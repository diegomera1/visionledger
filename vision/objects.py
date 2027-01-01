"""Small orthographic renderer. Each package has a physical front, side and top.

Colors are written as RGB hex for legibility and converted to OpenCV BGR.
Geometry uses local coordinates, so a single object can be reused as a sprite.
"""

from __future__ import annotations

import random
from dataclasses import dataclass
from functools import lru_cache

import cv2
import numpy as np

from .geometry import Box, Image

type Color = tuple[int, int, int]
type Point = tuple[int, int]
AA = cv2.LINE_AA


@lru_cache(128)
def ink(hex_code: str) -> Color:
    return (int(hex_code[4:6], 16), int(hex_code[2:4], 16), int(hex_code[:2], 16))


def shade(c: Color, gain: float) -> Color:
    v = [min(255, max(0, int(x * gain))) for x in c]
    return v[0], v[1], v[2]


def poly(im: Image, points: list[Point], c: Color) -> None:
    cv2.fillConvexPoly(im, np.array(points, dtype=np.int32), c, AA)


def rect(im: Image, a: Point, b: Point, c: Color) -> None:
    cv2.rectangle(im, a, b, c, -1, AA)


def line(im: Image, a: Point, b: Point, c: Color, w: int = 1) -> None:
    cv2.line(im, a, b, c, w, AA)


def type_on(im: Image, text: str, x: int, y: int, h: float, c: Color, thickness: int = 1) -> None:
    cv2.putText(im, text, (x, y), cv2.FONT_HERSHEY_SIMPLEX, h, c, thickness, AA)


