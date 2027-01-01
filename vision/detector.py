"""Detect moving cargo in a fixed camera view without accessing scene metadata."""

from __future__ import annotations

from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from time import perf_counter_ns

import cv2
import numpy as np

from .classifier import Classifier
from .geometry import GATE, HEIGHT, WIDTH, Box, Image, Observation
from .media import decode


@dataclass(frozen=True, slots=True)
class Crossing:
    observation: Observation
    votes: int
    samples: int
    first_frame: int
    last_frame: int


@dataclass(frozen=True, slots=True)
class Analysis:
    frames: list[list[Observation]]
    events: list[Crossing]
    processing_ms: list[float]
    total_ms: float


def separate(mask: Image, region: Box) -> list[Box]:
    """Find a visible gap hidden by the horizontal closing operation.

    Split a wide component only where the pre-closing mask leaves a
    sufficiently empty column. Refuse to guess through a solid occlusion.
    """
    if region.width <= 226:
        return [region]
    if region.width > 452:
        return []
    roi = region.crop(mask)
    coverage = np.count_nonzero(roi, axis=0)
    min_left = max(56, region.width - 226)
    gaps = np.flatnonzero(coverage <= 0.11 * region.height)
    valid = gaps[(gaps >= min_left) & (gaps <= region.width - min_left)]
    if not len(valid):
        return []
    divider = int(valid[np.argmin(np.abs(valid - region.width / 2))])
    parts = []
    for left, right in ((0, divider), (divider, region.width)):
        half = roi[:, left:right]
        if cv2.countNonZero(half) < 2850:
            return []
        x, y, w, h = cv2.boundingRect(half)
        if not 55 <= w <= 226 or not 39 <= h <= 190:
            return []
        parts.append(Box(region.left + left + x, region.top + y, w, h))
    return parts


class Detector:
    """Calibrated foreground proposals followed by a learned crop classifier."""

    def __init__(self, background: Image, model: Classifier) -> None:
        if background.shape != (HEIGHT, WIDTH, 3):
            raise ValueError("Unexpected calibration frame")
        self.background = background[158:392].copy()
        self.classifier = model
        self.opening = np.ones((3, 3), np.uint8)
        self.closing = np.ones((9, 21), np.uint8)

    def detect(self, index: int, frame: Image) -> list[Observation]:
        if frame.shape != (HEIGHT, WIDTH, 3):
            raise ValueError("Inconsistent frame size")
        delta = cv2.absdiff(frame[158:392], self.background)
        blue, green, red = cv2.split(delta)
        peak = cv2.max(cv2.max(blue, green), red)
        _, mask = cv2.threshold(peak, 32, 255, cv2.THRESH_BINARY)
        opened = cv2.morphologyEx(mask, cv2.MORPH_OPEN, self.opening)
        mask = cv2.morphologyEx(opened, cv2.MORPH_CLOSE, self.closing)
        contours, _ = cv2.findContours(mask, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
        out = []
        for contour in contours:
            x, y, w, h = cv2.boundingRect(contour)
            if (
                x < 1
                or x + w >= WIDTH
                or not 55 <= w <= 452
                or not 39 <= h <= 190
                or cv2.contourArea(contour) < 2850
            ):
                continue
            for part in separate(np.asarray(opened, dtype=np.uint8), Box(x, y, w, h)):
                box = Box(part.left, part.top + 158, part.width, part.height)
                kind = self.classifier.predict(box.crop(frame))
                if kind != "other":
                    out.append(Observation(index, kind, box))
        return sorted(out, key=lambda x: x.box.left)


def crossing(track: list[Observation]) -> Crossing | None:
    if len(track) < 5:
        return None
    if track[0].box.cx >= GATE - 12 or track[-1].box.cx <= GATE + 12:
        return None
    peak = min(track, key=lambda obs: abs(obs.box.cx - GATE))
    if abs(peak.box.cx - GATE) > 21:
        return None
    near = [e for e in track if abs(e.frame - peak.frame) <= 4]
    if len(near) < 5:
        return None
    kind, votes = Counter(e.kind for e in near).most_common(1)[0]
    if votes / len(near) < 0.7:
        return None
    return Crossing(
        Observation(peak.frame, kind, peak.box), votes, len(near), track[0].frame, track[-1].frame
    )


def track_events(frames: list[list[Observation]]) -> list[Crossing]:
    """Assign each detection at most once before consolidating a crossing."""
    tracks: list[list[Observation]] = []
    for index, detected in enumerate(frames):
        pairs: list[tuple[float, int, int]] = []
        for t, track in enumerate(tracks):
            last = track[-1]
            gap = index - last.frame
            if gap < 1 or gap > 3:
                continue
            dx = (
                10.0
                if len(track) < 2
                else (last.box.cx - track[-2].box.cx) / max(1, last.frame - track[-2].frame)
            )
            x_hat = last.box.cx + np.clip(dx, 4.0, 18.0) * gap
            for j, point in enumerate(detected):
                if point.box.cx < last.box.cx - 6 or abs(point.box.cy - last.box.cy) > 35:
                    continue
                distance = abs(x_hat - point.box.cx) + 0.5 * abs(point.box.cy - last.box.cy)
                if distance < 40 and last.box.iou(point.box) > 0.18:
                    pairs.append((float(distance), t, j))
        used_tracks: set[int] = set()
        assigned: set[int] = set()
        for _, t, j in sorted(pairs):
            if j in assigned or t in used_tracks:
                continue
            tracks[t].append(detected[j])
            used_tracks.add(t)
            assigned.add(j)
        tracks.extend([d] for j, d in enumerate(detected) if j not in assigned)
    events = [ev for tr in tracks if (ev := crossing(tr)) is not None]
    return sorted(events, key=lambda ev: ev.observation.frame)


def analyze(file: Path, model: Classifier) -> Analysis:
    start = perf_counter_ns()
    detected: list[list[Observation]] = []
    latency = []
    detector: Detector | None = None
    for index, frame in enumerate(decode(file)):
        if detector is None:
            detector = Detector(frame, model)
        t0 = perf_counter_ns()
        detected.append(detector.detect(index, frame))
        latency.append((perf_counter_ns() - t0) / 1_000_000)
    if not detected:
        raise ValueError("No decoded frames")
    events = track_events(detected)
    return Analysis(detected, events, latency, (perf_counter_ns() - start) / 1_000_000)
