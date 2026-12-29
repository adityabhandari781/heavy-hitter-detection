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

## Research extension — uncertainty-guided adaptation

**Status:** proposed implementation. See the research checklist in [todo.md](todo.md).

### Objective and scope

Determine whether an uncertainty-guided controller can identify threshold heavy hitters with less measured detector memory or better accuracy than fixed and replacement-rate policies on changing traffic, and demonstrate both controllers side by side on the same Kafka replay.

The target is a few days on one Windows laptop with the existing Python, NumPy, Streamlit and Kafka setup. Retain the 10,000 accepted-event tumbling window, inclusive 1% threshold and top-10 ranking from the project brief. The original detector and benchmark remain available as reference methods. Reuse the existing ingest, sketch, indexed heap, timing and reporting code. Exact counts are available only to the offline evaluator.

### Motivation and preliminary evidence

The original [experiment report](../docs/experiment-report.md) shows that uniform traffic causes candidate growth even without true 1% heavy hitters. On the pilot, the 128-slot Space Saving baseline achieved the same top-10 precision as the original adaptive hybrid with 25.8 KiB versus 108.2 KiB of average sampled detector state. The new controller must be compared against that strong baseline as well as the fixed 512-slot hybrid.

A development-only probe on seed 42 with fixed capacity 64 and sketch width 2048 produced the following number of windows for which all true threshold heavy hitters could be certified as present in the candidate set. The probe checked every reported bound against exact frequencies.

| Workload | Space Saving bound | Combined raw sketch bound | Combined residual sketch bound |
|---|---:|---:|---:|
| Pilot | 20/20 | 20/20 | 20/20 |
| Low-skew | 0/4 | 0/4 | 4/4 |
| Uniform | 0/4 | 4/4 | 4/4 |
| Near-threshold | 0/4 | 4/4 | 4/4 |
| Total | 20/32 | 28/32 | 32/32 |

Ambiguous tracked classifications did not decrease in this probe. This evidence motivates testing a policy based on coverage and uncertainty. A reproducible check, held-out experiments, memory accounting and prior-art review are required before claiming improved performance or originality.

### Algorithm specification

In an insertion-only window with `n > 0` accepted unit-weight events, define the integer threshold `T = ceil(n / 100)`. Each tracked key `x` has a Space Saving estimate `c(x)` and inherited error `e(x)`. Its known lower bound is `L(x) = c(x) - e(x)`. The true count satisfies `L(x) <= f(x) <= c(x)`. Count-Min Sketch (CMS) also supplies an upper bound.

For each sketch row `j`, compute a temporary residual counter array:

```text
R[j,b] = C[j,b] - sum(L(x) for tracked x with h_j(x) == b)
U(x)   = min(c(x), L(x) + min_j R[j,h_j(x)])
Bss    = minimum tracker count if the tracker is full, otherwise 0
Braw   = min(Bss, min_j max_b C[j,b])
B      = min(Bss, min_j max_b R[j,b])
```

All subtracted counts are guaranteed contributions. A residual bucket contains nonnegative residual frequencies of tracked keys and the full frequencies of untracked keys. Therefore each tracked count lies in `[L(x), U(x)]`, and every untracked count is at most `B`. The raw sketch and residual bounds are deterministic for this positive-update, non-overflowing representation. Show the following conditions explicitly:

- Confirmed heavy hitter when `L(x) >= T`.
- Possible heavy hitter when `L(x) < T <= U(x)`.
- Below threshold when `U(x) < T`.
- Candidate completeness certified when `B < T`. Every true heavy hitter belongs to the tracked set, even if some tracked memberships are ambiguous.
- Exact threshold set certified when candidate completeness holds and there are no possible-but-unconfirmed keys.

The strict inequality at the inclusive threshold is essential. An empty window has no certificate. Keep the estimated top-10 ranking available separately, with deterministic ties; candidate completeness is a threshold-query guarantee. The improved upper bound can tighten point estimates, but a wide Space Saving lower interval can still prevent confirmation. Preserve sketch counters during query-time residual computation. With depth d, width w and m tracked keys, a direct residual implementation costs O(d(w + m)) per snapshot and O(dw) scratch space, in addition to ranking and returned bounds. Charge residual scratch, returned bounds and any allocations during resizing to measured peak detector cost. Compute certification on demand at the shared reporting cadence and completed windows, with no exact counts or unbounded state in the detector.

### Controller and configuration policy

