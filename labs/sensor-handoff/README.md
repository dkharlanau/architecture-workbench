# LAB-004 · Where did the sensor reading go?

## Start here · The missing minute

At 09:42 the greenhouse sensor sent a reading. The next minute arrived, but the chart has a hole. A colleague suggests replaying Kafka. Before you agree, ask which system saw the missing event last.

This story uses synthetic times. The recorded reading is real lab input. Start with one prediction. If the bridge says “done” a moment too soon, how many copies can Kafka give you?

### One launch on Apple silicon

Use a local project folder without spaces. This launcher was tested on an Apple silicon Mac with Python 3.15, Homebrew in /opt/homebrew, Command Line Tools, OpenSSL 4 and uv. The first run needs internet access and several GB of free space. If uv or the required OpenSSL library is missing, install the missing package with Homebrew using `brew install uv` or `brew install openssl@4`.

Double-click [Run Sensor Lab.command](../../Run%20Sensor%20Lab.command) or use the following command at the repository root.

```sh
./Run\ Sensor\ Lab.command
```

1. **Prepare** — The launcher creates .workbench/sensor-kit, verifies downloaded Java, Kafka and HiveMQ archives against pinned checksums and installs the Python clients in a local environment. It extracts Homebrew bottles for Erlang and RabbitMQ, adjusts local paths and signs the relocated Erlang crypto library locally. It registers no background services. Homebrew versions can change. The dated report identifies the RabbitMQ package used.
2. **Run** — Each server listens on loopback. The launcher creates a new Kafka store and RabbitMQ database. Each test gets a new destination. Expect a pause during Kafka cleanup. The launcher waits up to 65 seconds for the first offset to advance.
3. **Investigate** — The servers stop and the completed report opens in the browser. Choose **Take the incident challenge**. Pick your first action. Expand **Inspect the recorded messages** and compare Early acknowledgement with Retry. Count only evt-42. Open the independent Kafka tab to compare the two types of retry.

For a terminal session use `./Run\ Sensor\ Lab.command --no-open`. The dated folder contains logs, raw JSON and sensors.html. The latest successful page is .workbench/my-sensors.html. Keep the HTML or the four JSON reports for a review. The private runtime folder also contains local server state. Keep it private.

**If startup fails**, check the dated folder printed in the terminal. Read the relevant .log for startup or .err for a probe. A busy port stops the run. Check ports 21883, 29092, 29093, 25672, 35672 and 24369. Leave unrelated services alone. A failed run does not update the last successful page. To remove the installation after shutdown, remove only the generated .workbench/sensor-kit folder after saving any reports you need. Other platforms can use the reference replay or the manual setup below.

### Practise with three skills

- **Investigate** — “Use $sensor-lab. Run the experiment and let me predict the database row count before you explain it.”
- **Review** — “Use $distributed-process-review. What if the device loses power before sending? Identify the last copy, the person responsible and the test we still need.”
- **Design** — “Use $workbench-compose. The greenhouse has one dashboard and can tolerate a five-minute delay. Compare a direct writer with a Kafka bridge. What would justify the extra service?”

### The business rule

A sensor reports 21.5 °C. Operations needs one saved reading per event and a visible gap if a reading cannot be recovered. The bridge is a small Python program that copies an event between systems.

```text
sensor-17 creates evt-42
    ↓  no send? check the device buffer
HiveMQ CE keeps a message for the subscribed bridge
    ↓  bridge replies too early? no further delivery in this run
Python bridge sends evt-42 to Kafka
    ↓  no reply to HiveMQ? the bridge may forward twice
Kafka holds the history
    ↓  consumer falls behind retention? the oldest record disappears
SQLite stores one row per event ID
```

RabbitMQ and the planned EMS queue are separate alternatives. Neither sits inside the measured bridge.

## Give a three-minute demo

From the repository root run `python3 tools/workbench.py cycle` and open .workbench/sensors.html. For a terminal replay use `python3 tools/workbench.py demo sensors` or add `--json`. These commands read [recorded observations](evidence/). They work offline.

1. Show **Normal**. “The broker says it received the reading. Does that mean the database has it?” Pause for a prediction.
2. Choose **Early acknowledgement**. “The bridge told HiveMQ it was done before forwarding. Find evt-42 in the MQTT list. Where is it in Kafka?” Expand the messages. Only the later marker control-43 reached Kafka.
3. Choose **Retry**. “Kafka saved the event, but the bridge gave HiveMQ no reply. How many rows should we charge for?” Show the two Kafka positions, 0 and 1, and one saved reading.
4. Select **Kafka** and **Retry**. Here the reader saw position 0 twice. Compare one record read twice with two separate writes. Ask the audience which team owns the fix.

