# Implementation checklist

- [x] Detector and replay. Verify upper estimates, heap indexing, window boundaries, and pilot counts.
- [x] Evaluation and exports. Verify matched held-out runs, timings, state accounting, and detection metrics.
- [x] Dashboard and report. Exercise a live replay and document the measured tradeoffs.

## Kafka replay on Windows

### 1. Round-trip a short replay through Kafka

Set up the broker and optional Python client. Build the publisher and consumer transport around the existing generator, CSV reader, and event schema.

- [ ] Run `docker info`, start Compose, and verify the topic has one partition, one replica, and the configured retention. Confirm the broker port is bound to loopback.
- [ ] Run `uv run --locked --with confluent-kafka==2.16.2 python check_kafka.py --broker` against a dedicated test topic. Verify ordered delivery of a short fixture, an acknowledged end marker, and a publisher failure reported by a nonzero exit status.
- [x] Run `check_kafka.py` without a broker using the project Python for decoding, malformed payloads, and rejection handling.

Dependencies: None. Likely files: `compose.yaml`, `pyproject.toml`, `uv.lock`, `kafka_replay.py`, `check_kafka.py`.

### 2. Show Kafka replay in the dashboard

Add Kafka to source selection and connect the consumer to the shared reporting path.

- [ ] Verify an idle input keeps the last snapshot visible and accumulating state resumes on the next event. Check that malformed records count as rejections, including during bursts of invalid input.
- [ ] Verify an end marker emits one final partial window when needed and no empty window after an exact boundary. Verify Stop and a second replay close or replace the previous consumer and the second replay starts with fresh state.
- [ ] Run the detector, dashboard, and Kafka checks. Compare Kafka and direct replay on identical inputs for accepted counts, window boundaries, rankings, threshold hits, active capacities, and decisions. Compare deterministic fields only.

Dependencies: Task 1. Likely files: `dashboard.py`, `detector.py`, `workload.py`, `kafka_replay.py`, `check_kafka.py`.

Local verification passed for the detector, synthetic dashboard replay, Kafka dashboard input with a simulated consumer, and the Compose config. The live broker checks remain open. Docker Desktop could not start from the restricted session because its log directory was inaccessible.

### Windows checkpoint

- [ ] Run the seed-42 pilot from PowerShell through Kafka and verify 200,000 accepted events in 20 windows. Try a pause during publishing and a broker outage. Verify that the browser remains responsive, offers Stop, and displays a broker error when the connection fails.
- [ ] Verify Synthetic and CSV dashboard replay and the CLI check with the broker stopped. Record the observed Docker footprint and the distinction between Kafka replay timing and detector benchmark timing.

### 3. Document the Windows demo

Add the tested commands and source-selection sequence to the README. Include expected status messages, broker stop/restart steps, retention and disk space, and a troubleshooting note for Docker engine or port errors.

- [ ] Follow the README from a fresh terminal and verify the documented startup, replay, and shutdown sequence.

Dependencies: Windows checkpoint. Likely file: `README.md`.
