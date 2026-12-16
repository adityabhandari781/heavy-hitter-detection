# Adaptive Heavy Hitter

A local Python prototype for finding frequent source IPs in a request stream. It uses a fixed 40 KiB Count-Min Sketch and an indexed Space Saving heap. The detector counts in 10,000-request tumbling windows and uses only the previous window's replacement rate to choose the next window's candidate capacity.

## Run on Windows

Requires Python 3.12–3.14 and uv. Run these commands in PowerShell from this directory. uv creates and manages the local `.venv` automatically.

```powershell
uv run --locked python check.py
uv run --locked --extra dashboard python -m streamlit run dashboard.py --server.address 127.0.0.1
```

Open `http://127.0.0.1:8501` for the dashboard.

Start a replay with the default synthetic pilot or upload a CSV. The dashboard shows estimated top 10, estimated 1% heavy hitters, measured update throughput, and capacity decisions. A fixed detector can replay the same source for a visual comparison.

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
