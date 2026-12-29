# Uncertainty-Guided Adaptive Heavy Hitter Detection in High-Velocity Data Streams

## Research question

Can deterministic frequency intervals and a certificate of candidate completeness guide a window-boundary controller toward a better memory and detection-quality trade-off under changing traffic? The baseline changes the Space Saving candidate capacity according to replacement rate. The proposed controller uses uncertainty and can adjust candidate capacity and Count-Min Sketch width.

## Method and proof

Let n denote the number of accepted unit updates in a window, T = ceil(n/100), and c(x) and e(x) the Space Saving counter and inherited error for tracked key x. Its exact count f(x) satisfies c(x) - e(x) <= f(x) <= c(x).

Define L(x) = c(x) - e(x). In every Count-Min row j, subtract each tracked key's guaranteed contribution L(x) from a copy of the corresponding bucket. For bucket b, the residual R(j,b) equals the sum of nonnegative residual frequencies of the tracked keys hashing to b and the full frequencies of the untracked keys hashing there.

The resulting tracked upper bound is

    U(x) = min(c(x), L(x) + min_j R(j,h_j(x))).

The Space Saving minimum counter Bss is an upper bound on any untracked frequency (zero when the tracker is not full). The residual sketch supplies a second upper bound, so

    B = min(Bss, min_j max_b R(j,b)).

Every untracked key contributes its full count to one bucket in every residual row. Consequently its count cannot exceed B. The bounds are deterministic for insertion-only, non-overflowing counters.

- Confirmed heavy hitter when L(x) >= T.
- Possible heavy hitter when L(x) < T <= U(x).
- Candidate completeness certificate when B < T. Every true threshold heavy hitter is tracked.
- Exact-set certificate when candidate completeness holds and there are no ambiguous tracked keys.

The strict inequality is necessary for the inclusive threshold. The guarantees apply to observed events and threshold membership. Top-10 ranking is measured separately. Computing the residual takes O(d(w + m)) work and O(dw) scratch for d rows, w counters per row and m tracked keys, plus ranking and returned intervals.

## Controller

The candidate-only controller keeps width fixed and grows the candidate capacity if coverage or membership is uncertain. The joint controller favors growth in the dimension that supplies the tighter unseen bound, or the sketch dimension when most ambiguous candidates have a sketch-limited upper bound. It tries another feasible growth step if the preferred step is blocked. After two consecutive fully certified windows, it selects a feasible one-step shrink with the lowest calibrated memory estimate. Otherwise it retains the present configuration.

The five rows use the original hash seeds. Candidate capacities are 32, 64, 128, 256 and 512; widths are 512, 1024, 2048 and 4096. The controller only uses pairs that fit the estimated allowance and starts at (64, 2048) when feasible. Changes occur at complete window boundaries and reset the summaries. A final partial window produces a report without a subsequent resize decision.

## Experimental protocol

The seed-42 development probe with a fixed 64-slot hybrid and width 2048 confirmed 20/32 candidate-complete windows with the heap bound, 28/32 with the combined raw sketch bound, and 32/32 with the residual bound. The existing check reproduces those figures and validates each bound with exact counts.

Development replays used seeds 42 and 43. The policy, thresholds and configuration grid were frozen before replaying held-out seeds 201–205. Each method receives identical accepted events grouped in 10,000-event windows, and research snapshots are taken every 100 events. The five workloads are the original pilot, low-skew, uniform and near-threshold workloads plus a uniform–burst–uniform workload with shifts crossing window boundaries. Exact counting is confined to the evaluation oracle.

Run environment: Windows 10 (build 19045), Intel64 Family 6 Model 140 Stepping 1, Python 3.13.5, NumPy 2.3.5 and psutil 7.2.2. The benchmark records these versions in each JSON export.

Baseline methods include exact counting, fixed Space Saving at multiple capacities, fixed hybrid configurations and replacement-rate adaptation. Research methods include a fixed certified hybrid, candidate-only uncertainty adaptation and joint uncertainty adaptation. The fixed certified method also isolates the heap, raw sketch and residual completeness bounds.

The memory allowance applies to detector-owned state. Configuration feasibility includes calibration of ordinary detector state, snapshot scratch and output, traced allocation peaks and a reserve for configuration and transition overhead. The measured peak in the export combines the sampled detector and snapshot sizes with scratch space. This is empirical sizing on the specified runtime rather than a strict byte-level allocator guarantee. Update rates are measured in separate replay passes using the actual selected configurations; certification snapshot and controller times are measured separately from updates. Broker and UI overhead is kept outside the core benchmark.

## Results

See the [measured held-out tables and ablation](uncertainty-results.md) and the [memory and ranking accuracy plot](uncertainty-memory-accuracy.html). The plot uses Altair and requires the Vega libraries from its configured CDN when opened in a browser.

Every generated research snapshot is checked against exact counts for tracked intervals, the maximum untracked frequency, confirmed keys, and any asserted completeness or exact-set certificate. The measurement does not establish that one policy will dominate all competitors or traffic distributions.

