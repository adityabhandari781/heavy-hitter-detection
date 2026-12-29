"""Bounded frequency summaries and count-window reporting."""
from array import array
from dataclasses import dataclass
from random import Random
from time import perf_counter_ns

CAPACITIES = (32, 64, 128, 256, 512)
WINDOW = 10_000
BUDGET = 1 << 20
WIDTH = 2048
WIDTHS = (512, 1024, 2048, 4096)
PRIME = (1 << 61) - 1


class Sketch:
    __slots__ = ("hashes", "counters", "width")

    def __init__(self, width=WIDTH):
        self.hashes = tuple(
            (rng.randrange(1, PRIME), rng.randrange(PRIME))
            for rng in (Random(seed) for seed in range(5))
        )
        self.reset(width)

    def reset(self, width=None):
        if width is not None:
            if width not in WIDTHS:
                raise ValueError("Unsupported sketch width")
            self.width = width
        self.counters = array("I", [0]) * (len(self.hashes) * self.width)

    def indices(self, key):
        for row, (a, b) in enumerate(self.hashes):
            yield row * self.width + (a * key + b) % PRIME % self.width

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
    previous_width: int | None = None
    next_width: int | None = None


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
    width: int | None = None
    bounds: list[tuple[int, int, int]] | None = None
    unseen_heap: int | None = None
    unseen_raw: int | None = None
    unseen_residual: int | None = None
    residual_max: int | None = None
    sketch_ambiguities: int = 0
    snapshot_ns: int = 0
    scratch_bytes: int = 0
    comparison: "Snapshot | None" = None

    @property
    def top(self):
        return self.ranked[:10]

    @property
    def threshold(self):
        return [(key, count) for key, count in self.ranked if count * 100 >= self.events]

    @property
    def confirmed(self):
        return [key for key, lo, _ in self.bounds or [] if lo * 100 >= self.events]

    @property
    def possible(self):
        return [key for key, lo, hi in self.bounds or [] if lo * 100 < self.events <= hi * 100]

    @property
    def complete(self):
        return bool(self.events and self.unseen_residual is not None
                    and self.unseen_residual * 100 < self.events)

    @property
    def exact_set(self):
        return self.complete and not self.possible


class Detector:
    __slots__ = ("tracker", "sketch", "controller")

    def __init__(self, capacity=64, *, hybrid=True, adaptive=False, feasible=CAPACITIES, width=WIDTH):
        self.controller = Controller(feasible) if adaptive else None
        self.tracker = SpaceSaving(self.controller.capacity if adaptive else capacity)
        self.sketch = Sketch(width) if hybrid else None

    def update(self, key):
        self.tracker.update(key)
        if self.sketch is not None:
            self.sketch.update(key)

    def snapshot(self, window_id, events, *, final, update_ns=0):
        started = perf_counter_ns()
        ranked = sorted(
            ((key, min(count, self.sketch.estimate(key)) if self.sketch else count)
             for count, key, _ in self.tracker.heap),
            key=lambda pair: (-pair[1], pair[0]),
        )
        return Snapshot(window_id, events, self.tracker.capacity,
                        self.tracker.replacements, ranked, final, update_ns,
                        width=self.sketch.width if self.sketch else None,
                        snapshot_ns=perf_counter_ns() - started)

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


