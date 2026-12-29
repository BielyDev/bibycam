# SPDX-License-Identifier: GPL-3.0-or-later
"""Find the face and draw a mask of its areas, used by the face effects.

Runs the MediaPipe face model directly in OpenCV. The MediaPipe library is not used because it
sends usage statistics to Google.
"""
import functools
import threading
import time
import zipfile

import cv2
import numpy as np

import paths

MODEL = paths.APP / "models" / "face_landmarker.task"
MASK_SIZE = 960  # longer side of the mask
FADE = 0.15  # seconds for the mask to appear or disappear

# outlines, as indexes of the 478 points of the model
OVAL = (10, 338, 297, 332, 284, 251, 389, 356, 454, 323, 361, 288, 397, 365, 379, 378, 400, 377, 152,
        148, 176, 149, 150, 136, 172, 58, 132, 93, 234, 127, 162, 21, 54, 103, 67, 109)
LIPS = (61, 146, 91, 181, 84, 17, 314, 405, 321, 375, 291, 409, 270, 269, 267, 0, 37, 39, 40, 185)
MOUTH = (78, 95, 88, 178, 87, 14, 317, 402, 318, 324, 308, 415, 310, 311, 312, 13, 82, 81, 80, 191)
EYES = ((33, 7, 163, 144, 145, 153, 154, 155, 133, 173, 157, 158, 159, 160, 161, 246),
        (263, 249, 390, 373, 374, 380, 381, 382, 362, 398, 384, 385, 386, 387, 388, 466))
BROWS = ((70, 63, 105, 66, 107, 55, 65, 52, 53, 46),
         (300, 293, 334, 296, 336, 285, 295, 282, 283, 276))
IRISES = (range(468, 473), range(473, 478))  # the center first, then four points of the edge


def draw_mask(points, size):
    """RGBA mask (skin, lips, inside of the mouth, eyes) from points in pixels."""
    width, height = size
    mask = np.zeros((height, width, 4), np.uint8)
    face_width = float(np.linalg.norm(points[454] - points[234]))
    margin = face_width * 0.15 + 4
    left, top = np.floor(points.min(0) - margin).astype(int)
    right, bottom = np.ceil(points.max(0) + margin).astype(int)
    left, top, right, bottom = max(left, 0), max(top, 0), min(right, width), min(bottom, height)
    if right - left < 8 or bottom - top < 8:
        return mask
    points = points - (left, top)

    def area(*outlines, grow=0.0, soft=0.0):
        """Filled outlines, enlarged and softened by fractions of the face width."""
        m = np.zeros((bottom - top, right - left), np.uint8)
        for outline in outlines:
            polygon = np.round(points[list(outline)] * 16).astype(np.int32)
            cv2.fillPoly(m, [polygon], 255, cv2.LINE_AA, shift=4)
            if grow:
                border = max(1, round(grow * face_width * 2))
                cv2.polylines(m, [polygon], True, 255, border, cv2.LINE_AA, shift=4)
        return cv2.GaussianBlur(m, (0, 0), max(soft * face_width, 0.6))

    eyes = area(*EYES, soft=0.006)
    mouth = area(MOUTH, soft=0.006)
    lips = cv2.subtract(area(LIPS, soft=0.008), mouth)
    keep = cv2.max(area(*EYES, *BROWS, grow=0.025, soft=0.02), area(LIPS, grow=0.01, soft=0.015))
    skin = cv2.subtract(area(OVAL, soft=0.035), keep)
    mask[top:bottom, left:right] = cv2.merge([skin, lips, mouth, eyes])
    return mask


def _fields(data):
    """(number, value) of each field of a Protocol Buffers message."""
    i = 0

    def number():
        nonlocal i
        result = shift = 0
        while True:
            byte = data[i]
            i += 1
            result |= (byte & 127) << shift
            shift += 7
            if byte < 128:
                return result

    while i < len(data):
        key = number()
        size = {0: 0, 5: 4, 2: -1}[key & 7]
        if not size:
            yield key >> 3, number()
            continue
        size = number() if size < 0 else size
        yield key >> 3, data[i:i + size]
        i += size


