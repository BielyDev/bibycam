# SPDX-License-Identifier: GPL-3.0-or-later
"""Image shape and frame."""
import re

import cv2
import numpy as np

TYPES = {"none": "No border", "straight": "Straight", "rounded": "Rounded", "circle": "Circle"}
DEFAULTS = dict(border="none", border_thickness=8.0, border_radius=0.15,
              border_color="#ffffff", border_background="#000000")
MAX_THICKNESS = 60.0  # in pixels, for a 1080-line image


def valid_color(text, default="#ffffff"):
    return text.lower() if isinstance(text, str) and re.fullmatch(r"#[0-9a-fA-F]{6}", text) else default


def rgb(text):
    return tuple(int(text[i:i + 2], 16) for i in (1, 3, 5))


def validate(cfg):
    """Fix the border keys of the settings."""
    if cfg["border"] not in TYPES:
        cfg["border"] = "none"
    cfg["border_thickness"] = min(max(cfg["border_thickness"], 0.0), MAX_THICKNESS)
    cfg["border_radius"] = min(max(cfg["border_radius"], 0.0), 1.0)
    for name in ("border_color", "border_background"):
        cfg[name] = valid_color(cfg[name], DEFAULTS[name])


class BorderPainter:
    """Apply the border. Prepares the mask once and reuses it until something changes."""

    def __init__(self):
        self.key = None

    def apply(self, img, cfg):
        if cfg["border"] == "none":
            return img
        height, width = img.shape[:2]
        key = width, height, *(cfg[k] for k in DEFAULTS)
        if key != self.key:
            self._prepare(width, height, cfg)
            self.key = key
        output = img.copy()
        cv2.copyTo(self.paint, self.covered, output)
        if len(self.edge):  # only the transition line needs blending
            pixels = output.reshape(-1, 3)
            pixels[self.edge] = pixels[self.edge] * self.weight + self.addition
        return output

    def _prepare(self, width, height, cfg):
        shorter = min(width, height)
        thickness = cfg["border_thickness"] * shorter / 1080
        half_w, half_h, radius = width / 2, height / 2, 0.0
        if cfg["border"] == "circle":
            half_w = half_h = radius = shorter / 2
        elif cfg["border"] == "rounded":
            radius = cfg["border_radius"] * shorter / 2
        # distance from each pixel to the outline: negative inside, positive outside
        # (the sides are even: a quarter of the image is enough, mirrored at the end)
        x = np.arange(width // 2, dtype=np.float32) + 0.5 - (half_w - radius)
        y = (np.arange(height // 2, dtype=np.float32) + 0.5 - (half_h - radius))[:, None]
        outer = np.hypot(np.maximum(x, 0), np.maximum(y, 0))
        distance = outer + np.minimum(np.maximum(x, y), 0) - radius
        shape = np.clip(0.5 - distance, 0, 1)
        inside = np.clip(0.5 - distance - thickness, 0, 1) if thickness > 0 else shape
        if radius == 0 and thickness == 0:
            inside = shape = np.ones_like(shape)

        line = np.array(rgb(cfg["border_color"])[::-1], np.float32)
        background = np.array(rgb(cfg["border_background"])[::-1], np.float32)
        paint = cv2.merge([(shape - inside) * l + (1 - shape) * f for l, f in zip(line, background)])

        def mirror(quarter):
            return cv2.copyMakeBorder(quarter, height // 2, 0, width // 2, 0, cv2.BORDER_REFLECT)

        self.paint = mirror(np.clip(paint + 0.5, 0, 255).astype(np.uint8))
        self.covered = mirror((inside <= 0).astype(np.uint8))
        transition = mirror(np.where((inside > 0) & (inside < 1), inside, 0).astype(np.float32))
        self.edge = np.flatnonzero(transition)
        self.weight = transition.reshape(-1)[self.edge][:, None]
        self.addition = self.paint.reshape(-1, 3)[self.edge].astype(np.float32)
