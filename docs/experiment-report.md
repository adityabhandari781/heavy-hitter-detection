# Adaptive heavy hitter experiment

The benchmark ran the pilot, low-skew, uniform, and near-threshold workloads on held-out seeds 101–105. Each seed produced 20 pilot windows or four stress windows, each with 10,000 accepted events. Each of the eight methods received the same events in the same order. The pilot uses 1.2 Zipf skew and a 30% burst. Low-skew uses 0.7 skew and the same burst. Uniform disables the burst. Near-threshold uses uniform traffic and a 1% burst injection.

Development replays used seed 42. The initial policy from the brief was retained. Its 25% growth threshold responded to the pilot's initial and cardinality-rise pressure, while both development replays stayed above the 5% shrink threshold. The runnable check exercises shrinking on a controlled rate sequence. The thresholds were held fixed across workloads and held-out seeds.

## Accuracy and detector state

Precision, recall, and relative error are means across windows with a defined value. Top-10 precision and recall coincide here because each ranking contains ten items. State is sampled every 100 events. Update throughput divides the accepted event total by the independent update pass time.

| Workload | Method | 1% precision | 1% recall | Top-10 precision | Mean relative error | Avg KiB | Peak KiB | Updates/s |
| --- | --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| pilot | exact | 1.000 | 1.000 | 1.000 | 0.000 | 59.6 | 124.2 | 2,276,207 |
| pilot | space-saving-32 | 0.298 | 0.824 | 0.859 | 0.199 | 7.0 | 7.6 | 519,686 |
| pilot | space-saving-64 | 0.982 | 1.000 | 0.996 | 0.001 | 13.4 | 14.7 | 492,532 |
| pilot | space-saving-128 | 1.000 | 1.000 | 1.000 | 0.000 | 25.8 | 28.1 | 464,461 |
| pilot | space-saving-512 | 1.000 | 1.000 | 1.000 | 0.000 | 91.7 | 110.8 | 506,853 |
| pilot | hybrid-64 | 0.999 | 1.000 | 1.000 | 0.000 | 54.3 | 55.6 | 139,627 |
| pilot | hybrid-512 | 1.000 | 1.000 | 1.000 | 0.000 | 132.6 | 151.7 | 136,742 |
| pilot | adaptive | 1.000 | 1.000 | 1.000 | 0.000 | 108.2 | 151.8 | 144,659 |
| low-skew | exact | 1.000 | 1.000 | 1.000 | 0.000 | 173.2 | 453.1 | 1,635,441 |
| low-skew | space-saving-32 | 0.041 | 0.433 | 0.220 | 1.253 | 7.0 | 8.5 | 288,696 |
| low-skew | space-saving-64 | 0.035 | 0.807 | 0.405 | 0.913 | 13.3 | 13.7 | 263,071 |
| low-skew | space-saving-128 | 1.000 | 1.000 | 0.650 | 0.452 | 26.0 | 26.8 | 258,961 |
| low-skew | space-saving-512 | 1.000 | 1.000 | 0.995 | 0.003 | 100.6 | 107.0 | 231,996 |
| low-skew | hybrid-64 | 1.000 | 0.807 | 0.410 | 0.592 | 54.2 | 54.6 | 101,726 |
| low-skew | hybrid-512 | 1.000 | 1.000 | 0.995 | 0.002 | 141.4 | 147.8 | 93,699 |
| low-skew | adaptive | 1.000 | 0.957 | 0.765 | 0.234 | 89.2 | 148.0 | 96,514 |
| uniform | exact | N/A | N/A | 1.000 | 0.000 | 242.3 | 505.2 | 1,668,045 |
| uniform | space-saving-32 | 0.000 | N/A | 0.005 | 1.873 | 7.1 | 8.5 | 317,266 |
| uniform | space-saving-64 | 0.000 | N/A | 0.005 | 1.760 | 13.4 | 13.6 | 278,342 |
| uniform | space-saving-128 | N/A | N/A | 0.005 | 1.549 | 26.3 | 26.8 | 244,208 |
| uniform | space-saving-512 | N/A | N/A | 0.030 | 1.179 | 102.6 | 109.3 | 182,603 |
| uniform | hybrid-64 | N/A | N/A | 0.040 | 0.959 | 54.2 | 54.5 | 101,827 |
| uniform | hybrid-512 | N/A | N/A | 0.220 | 0.759 | 143.4 | 150.2 | 72,078 |
| uniform | adaptive | N/A | N/A | 0.050 | 0.931 | 89.5 | 146.3 | 85,487 |
| near-threshold | exact | 1.000 | 1.000 | 1.000 | 0.000 | 241.9 | 505.2 | 1,709,974 |
| near-threshold | space-saving-32 | 0.000 | 0.000 | 0.005 | 1.894 | 7.1 | 8.5 | 316,543 |
| near-threshold | space-saving-64 | 0.001 | 0.333 | 0.005 | 1.758 | 13.4 | 13.6 | 266,348 |
| near-threshold | space-saving-128 | 1.000 | 1.000 | 0.030 | 1.593 | 26.3 | 26.8 | 231,614 |
| near-threshold | space-saving-512 | 1.000 | 1.000 | 0.055 | 1.138 | 102.6 | 109.3 | 175,358 |
| near-threshold | hybrid-64 | 1.000 | 0.333 | 0.055 | 0.944 | 54.2 | 54.5 | 98,670 |
| near-threshold | hybrid-512 | 1.000 | 1.000 | 0.245 | 0.734 | 143.4 | 150.2 | 96,586 |
| near-threshold | adaptive | 1.000 | 1.000 | 0.075 | 0.906 | 89.5 | 146.4 | 96,665 |

