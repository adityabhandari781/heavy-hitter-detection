# Adaptive heavy hitter implementation

The project brief in docs defines the acceptance criteria. Use a bounded single-process detector and keep exact counts on the evaluation side. Share ingestion and snapshot semantics across the CLI and dashboard. Calibrate detector-owned memory separately from the timing run.

## Kafka replay on Windows

Add Kafka as an optional dashboard source. The demo uses one local broker, one partition, and one publisher replay at a time. The publisher reads the seeded generator or a CSV. The dashboard consumes the replay while it is running and uses the existing event validation, detector, and 10,000-event windows.

### How a replay works

1. Start a single Apache Kafka broker in KRaft mode with Docker Compose. Bind the advertised client endpoint to `127.0.0.1:9092` on the Windows host and persist broker data in a Docker volume. Create a `heavy-hitter-events` topic with one partition and replication factor one.
2. Select **Kafka** in the dashboard and start the replay. Once the consumer has assigned the partition at its current end offset, show that it is ready. Then start the Python publisher in a separate PowerShell window. Starting at the current end and creating fresh ingestion and detector state for each replay allows event IDs to restart at one while old messages remain in the topic.
3. Publish compact JSON events with `event_id`, `event_time`, `item_id`, and optional `phase`. Check delivery acknowledgments and publish an end-of-replay marker after the events are acknowledged. Route malformed messages to the existing rejection counter. Control messages do not count as events.
4. Bound the number of records consumed and time spent processing per dashboard refresh, including rejected records. Keep the last snapshot visible when Kafka has no message ready. An end marker finalizes any partial window and closes the consumer. Stop, restart, and fatal broker errors also close the consumer. Show connection failures and allow a new replay to start from a fresh offset.

The current `reports()` iterator looks ahead to detect the final partial window. Add a way to distinguish temporary input pauses from the end of a replay while sharing the existing reporting logic. Preserve the approximately 0.5-second dashboard refresh and keep the Synthetic and CSV options available. Keep benchmark timing on the current CLI path so broker and UI work stay outside algorithm timing.

### Storage

Use 250 MB (`250000000` bytes) and 24-hour topic retention, with 32 MiB segments and an hourly segment roll so low-volume logs can expire. Kafka deletes whole segments asynchronously, so retention is a target. Plan for about 1–2 GB of extra disk space with Docker Desktop already installed. The broker image is about 0.23 GB compressed and one generated pilot measured about 0.015 GB of JSON payload before broker overhead. Confirm the Docker engine is reachable before pulling the image and record the image and volume footprint during the Windows smoke test.

### Planned commands

```powershell
docker info
docker compose up -d
uv run --locked --extra dashboard --with confluent-kafka==2.16.2 python -m streamlit run dashboard.py --server.address 127.0.0.1
# After the dashboard says the consumer is ready, run this in a second PowerShell window.
uv run --locked --with confluent-kafka==2.16.2 python kafka_replay.py publish --workload pilot --seed 42
uv run --locked --with confluent-kafka==2.16.2 python check_kafka.py
uv run --locked --with confluent-kafka==2.16.2 python check_kafka.py --broker
uv run --locked python check.py
uv run --locked --extra dashboard python check_dashboard.py
docker compose stop
```

These commands describe the planned integration. The ordered work and checkpoints are in [the implementation checklist](todo.md).

### References

- [Apache Kafka Docker setup](https://kafka.apache.org/44/getting-started/docker/)
- [Apache Kafka topic retention settings](https://kafka.apache.org/44/configuration/topic-configs/)
- [Confluent Python consumer and producer API](https://docs.confluent.io/platform/current/clients/confluent-kafka-python/html/index.html)
- [Apache Kafka image sizes](https://hub.docker.com/r/apache/kafka/tags)