**Can we replay a missing reading?** Check the last confirmed copy. The Kafka group can revisit an earlier offset while retained. An event that never entered Kafka needs another source. A later marker proves that a later message got through. It cannot explain the earlier gap on its own.

## What the local runs measured

[Server versions](evidence/versions.log) came from startup logs. All cases used synthetic data, a fresh destination and the same ID. Counts exclude the marker. The table shows deliveries of evt-42 to the reader and rows saved.

| Fault or control | [Kafka 4.1.1](evidence/kafka.json) | [RabbitMQ 4.4.1](evidence/rabbitmq.json) | [HiveMQ CE 2026.6](evidence/hivemq.json) |
|---|---|---|---|
| Sender withholds the reading | 0 → 0 | 0 → 0 | 0 → 0 |
| Reader offline during send, returns in time | 1 → 1 | 1 → 1 | 1 → 1 |
| Reader saves, withholds reply, reconnects | 2 → 1, offset 0 twice | 2 → 1, redelivery flag | 2 → 1, duplicate flag |
| Reader confirms progress and skips save | 1 → 0 | 1 → 0 | 1 → 0 |
| Reader returns after expiry | 0 → 0, earliest offset 1 | 0 → 0 | 0 → 0, session resumed |

| [Python bridge](evidence/bridge.json) | MQTT deliveries | Kafka records | Saved rows |
|---|---:|---:|---:|
| Normal | 1 | 1 | 1 |
| Reply before forwarding | 1 | 0 | 0 |
| Forward, withhold reply, reconnect | 2 | 2 | 1 |

The code deliberately omits a reply or write and reconnects. This tests ordering at a known point. The unsent case models a device gap. No physical radio, packet drop, server crash, cluster failover, vendor connector, production load or permanent loss was measured. A single marker bounds the observation. The in-memory bridge database shows the final contents during that run. No durability across restarts was tested.

## Repeat on disposable local servers

Use fresh installations with the versions above. Check licence terms before use. This run used macOS arm64, Temurin 21, Erlang 29.2, Python 3.12 and [pinned clients](requirements.txt). All listeners below are for a local lab. Keep them isolated. Do not point the probes at shared data. They create and delete temporary topics and queues. Use a separate terminal per server, starting at the repository root. Set K and H to absolute paths to fresh Kafka and HiveMQ CE distributions, and put java, Erlang and rabbitmq-server on PATH.

**Kafka** uses a single combined node, one partition and replication factor one. Format only the new temporary directory.

```sh
D=$(mktemp -d) && cp labs/sensor-handoff/config/kafka.properties "$D/" && cd "$D" || exit 1
"$K/bin/kafka-storage.sh" format --standalone -t "$("$K/bin/kafka-storage.sh" random-uuid)" -c kafka.properties &&
"$K/bin/kafka-server-start.sh" kafka.properties
```

