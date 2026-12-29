"""Run matched replays and export measured accuracy and resource costs."""
import argparse
import json
import platform
import sys
import tracemalloc
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from statistics import mean
from time import perf_counter_ns

import numpy as np
import psutil

from detector import BUDGET, CAPACITIES, WINDOW, WIDTH, WIDTHS, CertifiedDetector, Detector, Snapshot
from workload import BURST_KEY, MAX_KEY, WORKLOADS, RESEARCH_WORKLOADS, Ingestion, generate, read_csv, write_csv

PROCESS = psutil.Process()


def state_bytes(root):
    """Measure owned objects, including keys and index storage, once each."""
    seen = set()
    pending = [root]
    total = 0
    while pending:
        obj = pending.pop()
        if obj is None or id(obj) in seen:
            continue
        seen.add(id(obj))
        total += sys.getsizeof(obj)
        if isinstance(obj, dict):
            pending.extend(obj.keys())
            pending.extend(obj.values())
        elif isinstance(obj, (tuple, list)):
            pending.extend(obj)
        elif getattr(type(obj), "__slots__", ()):
            pending.extend(getattr(obj, attr) for cls in type(obj).__mro__
                           for attr in cls.__dict__.get("__slots__", ()) if hasattr(obj, attr))
    return total


def calibrate(budget, *, research=False):
    calibration = {}
    for hybrid in (False, True):
        measured = {}
        for capacity in CAPACITIES:
            detector = Detector(capacity, hybrid=hybrid, adaptive=hybrid)
            detector.tracker.reset(capacity)
            structural_peak = 0
            for index in range(WINDOW):
                detector.update(MAX_KEY - index)
                if (index + 1) % 100 == 0:
                    structural_peak = max(structural_peak, state_bytes(detector))
            if research:
                structural_peak += state_bytes(detector.snapshot(1, WINDOW, final=True)) + 4096

            tracemalloc.start()
            try:
                detector = Detector(capacity, hybrid=hybrid, adaptive=hybrid)
                detector.tracker.reset(capacity)
                for index in range(WINDOW):
                    detector.update(MAX_KEY - index)
                if research:
                    snapshot = detector.snapshot(1, WINDOW, final=True)
                    detector.advance(snapshot)
                _, traced_peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            # ponytail: observed calibration is a sizing estimate. For a strict
            # byte cap use packed preallocated candidate records and an index.
            measured[capacity] = {"state_bytes": structural_peak, "traced_peak_bytes": traced_peak}
        calibration["hybrid" if hybrid else "space-saving"] = measured
    feasible = tuple(capacity for capacity, row in calibration["hybrid"].items()
                     if max(row.values()) <= budget)
    if 64 not in feasible:
        raise ValueError("Budget cannot accommodate the calibrated initial hybrid capacity of 64")
    return calibration, feasible


def metrics(actual, snapshot):
    ranked = sorted(actual, key=lambda key: (-actual[key], key))[:10]
    actual_heavy = {key for key, count in actual.items() if count * 100 >= snapshot.events}
    estimates = dict(snapshot.ranked)
    predicted = {key for key, _ in snapshot.threshold}
    predicted_top = {key for key, _ in snapshot.top}
    overlap = len(predicted_top.intersection(ranked))
    matches = len(predicted & actual_heavy)
    return {
        "threshold_precision": matches / len(predicted) if predicted else None,
        "threshold_recall": matches / len(actual_heavy) if actual_heavy else None,
        "threshold_fp": len(predicted - actual_heavy),
        "threshold_fn": len(actual_heavy - predicted),
        "threshold_f1": 2 * matches / (len(predicted) + len(actual_heavy)) if predicted or actual_heavy else None,
        "precision_at_10": overlap / len(predicted_top),
        "recall_at_10": overlap / len(ranked),
        "mean_relative_error": mean(abs(estimates.get(key, 0) - actual[key]) / actual[key]
                                    for key in ranked),
    }


def increment(counts):
    def update(key):
        counts[key] += 1

    return update


def calibrate_certified(budget):
    costs = {}
    for width in WIDTHS:
        for capacity in CAPACITIES:
            detector = CertifiedDetector(capacity, width=width)
            for key in range(MAX_KEY-WINDOW, MAX_KEY):
                detector.update(key)
            base = state_bytes(detector)
            tracemalloc.start()
            snapshot = detector.snapshot(1, WINDOW, final=True)
            detector.advance(snapshot)
            _, peak = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            # shortcut: observed peak plus configuration reserve; use packed storage for a strict byte cap.
            # Include the retained snapshot, temporary scratch, and simultaneous old/new sketch.
            costs[capacity, width] = base + max(peak, state_bytes(snapshot) + snapshot.scratch_bytes) + 8192
    return {pair: cost for pair, cost in costs.items() if cost <= budget}


def verify_certificate(actual, snapshot):
    bounds = {key: (lo, hi) for key, lo, hi in snapshot.bounds}
    assert all(lo <= actual[key] <= hi for key, (lo, hi) in bounds.items())
    assert max((count for key, count in actual.items() if key not in bounds), default=0) <= snapshot.unseen_residual
    true = {key for key, count in actual.items() if count * 100 >= snapshot.events}
    assert set(snapshot.confirmed) <= true
    if snapshot.complete:
        assert true <= bounds.keys()
    if snapshot.exact_set:
        assert set(snapshot.confirmed) == true