@functools.cache
def flat_mesh():
    """The face opened flat, from the model: position of each of the 468 points, from 0 to 1 with Y
    pointing up, and the points of each triangle."""
    with zipfile.ZipFile(MODEL) as z:
        data = z.read("geometry_pipeline_metadata_landmarks.binarypb")
    mesh = list(_fields(next(value for n, value in _fields(data) if n == 1)))
    points = np.frombuffer(b"".join(v for n, v in mesh if n == 3), "<f4").reshape(-1, 5)[:, 3:]
    triangles = np.array([v for n, v in mesh if n == 4], np.int32)
    return (points * (1, -1) + (0, 1)).astype(np.float32), triangles


def _anchors():
    """Centers of the 896 boxes of the detector, from 0 to 1."""
    grid = []
    for cells, repeat in ((16, 2), (8, 6)):
        axis = (np.arange(cells) + 0.5) / cells
        x, y = np.meshgrid(axis, axis)
        grid.append(np.repeat(np.stack([x.ravel(), y.ravel()], 1), repeat, 0))
    return np.concatenate(grid).astype(np.float32)


def mask_size(width, height):
    scale = min(1.0, MASK_SIZE / max(width, height))
    return max(round(width * scale), 1), max(round(height * scale), 1)


class FaceTracker:
    """Give the face mask of each frame. The model loads in the background on first use."""

    def __init__(self):
        self.error = ""
        self.points = None  # last face found, in pixels of the image
        self._shape = None  # size of the image of the points
        self.depth = None  # of each point, in the same scale; smaller is closer
        self._detector = self._landmarks = self._loading = None
        self._anchors = _anchors()
        self._tracking = False
        self._presence = 0.0
        self._last_time = 0.0

    def _load(self):
        try:
            with zipfile.ZipFile(MODEL) as z:
                detector, landmarks = (
                    cv2.dnn.readNetFromTFLite(np.frombuffer(z.read(name), np.uint8))
                    for name in ("face_detector.tflite", "face_landmarks_detector.tflite"))
            self._detector, self._landmarks = detector, landmarks
        except Exception as e:
            self.error = str(e) or type(e).__name__

    def find(self, img, draw=True, size=None):
        """(RGBA mask, shader values), or (None, {}) without a face. Without draw, the mask is None.

        The values are for an image of this size, if img is a smaller copy of it."""
        if not self._landmarks:
            if not self._loading:
                self._loading = threading.Thread(target=self._load, daemon=True)
                self._loading.start()
            return None, {}
        height, width = img.shape[:2]
        if self.points is not None and self._shape != (width, height):  # the same face in another size
            self.points = self.points * (width / self._shape[0], height / self._shape[1])
            self.depth = self.depth * (width / self._shape[0])
        self._shape = width, height
        now = time.monotonic()
        step = min(now - self._last_time, 0.1) / FADE
        self._last_time = now
        found = self._find(img)
        self._presence = min(self._presence + step, 1.0) if found else max(self._presence - step, 0.0)
        if self.points is None or not self._presence:
            return None, {}
        full = size or (width, height)
        values = self._values(width, height, full[0] / width)
        if not draw:
            return None, values
        size = mask_size(*full)
        mask = draw_mask(self.points * (size[0] / width, size[1] / height), size)
        if self._presence < 1:
            mask = cv2.convertScaleAbs(mask, alpha=self._presence)
        return mask, values

    def _values(self, width, height, scale):
        """Positions for the shaders, in pixels with Y pointing up."""
        p = self.points * (1, -1) + (0, height)
        eyes = [p[list(eye)].mean(0) for eye in EYES]
        across = eyes[1] - eyes[0]
        mouth = p[list(LIPS)].mean(0)
        face = p[list(OVAL)].mean(0)
        irises = [p[list(iris)] for iris in IRISES]
        numbers = {
            "iFacePresence": (self._presence,),
            "iFaceWidth": (np.linalg.norm(p[454] - p[234]),),
            "iFaceCenter": (*face, np.arctan2(across[1], across[0])),
            "iEyes": (*eyes[0], *eyes[1]),
            "iIrises": (*irises[0][0], *irises[1][0]),
            "iIrisSize": (np.mean([np.linalg.norm(iris[1:] - iris[0], axis=1).mean() for iris in irises]),),
            "iMouth": (*mouth, np.linalg.norm(p[291] - p[61]), np.linalg.norm(p[13] - p[14])),
        }
        # for the graphics card to draw the mesh: from -1 to 1
        depth = np.clip(self.depth / max(numbers["iFaceWidth"][0], 1.0) / 2, -0.99, 0.99)
        for k, v in numbers.items():
            if k != "iFacePresence":
                numbers[k] = tuple(n if (k, i) == ("iFaceCenter", 2) else n * scale for i, n in enumerate(v))
        values = {k: tuple(map(float, v)) if len(v) > 1 else float(v[0]) for k, v in numbers.items()}
        values["mesh"] = np.column_stack([p / (width, height) * 2 - 1, depth])[:468].astype("f4")
        return values

    def _find(self, img):
        """Follow the face from the previous frame, or look for one in the whole image."""
        points = self._read_points(img, *self._area_of(self.points)) if self._tracking else None
        followed = points is not None
        if not followed:
            area = self._detect(img)
            points = self._read_points(img, *area) if area else None
        self._tracking = points is not None
        if points is None:
            return False
        if followed:
            # still points tremble a little: average them, but follow real movement at once
            width = max(float(np.linalg.norm(points[454] - points[234])), 1.0)
            moved = float(np.abs(points - self.points).mean()) / width
            points = self.points + (points - self.points) * min(0.35 + moved * 60, 1.0)
        self.points = points
        return True

    @staticmethod
    def _area_of(points):
        """Center, side and angle of the square around the face, straightened by the eyes."""
        (dx, dy) = points[263] - points[33]
        angle = float(np.arctan2(dy, dx))
        turn = np.array([[np.cos(angle), -np.sin(angle)], [np.sin(angle), np.cos(angle)]])
        straight = points @ turn
        low, high = straight.min(0), straight.max(0)
        return turn @ ((low + high) / 2), float((high - low).max()) * 1.5, angle

    def _detect(self, img):
        height, width = img.shape[:2]
        side = max(height, width)
        skip = max(side // 512, 1)
        small = img[::skip, ::skip]
        scale = 128 / max(small.shape[:2])
        small = cv2.resize(small, None, fx=scale, fy=scale, interpolation=cv2.INTER_AREA)[:128, :128]
        square = np.zeros((128, 128, 3), np.uint8)
        square[:small.shape[0], :small.shape[1]] = small
        self._detector.setInput(cv2.dnn.blobFromImage(square, 1 / 127.5, mean=(127.5,) * 3, swapRB=True))
        boxes, scores = self._detector.forward(["regressors", "classificators"])
        best = int(scores.reshape(-1).argmax())
        if scores.reshape(-1)[best] < 0:  # less than 50% sure
            return None
        values = boxes.reshape(-1, 16)[best].reshape(8, 2) / 128
        center = (values[0] + self._anchors[best]) * side
        dx, dy = values[3] - values[2]  # from one eye to the other
        return center, float(values[1].max()) * side * 1.5, float(np.arctan2(dy, dx))

    def _read_points(self, img, center, side, angle):
        if side < 24:
            return None
        skip = max(int(side / 512), 1)  # large faces do not need every pixel
        cos, sin = np.cos(angle) * side / 256, np.sin(angle) * side / 256
        # from the straight 256 x 256 square to the image
        turn = np.array([[cos, -sin], [sin, cos]])
        start = np.asarray(center) - turn @ (128, 128)
        # cut the region first: reading a whole 4K frame would be slow
        corners = np.array([(0, 0), (256, 0), (0, 256), (256, 256)]) @ turn.T + start
        left, top = np.maximum(np.floor(corners.min(0)).astype(int) - skip, 0)
        right, bottom = np.maximum(np.ceil(corners.max(0)).astype(int) + skip, 0)
        region = np.ascontiguousarray(img[top:bottom:skip, left:right:skip])
        if region.shape[0] < 2 or region.shape[1] < 2:
            return None
        crop = cv2.warpAffine(region, np.column_stack([turn, start - (left, top)]) / skip, (256, 256),
                              flags=cv2.INTER_LINEAR | cv2.WARP_INVERSE_MAP)
        self._landmarks.setInput(cv2.dnn.blobFromImage(crop, 1 / 255, swapRB=True))
        points, score = self._landmarks.forward(["Identity", "Identity_1"])
        if float(score.reshape(-1)[0]) < 0:
            return None
        points = points.reshape(-1, 3)
        self.depth = points[:, 2] * side / 256
        return (points[:, :2] @ turn.T + start).astype(np.float32)

    def close(self):
        if self._loading:
            self._loading.join(10)
        self._detector = self._landmarks = self._loading = self.points = None
        self._tracking, self._presence = False, 0.0