The publisher waits for all replicas, which means one here. The consumer assigns partition 0, disables automatic offset storage and commits, and resumes the same group. It starts at the earliest available position if no commit exists. For expiry, set retention to 2 seconds and segment time to 500 ms. The reference run used a marker after 800 ms to start another segment. On a cold start the first cleanup can come later. The launcher now waits for offset 0 to disappear before sending the marker. Both runs require the earliest offset to reach 1. See [offsets](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html) and [log retention](https://kafka.apache.org/41/implementation/log/).

**HiveMQ CE** uses a fresh installation with the local example access extension. Copy only into a disposable distribution.

```sh
cp labs/sensor-handoff/config/hivemq.xml "$H/conf/config.xml" &&
HIVEMQ_JMX_ENABLED=false JAVA_OPTS='-Xmx384m -XX:ActiveProcessorCount=4' bash "$H/bin/run.sh"
```

Use MQTT 5, subscribe before publishing, QoS 1 in both directions, manual PUBACK and no retained message. Reconnect with the same ID and a 60-second session. For expiry, give the message one second and wait two. Check the session flag separately. See [HiveMQ CE](https://github.com/hivemq/hivemq-community-edition) and [MQTT sessions](https://www.hivemq.com/blog/mqtt-essentials-part-7-persistent-session-queuing-messages/).

**RabbitMQ** uses a durable classic queue, persistent messages, mandatory routing and publisher confirms. The worker uses manual acknowledgements and reopens its channel. The expiry test waits two seconds for a message with a lifetime of 1,000 ms. See [confirms](https://www.rabbitmq.com/docs/confirms) and [message expiry](https://www.rabbitmq.com/docs/ttl).

```sh
D=$(mktemp -d) || exit 1
export HOME="$D" RABBITMQ_CONFIG_FILE="$PWD/labs/sensor-handoff/config/rabbitmq.conf"
export ERL_EPMD_ADDRESS=127.0.0.1 ERL_EPMD_PORT=24369
export RABBITMQ_NODENAME=wb105@localhost RABBITMQ_NODE_IP_ADDRESS=127.0.0.1
export RABBITMQ_NODE_PORT=25672 RABBITMQ_DIST_PORT=35672
export RABBITMQ_MNESIA_BASE="$D/db" RABBITMQ_LOG_BASE="$D/log" RABBITMQ_ENABLED_PLUGINS_FILE="$D/enabled_plugins"
export RABBITMQ_SERVER_ADDITIONAL_ERL_ARGS="+S 4:4 -kernel inet_dist_use_interface {127,0,0,1}"
rabbitmq-server
```

**Run the probes** in another terminal. Read the server versions from the startup logs first. The version argument is a manual label. Save new runs separately and check the exit status and JSON before using results.

```sh
python3.12 -m venv .workbench/probes
. .workbench/probes/bin/activate
python -m pip install -r labs/sensor-handoff/requirements.txt
python labs/sensor-handoff/probe.py kafka --server-version 4.1.1
python labs/sensor-handoff/probe.py rabbitmq --server-version 4.4.1
python labs/sensor-handoff/probe.py hivemq --server-version 2026.6
python labs/sensor-handoff/bridge.py
```

Stop only the disposable servers after testing. Keep the version lines, configs and outputs. The offline regression command is `python3 -B -m unittest discover -s labs/sensor-handoff -v`.

## TIBCO EMS · WB-115 · Plan only

No EMS server was available. All outcomes below are questions. Confirm [activation](https://docs.tibco.com/pub/ems/10.5.1/doc/html/users-guide/running-ems-license.htm) and the target release with the platform owner. Record the server, client, storage, expiry and redelivery policies. Use one fresh queue per case, a persistent JMS message, and a separate non-transacted CLIENT_ACKNOWLEDGE receiving session. Keep only one outstanding message since a reply can cover previous deliveries. Check [EMS acknowledgement modes](https://docs.tibco.com/pub/ems/10.5.1/doc/html/c-and-cobol-reference/tibemsacknowledgemod.htm) and the installed JMS client guide.

```text
JMS producer → dedicated queue → consumer → commit SQLite → acknowledge
```

| Action | Question for the operator | Observed |
|---|---|---|
| Send only control-43 | Is evt-42 absent from the producer log and sink? | Unrun |
| Send evt-42 while receiver is closed, then reopen | Does it arrive and save once? | Unrun |
| Save, close without acknowledging, reopen | Is JMSRedelivered true and the row count still one? | Unrun |
| Acknowledge, omit save, reconnect and send marker | Is the marker next with zero rows for evt-42? | Unrun |
| Give evt-42 a 1,000 ms lifetime, wait two seconds, send marker without expiry | Does the marker arrive alone and what does expiry monitoring show? | Unrun |

Use a bounded receive timeout. Record timestamps, provider IDs, application IDs, delivery flags, saved values and queue depth. Treat a missing control as inconclusive. Keep credentials and keys private.

## Decision for a project

Start with the existing broker and a direct writer if one team needs only the latest readings. If an occasional gap is acceptable, document the tolerance and the cost of doing nothing. Add Kafka history when independent readers need replay and the team can support a second handoff. Agree on the maximum outage and allow time for catching up before setting retention.

The device team owns the send buffer and sequence numbers. The integration team waits for the next confirmed write before replying. The data team checks missing sequences and compares repeated values. This lab accepts one fixed payload. In a fleet, use a stable event identity across devices and restarts. Hold conflicting values for review. Reconsider the design if a gap goes undetected, catch-up exceeds retention or two retries create two business effects.
