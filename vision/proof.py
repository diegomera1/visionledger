"""Check video evidence against the decoded source, including adjacent instants."""

from __future__ import annotations

import json
import re
from collections import defaultdict
from pathlib import Path
from typing import Any

import cv2
import numpy as np

from .build import bundle
from .geometry import FPS, Box, Image
from .media import decode, digest


def checked(folder: Path, key: str, suffix: str) -> Path:
    if not re.fullmatch("[0-9a-f]{64}", key) or suffix not in {".jpg", ".mp4"}:
        raise ValueError("Invalid evidence key")
    file = folder / (key + suffix)
    if file.is_symlink() or not file.is_file() or digest(file) != key:
        raise ValueError("Missing or modified evidence file")
    return file


def pixel_error(image: Image, reference: Image, box: Box) -> float:
    if image.shape != reference.shape:
        raise ValueError("Evidence dimensions changed")
    # Include both edges of the moving object. A solid patch in its center
    # would not distinguish two adjacent frames with the same color.
    focus = Box(box.left - 14, box.top - 6, box.width + 28, box.height + 12)
    return float(np.mean(cv2.absdiff(focus.crop(image), focus.crop(reference))))


def verify_event(folder: Path, row: dict[str, Any], anchors: dict[int, Image]) -> dict[str, Any]:
    start, end = row["fromMs"], row["toMs"]
    peak = row["frame"]
    if peak * 1000 != row["atMs"] * FPS or not start <= row["atMs"] < end:
        raise ValueError("Invalid time mapping")
    box = Box(*row["box"])
    offset = peak - start * FPS // 1000
    if not 0 < (end - start) * FPS // 1000 <= FPS * 5:
        raise ValueError("Unexpected clip duration")
    poster = checked(folder, row["still"], ".jpg")
    still = np.asarray(cv2.imread(str(poster)), dtype=np.uint8)
    source = anchors[peak]
    err_still = pixel_error(still, source, box)
    clip = checked(folder, row["clip"], ".mp4")
    target: Image | None = None
    size = 0
    for index, frame in enumerate(decode(clip)):
        if index == offset:
            target = frame
        size += 1
    if size * 1000 != (end - start) * FPS or target is None:
        raise ValueError("Invalid clip length")
    scores = [
        (pixel_error(target, anchors[t], box), t) for t in range(peak - 1, peak + 2) if t in anchors
    ]
    error, closest = min(scores)
    if closest != peak or error > 6 or err_still > 7:
        raise ValueError("Evidence does not match the cited source frame")
    return {
        "id": row["id"],
        "frame": peak,
        "clipOffsetFrames": offset,
        "clipFrames": size,
        "clipMAE": round(error, 4),
        "posterMAE": round(err_still, 4),
        "nearestFrame": closest,
    }


def verify(folder: Path) -> dict[str, Any]:
    data = json.loads((folder / "manifest.json").read_text(encoding="utf-8"))
    for_model = folder / "classifier.xml"
    if digest(for_model) != data["model"]["hash"]:
        raise ValueError("Changed classifier")
    events = defaultdict(list)
    for row in data["events"]:
        events[row["code"]].append(row)
    verified = []
    for source in data["recordings"]:
        path = checked(folder, source["source"], ".mp4")
        group = events[source["code"]]
        wanted = {row["frame"] + d for row in group for d in (-1, 0, 1)}
        anchors = {}
        count = 0
        for index, frame in enumerate(decode(path)):
            if index in wanted:
                anchors[index] = frame
            count += 1
        if count != source["frames"]:
            raise ValueError("Incomplete video")
        for row in group:
            verified.append(verify_event(folder, row, anchors))
    if len(verified) != len(data["events"]) or len({row["id"] for row in verified}) != len(verified):
        raise ValueError("Duplicate or unrecognized event")
    return {
        "batch": digest(folder / "manifest.json"),
        "recordings": len(data["recordings"]),
        "events": len(verified),
        "checks": verified,
    }


if __name__ == "__main__":
    folder = bundle()
    report = verify(folder)
    (folder / "proof.json").write_text(json.dumps(report, indent=2) + "\n", encoding="utf-8")
    print("Sources", report["recordings"], "Verified video and poster pairs", report["events"])
    print("Largest mean absolute pixel error", max(e["clipMAE"] for e in report["checks"]))
