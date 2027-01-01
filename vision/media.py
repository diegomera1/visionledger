"""Only process the project's synthetic frames and known local output paths."""

from __future__ import annotations

import hashlib
import shutil
import subprocess
from collections.abc import Iterator
from pathlib import Path

import cv2
import numpy as np

from .geometry import FPS, HEIGHT, WIDTH, Image
from .synthetic import Scene, frame_at, machine

ENCODE = [
    "-an",
    "-c:v",
    "libx264",
    "-preset",
    "veryfast",
    "-crf",
    "18",
    "-threads",
    "3",
    "-pix_fmt",
    "yuv420p",
    "-movflags",
    "+faststart",
    "-map_metadata",
    "-1",
]


def digest(file: Path) -> str:
    with file.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


def ffmpeg() -> str:
    tool = shutil.which("ffmpeg")
    if tool is None:
        raise RuntimeError("FFmpeg with libx264 must be available in PATH")
    return tool


def encode(scene: Scene, destination: Path) -> None:
    base = machine(scene)
    args = [
        ffmpeg(),
        "-v",
        "error",
        "-nostdin",
        "-y",
        "-f",
        "rawvideo",
        "-pixel_format",
        "bgr24",
        "-video_size",
        f"{WIDTH}x{HEIGHT}",
        "-framerate",
        str(FPS),
        "-i",
        "pipe:0",
        *ENCODE,
        str(destination),
    ]
    with subprocess.Popen(args, stdin=subprocess.PIPE) as child:
        stream = child.stdin
        if stream is None:
            raise RuntimeError("FFmpeg stdin missing")
        try:
            for i in range(scene.frames):
                frame, _ = frame_at(scene, base, i)
                stream.write(frame.tobytes())
        finally:
            stream.close()
        if child.wait(timeout=60):
            raise RuntimeError("FFmpeg failed to encode synthetic footage")


def decode(file: Path) -> Iterator[Image]:
    if not file.is_file() or file.suffix.lower() != ".mp4":
        raise ValueError("Expected a local generated MP4")
    source = cv2.VideoCapture(str(file), cv2.CAP_FFMPEG)
    try:
        if not source.isOpened() or abs(source.get(cv2.CAP_PROP_FPS) - FPS) > 0.01:
            raise ValueError("Invalid recording or frame rate")
        while True:
            ok, raw = source.read()
            if not ok:
                break
            if raw is None or raw.shape != (HEIGHT, WIDTH, 3):
                raise ValueError("Unexpected recording dimensions")
            yield np.asarray(raw, dtype=np.uint8)
    finally:
        source.release()


def crop_clip(source: Path, destination: Path, start: int, stop: int) -> None:
    if start < 0 or stop <= start or stop - start > FPS * 5 or source.resolve() == destination.resolve():
        raise ValueError("The clip requires a distinct destination and a bounded interval")
    subprocess.run(
        [
            ffmpeg(),
            "-v",
            "error",
            "-nostdin",
            "-y",
            "-i",
            str(source),
            "-vf",
            f"trim=start_frame={start}:end_frame={stop},setpts=PTS-STARTPTS",
            *ENCODE,
            str(destination),
        ],
        check=True,
        timeout=45,
    )
