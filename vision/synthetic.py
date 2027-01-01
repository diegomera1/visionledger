"""Render fictional conveyor recordings with independent truth annotations.

Only evaluation code may consume truth. Detection operates on decoded pixels.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, datetime
from functools import lru_cache

import cv2
import numpy as np

from .geometry import FPS, GATE, HEIGHT, WIDTH, Box, Image, Observation
from .objects import AA, Item, draw, ink, item, line, poly, rect, type_on


@dataclass(frozen=True, slots=True)
class Load:
    frame: int
    spec: Item
    baseline: int


@dataclass(frozen=True, slots=True)
class Scene:
    code: str
    title: str
    condition: str
    start: int
    velocity: int
    gain: float
    loads: tuple[Load, ...]
    frames: int = 400

    @property
    def duration_ms(self) -> int:
        return self.frames * 1000 // FPS

    def box(self, load: Load, index: int) -> Box:
        center = GATE + round((index - load.frame) * self.velocity / FPS)
        return load.spec.bounds(center, load.baseline)


def scene(
    code: str,
    title: str,
    condition: str,
    index: int,
    velocity: int,
    gain: float,
    layout: list[tuple[int, str, str]],
) -> Scene:
    epoch = int(datetime(2026, 11, 18, 10 + index * 2, 15, tzinfo=UTC).timestamp() * 1000)
    loads = tuple(
        Load(frame, item(kind, 91001 + index * 100 + i, variant), 344 + ((i * 11) % 30))
        for i, (frame, kind, variant) in enumerate(layout)
    )
    return Scene(code, title, condition, epoch, velocity, gain, loads)


def scenes() -> tuple[Scene, ...]:
    return (
        scene(
            "inbound",
            "Inbound dock",
            "Standard light",
            0,
            212,
            1.0,
            [
                (62, "carton", ""),
                (107, "tote", ""),
                (154, "drum", ""),
                (196, "other", ""),
                (235, "carton", ""),
                (281, "tote", ""),
                (331, "carton", ""),
            ],
        ),
        scene(
            "sorting",
            "Sorting lane",
            "Low light",
            1,
            238,
            0.71,
            [
                (56, "tote", ""),
                (94, "other", ""),
                (132, "drum", ""),
                (169, "carton", "oversize"),
                (212, "tote", "green"),
                (248, "carton", ""),
                (286, "drum", ""),
                (337, "tote", ""),
            ],
        ),
        scene(
            "dispatch",
            "Dispatch lane",
            "Occlusion and unfamiliar colors",
            2,
            216,
            0.95,
            [
                (59, "drum", "steel"),
                (103, "carton", "pale"),
                (142, "tote", "green"),
                (184, "carton", "oversize"),
                (201, "tote", ""),
                (238, "other", "wrapped"),
                (282, "drum", ""),
                (333, "carton", ""),
            ],
        ),
    )


def stripe(im: Image, a: int, b: int, top: str, bottom: str) -> None:
    gradient = np.linspace(ink(top), ink(bottom), b - a, dtype=np.uint8)
    im[a:b, :] = gradient[:, None]


def machine(scene: Scene) -> Image:
    frame = np.zeros((HEIGHT, WIDTH, 3), dtype=np.uint8)
    stripe(frame, 0, HEIGHT, "121f2b", "243440")
    stripe(frame, 0, 127, "253844", "13252e")
    for i in range(0, WIDTH, 121):
        line(frame, (i, 0), (i, 124), ink("0f212b"), 2)
        line(frame, (i + 2, 0), (i + 2, 124), ink("3b515c"))
        rect(frame, (i + 11, 111), (i + 103, 114), ink("0c1a21"))
    for i in (30, 650):
        rect(frame, (i, 20), (i + 269, 45), ink("0f202a"))
        rect(frame, (i + 7, 32), (i + 259, 40), ink("b7f4ef"))
        line(frame, (i + 8, 37), (i + 257, 37), ink("e7fffe"), 2)
        for j in (i + 3, i + 264):
            cv2.circle(frame, (j, 32), 2, ink("5c707c"), -1, AA)
    for i in [64, 254, 782, 875]:
        rect(frame, (i, 59), (i + 23, 128), ink("304451"))
        rect(frame, (i + 6, 63), (i + 17, 121), ink("0f212c"))
        rect(frame, (i + 6, 63), (i + 17, 67), ink("82a2ad"))
    rect(frame, (349, 18), (609, 95), ink("162530"))
    rect(frame, (355, 24), (603, 89), ink("243743"))
    line(frame, (355, 24), (603, 24), ink("506672"))
    type_on(
        frame,
        "LINE  0" + str(["inbound", "sorting", "dispatch", "transfer", "returns"].index(scene.code) + 1),
        384,
        64,
        0.85,
        ink("d6e7eb"),
        2,
    )
    for j in range(3):
        i = 522 + 22 * j
        poly(
            frame, [(i, 41), (i + 9, 41), (i + 18, 55), (i + 9, 69), (i, 69), (i + 9, 55)], ink("e7ad4f")
        )
    stripe(frame, 126, 145, "8eabb3", "47606a")
    stripe(frame, 145, 167, "273942", "15252c")
    stripe(frame, 167, 182, "5d7985", "3c535f")
    stripe(frame, 182, 395, "253c47", "394e5a")
    stripe(frame, 395, 404, "233743", "0e212b")
    stripe(frame, 404, 418, "8babb5", "506875")
    stripe(frame, 418, 481, "36515e", "253946")
    stripe(frame, 481, 492, "101e27", "23363e")
    stripe(frame, 492, HEIGHT, "1f313d", "111f29")
    for x in range(30, WIDTH, 83):
        for y in (135, 175, 444):
            cv2.circle(frame, (x, y), 5, ink("13252e"), -1, AA)
            cv2.circle(frame, (x, y - 1), 3, ink("9cb1bb"), -1, AA)
            line(frame, (x - 1, y - 1), (x + 1, y - 1), ink("3c5861"))
    for x in (41, 713):
        rect(frame, (x, 451), (x + 176, 469), ink("17252c"))
        for k in range(8):
            xx = x + 3 + k * 21
            poly(frame, [(xx, 467), (xx + 9, 453), (xx + 19, 453), (xx + 10, 467)], ink("ebb554"))
    rect(frame, (355, 421), (604, 471), ink("132630"))
    rect(frame, (362, 425), (597, 466), ink("1b3541"))
    for x in (345, 615):
        cv2.circle(frame, (x, 444), 4, ink("a6b7bb"), -1, AA)
    type_on(frame, "TRIP LINE", 382, 452, 0.55, ink("b0c5cc"))
    type_on(frame, "A1", 542, 452, 0.55, ink("63ecc8"), 1)
    for x in [30, 335, 643]:
        rect(frame, (x, 505), (x + 281, 530), ink("13232b"))
        line(frame, (x, 506), (x + 281, 506), ink("425b68"))
        for off in range(8, 269, 11):
            line(frame, (x + off + 4, 512), (x + off, 525), ink("293f49"), 3)
    # A fixed physical marker on both edge rails defines the count line.
    for y, direction in ((164, 1), (415, -1)):
        poly(frame, [(GATE - 13, y), (GATE + 13, y), (GATE, y + direction * 15)], ink("55f3d2"))
    cv2.circle(frame, (505, 446), 6, ink("439f85"), -1, AA)
    return frame


@lru_cache(maxsize=140)
def sprite(s: Item) -> tuple[Image, Image]:
    w, h = s.width + s.depth_x, s.height + s.depth_y
    im = np.zeros((h + 6, w + 6, 3), dtype=np.uint8)
    draw(im, s, Box(3, 3, w, h))
    mask = cv2.threshold(cv2.cvtColor(im, cv2.COLOR_BGR2GRAY), 4, 255, cv2.THRESH_BINARY)[1]
    return im, np.asarray(mask, dtype=np.uint8)


def place(frame: Image, s: Item, b: Box) -> None:
    im, mask = sprite(s)
    left, top = b.left - 3, b.top - 3
    x0, y0 = max(0, left), max(0, top)
    x1, y1 = min(frame.shape[1], left + im.shape[1]), min(frame.shape[0], top + im.shape[0])
    if x0 >= x1 or y0 >= y1:
        return
    source = im[y0 - top : y1 - top, x0 - left : x1 - left]
    alpha = mask[y0 - top : y1 - top, x0 - left : x1 - left]
    cv2.copyTo(source, alpha, frame[y0:y1, x0:x1])


def frame_at(scene: Scene, base: Image, index: int) -> tuple[Image, list[Observation]]:
    im = base.copy()
    phase = round(index * scene.velocity / FPS) % 64
    # Belt seams move at the load velocity. Their contrast stays below the
    # foreground threshold so the detector can use the first empty frame.
    for x in range(phase - 128, WIDTH + 128, 64):
        line(im, (x, 392), (x + 72, 185), ink("2a404c"), 2)
        line(im, (x + 2, 392), (x + 74, 185), ink("405461"))
    active = []
    for load in scene.loads:
        b = scene.box(load, index)
        if b.right < -5 or b.left > WIDTH + 5:
            continue
        active.append((load, b))
        cv2.ellipse(
            im, (int(b.cx) - 5, b.bottom - 8), (b.width // 2 + 7, 15), -3, 0, 360, ink("1a2e39"), -1, AA
        )
    truth = []
    for load, b in sorted(active, key=lambda pair: pair[0].baseline):
        place(im, load.spec, b)
        truth.append(Observation(index, load.spec.kind, b))
    if scene.code in {"dispatch", "returns"}:
        # Foreground parts of the machine occlude a fixed strip of every frame.
        rect(im, (514, 97), (523, 411), ink("1f3643"))
        line(im, (514, 97), (514, 411), ink("3f5360"), 2)
        rect(im, (510, 98), (526, 129), ink("747f7f"))
        rect(im, (510, 395), (526, 409), ink("758993"))
    gain = scene.gain
    if scene.code in {"sorting", "transfer"}:
        gain += 0.03 * np.sin(index / 22)
    if abs(gain - 1) > 0.001:
        im = np.asarray(cv2.convertScaleAbs(im, alpha=float(gain)), dtype=np.uint8)
    return im, truth


def holdout() -> tuple[Scene, ...]:
    """Additional seeds for the final, post-tuning diagnostic only."""
    return (
        scene(
            "transfer",
            "Transfer belt",
            "Dim light and a close pair",
            3,
            204,
            0.60,
            [
                (65, "tote", "green"),
                (101, "drum", "steel"),
                (135, "other", ""),
                (170, "carton", ""),
                (187, "tote", "green"),
                (238, "drum", ""),
                (274, "carton", "pale"),
                (324, "tote", ""),
            ],
        ),
        scene(
            "returns",
            "Return dock",
            "Obstruction and tight spacing",
            4,
            224,
            0.83,
            [
                (60, "carton", "pale"),
                (103, "drum", ""),
                (143, "tote", ""),
                (158, "tote", "green"),
                (199, "other", "wrapped"),
                (232, "carton", "oversize"),
                (248, "carton", ""),
                (291, "drum", "steel"),
                (337, "carton", ""),
            ],
        ),
    )
