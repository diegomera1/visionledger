from __future__ import annotations

import hashlib
import json
from pathlib import Path

import cv2
import numpy as np
import pytest

from vision.build import bundle
from vision.classifier import SAMPLES_PER_KIND, TRAIN_SEED, Classifier, feature
from vision.detector import Detector, separate, track_events
from vision.evaluation import Counts, match, percentile
from vision.geometry import GATE, KINDS, Box, Image, Observation
from vision.media import crop_clip, decode
from vision.proof import checked, verify, verify_event
from vision.synthetic import holdout, scenes
from vision.tools import CatalogReader
from vision.transport import origin


@pytest.fixture(scope="module")
def folder() -> Path:
    return bundle()


def test_disjoint_training_and_recording_seeds() -> None:
    seeds = {TRAIN_SEED + 200 * i + j for i in range(len(KINDS)) for j in range(SAMPLES_PER_KIND)}
    tuning = {load.spec.seed for s in scenes() for load in s.loads}
    test = {load.spec.seed for s in holdout() for load in s.loads}
    assert len(seeds) == 600
    assert tuning.isdisjoint(test)
    assert seeds.isdisjoint(test | tuning)
    for s in scenes() + holdout():
        assert all(s.box(o, 0).right < 0 for o in s.loads)


def test_empty_scene_and_invalid_crops(folder: Path) -> None:
    model = Classifier(folder / "classifier.xml")
    empty = np.zeros((540, 960, 3), dtype=np.uint8)
    assert Detector(empty, model).detect(1, empty) == []
    with pytest.raises(ValueError):
        feature(empty[:0])
    with pytest.raises(ValueError):
        Detector(empty[:88], model)


def test_visible_gap_restores_a_pair_while_an_opaque_block_is_rejected() -> None:
    mask = np.zeros((110, 320), np.uint8)
    cv2.rectangle(mask, (5, 5), (314, 102), 255, -1)
    region = Box(5, 5, 310, 98)
    assert separate(mask, region) == []
    mask[:, 150:159] = 0
    halves = separate(mask, region)
    assert len(halves) == 2
    assert halves[0].right <= halves[1].left


def test_matching_does_not_credit_duplicates_wrong_kind_late_or_shifted_events() -> None:
    box = Box(418, 220, 122, 114)
    truth = Observation(52, "tote", box)
    guesses = [
        truth,
        truth,
        Observation(51, "drum", box),
        Observation(58, "tote", box),
        Observation(52, "tote", Box(40, 200, 110, 100)),
    ]
    counts, pairs = match(guesses, [truth], 5)
    assert counts == Counts(1, 4, 0)
    assert pairs == [(0, 0)]
    assert match(guesses[2:], [truth], 5)[0].fn == 1


def test_temporal_tracking_rejects_jitter_and_duplicate_frame_votes() -> None:
    timeline: list[list[Observation]] = []
    for i in range(22):
        row = [Observation(i, "tote" if i != 10 else "carton", Box(GATE - 155 + 10 * i, 232, 110, 120))]
        if i == 9:
            row = []
        timeline.append(row)
    found = track_events(timeline)
    assert len(found) == 1 and found[0].observation.frame == 10
    assert found[0].observation.kind == "tote"
    assert found[0].votes == 7 and found[0].samples == 8
    assert not track_events(timeline[:4])
    assert not track_events([[Observation(i, "drum", Box(GATE - 55, 228, 110, 116))] for i in range(10)])


def test_nearest_rank_and_empty_counts_are_explicit() -> None:
    assert percentile([4, 3, 2, 1], 0.5) == 2
    assert percentile([4, 3, 2, 1], 0.95) == 4
    assert Counts().metrics()["precision"] is None
    with pytest.raises(ValueError):
        percentile([], 0.9)


def test_clips_match_frame_count_time_and_spatial_evidence(folder: Path) -> None:
    proof = verify(folder)
    manifest = json.loads((folder / "manifest.json").read_text())
    assert proof["events"] == len(manifest["events"]) >= 28
    assert proof["recordings"] == 5
    assert all(row["frame"] == row["nearestFrame"] and row["clipFrames"] == 60 for row in proof["checks"])
    by_split = {report["split"]: report for report in manifest["metrics"]}
    assert by_split["holdout"]["frames"] == 800
    assert by_split["tuning"]["frames"] == 1200
    # A meaningful threshold on the small regression set, not a general claim.
    assert by_split["holdout"]["crossings"]["truePositives"] >= 11


def test_another_valid_clip_cannot_be_substituted(folder: Path) -> None:
    manifest = json.loads((folder / "manifest.json").read_text())
    a, b = manifest["events"][:2]
    path = checked(folder, manifest["recordings"][0]["source"], ".mp4")
    i = a["frame"]
    anchors: dict[int, Image] = {n: f for n, f in enumerate(decode(path)) if abs(n - i) <= 1}
    with pytest.raises(ValueError, match="does not match"):
        verify_event(folder, {**a, "clip": b["clip"]}, anchors)
    with pytest.raises(ValueError, match="Invalid time mapping"):
        verify_event(folder, {**a, "atMs": -1}, anchors)


def test_modified_or_invalid_media_is_never_accepted(tmp_path: Path) -> None:
    key = hashlib.sha256(b"original").hexdigest()
    file = tmp_path / (key + ".mp4")
    file.write_bytes(b"not the original")
    with pytest.raises(ValueError):
        checked(tmp_path, key, ".mp4")
    with pytest.raises(ValueError):
        checked(tmp_path, "../private", ".jpg")
    with pytest.raises(ValueError):
        list(decode(tmp_path / "missing.mp4"))
    with pytest.raises(ValueError):
        crop_clip(file, file, 0, 1)
    with pytest.raises(ValueError):
        crop_clip(file, tmp_path / "other.mp4", 5, 2)


def test_mcp_never_opens_user_supplied_urls() -> None:
    with pytest.raises(ValueError):
        origin(8080)
    with pytest.raises(ValueError):
        CatalogReader(6216).link("0" * 64, "../../outside")
