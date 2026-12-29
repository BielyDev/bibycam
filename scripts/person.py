# SPDX-License-Identifier: GPL-3.0-or-later
"""Find the people in the image, used to remove the background.

Like the face, runs a MediaPipe model directly in OpenCV. The mask belongs to the same frame it is
used on, so the background does not show around someone who moves. On a busy computer the model runs
only on some frames, and the last mask is fitted to the image of the others.
"""
import time

import cv2
import numpy as np

import paths

MODEL = paths.APP / "models" / "selfie_segmenter.tflite"
SIDE = 256  # of the square the model reads
EDGE_SIDE = 320  # longest side of the image used to find the edges
BUDGET = 0.018  # seconds per frame, on average


def edge_size(width, height):
    scale = EDGE_SIDE / max(width, height)
    return max(round(width * scale), 1), max(round(height * scale), 1)


def _edges(mask, small):
    """How the mask follows the light of the image around each point (a guided filter).

    Two values per pixel: mask = light * first + second. The graphics card does that last step with
    the full image, so the edges are as sharp as the image and cost almost nothing.
    """
    light = cv2.cvtColor(small, cv2.COLOR_BGR2GRAY).astype(np.float32) / 255
    mask = cv2.resize(mask, light.shape[::-1], interpolation=cv2.INTER_LINEAR)
    side = max(EDGE_SIDE // 60, 2) * 2 + 1

    def mean(x):
        return cv2.blur(x, (side, side))
    middle, average = mean(light), mean(mask)
    slope = (mean(light * mask) - middle * average) / (mean(light * light) - middle * middle + 0.0008)
    return cv2.merge([mean(slope), mean(average - slope * middle)])


class PersonFinder:
    def __init__(self):
        self.error = ""
        self._net = self._mask = None
        self._cost = 0.0  # seconds the model takes, on average
        self._owed = 0.0  # time still to be spread over the next frames
        self._seen, self._shape = 0.0, None

    def find(self, img, size=None):
        """The values of _edges() for this image, or for one of this size. None if the model does not work."""
        if self.error:
            return None
        try:
            now = time.monotonic()
            if self._mask is None or img.shape != self._shape or now - self._seen > 0.4:
                self._mask, self._owed = None, 0.0
            self._shape = img.shape
            small = cv2.resize(img, edge_size(*(size or img.shape[1::-1])), interpolation=cv2.INTER_AREA)
            self._owed -= BUDGET
            if self._mask is None or self._owed <= 0:
                self._read(small)
                self._owed = max(self._owed, 0.0) + self._cost
                self._seen = time.monotonic()
            return _edges(self._mask, small)
        except Exception as e:
            self.error = str(e) or type(e).__name__
            return None

    def _read(self, small):
        if self._net is None:
            self._net = cv2.dnn.readNetFromTFLite(np.fromfile(MODEL, np.uint8))
        start = time.perf_counter()
        self._net.setInput(cv2.dnn.blobFromImage(small, 1 / 255, (SIDE, SIDE), swapRB=True))
        new = self._net.forward()[0, 0].copy()
        if self._mask is not None:  # large changes apply at once and small ones slowly, so the edge does not shake
            change = new - self._mask
            new = self._mask + change * np.clip(np.abs(change) * 4, 0.4, 1)
        self._mask = new
        took = time.perf_counter() - start
        self._cost = took if not self._cost else self._cost * 0.8 + took * 0.2

    def close(self):
        self._net = self._mask = None