class CertifiedDetector(Detector):
    __slots__ = ("configurations", "policy", "stable")

    def __init__(self, capacity=64, *, width=WIDTH, configurations=None, policy="fixed"):
        self.configurations = configurations if configurations is not None else {(capacity, width): 0}
        if not self.configurations:
            raise ValueError("No feasible certified configuration")
        self.policy = policy
        self.stable = 0
        if (capacity, width) not in self.configurations:
            capacity, width = min(self.configurations, key=lambda pair: (abs(pair[0]-capacity), abs(pair[1]-width), pair))
        super().__init__(capacity, width=width)

    def snapshot(self, window_id, events, *, final, update_ns=0):
        started = perf_counter_ns()
        sketch, tracker = self.sketch, self.tracker
        residual = array("I", sketch.counters)
        for count, key, error in tracker.heap:
            for idx in sketch.indices(key):
                residual[idx] -= count - error
        heap_bound = tracker.heap[0][0] if len(tracker.heap) == tracker.capacity else 0
        raw_max = min(max(sketch.counters[i:i+sketch.width])
                      for i in range(0, len(residual), sketch.width))
        residual_max = min(max(residual[i:i+sketch.width])
                           for i in range(0, len(residual), sketch.width))
        bounds = []
        sketch_ambiguities = 0
        for count, key, error in tracker.heap:
            lo = count - error
            sketch_hi = lo + min(residual[idx] for idx in sketch.indices(key))
            hi = min(count, sketch_hi)
            bounds.append((key, lo, hi))
            if lo * 100 < events <= hi * 100 and sketch_hi <= count:
                sketch_ambiguities += 1
        bounds.sort(key=lambda row: (-row[2], row[0]))
        return Snapshot(window_id, events, tracker.capacity, tracker.replacements,
                        [(key, hi) for key, _, hi in bounds], final, update_ns,
                        width=sketch.width, bounds=bounds, unseen_heap=heap_bound,
                        unseen_raw=min(heap_bound, raw_max),
                        unseen_residual=min(heap_bound, residual_max),
                        residual_max=residual_max, sketch_ambiguities=sketch_ambiguities,
                        snapshot_ns=perf_counter_ns()-started,
                        scratch_bytes=residual.itemsize * (len(residual) + sketch.width))

    def advance(self, snapshot):
        started = perf_counter_ns()
        current = (self.tracker.capacity, self.sketch.width)
        selected = current
        reason = "fixed configuration"
        if self.policy != "fixed":
            ambiguous = len(snapshot.possible)
            dimensions = (CAPACITIES, WIDTHS)
            neighbors = {}
            for axis, values in enumerate(dimensions):
                if axis == 1 and self.policy == "candidate":
                    continue
                for step in (-1, 1):
                    index = values.index(current[axis]) + step
                    if 0 <= index < len(values):
                        pair = list(current)
                        pair[axis] = values[index]
                        if tuple(pair) in self.configurations:
                            neighbors[axis, step] = tuple(pair)
            if not snapshot.complete or ambiguous:
                self.stable = 0
                prefer_width = (snapshot.residual_max < snapshot.unseen_heap if not snapshot.complete
                                else snapshot.sketch_ambiguities * 2 > ambiguous)
                axis = int(prefer_width and self.policy == "joint")
                selected = neighbors.get((axis, 1), neighbors.get((1-axis, 1), current))
                reason = "coverage uncertain" if not snapshot.complete else "threshold membership uncertain"
                if selected == current:
                    reason += "; no feasible growth"
            else:
                self.stable += 1
                reason = "certified; waiting for second window"
                if self.stable >= 2:
                    selected = min((pair for (_, step), pair in neighbors.items() if step == -1),
                                   key=lambda pair: (self.configurations[pair], pair), default=current)
                    reason = "two certified windows" if selected != current else "minimum feasible configuration"
                    self.stable = 0
            snapshot.decision = Decision(current[0], selected[0], snapshot.replacements / snapshot.events,
                                         reason, perf_counter_ns()-started, current[1], selected[1])
        self.tracker.reset(selected[0])
        self.sketch.reset(selected[1])


class ComparisonDetector:
    """Feed both detectors from the same reporting iterator."""
    __slots__ = ("original", "proposed", "original_ns", "proposed_ns")

    def __init__(self, original, proposed):
        self.original, self.proposed = original, proposed
        self.original_ns = self.proposed_ns = 0

    def update(self, key):
        started = perf_counter_ns()
        self.original.update(key)
        self.original_ns += perf_counter_ns() - started
        started = perf_counter_ns()
        self.proposed.update(key)
        self.proposed_ns += perf_counter_ns() - started

    def snapshot(self, window_id, events, *, final, update_ns=0):
        original = self.original.snapshot(window_id, events, final=final, update_ns=self.original_ns)
        original.comparison = self.proposed.snapshot(window_id, events, final=final, update_ns=self.proposed_ns)
        return original

    def advance(self, snapshot):
        self.original.advance(snapshot)
        self.proposed.advance(snapshot.comparison)
        self.original_ns = self.proposed_ns = 0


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