def evaluate(chunks, method, feasible, budget, interval, configurations=None):
    detector = make_detector(method, feasible, configurations)
    results = []
    for window_id, keys in enumerate(chunks, 1):
        actual = Counter()
        onset = delay = None
        has_burst = BURST_KEY in keys
        peak = samples = total = 0
        snapshot_ns = certificate_samples = certificate_complete = 0
        snapshot_peak = 0
        if method[0] == "exact":
            update = increment(actual)
        else:
            update = detector.update
        for n, key in enumerate(keys, 1):
            update(key)
            if method[0] != "exact":
                actual[key] += 1
            if has_burst and onset is None and actual[BURST_KEY] * 100 >= n:
                onset = n
            final = n == len(keys)
            if final or n % interval == 0:
                size = state_bytes(detector if detector else actual)
                peak = max(peak, size)
                samples += 1
                total += size
                if detector and size > budget:
                    raise ValueError(f"{method[0]} exceeded the measured state allowance in window {window_id}")
                if final or configurations is not None or (onset is not None and delay is None):
                    if detector:
                        snapshot = detector.snapshot(window_id, n, final=final)
                    else:
                        ranked = sorted(actual.items(), key=lambda pair: (-pair[1], pair[0]))
                        snapshot = Snapshot(window_id, n, None, 0, ranked, final)
                    snapshot_ns += snapshot.snapshot_ns
                    if configurations is not None and detector:
                        snapshot_peak = max(snapshot_peak, size + state_bytes(snapshot) + snapshot.scratch_bytes)
                        if snapshot_peak > budget:
                            raise ValueError(f"{method[0]} exceeded measured snapshot allowance ({snapshot_peak})")
                    if snapshot.bounds is not None:
                        verify_certificate(actual, snapshot)
                        certificate_samples += 1
                        certificate_complete += snapshot.complete
                    if onset is not None and delay is None and BURST_KEY in dict(snapshot.threshold):
                        delay = n - onset
        if detector and len(keys) == WINDOW:
            detector.advance(snapshot)
        record = {
            "window_id": window_id, "events": len(keys), "capacity": snapshot.capacity,
            "top": snapshot.top, "threshold": snapshot.threshold,
            "replacements": snapshot.replacements, "state_peak_bytes": peak,
            "state_average_bytes": total / samples, "rss_bytes": PROCESS.memory_info().rss,
            "burst_threshold_onset": onset, "detection_delay_events": delay,
            "missed_detection": onset is not None and delay is None,
            "decision": asdict(snapshot.decision) if snapshot.decision else None,
            "width": snapshot.width, "snapshot_ns": snapshot_ns,
            "snapshot_peak_bytes": snapshot_peak or None,
            "certificate_samples": certificate_samples, "certificate_complete": certificate_complete,
            "complete": snapshot.complete, "exact_set": snapshot.exact_set,
            "confirmed": snapshot.confirmed, "possible": snapshot.possible,
            "unseen_heap": snapshot.unseen_heap, "unseen_raw": snapshot.unseen_raw,
            "unseen_residual": snapshot.unseen_residual,
            "mean_interval_width": mean(hi-lo for _, lo, hi in snapshot.bounds) if snapshot.bounds else None,
        }
        results.append(record | metrics(actual, snapshot))
    return results


def make_detector(method, feasible, configurations=None):
    name, capacity, hybrid = method
    if name.startswith("certified"):
        policy = {"certified-fixed": "fixed", "certified-candidate": "candidate",
                  "certified-joint": "joint"}[name]
        pairs = configurations if policy == "joint" else {
            pair: cost for pair, cost in configurations.items() if pair[1] == WIDTH}
        if not pairs:
            pairs = {pair: cost for pair, cost in configurations.items()
                     if pair[1] == min(p[1] for p in configurations)}
        return CertifiedDetector(capacity, configurations=pairs, policy=policy)
    return Detector(capacity, hybrid=hybrid, adaptive=name == "adaptive",
                    feasible=feasible) if name != "exact" else None


def timing(chunks, method, windows, *, latency=False):
    """Time updates only, replaying the same capacities selected during evaluation."""
    samples = []
    for keys, record in zip(chunks, windows, strict=True):
        if method[0] == "exact":
            update = increment(Counter())
        else:
            detector = Detector(record["capacity"], hybrid=method[2], width=record["width"] or WIDTH)
            update = detector.update
        if latency:
            for index, key in enumerate(keys):
                # ponytail: systematic sampling reduces timer cost. Use a full
                # instrumented pass if rare latency spikes become the focus.
                if index % 97:
                    update(key)
                else:
                    started = perf_counter_ns()
                    update(key)
                    samples.append(perf_counter_ns() - started)
        else:
            started = perf_counter_ns()
            for key in keys:
                update(key)
            elapsed = perf_counter_ns() - started
            record.update(update_ns=elapsed, events_per_second=len(keys) * 1e9 / elapsed)
    return {f"p{p}": float(np.percentile(samples, p)) for p in (50, 95, 99)} if samples else {}