At the 128 KiB allowance, held-out pilot windows average 47.0 KiB of sampled detector state for joint adaptation versus 81.8 KiB for replacement-rate adaptation, a reduction of approximately 42.5%. Top-10 precision is 0.999 versus 1.000 and threshold F1 is 0.998 versus 1.000. Including the sampled snapshot and scratch, peaks are 116.6 KiB versus 119.7 KiB. The fixed 128-slot Space Saving method uses only 24.9 KiB on average and achieves 1.000 top-10 precision and F1. The uncertainty method cannot claim superior memory efficiency over that baseline on the pilot.

For uniform and mixed-shift traffic at the same allowance, joint adaptation achieves candidate completeness in all 20 final windows of each workload and averages 45.0 KiB compared with 75.5 KiB for replacement-rate adaptation. Near-threshold F1 drops to 0.800 compared with 1.000. On low-skew traffic, both adaptive methods achieve 0.961 threshold F1, while top-10 precision falls from 0.745 to 0.395. The new policy trades ranking quality and sensitivity to abrupt changes for lower steady-state memory, and its certification signal supplies explicit information about missed-candidate risk.

For the fixed certified hybrid on held-out low-skew traffic, the heap-only and combined raw bounds certify zero of 20 final windows. The residual bound certifies nine. This is weaker than the seed-42 probe's four of four and illustrates why the held-out evaluation is necessary.

At 256 KiB, joint adaptation uses 66.3 KiB on the pilot versus 98.2 KiB for the original adaptive policy (approximately 32.5% less mean state), while the sampled peak including scratch grows to 228.6 KiB versus 195.6 KiB. On low-skew traffic, the joint policy uses 88.9 KiB compared with 87.3 KiB and reduces top-10 precision from 0.755 to 0.490 at the same threshold F1 of 0.961. Joint width growth can spend resources on membership uncertainty even when expanding the candidate set would better serve ranking quality.

At 1 MiB, joint adaptation averages 65.3 KiB on the pilot versus 98.2 KiB for the original adaptive method, with sampled peaks of 269.7 and 195.6 KiB respectively. Uniform and mixed-shift workloads remain certified in all 20 final windows at each allowance. The wider feasible set does not resolve the near-threshold weakness (F1 remains 0.800 versus 1.000).

All three held-out allowances completed, producing 825 matched method/workload/seed runs. The evaluator successfully checked 162,000 certified-method snapshots against exact frequencies, including all reported completeness and exact-set claims. Every sampled approximate-detector state and snapshot peak fit its requested allowance. The full 256 KiB and 1 MiB sweeps took approximately 12 minutes 34 seconds and 6 minutes 50 seconds wall time respectively; the latter used equivalent, faster structural-size traversal. Core update and snapshot times are reported separately from whole-benchmark duration.

The direct comparison replay reproduced the original adaptive rankings and decisions on the same 200,000-event pilot and 40,000-event uniform and mixed-shift streams, across 20, 4 and 4 aligned windows. A 32-refresh Streamlit AppTest check of the comparison view measured 43.1 ms median and 65.9 ms maximum server-side rerun time with calibration cached. It also passed with a simulated Kafka consumer. Actual browser refresh cadence and the live comparison broker remain unverified because the Docker Linux engine was inaccessible to the test session.

## Related work and novelty assessment

The counting guarantees derive from [Space Saving](https://cs.ucsb.edu/sites/default/files/documents/2005-23.pdf) and the [Count-Min Sketch](https://www.cs.ox.ac.uk/people/graham.cormode/pubs/html/CormodeMuthukrishnan04CMJalg.html). Adaptive measurement resource allocation has been explored by [DREAM (SIGCOMM 2014)](https://doi.org/10.1145/2619239.2626291), [ChameleMon (SIGCOMM 2023)](https://arxiv.org/abs/2301.00615) and [SketchPlan (IMC 2024)](https://doi.org/10.1145/3646547.3689016). [Cuckoo Heavy Keeper (PVLDB 2025)](https://www.vldb.org/pvldb/vol18/p3149-ngo.pdf) also provides an important accuracy, memory and throughput comparison context.

The contribution investigated here is a specific uncertainty-feedback policy for the hybrid summaries and its empirical evaluation. The frequency bounds and linear sketch operations are established concepts. A broader comparison to alternative sketches and prior work specifically on residual inference and online allocation is needed before making a publication-level novelty claim.

## Limitations

The controller reacts to completed windows; abrupt changes can produce uncertified windows or missed threshold candidates before the next resize. A smaller candidate set can reduce ranking accuracy even when the threshold set is complete. The lower bound may remain too weak to resolve near-threshold membership. Snapshot overhead matters because residual scans add work beyond the original update-only path. The experiments use synthetic data on one Windows laptop. Real anonymized traffic, production-grade recovery, distributed detectors and sliding windows remain directions for validation.

## Reproduction

Run the research study commands in the [README](../README.md), then run `uv run --locked --extra dashboard python research_report.py` to regenerate the measured tables and plot. The raw exports contain runtime configuration, hardware metadata, intervals, accuracy, decisions and resource measurements.
