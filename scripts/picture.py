# SPDX-License-Identifier: GPL-3.0-or-later
"""A frame of the camera with the adjustments to apply to it: color, rotation, mirror, zoom and crop.

The graphics card does it all when it can, from planes(), matrix() and place(). The processor does the
same in bgr(), used to look for faces, in a smaller size, and on computers without a usable card.
"""
import threading

import cv2
import numpy as np
from av.video.reformatter import VideoReformatter

PLANAR = ("yuv420p", "yuvj420p", "yuv422p", "yuvj422p", "yuv444p", "yuvj444p", "nv12")
CONVERTED = {"yuyv422": "yuv422p", "uyvy422": "yuv422p", "p010le": "nv12", "yuv420p10le": "nv12"}
WEIGHTS = {1: (0.2126, 0.0722), 9: (0.2627, 0.0593), 10: (0.2627, 0.0593)}  # colorspace: red and blue in the light
_local = threading.local()  # a converter cannot be used by two threads


def _converter():
    if not hasattr(_local, "converter"):
        _local.converter = VideoReformatter()
    return _local.converter


def build_adjustment(cfg):
    """Return (BGR per-channel table, saturation matrix). Scale similar to OBS."""
    x = np.arange(256, dtype=np.float32) / 255
    g, c = cfg["gamma"], cfg["contrast"]
    exponent = 1 - g if g < 0 else 1 / (1 + g)
    gain = 1 / (1 - c) if c < 0 else 1 + c
    t = cfg["temperature"] * 0.25
    channels = []
    for mult in (1 - t, 1.0, 1 + t):  # B, G, R
        y = np.power(np.clip(x * mult, 0, 1), exponent)
        y = (y - 0.5) * gain + 0.5 + cfg["brightness"]
        channels.append(np.clip(y * 255 + 0.5, 0, 255).astype(np.uint8))
    table = np.stack(channels, axis=-1).reshape(1, 256, 3)
    s = 1 + cfg["saturation"]
    luma = np.array([0.0722, 0.7152, 0.2126], dtype=np.float32)
    matrix = np.eye(3, dtype=np.float32) * s + (1 - s) * np.tile(luma, (3, 1))
    return table, matrix


def output_size(width, height, rotation):
    """Limit the shorter side to 1080, with dimensions that are multiples of 4."""
    if rotation in ("90", "270"):
        width, height = height, width
    scale = min(1.0, 1080 / min(width, height))
    return int(width * scale) // 4 * 4, int(height * scale) // 4 * 4


def process(frame, output, cfg, adjustment, converter):
    """The whole image, adjusted by the processor."""
    width, height = output
    if cfg["rotation"] in ("90", "270"):
        width, height = height, width
    # more threads would spend almost twice the processor to save 1 ms
    img = converter.reformat(frame, width=width, height=height, format="bgr24", threads=4).to_ndarray()
    rotate_code = {"90": cv2.ROTATE_90_CLOCKWISE, "180": cv2.ROTATE_180,
                   "270": cv2.ROTATE_90_COUNTERCLOCKWISE}.get(cfg["rotation"])
    if rotate_code is not None:
        img = cv2.rotate(img, rotate_code)
    if cfg["mirror"]:
        img = cv2.flip(img, 1)
    table, matrix = adjustment
    img = cv2.LUT(img, table)
    if cfg["saturation"]:
        img = cv2.transform(img, matrix)
    return np.ascontiguousarray(img)


class Picture:
    def __init__(self, frame, cfg, adjustment, box, zoom=1.0):
        """box: (left, top, width, height) of the crop in the whole image."""
        self.frame, self.cfg, self.adjustment, self.box, self.zoom = frame, cfg, adjustment, box, zoom
        self.whole = output_size(frame.width, frame.height, cfg["rotation"])  # size before the crop
        self.size = tuple(box[2:])

    def bgr(self, shorter=0, whole=False):
        """The image made by the processor, up to a size of the shorter side if there is one."""
        scale = min(1.0, shorter / min(self.whole if whole else self.size)) if shorter else 1.0
        width, height = (max(round(n * scale), 2) for n in self.whole)
        img = process(self.frame, (width, height), self.cfg, self.adjustment, _converter())
        if self.zoom > 1:
            w, h = round(width / self.zoom), round(height / self.zoom)
            x, y = (width - w) // 2, (height - h) // 2
            img = cv2.resize(img[y:y + h, x:x + w], (width, height), interpolation=cv2.INTER_LINEAR)
        if whole or self.size == self.whole:
            return img
        x, y, w, h = (round(n * scale) for n in self.box)
        return np.ascontiguousarray(img[y:y + h, x:x + w])

    def planes(self):
        """(light, two colors) as the camera sent them, or None if the format is an unusual one."""
        frame = self.frame
        if frame.format.name in CONVERTED:
            frame = _converter().reformat(frame, format=CONVERTED[frame.format.name], threads=2)
        name = frame.format.name
        if name not in PLANAR:
            return None

        def plane(n, width):
            p = frame.planes[n]
            return np.frombuffer(p, np.uint8).reshape(-1, p.line_size)[:p.height, :width]
        light = np.ascontiguousarray(plane(0, frame.width))
        if name == "nv12":
            width = frame.planes[1].width
            colors = plane(1, width * 2)
            return light, np.ascontiguousarray(colors).reshape(colors.shape[0], width, 2)
        return light, cv2.merge([np.ascontiguousarray(plane(n, frame.planes[n].width)) for n in (1, 2)])

    def matrix(self):
        """(3x3, shift): rgb = matrix @ (light, colors) + shift, all from 0 to 1."""
        red, blue = WEIGHTS.get(int(self.frame.colorspace), (0.299, 0.114))
        green = 1 - red - blue
        full = int(self.frame.color_range) == 2 or self.frame.format.name.startswith("yuvj")
        light, color, dark = (1.0, 1.0, 0.0) if full else (255 / 219, 255 / 224, 16 / 255)
        m = np.array([[light, 0, 2 * (1 - red) * color],
                      [light, -2 * blue * (1 - blue) / green * color, -2 * red * (1 - red) / green * color],
                      [light, 2 * (1 - blue) * color, 0]])
        return m, -m @ (dark, 128 / 255, 128 / 255)

    def place(self):
        """Where the finished image is in the frame: its top left corner, and the way to the right and down."""
        def source(u, v):
            x, y = ((start + part * side) / total for start, part, side, total in
                    zip(self.box[:2], (u, v), self.size, self.whole))
            x, y = 0.5 + (x - 0.5) / self.zoom, 0.5 + (y - 0.5) / self.zoom
            if self.cfg["mirror"]:
                x = 1 - x
            return np.array({"90": (y, 1 - x), "180": (1 - x, 1 - y), "270": (1 - y, x)}.get(
                self.cfg["rotation"], (x, y)))
        corner = source(0, 0)
        return corner, source(1, 0) - corner, source(0, 1) - corner