Implement the candidate-only uncertainty policy first at the original width, then extend it to joint candidate and sketch-width decisions. Use the existing five sketch rows and seeded hashes. Explore candidate capacities 32, 64, 128, 256 and 512 and widths 512, 1024, 2048 and 4096. Calibrate feasible configurations on the local runtime, including temporary snapshot and transition costs. Start with capacity 64 and width 2048 when feasible, otherwise choose a feasible starting pair using a documented deterministic rule. The default 1 MiB allowance and tighter measured budgets should be supported when a comparable configuration fits.

Initial policy to tune on development seeds 42 and 43, then freeze:

| Observed window | Initial decision rule |
|---|---|
| B >= T | Grow the dimension supplying the smaller of the two unseen bounds (heap minimum or residual row maximum), since it is the tighter existing constraint. If that step cannot fit, try the other feasible growth step. |
| B < T and tracked membership is ambiguous | Grow the candidate capacity if the Space Saving interval is the main source of ambiguity. Try a wider sketch if the residual sketch upper bound is the tighter constraint for most ambiguous candidates. Treat this as a heuristic, since a higher width cannot directly raise a weak lower bound. |
| Candidate set complete and no ambiguity during two consecutive full windows | Try a single feasible shrink step with the largest calibrated memory saving. Reset the stability streak after resizing. |
| Neither viable growth nor shrink step | Retain the present configuration and record the capacity or budget constraint. |

Use one-step changes on the configured grid, deterministic tie-breaking and the same two-window shrink hysteresis as the existing controller. For the joint policy, an optional adjacent trade between width and slots may be evaluated if a growth step is blocked by the hard configuration allowance. Record every observed certificate, active configuration, next configuration, reason, elapsed decision time and whether a budget constraint prevented a requested change. Resize only at complete window boundaries before ingesting the next event, since the summaries reset there. An incomplete final window has no next-window decision. Certificates describe observed events in the current window; future traffic may invalidate previous assumptions. Evaluate reaction to unexpected distribution changes and oscillations explicitly.

### Evaluation protocol

- Keep the original benchmark and Linux/Windows result files. Add an opt-in research mode to `experiment.py` with an explicit research output path and retain existing CLI and result fields.
- Compare exact offline counts, the original fixed Space Saving and hybrid baselines (including the strongest feasible fixed configuration), original replacement-rate adaptive, fixed certified hybrid, candidate-only uncertainty adaptive, and joint-width uncertainty adaptive. Include the raw versus residual completeness bound as an ablation. Run all methods on identical accepted events and windows.
- Use seed 42 to reproduce the probe and seed 43 for development stress checks. Freeze policies, hash seeds, thresholds, workloads and configuration grids before evaluating fresh held-out seeds 201–205. Run pilot, low-skew, uniform, and near-threshold workloads. Add a controlled uniform-to-burst-to-uniform workload with changes that cross window boundaries, so the current-window certificate and next-window reaction can be evaluated separately.
- Recalibrate every measured memory budget on Windows. Start with 128 and 256 KiB as tight comparison points and retain 1 MiB as the original allowance. Record which methods and configuration pairs fit. Compare across the same maximum allowances and report total measured detector state, average and peak resident state, scratch memory and snapshot/transition peaks. Exact counting remains the accuracy oracle, with its own reported cost.
- Preserve existing threshold precision/recall, false positives/negatives, top-10 precision/recall, relative frequency error, delay and miss rates. Add candidate completeness coverage, exact-set certification coverage, ambiguous/confirmed counts, interval width and violations, active sketch width and capacity history. Report threshold F1 wherever denominators permit. Record update-only throughput separately from snapshot certification and controller latency, end-to-end detector throughput, and Kafka/UI timing. Use paired summaries and variability across held-out seeds; disclose undefined metrics and include a memory/accuracy trade-off plot.
- Research success means every asserted certificate agrees with exact ground truth on all tested snapshots, configurations respect the measured allowance, and the comparison is reproducible. Evidence for the algorithmic hypothesis is a better memory/accuracy or memory/certification trade-off against strong fixed and adaptive baselines at matched budgets. Report negative findings, including rankings under uniform traffic, overhead, and near-threshold ambiguity, if the proposed method loses.
- If time and storage allow, evaluate a small reproducible sample of anonymized network traffic from MAWI, preserving packet order through the existing CSV schema and recording trace date, extraction and sample size. A synthetic heavy hitter is a traffic-frequency measurement. Attack classification would require separate evidence.

### Live demonstration

Add an optional **Compare adaptive detectors** view. It consumes one validated stream and updates the original adaptive and joint uncertainty-guided detectors with every event exactly once. Share window IDs, report intervals, pause and end handling. Avoid duplicating the input by running two independent consumers or buffering the stream. Preserve existing single-detector modes for Synthetic, CSV and Kafka.

