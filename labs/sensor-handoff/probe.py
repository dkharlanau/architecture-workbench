"""Run only against disposable loopback brokers. Each case uses a fresh destination."""
import argparse
import json
import sqlite3
from contextlib import closing
from importlib.metadata import version
from pathlib import Path
from tempfile import TemporaryDirectory
from time import monotonic, sleep
from uuid import uuid4

HOST = "127.0.0.1"
EVENT = "evt-42"
CONTROL = "control-43"


def require(condition, message):
    if not condition:
        raise RuntimeError(message)


READING = {"sensor": "sensor-17", "id": EVENT, "celsius": 21.5}


def encode(payload):
    return json.dumps(READING if payload == EVENT else {"id": CONTROL})


def decode(raw):
    data = json.loads(raw)
    require(data in (READING, {"id": CONTROL}), "Unexpected reading")
    return data["id"]


def save_reading(store, payload):
    require(payload == EVENT, "Unexpected control in sink")
    with store:
        store.execute("INSERT OR IGNORE INTO readings VALUES (?, ?, ?)",
                      (payload, READING["sensor"], READING["celsius"]))


class Kafka:
    client = "confluent-kafka"

    def __init__(self, name, expiry):
        from confluent_kafka import Producer, TopicPartition
        from confluent_kafka.admin import AdminClient, NewTopic
        self.name = name
        self.config = {"bootstrap.servers": HOST + ":29092"}
        self.partition = TopicPartition(name, 0)
        self.admin = AdminClient(self.config)
        settings = {"retention.ms": "2000", "segment.ms": "500", "cleanup.policy": "delete"} if expiry else {}
        topic = NewTopic(name, 1, 1, config=settings)
        self.admin.create_topics([topic], request_timeout=10)[name].result(15)
        self.pub = Producer({**self.config, "acks": "all", "message.timeout.ms": 8000})
        self.extra = {"topic_settings": settings, "offsets_read": []}

    def publish(self, payload):
        delivered = []
        self.pub.produce(self.name, key="sensor-17", value=encode(payload),
                         on_delivery=lambda err, msg: delivered.append(err))
        self.pub.flush(10)
        require(delivered == [None], "Kafka publish failed")

    def connect(self):
        from confluent_kafka import Consumer
        self.sub = Consumer({**self.config, "group.id": self.name, "enable.auto.commit": False,
                             "enable.auto.offset.store": False, "auto.offset.reset": "earliest"})
        self.sub.assign([self.partition])

    def read(self, ack, persist):
        msg = self.sub.poll(12)
        require(msg is not None and not msg.error(), f"Kafka poll failed: {msg}")
        self.extra["offsets_read"].append(msg.offset())
        payload = decode(msg.value())
        if persist:
            persist(payload)
        if ack:
            self.sub.commit(message=msg, asynchronous=False)
        return payload

    def disconnect(self):
        self.sub.close()

    def expire(self):
        # On cold starts cleanup may begin after both messages would expire.
        # Wait for observed deletion before sending the fresh control.
        self.connect()
        try:
            deadline = monotonic() + 65
            while monotonic() < deadline:
                low, high = self.sub.get_watermark_offsets(self.partition, timeout=4)
                if low == 1 and high == 1:
                    self.publish(CONTROL)
                    self.extra["earliest_offset"] = low
                    return
                sleep(0.1)
            raise RuntimeError("Retention did not advance to offset 1")
        finally:
            self.disconnect()

    def close(self):
        self.admin.delete_topics([self.name], request_timeout=10)[self.name].result(15)


class Rabbit:
    client = "pika"

    def __init__(self, name, expiry):
        import pika
        self.pika = pika
        self.name = name
        self.expiry = expiry
        self.conn = pika.BlockingConnection(pika.ConnectionParameters(HOST, 25672, heartbeat=30))
        self.pub = self.conn.channel()
        self.pub.queue_declare(queue=name, durable=True, arguments={"x-queue-type": "classic"})
        self.pub.confirm_delivery()
        self.extra = {"redelivered": []}

    def publish(self, payload):
        ttl = "1000" if self.expiry and payload == EVENT else None
        props = self.pika.BasicProperties(delivery_mode=2, expiration=ttl)
        self.pub.basic_publish("", self.name, encode(payload).encode(), properties=props, mandatory=True)

    def connect(self):
        self.sub = self.conn.channel()

    def read(self, ack, persist):
        msg, _, body = self.sub.basic_get(self.name, auto_ack=False)
        require(msg is not None, "No RabbitMQ message")
        self.extra["redelivered"].append(msg.redelivered)
        payload = decode(body)
        if persist:
            persist(payload)
        if ack:
            self.sub.basic_ack(msg.delivery_tag)
        return payload

    def disconnect(self):
        self.sub.close()

    def expire(self):
        sleep(2)
        self.publish(CONTROL)

    def close(self):
        self.pub.queue_delete(self.name)
        self.conn.close()