## Adaptive behavior

Detection delay starts when the injected item first reaches an exact 1% share within a window. Detection is checked every 100 accepted events and at window end. Delay is expressed as a median across detections. P99 is the median of the five per-replay P99 update latencies. Controller time is measured per completed window.

| Workload | Resizes / windows | Burst hits / eligible windows | Median delay, events | P99 update, µs | Mean controller, µs |
| --- | ---: | ---: | ---: | ---: | ---: |
| pilot | 15/100 | 25/25 | 98 | 16.64 | 6.41 |
| low-skew | 15/20 | 5/5 | 97 | 22.14 | 6.13 |
| uniform | 15/20 | 0/0 | N/A | 23.12 | 6.33 |
| near-threshold | 15/20 | 4/4 | 26 | 22.76 | 6.15 |

## Findings

- On the pilot, adaptation matched the top-10 precision of the 512-slot hybrid while using about 18% less average detector state. Both reached the same peak to within 0.1 KiB. The 128-slot Space Saving baseline also matched that precision, used less state, and processed more updates per second.
- Low-skew traffic showed the clearest benefit over the fixed 64-slot hybrid. Adaptation recovered much of the top-10 precision lost at 64 slots. The fixed 512-slot trackers still recovered more top-10 items.
- Uniform traffic grew the candidate set despite having zero exact 1% heavy hitters. Replacement pressure measures churn. It can stay high when the stream has no threshold items to recover.
- Near the threshold, adaptation recovered the true 1% item in every qualifying final window. Ranking the rest of the top 10 remained difficult under a flat distribution, where many items have nearly tied counts.

## Measurement scope

Run environment was 11th Gen Intel(R) Core(TM) i5-1135G7 @ 2.40GHz, Linux-7.3.3-200.fc44.x86_64-x86_64-with-glibc2.43, Python 3.14.10, NumPy 2.3.5 and psutil 7.2.2. The sketch counter payload was 40 KiB. The 512-slot hybrid calibrated at 147.4 KiB sampled state and 137.8 KiB peak traced allocations in the separate churn test. All five capacities fit the 1 MiB allowance in calibration. The benchmark process RSS ranged from 48.1 to 59.3 MiB and includes Python, dependencies, staged replay keys, and result storage.

Capacity bounds limit the number of records and index entries. Calibration and structural samples provide observed byte use on this runtime. Update throughput excludes snapshot generation, controller decisions, ingestion, memory measurement, and UI rendering. Timing can vary with host load. The full per-window export is generated at `results/benchmark.json`.

Reproduce with `uv run --locked python experiment.py benchmark`.