def run(args):
    calibration, feasible = calibrate(args.budget, research=args.uncertainty)
    fixed = [capacity for capacity, row in calibration["space-saving"].items()
             if max(row.values()) <= args.budget]
    if not fixed:
        raise ValueError("Budget cannot accommodate a calibrated Space Saving baseline")
    methods = [("exact", None, False)]
    methods += [(f"space-saving-{m}", m, False) for m in sorted(set(fixed[:3] + [max(fixed)]))]
    methods += [(f"hybrid-{m}", m, True) for m in sorted({64, max(feasible)})]
    methods.append(("adaptive", 64, True))
    configurations = calibrate_certified(args.budget) if args.uncertainty else None
    if args.uncertainty:
        if not configurations:
            raise ValueError("No certified configuration fits the measured budget")
        methods += [(name, 64, True) for name in ("certified-fixed", "certified-candidate", "certified-joint")]
    cpu = platform.processor()
    if not cpu and Path("/proc/cpuinfo").is_file():
        cpu = next((line.partition(":")[2].strip() for line in Path("/proc/cpuinfo").read_text().splitlines()
                    if line.startswith("model name")), "")
    metadata = {
        "config": {"window": WINDOW, "interval": args.interval, "budget_bytes": args.budget,
                   "sketch_counter_bytes": 40960, "methods": methods, "seeds": args.seeds,
                   "workloads": args.workloads, "replay": str(args.csv) if args.csv else None,
                   "adaptive_thresholds": {"increase_above": 0.25, "decrease_below": 0.05,
                                           "low_streak": 2}},
        "environment": {"python": platform.python_version(), "os": platform.platform(),
                        "cpu": cpu, "numpy": np.__version__, "psutil": psutil.__version__},
        "calibration": calibration,
        "feasible_hybrid_capacities": feasible,
        "runs": [],
    }
    if configurations:
        metadata["certified_configurations"] = [{"capacity": m, "width": w, "estimated_peak_bytes": cost}
                                                for (m, w), cost in configurations.items()]
    sources = [(workload, seed) for workload in args.workloads for seed in args.seeds]
    if args.csv:
        sources = [("csv", None)]
    for workload, seed in sources:
        ingestion = Ingestion()
        if args.csv:
            with args.csv.open(newline="", encoding="utf-8-sig") as source:
                keys = [event.key for event in ingestion.accept(read_csv(source))]
        else:
            keys = [event.key for event in ingestion.accept(generate(seed, workload=workload))]
        if not keys:
            raise ValueError("The replay contains no accepted records")
        chunks = [keys[i:i + WINDOW] for i in range(0, len(keys), WINDOW)]
        for method in methods:
            windows = evaluate(chunks, method, feasible, args.budget, args.interval, configurations)
            timing(chunks, method, windows)
            latency = timing(chunks, method, windows, latency=True)
            metadata["runs"].append({
                "run_id": f"{workload}/{seed}/{method[0]}",
                "workload": workload, "seed": seed, "method": method[0],
                "rejected_events": ingestion.rejected, "latency_ns": latency,
                "windows": windows,
            })
        print(f"Completed {workload}, seed {seed:,}" if seed is not None else "Completed CSV replay", flush=True)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    args.output.write_text(json.dumps(metadata, indent=2) + "\n", encoding="utf-8")
    print(f"Results written to {args.output}")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="command", required=True)
    csv_command = commands.add_parser("generate", help="Export a seeded workload to CSV")
    csv_command.add_argument("output", type=Path)
    csv_command.add_argument("--seed", type=int, default=42)
    csv_command.add_argument("--workload", choices=RESEARCH_WORKLOADS, default="pilot")
    benchmark = commands.add_parser("benchmark", help="Evaluate matched replays")
    benchmark.add_argument("--workloads", nargs="+", choices=RESEARCH_WORKLOADS, default=WORKLOADS)
    benchmark.add_argument("--uncertainty", action="store_true")
    benchmark.add_argument("--seeds", nargs="+", type=int, default=[101, 102, 103, 104, 105])
    benchmark.add_argument("--interval", type=int, default=100)
    benchmark.add_argument("--budget", type=int, default=BUDGET)
    benchmark.add_argument("--output", type=Path, default=Path("results/benchmark.json"))
    benchmark.add_argument("--csv", type=Path)
    args = parser.parse_args()
    try:
        if args.command == "generate":
            if args.seed < 0:
                raise ValueError("Seed must be nonnegative")
            args.output.parent.mkdir(parents=True, exist_ok=True)
            with args.output.open("w", newline="", encoding="utf-8") as destination:
                write_csv(generate(args.seed, workload=args.workload), destination)
        else:
            if args.interval < 1:
                raise ValueError("Reporting interval must be positive")
            if args.uncertainty and args.output == Path("results/benchmark.json"):
                raise ValueError("Choose a separate --output for the uncertainty benchmark")
            run(args)
    except (ValueError, OSError) as exc:
        parser.error(str(exc))


if __name__ == "__main__":
    main()