class Hive:
    client = "paho-mqtt"

    def __init__(self, name, expiry):
        import paho.mqtt.client as mqtt
        self.mqtt = mqtt
        self.name = name
        self.expiry = expiry
        self.extra = {"duplicate_flag": [], "session_resumed": []}
        self.pub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, protocol=mqtt.MQTTv5)
        self.pub.connect(HOST, 21883)
        self.pub.loop_start()
        self.connect(first=True)
        self.disconnect()

    def connect(self, first=False):
        from queue import Queue
        mqtt = self.mqtt
        self.received = Queue()
        ready = Queue()
        self.sub = mqtt.Client(mqtt.CallbackAPIVersion.VERSION2, client_id=self.name,
                               protocol=mqtt.MQTTv5, manual_ack=True)
        def connected(client, userdata, flags, reason, props):
            self.extra["session_resumed"].append(flags.session_present)
            if first:
                client.subscribe(self.name, qos=1)
            else:
                ready.put(flags.session_present and not reason.is_failure)
        self.sub.on_connect = connected
        self.sub.on_subscribe = lambda c, u, mid, codes, p: ready.put(codes[0].value == 1)
        self.sub.on_message = lambda c, u, msg: self.received.put(msg)
        props = mqtt.Properties(mqtt.PacketTypes.CONNECT)
        props.SessionExpiryInterval = 60
        self.sub.connect(HOST, 21883, clean_start=first, properties=props)
        self.sub.loop_start()
        require(ready.get(timeout=6), "MQTT session or subscription failed")

    def publish(self, payload):
        props = self.mqtt.Properties(self.mqtt.PacketTypes.PUBLISH)
        if self.expiry and payload == EVENT:
            props.MessageExpiryInterval = 1
        token = self.pub.publish(self.name, encode(payload), qos=1, properties=props)
        token.wait_for_publish(6)
        require(token.is_published(), "MQTT publish timeout")

    def read(self, ack, persist):
        msg = self.received.get(timeout=6)
        self.extra["duplicate_flag"].append(msg.dup)
        payload = decode(msg.payload)
        if persist:
            persist(payload)
        if ack:
            require(self.sub.ack(msg.mid, msg.qos) == 0, "PUBACK failed")
        return payload

    def disconnect(self):
        self.sub.disconnect()
        self.sub.loop_stop()

    def expire(self):
        sleep(2)
        self.publish(CONTROL)

    def close(self):
        self.pub.disconnect()
        self.pub.loop_stop()


def scenario(driver, case, path):
    bridge = driver("wb105-" + uuid4().hex, case == "expiry")
    seen = []
    def receive(ack=True, persist=None):
        bridge.connect()
        try:
            seen.append(bridge.read(ack, persist))
        finally:
            bridge.disconnect()
    try:
        with closing(sqlite3.connect(path)) as store:
            store.execute("CREATE TABLE readings (id TEXT PRIMARY KEY, sensor TEXT, celsius REAL)")
            def save(payload):
                save_reading(store, payload)
            # The subscriber is offline for the publish in every run.
            if case != "unsent":
                bridge.publish(EVENT)
            if case == "unsent":
                bridge.publish(CONTROL)
                receive()
            elif case == "expiry":
                bridge.expire()
                receive()
            elif case == "early":
                receive()
                # No local write. Reconnect after the checkpoint.
                bridge.publish(CONTROL)
                receive()
            elif case == "lost":
                receive(ack=False, persist=save)
                receive(persist=save)
            else:
                receive(persist=save)
            count, = store.execute("SELECT COUNT(*) FROM readings WHERE id=?", (EVENT,)).fetchone()
            return {"received": seen, "saved": count, "values": [r[0] for r in store.execute("SELECT celsius FROM readings")], **bridge.extra}
    finally:
        bridge.close()


def verify(cases):
    expected = {"unsent": ([CONTROL], 0), "offline": ([EVENT], 1), "lost": ([EVENT, EVENT], 1),
                "early": ([EVENT, CONTROL], 0), "expiry": ([CONTROL], 0)}
    for name, result in expected.items():
        row = cases[name]
        require((row["received"], row["saved"]) == result, f"Unexpected {name}: {row}")


if __name__ == "__main__":
    drivers = {"kafka": Kafka, "rabbitmq": Rabbit, "hivemq": Hive}
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("broker", choices=drivers)
    parser.add_argument("--server-version", required=True, help="Version from the local startup log")
    args = parser.parse_args()
    driver = drivers[args.broker]
    cases = {}
    with TemporaryDirectory() as folder:
        for case in ("unsent", "offline", "lost", "early", "expiry"):
            cases[case] = scenario(driver, case, Path(folder) / case)
    print(json.dumps({"reading": READING, "broker": args.broker, "server": args.server_version,
                      "client": driver.client + " " + version(driver.client), "cases": cases}, indent=2))
    verify(cases)
