"""Seeded synthetic request streams and strictly ordered CSV ingestion."""
import csv
from dataclasses import dataclass
from ipaddress import IPv4Address
from math import isfinite

import numpy as np

from detector import INPUT_PAUSED

MAX_KEY = (1 << 32) - 1 - 0x0A000001
BURST_KEY = 50_001
PHASES = (
    ("Stable", 2_000, 0, 1_000),
    ("Cardinality rise", 20_000, 0, 2_000),
    ("Popularity shift", 20_000, 20_000, 2_000),
    ("Burst", 20_000, 20_000, 5_000),
)
FIELDS = ("event_id", "event_time", "item_id", "source_ip", "phase")
WORKLOADS = ("pilot", "low-skew", "uniform", "near-threshold")
RESEARCH_WORKLOADS = (*WORKLOADS, "mixed-shift")


@dataclass(frozen=True, slots=True)
class Event:
    id: int
    time: float
    key: int
    phase: str = ""


def ip(key):
    return str(IPv4Address(0x0A000001 + key))


def generate(seed=42, *, workload="pilot", phase_size=None):
    if workload == "mixed-shift":
        rng = np.random.default_rng(seed)
        phases = (("Uniform", 13_000, 0), ("Burst", 14_000, 0.08), ("Uniform again", 13_000, 0))
        index = 0
        for phase, size, probability in phases:
            for key in rng.integers(0, 20_000, size):
                if probability and rng.random() < probability:
                    key = BURST_KEY
                yield Event(index + 1, index / 2000, int(key), phase)
                index += 1
        return
    skew = {"pilot": 1.2, "low-skew": 0.7, "uniform": 0.0, "near-threshold": 0.0}[workload]
    size = (50_000 if workload == "pilot" else 10_000) if phase_size is None else phase_size
    if size < 1:
        raise ValueError("Phase size must be positive")
    rng = np.random.default_rng(seed)
    elapsed = 0.0
    for phase_index, (name, pool, offset, rate) in enumerate(PHASES):
        p = np.arange(1, pool + 1, dtype=float) ** -skew
        p /= p.sum()
        keys = rng.choice(pool, size, p=p) + offset
        if name == "Burst":
            probability = {"pilot": 0.30, "low-skew": 0.30,
                           "uniform": 0.0, "near-threshold": 0.01}[workload]
            if probability:
                keys[rng.random(size) < probability] = BURST_KEY
        for index, key in enumerate(keys):
            yield Event(phase_index * size + index + 1, elapsed + index / rate, int(key), name)
        elapsed += size / rate


def read_csv(source):
    rows = csv.DictReader(source, strict=True)
    try:
        header = rows.fieldnames or []
    except csv.Error as exc:
        raise ValueError("Malformed CSV header") from exc
    if len(header) != len(set(header)) or not set(FIELDS[:3]) <= set(header):
        raise ValueError("CSV requires unique columns, including event_id, event_time, and item_id")
    while True:
        try:
            row = next(rows)
        except StopIteration:
            return
        except csv.Error:
            yield None
            continue
        if None in row:
            yield None
            continue
        try:
            yield Event(int(row["event_id"]), float(row["event_time"]),
                        int(row["item_id"]), row.get("phase") or "")
        except (TypeError, ValueError):
            yield None


def write_csv(events, destination):
    writer = csv.writer(destination)
    writer.writerow(FIELDS)
    for event in events:
        writer.writerow((event.id, event.time, event.key, ip(event.key), event.phase))


class Ingestion:
    def __init__(self):
        self.rejected = 0
        self.last_id = 0
        self.last_time = float("-inf")

    def accept(self, events):
        for event in events:
            if event is INPUT_PAUSED:
                yield event
                continue
            if (event is None or type(event.id) is not int or event.id <= self.last_id
                    or type(event.key) is not int or not 0 <= event.key <= MAX_KEY
                    or type(event.time) not in (float, int) or not isfinite(event.time)
                    or event.time < 0 or event.time <= self.last_time):
                self.rejected += 1
                continue
            self.last_id, self.last_time = event.id, event.time
            yield event
