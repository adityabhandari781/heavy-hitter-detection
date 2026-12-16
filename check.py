"""Run with uv run python check.py."""
from collections import Counter
from io import StringIO
from random import Random

from detector import CAPACITIES, Controller, Detector, Sketch, SpaceSaving, reports
from experiment import evaluate, timing
from workload import BURST_KEY, Ingestion, generate, read_csv, write_csv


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
    print("Detector, controller, ingestion, pilot, and evaluation checks passed.")


if __name__ == "__main__":
    main()
