---
name: sensor-lab
description: Run a disposable local telemetry experiment, trace one reading through HiveMQ and Kafka, compare RabbitMQ and explain a missing or repeated event.
---

# Investigate the missing minute

Read [LAB-004](../../labs/sensor-handoff/README.md). Ask the learner to predict
the number of Kafka records and database rows before opening the trace.

1. Choose a fresh local experiment or recorded evidence. For a fresh run use
   `./Run\ Sensor\ Lab.command --no-open` from the repository root on a supported
   Mac. Check the exit status and use the dated folder printed by this run.
   A failed run leaves the last successful report in place. Do not present that
   file as a fresh result. Leave unrelated services and ports alone.
2. Read bridge.json. Count evt-42 separately from control-43 in mqtt and kafka.
   Show the positions and the row. Compare normal, early and lost. Locate
   the last confirmed copy before suggesting a recovery.
3. Open kafka.json, rabbitmq.json and hivemq.json. Compare offline with
   expiry. Explain the difference between a consumer reading offset 0 twice
   and the bridge producing at offsets 0 and 1. Treat EMS as a plan only.
4. Return the report path, a small table and one decision. Name who owns
   recovery and what would change the choice. Ask what happens if the same
   ID carries a new value. This fixed-payload experiment cannot settle it.

Use synthetic inputs only. Never connect to customer systems. If installation
is unavailable, report the dependency and offer the labelled reference traces.
