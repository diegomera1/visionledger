"""Pixel-space boxes shared by the renderer, detector and evaluator."""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np
from numpy.typing import NDArray

type Image = NDArray[np.uint8]
WIDTH, HEIGHT, FPS = 960, 540, 20
GATE = WIDTH // 2
KINDS = ("other", "carton", "tote", "drum")
TARGETS = KINDS[1:]


@dataclass(frozen=True, slots=True)
class Box:
    left: int
    top: int
    width: int
    height: int

    @property
    def cx(self) -> float:
        return self.left + self.width / 2

    @property
    def cy(self) -> float:
        return self.top + self.height / 2

    @property
    def right(self) -> int:
        return self.left + self.width

    @property
    def bottom(self) -> int:
        return self.top + self.height

    @property
    def area(self) -> int:
        return self.width * self.height

    def iou(self, other: Box) -> float:
        w = max(0, min(self.right, other.right) - max(self.left, other.left))
        h = max(0, min(self.bottom, other.bottom) - max(self.top, other.top))
        union = self.area + other.area - w * h
        return w * h / union if union else 0.0

    def crop(self, frame: Image) -> Image:
        return frame[max(0, self.top) : self.bottom, max(0, self.left) : self.right]

    def json(self) -> list[int]:
        return [self.left, self.top, self.width, self.height]


@dataclass(frozen=True, slots=True)
class Observation:
    frame: int
    kind: str
    box: Box
