"""Check Kafka replay semantics, optionally using a running broker."""
import argparse
from time import monotonic, sleep

from detector import INPUT_PAUSED, CertifiedDetector, ComparisonDetector, Detector, reports
from kafka_replay import END, decode, publish, subscribe
from workload import Event, Ingestion


def snapshots(records, *, compare=False):
    ingestion = Ingestion()
    observed = []
    deadline = monotonic() + 10
    detector = Detector(adaptive=True)
    if compare:
        detector = ComparisonDetector(detector, CertifiedDetector(
            configurations={(32, 2048): 1, (64, 2048): 2}, policy="joint"))
    for snapshot in reports(ingestion.accept(records), detector, window=3, interval=2):
        if snapshot is None:
            assert monotonic() < deadline, "Timed out waiting for the replay"
            sleep(0.01)
        else:
            observed.append((snapshot.window_id, snapshot.events, snapshot.final, snapshot.top,
                             snapshot.decision.next_capacity if snapshot.decision else None))
            if compare:
                other = snapshot.comparison
                assert other.window_id == snapshot.window_id and other.events == snapshot.events
                observed[-1] += (other.bounds, other.complete, other.exact_set, other.width,
                                 other.decision.next_capacity if other.decision else None)
    return observed, ingestion.rejected


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--broker", action="store_true")
    args = parser.parse_args()
    events = [Event(i, float(i), i % 2) for i in range(1, 6)]
    expected, _ = snapshots(events)
    assert decode(b'{"end":true}') is END and decode(b'{"end":1}') is None
    assert decode(b'invalid') is None and decode(b'[]') is None
    observed, rejected = snapshots([INPUT_PAUSED, *events[:2], INPUT_PAUSED, None,
                                     *events[2:], INPUT_PAUSED])
    assert observed == expected[:-1] + [(2, 2, False, expected[-1][3], None), expected[-1]]
    assert rejected == 1
    assert snapshots([*events[:3], INPUT_PAUSED])[0] == snapshots(events[:3])[0]
    assert snapshots([INPUT_PAUSED, *events], compare=True) == snapshots(events, compare=True)
    if args.broker:
        topic = "heavy-hitter-test"
        consumer, records = subscribe(topic)
        try:
            assert publish(events, topic) == (5, 0)
            assert snapshots(records, compare=True) == snapshots(events, compare=True)
        finally:
            consumer.close()
    print("Kafka replay checks passed.")
