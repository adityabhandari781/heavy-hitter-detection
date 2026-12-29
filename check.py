"""Run with uv run python check.py."""
from collections import Counter
from io import StringIO
from random import Random

from detector import CAPACITIES, WIDTHS, CertifiedDetector, ComparisonDetector, Controller, Detector, Sketch, Snapshot, SpaceSaving, reports
from experiment import evaluate, timing, verify_certificate
from workload import BURST_KEY, WORKLOADS, Ingestion, generate, read_csv, write_csv


def main():
    rng = Random(12)
    exact = Counter()
    sketch = Sketch()
    tracker = SpaceSaving(32)
    for _ in range(3000):
        key = rng.randrange(90)
        exact[key] += 1
        sketch.update(key)
        tracker.update(key)
    assert sketch.counters.itemsize * len(sketch.counters) == 40960
    assert len(tracker.heap) == len(tracker.positions) == 32
    for i, (count, key, error) in enumerate(tracker.heap):
        assert tracker.positions[key] == i
        assert i == 0 or tracker.heap[(i - 1) // 2] <= tracker.heap[i]
        assert count - error <= exact[key] <= min(count, sketch.estimate(key))
    assert sum(count for count, _, _ in tracker.heap) == 3000
    assert all(sketch.estimate(key) >= count for key, count in exact.items())
    sketch.reset()
    assert all(sketch.estimate(key) == 0 for key in exact)
    controller = Controller(CAPACITIES)
    assert controller.decide(26, 100)[0] == 128
    assert controller.decide(4, 100)[0] == 128
    assert controller.decide(5, 100)[0] == 128
    assert controller.decide(4, 100)[0] == 128
    assert controller.decide(4, 100)[0] == 64

    rows = StringIO("event_id,event_time,item_id\n1,0,4\n1,1,9\n2,nan,5\n3,2,4\n4,3,7\n")
    ingestion = Ingestion()
    output = list(reports(ingestion.accept(read_csv(rows)), Detector(adaptive=True), window=2, interval=1))
    assert ingestion.rejected == 2
    assert [(s.window_id, s.events, s.final) for s in output] == [
        (1, 1, False), (1, 2, True), (2, 1, True)
    ]
    assert output[1].top == [(4, 2)] and output[2].top == [(7, 1)]
    assert output[1].decision and output[2].decision is None
    malformed = StringIO('event_id,event_time,item_id\n1,0,"4"x\n2,1,4\n')
    ingestion = Ingestion()
    assert [event.id for event in ingestion.accept(read_csv(malformed))] == [2]
    assert ingestion.rejected == 1
    replay = StringIO()
    expected = list(generate(42, phase_size=20))
    write_csv(iter(expected), replay)
    replay.seek(0)
    assert list(Ingestion().accept(read_csv(replay))) == expected
    phase_counts = Counter(event.key for event in generate(42))
    assert len(phase_counts) == 12519 and phase_counts[50001] == 14962
    keys = [BURST_KEY] * 100 + list(range(100))
    windows = evaluate([keys], ("adaptive", 64, True), CAPACITIES, 1 << 20, 10)
    window = windows[0]
    assert window["threshold_recall"] == 1.0
    assert window["burst_threshold_onset"] == 1 and window["detection_delay_events"] == 9
    assert window["decision"] is None and window["top"][0] == (BURST_KEY, 100)
    timing([keys], ("adaptive", 64, True), windows)
    assert window["events_per_second"] > 0
    for width in WIDTHS:
        certified = CertifiedDetector(32, width=width)
        actual = Counter(rng.randrange(100) for _ in range(1000))
        for key, count in actual.items():
            for _ in range(count):
                certified.update(key)
        before = certified.sketch.counters[:]
        assert not CertifiedDetector().snapshot(1, 0, final=False).complete
        snapshot = certified.snapshot(1, 1000, final=True)
        verify_certificate(actual, snapshot)
        assert before == certified.sketch.counters
        certified.advance(snapshot)
        assert not any(certified.sketch.counters)
    collision = CertifiedDetector(32, width=512)
    bucket = next(collision.sketch.indices(1))
    colliding_key = next(key for key in range(2, 10000)
                         if next(collision.sketch.indices(key)) == bucket)
    for _ in range(99):
        collision.update(1)
    collision.update(colliding_key)
    assert collision.sketch.counters[bucket] == 100
    snapshot = collision.snapshot(1, 100, final=True)
    verify_certificate(Counter({1: 99, colliding_key: 1}), snapshot)
    assert snapshot.exact_set and set(snapshot.confirmed) == {1, colliding_key}

    totals = [0, 0, 0]
    for workload in WORKLOADS:
        certified = CertifiedDetector()
        actual = Counter()
        for event in generate(42, workload=workload):
            certified.update(event.key)
            actual[event.key] += 1
            if event.id % 10_000 == 0:
                snapshot = certified.snapshot(event.id // 10000, 10000, final=True)
                verify_certificate(actual, snapshot)
                for index, bound in enumerate((snapshot.unseen_heap, snapshot.unseen_raw, snapshot.unseen_residual)):
                    totals[index] += bound < 100
                certified.advance(snapshot)
                actual.clear()
    assert totals == [20, 28, 32], totals
    print("Seed-42 certification counts:", totals)
    configurations = {(m, w): m * 100 + w for m in (32, 64, 128) for w in WIDTHS}
    candidate = CertifiedDetector(configurations=configurations, policy="candidate")
    for window_id in (1, 2):
        for _ in range(100):
            candidate.update(1)
        stable = candidate.snapshot(window_id, 100, final=True)
        assert stable.exact_set
        candidate.advance(stable)
    assert candidate.tracker.capacity == 32 and candidate.sketch.width == 2048
    uncertain = Snapshot(3, 10000, 64, 1000, [], True, width=2048, bounds=[],
                         unseen_heap=200, unseen_raw=150, unseen_residual=100, residual_max=100)
    joint = CertifiedDetector(configurations=configurations, policy="joint")
    assert not uncertain.complete
    joint.advance(uncertain)
    assert (joint.tracker.capacity, joint.sketch.width) == (64, 4096)
    candidate = CertifiedDetector(configurations=configurations, policy="candidate")
    candidate.advance(uncertain)
    assert (candidate.tracker.capacity, candidate.sketch.width) == (128, 2048)
    small = CertifiedDetector(configurations={(32, 512): 1}, policy="joint")
    assert (small.tracker.capacity, small.sketch.width) == (32, 512)
    restricted = CertifiedDetector(configurations={(64, 2048): 1}, policy="joint")
    restricted.advance(uncertain)
    assert "no feasible growth" in uncertain.decision.reason
    assert (restricted.tracker.capacity, restricted.sketch.width) == (64, 2048)
    both = ComparisonDetector(Detector(adaptive=True),
                              CertifiedDetector(configurations=configurations, policy="joint"))
    paired = list(reports(generate(42, phase_size=2), both, window=3, interval=2))
    assert all(s.events == s.comparison.events and s.window_id == s.comparison.window_id for s in paired)
    assert paired[-1].final and paired[-1].comparison.decision is None
    assert paired[1].comparison.decision.next_capacity in CAPACITIES
    print("Detector, controller, ingestion, pilot, and evaluation checks passed.")


if __name__ == "__main__":
    main()
