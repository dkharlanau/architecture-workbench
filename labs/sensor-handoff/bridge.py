"""Forward the same sensor reading through HiveMQ CE and Apache Kafka."""
from contextlib import closing
import json
import sqlite3
from uuid import uuid4

from probe import CONTROL, EVENT, READING, Hive, Kafka, require, save_reading


def trace(case):
    name = "wb105-" + uuid4().hex
    with closing(Hive(name, False)) as source, closing(Kafka(name, False)) as history:
        source.publish(EVENT)
        seen = []

        def forward(ack, send):
            source.connect()
            try:
                seen.append(source.read(ack, history.publish if send else None))
            finally:
                source.disconnect()

        # Stop after the MQTT acknowledgement but before forwarding, or
        # stop after Kafka confirms the append but before MQTT acknowledgement.
        forward(case != "lost", case != "early")
        if case == "lost":
            forward(True, True)
        source.publish(CONTROL)
        forward(True, True)
        history.connect()
        records = []
        try:
            with closing(sqlite3.connect(":memory:")) as db:
                db.execute("CREATE TABLE readings (id TEXT PRIMARY KEY, sensor TEXT, celsius REAL)")

                def sink(payload):
                    if payload != CONTROL:
                        save_reading(db, payload)

                for _ in range(4):
                    records.append(history.read(True, sink))
                    if records[-1] == CONTROL:
                        break
                rows = db.execute("SELECT * FROM readings").fetchall()
        finally:
            history.disconnect()
        expected = {"early": 0, "normal": 1, "lost": 2}[case]
        require(records == [EVENT] * expected + [CONTROL], "Unexpected log sequence")
        require(len(rows) == min(expected, 1), "Unexpected row count")
        return {"mqtt": seen, "kafka": records, "offsets": history.extra["offsets_read"],
                "dup": source.extra["duplicate_flag"], "rows": rows}


if __name__ == "__main__":
    print(json.dumps({"reading": READING, "cases": {k: trace(k) for k in ("normal", "early", "lost")}},
                     indent=2))
