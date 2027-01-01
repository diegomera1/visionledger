"""One-to-one class, time and box matching on unseen synthetic videos."""

from __future__ import annotations

import math
from dataclasses import dataclass
from typing import Any

from .detector import Analysis
from .geometry import FPS, WIDTH, Observation
from .synthetic import Scene

TOLERANCE_FRAMES = 5
MINIMUM_IOU = 0.5


@dataclass(slots=True)
class Counts:
    tp: int = 0
    fp: int = 0
    fn: int = 0

    def add(self, o: Counts) -> None:
        self.tp += o.tp
        self.fp += o.fp
        self.fn += o.fn

    def metrics(self) -> dict[str, int | float | None]:
        return {
            "truePositives": self.tp,
            "falsePositives": self.fp,
            "falseNegatives": self.fn,
            "precision": round(self.tp / (self.tp + self.fp), 5) if self.tp + self.fp else None,
            "recall": round(self.tp / (self.tp + self.fn), 5) if self.tp + self.fn else None,
        }


def match(
    actual: list[Observation], expected: list[Observation], tolerance: int
) -> tuple[Counts, list[tuple[int, int]]]:
    # Match the closest time, breaking ties by overlap. Unmatched predictions
    # count as false alarms even if a different class was present.
    candidates = []
    for i, left in enumerate(actual):
        for j, right in enumerate(expected):
            delta = abs(left.frame - right.frame)
            overlap = left.box.iou(right.box)
            if left.kind == right.kind and delta <= tolerance and overlap >= MINIMUM_IOU:
                candidates.append((delta, -overlap, i, j))
    pairs = []
    seen_a: set[int] = set()
    seen_e: set[int] = set()
    for _, _, i, j in sorted(candidates):
        if i in seen_a or j in seen_e:
            continue
        seen_a.add(i)
        seen_e.add(j)
        pairs.append((i, j))
    return Counts(len(pairs), len(actual) - len(pairs), len(expected) - len(pairs)), pairs


def describe(obs: Observation) -> dict[str, Any]:
    return {"kind": obs.kind, "frame": obs.frame, "ms": obs.frame * 1000 // FPS, "box": obs.box.json()}


def evaluate(scene: Scene, result: Analysis) -> tuple[Counts, Counts, dict[str, Any]]:
    if len(result.frames) != scene.frames:
        raise ValueError("Incomplete decode")
    frame_counts = Counts()
    for index, detected in enumerate(result.frames):
        # Report objects centered in the inspection zone. Ignore cropped
        # arrivals and departures symmetrically on both sides.
        def inside(obs: Observation) -> bool:
            return 125 <= obs.box.cx <= WIDTH - 125

        truth = [
            Observation(index, load.spec.kind, scene.box(load, index))
            for load in scene.loads
            if load.spec.kind != "other"
        ]
        counts, _ = match(list(filter(inside, detected)), list(filter(inside, truth)), 0)
        frame_counts.add(counts)
    expected = [
        Observation(load.frame, load.spec.kind, scene.box(load, load.frame))
        for load in scene.loads
        if load.spec.kind != "other"
    ]
    predicted = [e.observation for e in result.events]
    events, pairs = match(predicted, expected, TOLERANCE_FRAMES)
    found = {i: j for i, j in pairs}
    matched = set(found.values())
    measures = {
        "code": scene.code,
        "condition": scene.condition,
        "frames": scene.frames,
        "frameDetection": frame_counts.metrics(),
        "crossings": events.metrics(),
        "decodeDetectTrackMs": round(result.total_ms, 2),
        "calibration": "empty first frame",
        "annotations": [describe(e) for e in expected],
        "distractors": [load.frame for load in scene.loads if load.spec.kind == "other"],
        "predictions": [{**describe(e), "truthIndex": found.get(i)} for i, e in enumerate(predicted)],
        "missed": [describe(e) for j, e in enumerate(expected) if j not in matched],
    }
    return frame_counts, events, measures


def percentile(values: list[float], q: float) -> float:
    if not values or not 0 < q <= 1:
        raise ValueError("Invalid percentile")
    return round(sorted(values)[math.ceil(len(values) * q) - 1], 4)
