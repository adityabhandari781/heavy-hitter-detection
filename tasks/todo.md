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

## Uncertainty-guided research extension

Source specification and research protocol — [plan.md](plan.md#research-extension--uncertainty-guided-adaptation). The existing Kafka checks above remain tracked.

### R1. Certify threshold heavy hitters (Day 1)

Implement the two-sided tracked bounds and unseen bound at snapshot time using the existing sketch and Space Saving heap. Keep the original upper-estimate reporting path available for comparisons.

- [x] Confirm that every tracked interval contains its exact count and every untracked key has exact count at most the reported unseen bound. Verify residual counters are nonnegative and the original sketch remains unchanged during queries.
- [x] Check inclusive threshold equality, ambiguous and confirmed status, exact-set and completeness flags, forced hash collisions, non-full heap, zero events, partial windows, and reset. Whenever a certificate is claimed, verify it with the exact oracle.
- [x] Reproduce the seed-42 fixed-64 probe (20/32 heap-only, 28/32 raw sketch, 32/32 residual completeness certifications) and record the reproducible output. Investigate any discrepancy.

Verification — `uv run --locked python check.py`, with a focused assert-based certificate check using `Counter` solely as the test oracle.

Dependencies — none. Likely files — `detector.py`, `check.py`. Scope — small.

### R2. Adapt candidate capacity from uncertainty (Day 1)

Add the threshold-focused candidate-only policy as a selectable variant. Keep the original replacement-rate controller as a baseline.

- [x] Exercise coverage failure, tracked ambiguity, stable complete windows, minimum/maximum feasible capacities and abrupt regime changes. Verify one-step candidate changes, the two-window shrink rule and explicit decision reasons.
- [x] Verify that adaptation occurs after a full window, the applied capacity matches the logged decision, and a partial final window produces no next-window decision. Keep the original controller checks passing.

Verification — `uv run --locked python check.py`. Replay a short mixed stream through the reporting iterator.

Dependencies — R1. Likely files — `detector.py`, `check.py`. Scope — small.

### Checkpoint — algorithm and proof

- [x] All deterministic interval and certificate assertions pass, existing detector tests pass and the seed-42 evidence is reproducible. The proposed method runs against the existing sources without requiring Kafka.

### R3. Adapt the sketch width under a memory allowance (Day 2)

Parameterize the sketch width and calibrate valid capacity/width combinations. Implement the joint policy with one-step deterministic decisions at full window boundaries.

- [x] Verify bounds and indexing at all supported widths, default 40 KiB payload, unchanged hash determinism and resets. Exercise feasible and infeasible configurations, low-budget startup, and growth/shrink decisions under the allowance.
- [x] Measure ordinary state plus temporary residual arrays, bound output and peak resize cost in calibration. Test that each selected pair fits the measured allowance and that infeasible moves retain a valid pair with a reason.
- [x] Verify candidate-only versus joint policy are separately selectable and old detector/benchmark callers continue to use the default width.

Verification — `uv run --locked python check.py`; run a small calibration/smoke experiment at the proposed tight budgets.

Dependencies — R2. Likely files — `detector.py`, `experiment.py`, `check.py`. Scope — medium.

### R4. Run the matched research benchmark (Day 2)

Extend the current evaluator and timing replay for the original and new policies. Add the mixed-shift workload and the opt-in research CLI path.

- [x] Export certificates, uncertainty, chosen widths/capacities, reasons, original accuracy metrics and separately measured update, snapshot and controller costs. Verify timing replays use the actual chosen width and capacity per window. Quantify average/peak state and peak snapshot/resize memory.
- [x] Run development seeds 42 and 43 on all five workloads. Freeze parameters and configuration grid, then run fresh held-out seeds 201–205 at 128/256 KiB and the original 1 MiB allowance. Include fair fixed/adaptive comparisons and raw-versus-residual ablation in distinct Windows result files.
- [x] Verify expected method/workload/seed/window coverage, certificate agreement with exact counts at each checked snapshot, budget compliance, and validity of metrics. Produce tables and memory-versus-accuracy plots with variability across seeds.

Verification — run the documented research benchmark commands in `plan.md` and the existing CLI check. Record the actual Windows environment and elapsed benchmark time.

Dependencies — R3. Likely files — `experiment.py`, `workload.py`, `check.py`, `results/`. Scope — medium.

### Checkpoint — research evidence

- [x] Held-out results are complete and reproducible, with original result files preserved. Review evidence for the hypothesis and report any trade-off or failure rather than tuning on held-out data. Check that the resource claims include computation and storage overhead of certification.

### R5. Demonstrate both algorithms on the same live stream (Day 3)

Add an opt-in comparison view with both detectors updating on the same accepted event and shared reporting boundaries. Reuse the existing dashboard and Kafka subscription.

- [x] Review original, fixed and comparison modes on Synthetic and CSV. Verify the two comparison panes see identical event counts and windows, show separate timings, active/next configurations, threshold bounds and certificate status. Include both algorithms in the window history and snapshot download.
- [ ] Extend the dashboard and Kafka checks for paused input, partial and complete final windows, rejection counts, Stop, repeated starts, error handling and direct versus Kafka parity. Verify the same event affects both detector states exactly once and the consumer closes once.
- [ ] Replay the 200,000-event pilot, uniform and mixed-shift workloads using the user's Windows Kafka setup. Verify 20 aligned pilot windows, certificate explanations, differences in capacity decisions and approximately half-second dashboard updates without multi-second loading pauses. Measure live refresh time and lazy history rendering.

Verification — `uv run --locked --extra dashboard python check_dashboard.py`, `uv run --locked python check_kafka.py`, and `uv run --locked --with confluent-kafka==2.16.2 python check_kafka.py --broker` on the running broker. Manual browser demo with the existing publisher.

Dependencies — R3; R4 provides measured outcomes for the demo. Likely files — `dashboard.py`, `detector.py`, `check_dashboard.py`, `check_kafka.py`. Scope — medium.

Local evidence: original/fixed/comparison AppTests and simulated Kafka comparison passed; direct paired pilot (200,000 events), uniform and mixed-shift replay matched the baseline's rankings and decisions. Paired CSV and synthetic replay matched. Comparison AppTest server-side median/max rerun time was 43.1/65.9 ms across 32 cached-calibration refreshes. The live broker and browser cadence checks remain open because the restricted session could not reach the Docker Linux engine.

### R6. Write the research report and reproduction guide (Day 3)

Turn the measured findings into a report suitable for the course presentation and a potential paper.

- [x] Write a dedicated research report containing the research question, prior art (especially bound-based allocation), notation and proof, policy pseudocode, calibration/metrics, experimental protocol, results, ablations, plots, limitations and novelty assessment. Clearly distinguish the exploratory seed-42 evidence, held-out results and the claims supported by those results.
- [x] Update the README with tested commands, comparison-mode use and a reproducible benchmark/demo sequence. Keep the original report and benchmark results accessible. The optional MAWI sample is deferred.

Verification — cross-check all figures and metrics against saved JSON, source-check the research claims, and reproduce the few-command smoke/demo sequence. Run all existing project checks after documentation.

Dependencies — R4 and R5. Likely files — `README.md`, `docs/uncertainty-research-report.md`, relevant saved results/figures. Scope — medium.

### Final checkpoint

- [x] Existing and new offline checks pass; no unrelated changes.
- [x] Correctness certificates, memory measurements, baseline comparisons and the reproducible report support the final research conclusions.
- [ ] Dashboard and live Kafka comparison work on Windows, and any remaining runtime checks are explicitly identified.
