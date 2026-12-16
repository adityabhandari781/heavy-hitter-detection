"""Bounded frequency summaries and count-window reporting."""
from array import array
from dataclasses import dataclass
from random import Random
from time import perf_counter_ns

CAPACITIES = (32, 64, 128, 256, 512)
WINDOW = 10_000
BUDGET = 1 << 20
WIDTH = 2048
PRIME = (1 << 61) - 1


class Sketch:
    __slots__ = ("hashes", "counters")

    def __init__(self):
        self.hashes = tuple(
            (rng.randrange(1, PRIME), rng.randrange(PRIME))
            for rng in (Random(seed) for seed in range(5))
        )
        self.reset()

    def reset(self):
        self.counters = array("I", [0]) * (len(self.hashes) * WIDTH)

    def indices(self, key):
        for row, (a, b) in enumerate(self.hashes):
            yield row * WIDTH + (a * key + b) % PRIME % WIDTH

    def update(self, key):
        for index in self.indices(key):
            self.counters[index] += 1

    def estimate(self, key):
        return min(self.counters[index] for index in self.indices(key))


class SpaceSaving:
    __slots__ = ("capacity", "heap", "positions", "replacements")

    def __init__(self, capacity):
        self.reset(capacity)

    def reset(self, capacity):
        if capacity not in CAPACITIES:
            raise ValueError("Unsupported candidate capacity")
        self.capacity = capacity
        self.heap = []
        self.positions = {}
        self.replacements = 0

    def place(self, index, entry):
        self.heap[index] = entry
        self.positions[entry[1]] = index

    def update(self, key):
        heap, positions = self.heap, self.positions
        index = positions.get(key)
        if index is not None:
            count, _, error = heap[index]
        elif len(heap) < self.capacity:
            index = len(heap)
            entry = (1, key, 0)
            heap.append(entry)
            while index and entry < heap[parent := (index - 1) // 2]:
                self.place(index, heap[parent])
                index = parent
            self.place(index, entry)
            return
        else:
            index = 0
            count, evicted, _ = heap[0]
            error = count
            del positions[evicted]
            self.replacements += 1

        entry = (count + 1, key, error)
        child = 2 * index + 1
        while child < len(heap):
            if child + 1 < len(heap) and heap[child + 1] < heap[child]:
                child += 1
            if entry <= heap[child]:
                break
            self.place(index, heap[child])
            index = child
            child = 2 * index + 1
        self.place(index, entry)


@dataclass(frozen=True, slots=True)
class Decision:
    previous: int
    next_capacity: int
    replacement_rate: float
    reason: str
    elapsed_ns: int


class Controller:
    __slots__ = ("capacities", "capacity", "low_streak")

    def __init__(self, capacities):
        if 64 not in capacities:
            raise ValueError("The budget must support the initial capacity of 64")
        self.capacities = capacities
        self.capacity = 64
        self.low_streak = 0

    def decide(self, replacements, events):
        previous = self.capacity
        index = self.capacities.index(previous)
        self.low_streak = self.low_streak + 1 if 20 * replacements < events else 0
        if 4 * replacements > events:
            if index + 1 == len(self.capacities):
                return previous, "maximum feasible capacity"
            self.capacity = self.capacities[index + 1]
            return self.capacity, "high replacement rate"
        if self.low_streak == 2:
            self.low_streak = 0
            if index == 0:
                return previous, "minimum feasible capacity"
            self.capacity = self.capacities[index - 1]
            return self.capacity, "two low-pressure windows"
        return previous, "waiting for second low-pressure window" if self.low_streak else "steady"


@dataclass(slots=True)
class Snapshot:
    window_id: int
    events: int
    capacity: int | None
    replacements: int
    ranked: list[tuple[int, int]]
    final: bool
    update_ns: int = 0
    decision: Decision | None = None

    @property
    def top(self):
        return self.ranked[:10]

    @property
    def threshold(self):
        return [(key, count) for key, count in self.ranked if count * 100 >= self.events]


class Detector:
    __slots__ = ("tracker", "sketch", "controller")

    def __init__(self, capacity=64, *, hybrid=True, adaptive=False, feasible=CAPACITIES):
        self.controller = Controller(feasible) if adaptive else None
        self.tracker = SpaceSaving(self.controller.capacity if adaptive else capacity)
        self.sketch = Sketch() if hybrid else None

    def update(self, key):
        self.tracker.update(key)
        if self.sketch is not None:
            self.sketch.update(key)

    def snapshot(self, window_id, events, *, final, update_ns=0):
        ranked = sorted(
            ((key, min(count, self.sketch.estimate(key)) if self.sketch else count)
             for count, key, _ in self.tracker.heap),
            key=lambda pair: (-pair[1], pair[0]),
        )
        return Snapshot(window_id, events, self.tracker.capacity,
                        self.tracker.replacements, ranked, final, update_ns)

    def advance(self, snapshot):
        capacity = self.tracker.capacity
        if self.controller:
            started = perf_counter_ns()
            capacity, reason = self.controller.decide(snapshot.replacements, snapshot.events)
            snapshot.decision = Decision(snapshot.capacity, capacity,
                                         snapshot.replacements / snapshot.events,
                                         reason, perf_counter_ns() - started)
        self.tracker.reset(capacity)
        if self.sketch is not None:
            self.sketch.reset()


INPUT_PAUSED = object()


def reports(events, detector, *, window=WINDOW, interval=1000):
    if not 1 <= window <= WINDOW or interval < 1:
        raise ValueError("Use a window in 1..10000 and a positive reporting interval")
    events = iter(events)
    event = next(events, None)
    window_id = 1
    count = update_ns = 0
    while event is not None:
        if event is INPUT_PAUSED:
            yield None
            event = next(events, None)
            if event is None and count:
                yield detector.snapshot(window_id, count, final=True, update_ns=update_ns)
            continue
        started = perf_counter_ns()
        detector.update(event.key)
        update_ns += perf_counter_ns() - started
        count += 1
        event = next(events, None)
        full = count == window
        final = full or event is None
        if final or count % interval == 0:
            snapshot = detector.snapshot(window_id, count, final=final, update_ns=update_ns)
            if full:
                detector.advance(snapshot)
            yield snapshot
        if full:
            window_id += 1
            count = update_ns = 0
        if event is INPUT_PAUSED and (full or count % interval == 0):
            # The snapshot already gave the caller a chance to refresh.
            event = next(events, None)
            if event is None and count:
                yield detector.snapshot(window_id, count, final=True, update_ns=update_ns)
