# SPDX-License-Identifier: GPL-3.0-or-later
"""Find the hair, used by the hair effects.

Like the face, runs a MediaPipe model directly in OpenCV. It is too slow to run on every frame, so it
works in its own thread at the pace chosen in the settings, and the last mask follows the face in between.
"""
import threading
import time

import cv2
import numpy as np

import paths
from face import OVAL

MODEL = paths.APP / "models" / "hair_segmenter.tflite"
SIDE = 512  # of the square the model reads
PACE = {"light": 0.25, "balanced": 0.1, "best": 0.0}  # seconds between two searches, at least


def _to_square(points):
    """Matrix from the image to a square around the head, with room for long hair."""
    across, down = points[454] - points[234], points[152] - points[10]
    # the width shrinks when the head turns and the height when it tilts
    size = max(float(np.linalg.norm(across)), float(np.linalg.norm(down)) * 0.8, 1.0)
    dx, dy = points[263] - points[33]
    angle = np.arctan2(dy, dx)
    scale = SIDE / (size * 3.4)
    turn = np.array([[np.cos(angle), np.sin(angle)], [-np.sin(angle), np.cos(angle)]]) * scale
    center = points[list(OVAL)].mean(0) + np.array([-np.sin(angle), np.cos(angle)]) * size * 0.1
    return np.column_stack([turn, np.full(2, SIDE / 2) - turn @ center])


class HairTracker:
    def __init__(self):
        self.error = ""
        self._mask = None  # in the square around the head, from 0 to 255
        self._seen = 0.0  # when the last mask was made
        self._crop = None  # next square to read
        self.pace = PACE["balanced"]
        self._asked = 0.0  # when the last search started
        self._wake = threading.Event()
        self._thread = None
        self._closing = False

    def find(self, img, points, size):
        """Mask with this size, or None while there is not one yet."""
        if self.error:
            return None
        if not self._thread:
            self._closing = False
            self._thread = threading.Thread(target=self._run, daemon=True)
            self._thread.start()
        matrix = _to_square(points)
        now = time.monotonic()
        if self._crop is None and now - self._asked >= self.pace - 0.01:  # the frames do not arrive exactly on time
            self._asked = now
            self._crop = self._cut(img, matrix)
            self._wake.set()
        mask = self._mask
        if mask is None or time.monotonic() - self._seen > 1:
            return None
        height, width = img.shape[:2]
        resize = np.array([[width / size[0], 0], [0, height / size[1]]])
        matrix = np.column_stack([matrix[:, :2] @ resize, matrix[:, 2]])
        return cv2.warpAffine(mask, matrix, size, flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)

    @staticmethod
    def _cut(img, matrix):
        """The square around the head, reading only the pixels it needs."""
        back = cv2.invertAffineTransform(matrix)
        skip = max(int(np.hypot(*back[:, 0])), 1)
        small = np.ascontiguousarray(img[::skip, ::skip]) if skip > 1 else img
        matrix = np.column_stack([matrix[:, :2] * skip, matrix[:, 2]])
        return cv2.warpAffine(small, matrix, (SIDE, SIDE), flags=cv2.INTER_LINEAR)

    def _run(self):
        try:
            net = cv2.dnn.readNetFromTFLite(np.fromfile(MODEL, np.uint8))
            fade = np.zeros((SIDE, SIDE), np.float32)  # no hard line where the square ends
            fade[8:-8, 8:-8] = 1
            fade = cv2.GaussianBlur(fade, (0, 0), 6)
            # red, green, blue and the previous mask, which keeps dark objects behind the person out
            data = np.zeros((1, 4, SIDE, SIDE), np.float32)
            while True:
                self._wake.wait()
                self._wake.clear()
                if self._closing:
                    return
                data[0, :3] = self._crop[..., ::-1].transpose(2, 0, 1) / np.float32(255)
                old = self._mask if time.monotonic() - self._seen < 0.5 else None
                data[0, 3] = 0 if old is None else old / np.float32(255)
                net.setInput(data)
                other, hair = net.forward()[0]
                new = 255 * fade / (1 + np.exp(np.clip(other - hair, -30, 30)))
                self._mask = new.astype(np.uint8) if old is None else cv2.addWeighted(
                    new.astype(np.uint8), 0.7, old, 0.3, 0)
                self._seen = time.monotonic()
                self._crop = None
        except Exception as e:
            self.error = str(e) or type(e).__name__

    def close(self):
        if self._thread:
            self._closing = True
            self._wake.set()
            self._thread.join(10)
        self._thread = self._mask = self._crop = None
        self._wake.clear()