def sticker(im: Image, x: int, y: int, w: int, h: int, seed: int) -> None:
    rng = random.Random(seed + 817)
    rect(im, (x, y), (x + w, y + h), ink("f3eee0"))
    navy = ink("23323a")
    rect(im, (x + 3, y + 3), (x + w // 2, y + 4), navy)
    k = 3
    while k < w - 4:
        bw = rng.choice([1, 1, 2, 3])
        cv2.rectangle(im, (x + k, y + 7), (x + k + bw - 1, y + h - 3), navy, -1)
        k += bw + rng.choice([1, 1, 2])
    line(im, (x + w - 7, y + 4), (x + w - 3, y + 4), navy, 1)


@dataclass(frozen=True, slots=True)
class Item:
    kind: str
    seed: int
    width: int
    height: int
    depth_x: int
    depth_y: int
    color: Color

    def bounds(self, center: int, baseline: int) -> Box:
        full = self.width + self.depth_x
        return Box(
            center - full // 2, baseline - self.height - self.depth_y, full, self.height + self.depth_y
        )


def item(kind: str, seed: int, variant: str = "ordinary") -> Item:
    rng = random.Random(seed)
    colors = {
        "carton": ["c89254", "b7824a", "e0aa63", "d59959", "c18957", "d4a66e"],
        "tote": ["2375b9", "087fa9", "2a5ab2", "1883c5", "257aaf", "157492"],
        "drum": ["d85330", "c84e2b", "d25634", "be452b"],
        "other": ["717e85", "6b6970", "6a7d86", "797675"],
    }
    color = ink(rng.choice(colors[kind]))
    if kind == "carton":
        w, h, dx, dy = (
            rng.randint(95, 146),
            rng.randint(68, 102),
            rng.randint(21, 38),
            rng.randint(31, 49),
        )
        if variant == "pale":
            color = ink("b5b6b3")
        if variant == "oversize":
            w, h = 177, 113
    elif kind == "tote":
        w, h, dx, dy = (
            rng.randint(107, 158),
            rng.randint(59, 85),
            rng.randint(22, 35),
            rng.randint(36, 53),
        )
        if variant == "green":
            color = ink("35895c")
    elif kind == "drum":
        w, h, dx, dy = rng.randint(87, 107), rng.randint(86, 115), 0, 30
        if variant == "steel":
            color = ink("71868b")
    else:
        w, h, dx, dy = rng.randint(82, 152), rng.randint(14, 27), rng.randint(23, 39), rng.randint(34, 56)
        if variant == "wrapped":
            color = ink("c28a56")
            h = 59
    return Item(kind, seed, w, h, dx, dy, color)


def carton(im: Image, s: Item, p: Point) -> None:
    x, y = p
    w, h, dx, dy = s.width, s.height, s.depth_x, s.depth_y
    c = s.color
    poly(im, [(x, y), (x + dx, y - dy), (x + w + dx, y - dy), (x + w, y)], shade(c, 1.22))
    poly(im, [(x + w, y), (x + w + dx, y - dy), (x + w + dx, y + h - dy), (x + w, y + h)], shade(c, 0.68))
    rect(im, (x, y), (x + w, y + h), c)
    line(im, (x + 1, y + h - 2), (x + w - 2, y + h - 2), shade(c, 0.78))
    line(im, (x + 1, y + 1), (x + w - 2, y + 1), shade(c, 1.21))
    line(im, (x + w + 2, y), (x + w + dx - 1, y - dy + 2), shade(c, 0.88))
    line(im, (x + dx // 2, y - dy // 2), (x + w + dx // 2, y - dy // 2), shade(c, 0.84))
    cx = x + w // 2
    strip = shade(c, 0.86)
    poly(im, [(cx - 9, y), (cx - 9 + dx, y - dy), (cx + 9 + dx, y - dy), (cx + 9, y)], shade(c, 1.04))
    rect(im, (cx - 9, y), (cx + 9, y + h // 3), strip)
    line(im, (cx, y), (cx + dx, y - dy), shade(c, 0.83))
    line(im, (cx, y + 1), (cx, y + h // 3 - 2), shade(c, 0.78))
    rect(im, (cx - 9, y + h - 12), (cx + 9, y + h - 1), strip)
    sticker(im, x + 9, y + 13, 32, 23, s.seed)
    brown = shade(c, 0.39)
    for q in [x + w - 27, x + w - 16]:
        cv2.arrowedLine(im, (q, y + h - 14), (q, y + h - 29), brown, 1, AA, 0, 0.25)
    line(im, (x + w - 32, y + h - 11), (x + w - 11, y + h - 11), brown)
    for row in [5, 8]:
        line(im, (x + dx + 7, y - dy + row), (x + dx + w // 4, y - dy + row), shade(c, 0.91))


def tote(im: Image, s: Item, p: Point) -> None:
    x, y = p
    w, h, dx, dy = s.width, s.height, s.depth_x, s.depth_y
    c = s.color
    poly(im, [(x, y), (x + w, y), (x + w - 6, y + h), (x + 6, y + h)], c)
    poly(
        im,
        [(x + w, y), (x + w + dx, y - dy), (x + w + dx - 6, y + h - dy), (x + w - 6, y + h)],
        shade(c, 0.68),
    )
    poly(im, [(x, y), (x + dx, y - dy), (x + w + dx, y - dy), (x + w, y)], shade(c, 1.34))
    poly(
        im,
        [(x + 12, y - 6), (x + dx + 5, y - dy + 6), (x + w + dx - 12, y - dy + 6), (x + w - 5, y - 6)],
        shade(c, 0.38),
    )
    poly(im, [(x + 12, y - 6), (x + dx + 5, y - dy + 6), (x + dx + 5, y - 6)], shade(c, 0.67))
    line(im, (x + dx + 6, y - dy + 8), (x + w + dx - 13, y - dy + 8), shade(c, 0.51), 3)
    for i in range(7):
        a = x + 8 + int((w - 16) * i / 6)
        z = x + 12 + int((w - 24) * i / 6)
        line(im, (a, y + 8), (z, y + h - 6), shade(c, 0.66), 4)
        line(im, (a - 1, y + 8), (z - 1, y + h - 6), shade(c, 1.14), 2)
    for i in range(1, 4):
        a = x + w + i * dx // 4
        line(im, (a, y + 5 - i * dy // 4), (a - 5, y + h - 6 - i * dy // 4), shade(c, 0.51), 3)
    rect(im, (x, y), (x + w, y + 7), shade(c, 1.21))
    line(im, (x, y), (x + w, y), shade(c, 1.48))
    line(im, (x + w, y + 4), (x + w + dx, y - dy + 4), shade(c, 0.82), 6)
    line(im, (x + 4, y + h - 6), (x + w - 4, y + h - 6), shade(c, 0.67), 5)
    rect(im, (x + w // 2 - 16, y + 8), (x + w // 2 + 16, y + 18), shade(c, 0.33))
    sticker(im, x + 13, y + h // 2 - 6, 34, 21, s.seed)


def drum(im: Image, s: Item, p: Point) -> None:
    x, y = p
    h = s.height
    rx, ry = s.width // 2, s.depth_y // 2
    cx = x + rx
    c = s.color
    cv2.ellipse(im, (cx, y + h - ry), (rx, ry), 0, 0, 360, shade(c, 0.70), -1, AA)
    for u in range(-rx, rx + 1):
        ratio = u / rx
        gain = (
            0.83 - 0.26 * ratio + 0.28 * (1 - ratio**2) + 0.18 * np.exp(-(((ratio + 0.53) / 0.12) ** 2))
        )
        line(
            im,
            (cx + u, y - ry),
            (cx + u, y + h - ry + int(ry * (1 - ratio**2) ** 0.5)),
            shade(c, float(gain)),
        )
    for off in (0, h // 3, 2 * h // 3, h):
        pos = (cx, y - ry + off)
        cv2.ellipse(im, pos, (rx, ry), 0, 0, 180, shade(c, 0.54), 3, AA)
        cv2.ellipse(im, (cx, pos[1] - 2), (rx, ry), 0, 0, 180, shade(c, 1.27), 2, AA)
    cv2.ellipse(im, (cx, y - ry), (rx, ry), 0, 0, 360, shade(c, 1.24), -1, AA)
    cv2.ellipse(im, (cx, y - ry), (rx - 4, ry - 3), 0, 0, 360, shade(c, 0.72), 2, AA)
    cv2.ellipse(im, (cx + rx // 2, y - ry), (7, 4), 0, 0, 360, ink("b2b4ab"), -1, AA)
    sticker(im, cx - 17, y + h // 2 - 11, 34, 21, s.seed)


def pad(im: Image, s: Item, p: Point) -> None:
    x, y = p
    c = s.color
    w, h, dx, dy = s.width, s.height, s.depth_x, s.depth_y
    poly(im, [(x, y), (x + dx, y - dy), (x + w + dx, y - dy), (x + w, y)], shade(c, 1.14))
    poly(im, [(x + w, y), (x + w + dx, y - dy), (x + w + dx, y - dy + h), (x + w, y + h)], shade(c, 0.64))
    rect(im, (x, y), (x + w, y + h), shade(c, 0.86))
    for offset in [10, 16, w - 16, w - 10]:
        line(im, (x + offset, y), (x + offset + dx, y - dy), ink("3e5057"), 3)
        line(im, (x + offset, y), (x + offset, y + h), ink("23363b"), 3)


def draw(im: Image, s: Item, b: Box) -> None:
    x, y = b.left, b.top + s.depth_y
    render = {"carton": carton, "tote": tote, "drum": drum, "other": pad}[s.kind]
    render(im, s, (x, y))