Display the two methods side by side with active/next capacity, sketch width, memory usage, update performance, estimated heavy hitters and decision explanation. Apply the same calibrated detector budget to each pane and account for the sum of both detectors and shared replay overhead separately. Show the proposed detector's lower/upper frequency bounds, confirmed and possible counts, unseen bound against the current threshold, and completeness and exact-set certificate status. Completed-window charts and exports must align both methods. Keep the 0.5-second refresh target and lazily render historical charts. Label live memory and latency with their measurement scope. Use the existing producer, broker and topic for the demo.

### Implementation order and commands

The ordered checklist lives in [todo.md](todo.md#uncertainty-guided-research-extension). The work fits three focused days.

1. Day 1 — implement the bound and candidate-only controller, verify with the exact oracle on development data.
2. Day 2 — implement joint allocation, calibrate and profile, freeze settings and run held-out benchmarks.
3. Day 3 — integrate the comparison dashboard, verify Kafka replay, and write the measured research report and reproduction instructions.

The following commands define the planned interface. The `--uncertainty` flag and `mixed-shift` workload are to be implemented.

```powershell
uv run --locked python check.py
uv run --locked python check_kafka.py
uv run --locked --extra dashboard python check_dashboard.py
uv run --locked python experiment.py benchmark --uncertainty --workloads pilot low-skew uniform near-threshold mixed-shift --seeds 42 43 --budget 131072 --output results/uncertainty-dev-128k.json
uv run --locked python experiment.py benchmark --uncertainty --workloads pilot low-skew uniform near-threshold mixed-shift --seeds 201 202 203 204 205 --budget 131072 --output results/uncertainty-heldout-128k.json
uv run --locked python experiment.py benchmark --uncertainty --workloads pilot low-skew uniform near-threshold mixed-shift --seeds 201 202 203 204 205 --budget 262144 --output results/uncertainty-heldout-256k.json
uv run --locked --extra dashboard --with confluent-kafka==2.16.2 python -m streamlit run dashboard.py --server.address 127.0.0.1
```

Repeat the research benchmark at the original allowance (1048576 bytes) with an independent output file. For Kafka startup and publishing, use the existing README sequence. No new runtime service or library is required for this extension.

### Risks and scope

| Risk | Mitigation |
|---|---|
| Certified candidates may still have uncertain true counts | Display distinct coverage and exact-set statuses. Validate both against ground truth. |
| Residual scans or a wider sketch can cost more than saved candidate memory | Include scratch, transition, snapshot latency and equal-budget fixed baselines. |
| Previous-window signals cannot predict abrupt changes | Evaluate mixed-shift replay and limit shrink frequency with hysteresis. |
| Held-out data influences policy selection | Freeze settings using development seeds and keep any later changes for a fresh evaluation. |
| Kafka engine is unavailable in the restricted session | Verify the shared topology with the simulated consumer and complete live parity on the user's running Windows broker when available. |

The few-day scope focuses on threshold estimation and resource allocation on one laptop. A multi-partition distributed study, sliding windows, subnet analytics and automated mitigation are future research directions. Real trace ingestion is secondary to a complete, reproducible core comparison.

### Research context

- [Metwally et al., Space Saving and frequent/top-k guarantees](https://cs.ucsb.edu/sites/default/files/documents/2005-23.pdf)
- [Cormode and Muthukrishnan, Count-Min Sketch](https://www.cs.ox.ac.uk/people/graham.cormode/pubs/html/CormodeMuthukrishnan04CMJalg.html)
- [DREAM, adaptive measurement resource allocation (SIGCOMM 2014)](https://doi.org/10.1145/2619239.2626291)
- [ChameleMon, adaptive measurement attention (SIGCOMM 2023)](https://arxiv.org/abs/2301.00615)
- [SketchPlan, resource-aware sketch configuration (IMC 2024)](https://doi.org/10.1145/3646547.3689016)
- [Cuckoo Heavy Keeper, throughput, memory and accuracy trade-offs (PVLDB 2025)](https://www.vldb.org/pvldb/vol18/p3149-ngo.pdf)
- [MAWI anonymized network traces](https://mawi.nezu.wide.ad.jp/mawi/)

Investigate prior work specifically on residual sketch inference and using candidate-completeness certificates for online allocation before making a novelty claim. The proof above follows existing one-sided bounds and sketch linearity; novelty of the controller and experimental contribution is a hypothesis.
