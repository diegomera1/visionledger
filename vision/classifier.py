"""Learn a local multiclass linear SVM on synthetic training crops."""

from __future__ import annotations

import random
from pathlib import Path

import cv2
import numpy as np
from numpy.typing import NDArray

from .geometry import KINDS, Image
from .objects import draw, item

HOG = cv2.HOGDescriptor((64, 64), (16, 16), (8, 8), (8, 8), 9)
TRAIN_SEED = 1681
SAMPLES_PER_KIND = 150


def feature(crop: Image) -> NDArray[np.float32]:
    if crop.size == 0:
        raise ValueError("Empty candidate")
    gray = cv2.cvtColor(cv2.resize(crop, (64, 64), interpolation=cv2.INTER_AREA), cv2.COLOR_BGR2GRAY)
    hist = np.asarray(HOG.compute(gray), dtype=np.float32).reshape(-1)
    hsv = cv2.cvtColor(crop, cv2.COLOR_BGR2HSV)
    color = cv2.calcHist([hsv], [0, 1], None, [12, 4], [0, 180, 0, 256])
    color = cv2.normalize(color, color).reshape(-1)
    aspect = crop.shape[1] / crop.shape[0]
    return np.concatenate((hist, color * 2.0, [aspect * 1.4])).astype(np.float32)


def training_crop(kind: str, index: int) -> Image:
    if kind not in KINDS or not 0 <= index < SAMPLES_PER_KIND:
        raise ValueError("Unknown training sample")
    seed = TRAIN_SEED + KINDS.index(kind) * 200 + index
    rng = random.Random(seed)
    bg = np.full(
        (240, 275, 3), (rng.randint(70, 103), rng.randint(55, 80), rng.randint(36, 62)), dtype=np.uint8
    )
    s = item(kind, seed)
    b = s.bounds(135, 196)
    draw(bg, s, b)
    x0, y0 = b.left + rng.randint(-6, 6), b.top + rng.randint(-6, 6)
    x1, y1 = b.right + rng.randint(-6, 6), b.bottom + rng.randint(-6, 6)
    patch = bg[y0:y1, x0:x1]
    if index % 6 == 0:
        patch = np.asarray(cv2.GaussianBlur(patch, (5, 5), 1), dtype=np.uint8)
    scaled = cv2.convertScaleAbs(patch, alpha=rng.uniform(0.63, 1.18), beta=rng.randint(-5, 8))
    return np.asarray(scaled, dtype=np.uint8)


def train(destination: Path) -> None:
    # Training labels and seeds are independent of the video fixtures.
    samples, labels = [], []
    for index in range(SAMPLES_PER_KIND):
        for label, kind in enumerate(KINDS):
            samples.append(feature(training_crop(kind, index)))
            labels.append(label)
    model = cv2.ml.SVM.create()
    model.setType(cv2.ml.SVM_C_SVC)
    model.setKernel(cv2.ml.SVM_LINEAR)
    model.setC(1.0)
    trained = model.train(np.stack(samples), cv2.ml.ROW_SAMPLE, np.array(labels, dtype=np.int32))
    if not trained or not model.isTrained():
        raise RuntimeError("Training failed")
    model.save(str(destination))


class Classifier:
    def __init__(self, path: Path) -> None:
        self.model = cv2.ml.SVM.load(str(path))
        if not self.model or not self.model.isTrained():
            raise ValueError("Missing or untrained classifier")

    def predict(self, crop: Image) -> str:
        sample = feature(crop)
        _, outputs = self.model.predict(sample.reshape(1, -1))
        label = int(outputs[0, 0])
        if not 0 <= label < len(KINDS):
            raise ValueError("Unknown classifier output")
        return KINDS[label]
