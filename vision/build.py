"""Construct a content-addressed local bundle with media and measured results."""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import platform
import subprocess
import tempfile
from pathlib import Path
from typing import Any

import cv2

from .classifier import SAMPLES_PER_KIND, Classifier, train
from .detector import Analysis, analyze
from .evaluation import MINIMUM_IOU, TOLERANCE_FRAMES, Counts, evaluate, percentile
from .geometry import FPS, HEIGHT, KINDS, WIDTH
from .media import crop_clip, decode, digest, encode, ffmpeg
from .synthetic import Scene, holdout, scenes

ROOT = Path(__file__).resolve().parents[1]
DEFAULT = ROOT / ".local" / "bundles"
type Record = dict[str, Any]


def put(file: Path) -> str:
    key = digest(file)
    destination = file.with_name(key + file.suffix)
    file.replace(destination)
    return key


def extract(folder: Path, scene: Scene, source: Path, analysis: Analysis) -> list[Record]:
    """Extract raw evidence clips, plus an exact decoded reference frame.

    Presentation overlays are drawn by the web app. No boxes or labels
    are burned into the evidence.
    """
    recording_key = source.stem
    wanted = {event.observation.frame for event in analysis.events}
    shots = {i: im for i, im in enumerate(decode(source)) if i in wanted}
    rows: list[Record] = []
    for crossing in analysis.events:
        obs = crossing.observation
        event_id = hashlib.sha256(
            f"{scene.code}:{recording_key}:{obs.frame}:{obs.kind}".encode()
        ).hexdigest()[:16]
        start = max(0, obs.frame - FPS * 3 // 2)
        stop = min(scene.frames, obs.frame + FPS * 3 // 2)
        clip = folder / "clip.mp4"
        poster = folder / "still.jpg"
        crop_clip(source, clip, start, stop)
        if not cv2.imwrite(str(poster), shots[obs.frame], [int(cv2.IMWRITE_JPEG_QUALITY), 94]):
            raise RuntimeError("Unable to write the reference frame")
        rows.append(
            {
                "id": event_id,
                "code": scene.code,
                "kind": obs.kind,
                "frame": obs.frame,
                "atMs": obs.frame * 1000 // FPS,
                "fromMs": start * 1000 // FPS,
                "toMs": stop * 1000 // FPS,
                "box": obs.box.json(),
                "clip": put(clip),
                "still": put(poster),
                "votes": crossing.votes,
                "samples": crossing.samples,
            }
        )
    return rows


def measure(
    scenes_to_check: tuple[Scene, ...], split: str, folder: Path, model: Classifier
) -> tuple[list[Record], list[Record], Record, Record]:
    frame_counts = Counts()
    events = Counts()
    timings: list[float] = []
    details = []
    misses: list[Record] = []
    recordings = []
    observations = []
    for scene in scenes_to_check:
        source = folder / "source.mp4"
        encode(scene, source)
        key = put(source)
        path = folder / (key + ".mp4")
        analysis = analyze(path, model)
        frame_result, event_result, report = evaluate(scene, analysis)
        timings.extend(analysis.processing_ms)
        frame_counts.add(frame_result)
        events.add(event_result)
        details.append(report)
        misses.extend({"code": scene.code, **entry} for entry in report["missed"])
        recordings.append(
            {
                "title": scene.title,
                "condition": scene.condition,
                "split": split,
                "code": scene.code,
                "startUtc": scene.start,
                "durationMs": scene.duration_ms,
                "fps": FPS,
                "width": WIDTH,
                "height": HEIGHT,
                "frames": scene.frames,
                "source": key,
            }
        )
        observations.extend(extract(folder, scene, path, analysis))
        print(
            f"{scene.code} · {scene.frames} frames · {event_result.tp} hits, {event_result.fp} extra, {event_result.fn} missed",
            flush=True,
        )
    report = {
        "split": split,
        "frames": len(timings),
        "frameDetection": frame_counts.metrics(),
        "crossings": events.metrics(),
        "p50ms": percentile(timings, 0.50),
        "p95ms": percentile(timings, 0.95),
        "pipelineMs": round(sum(x["decodeDetectTrackMs"] for x in details), 2),
        "missed": misses,
    }
    return (
        recordings,
        observations,
        report,
        {**report, "scenes": details, "latencyMs": [round(v, 6) for v in timings]},
    )


def build(folder: Path) -> None:
    if any(folder.iterdir()):
        raise FileExistsError("Choose a new, empty bundle folder")
    cv2.setNumThreads(1)
    model_path = folder / "classifier.xml"
    train(model_path)
    classifier = Classifier(model_path)
    model = {
        "name": "HOG + HSV linear SVM",
        "license": "MIT",
        "hash": digest(model_path),
        "trainingCrops": SAMPLES_PER_KIND * len(KINDS),
        "opencv": cv2.__version__,
    }
    manifest: Record = {
        "schema": "visionledger.v1",
        "model": model,
        "recordings": [],
        "events": [],
        "metrics": [],
    }
    results: Record = {
        "model": model,
        "toleranceFrames": TOLERANCE_FRAMES,
        "minimumIoU": MINIMUM_IOU,
        "machine": platform.machine(),
        "python": platform.python_version(),
        "opencvThreads": cv2.getNumThreads(),
        "ffmpeg": subprocess.check_output([ffmpeg(), "-version"], text=True).splitlines()[0],
        "splits": [],
    }
    for split, group in [("tuning", scenes()), ("holdout", holdout())]:
        recordings, events, metrics, detail = measure(group, split, folder, classifier)
        manifest["recordings"].extend(recordings)
        manifest["events"].extend(events)
        manifest["metrics"].append(metrics)
        results["splits"].append(detail)
    (folder / "measurements.json").write_text(
        json.dumps(results, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    (folder / "manifest.json").write_text(
        json.dumps(manifest, sort_keys=True, separators=(",", ":")), encoding="utf-8"
    )


def fingerprint() -> str:
    key = hashlib.sha256()
    for module in (
        "build",
        "classifier",
        "detector",
        "evaluation",
        "geometry",
        "media",
        "objects",
        "synthetic",
    ):
        key.update((ROOT / "vision" / (module + ".py")).read_bytes())
    key.update(cv2.__version__.encode())
    key.update(subprocess.check_output([ffmpeg(), "-version"]))
    return key.hexdigest()[:20]


def bundle(parent: Path = DEFAULT) -> Path:
    """Build in a temporary folder first, preserving every completed run."""
    parent.mkdir(parents=True, exist_ok=True)
    target = parent / fingerprint()
    if (target / "manifest.json").is_file():
        return target
    with tempfile.TemporaryDirectory(dir=parent) as name:
        tmp = Path(name)
        build(tmp)
        if not target.exists():
            os.replace(tmp, target)
        elif not (target / "manifest.json").is_file():
            raise RuntimeError("A prior dataset is incomplete. Build in a new directory.")
    return target


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--fresh", action="store_true", help="Force a new measurement without replacing previous data"
    )
    args = parser.parse_args()
    parent = DEFAULT
    if args.fresh:
        DEFAULT.mkdir(parents=True, exist_ok=True)
        parent = Path(tempfile.mkdtemp(prefix="trial-", dir=DEFAULT))
    print("Bundle", bundle(parent).relative_to(ROOT))
