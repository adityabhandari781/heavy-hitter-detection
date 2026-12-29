# Adaptive Heavy Hitter

A local Python prototype for finding frequent source IPs in a request stream. It counts in 10,000-request tumbling windows using Count-Min Sketch and an indexed Space Saving heap. The original adaptive policy changes candidate capacity from the previous window's replacement rate. The uncertainty-guided research variant certifies candidate completeness and adapts both candidate capacity and sketch width.

## Run on Windows

Run these commands in PowerShell from the project directory. Both setups require Python 3.12–3.14.

### Using pip

Create a fresh virtual environment and install the dependencies. If you already have a `.venv` managed by uv, use a different folder name throughout these commands.

```powershell
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install numpy==2.3.5 psutil==7.2.2 streamlit==1.67.0 altair==6.3.0
python check.py
python -m streamlit run dashboard.py --server.address 127.0.0.1
```

Replace `-3.13` with `-3.12` or `-3.14` if needed. If PowerShell blocks activation, use `.\.venv\Scripts\python.exe` in place of `python` in every command.

For the benchmarks, CSV generation and report commands below, start each command at `python` and keep the remaining arguments. For example, regenerate the report after the held-out runs with `python research_report.py`.

### Using uv

uv creates and manages the local `.venv` automatically.

```powershell
uv run --locked python check.py
uv run --locked --extra dashboard python -m streamlit run dashboard.py --server.address 127.0.0.1
```

### Dashboard

Open `http://127.0.0.1:8501` for the dashboard.

Start a replay with the default synthetic pilot or upload a CSV. The dashboard shows estimated top 10, estimated 1% heavy hitters, measured update throughput, and capacity decisions. A fixed detector can replay the same source for a visual comparison.

Select **Compare adaptive detectors** to feed both adaptive policies the same accepted events. The proposed method shows frequency bounds, confirmed and possible threshold heavy hitters, a bound on the frequency of any untracked key, certificate status, and the next configuration. The first comparison calibrates the feasible configurations. Select **mixed-shift** to demonstrate a uniform-to-burst-to-uniform distribution.

## Reproduce the uncertainty-guided study

```powershell
uv run --locked python check.py
uv run --locked python experiment.py benchmark --uncertainty --workloads pilot low-skew uniform near-threshold mixed-shift --seeds 42 43 --budget 131072 --output results/uncertainty-dev-128k.json
uv run --locked python experiment.py benchmark --uncertainty --workloads pilot low-skew uniform near-threshold mixed-shift --seeds 201 202 203 204 205 --budget 131072 --output results/uncertainty-heldout-128k.json
```

Repeat the held-out command with `--budget 262144` and `--budget 1048576`, and distinct filenames ending in `256k.json` and `1024k.json`. The research mode reports certificate coverage, ambiguous memberships, frequency intervals, widths, snapshot cost and sampled detector memory alongside accuracy and update-only timing.

See the [research report](docs/uncertainty-research-report.md) for the proof, comparisons, and limitations. A completeness certificate means every true threshold heavy hitter is present among the candidates for the observed window. Exact-set certification additionally requires that no tracked key has an ambiguous membership.

## Replay through Kafka

**pip users** can install the Kafka client once in the same environment with `python -m pip install confluent-kafka==2.16.2`. Run the Docker commands below as written, then start the dashboard with the pip command above. In the second PowerShell window, activate the same environment and run `python kafka_replay.py publish --workload pilot --seed 42` when the dashboard says **Kafka is ready**. Use `python check_kafka.py --broker` for the broker check described below.

Open Docker Desktop in Linux containers mode and wait for the engine to start. In PowerShell, from this folder, start the broker and create the topic. If the topic command reports that the broker is still starting, retry it once the broker is ready.

```powershell
docker compose up -d
docker compose exec kafka /opt/kafka/bin/kafka-topics.sh --bootstrap-server 127.0.0.1:9092 --create --if-not-exists --topic heavy-hitter-events --partitions 1 --replication-factor 1 --config retention.bytes=250000000 --config retention.ms=86400000 --config segment.bytes=33554432 --config segment.ms=3600000
uv run --locked --extra dashboard --with confluent-kafka==2.16.2 python -m streamlit run dashboard.py --server.address 127.0.0.1
```

Select **Use Kafka input** and click **Start replay**. Wait for **Kafka is ready**, then publish from a second PowerShell window in this folder. The consumer starts at the end of the topic each time, so start it before the publisher. Run one publisher replay at a time.

```powershell
uv run --locked --with confluent-kafka==2.16.2 python kafka_replay.py publish --workload pilot --seed 42
```

For a CSV, use `publish --csv results/pilot.csv`. The seeded pilot produces 200,000 events in 20 windows. To run the broker check, create a second topic named `heavy-hitter-test` with the same topic command and run `uv run --locked --with confluent-kafka==2.16.2 python check_kafka.py --broker`. Omit `--broker` to run the replay checks without Kafka.

`docker compose stop` stops the broker and keeps its volume. Start it again with `docker compose up -d`. If Docker reports a missing Linux engine, check `docker info` in a regular PowerShell window after opening Docker Desktop. This setup uses local port 9092. Allow about 1–2 GB extra disk space. The replay topic targets 250 MB or 24 hours of retention, with segment-based cleanup.

## Reproduce the experiment

```powershell
uv run --locked python experiment.py generate results/pilot.csv
uv run --locked python experiment.py benchmark --output results/benchmark-windows.json
uv run --locked python experiment.py benchmark --csv results/pilot.csv --output results/pilot.json
```

The copied `results/benchmark.json` contains the original Linux measurements. The command above saves Windows measurements to `results/benchmark-windows.json`. It runs the pilot and three stress workloads across held-out seeds 101–105. For a short run, pass `--workloads uniform --seeds 101`. The generated pilot defaults to seed 42 and uses the NumPy version from the brief.

A replay CSV requires `event_id`, `event_time`, and `item_id`. IDs are positive and strictly increasing. Times are finite, nonnegative and strictly increasing. Invalid rows are rejected before window assignment. Optional `source_ip` and `phase` columns describe the synthetic workload. The detector uses the integer key and derives the displayed IP from it.

Window summaries include estimated counts, accuracy metrics, sampled detector-owned state and process RSS. Timing uses a separate update-only replay. A third pass samples individual updates for latency percentiles. The benchmark stages the keys offline so every method receives the same events and the core timing excludes ingestion, UI rendering, and profiling. Undefined precision and recall are JSON `null`.

The result file records the software and hardware environment, calibrated memory estimates, and per-window decisions. See [the project brief](docs/Adaptive_Heavy_Hitter_Project_Components.pdf) and [the experiment report](docs/experiment-report.md).
