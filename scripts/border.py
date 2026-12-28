# SPDX-License-Identifier: GPL-3.0-or-later
"""Image shape and frame."""
import functools
import re
import shutil
from pathlib import Path

import cv2
import numpy as np

TYPES = {"none": "No border", "straight": "Straight", "rounded": "Rounded", "circle": "Circle", "custom": "Custom"}
SHAPES = {"straight": "Straight", "rounded": "Rounded", "circle": "Circle", "hexagon": "Hexagon",
          "heart": "Heart", "star": "Star"}  # of the custom border
DEFAULTS = dict(border="none", border_thickness=8.0, border_radius=0.15,
              border_color="#ffffff", border_background="#000000",
              border_shape="heart", border_color2="#ff5fa2", border_glow=0.3, border_image="")
MAX_THICKNESS = 60.0  # in pixels, for a 1080-line image
GLOW_REACH = 160  # in the same pixels, with the glow at the maximum
USER_FOLDER = None  # frame images chosen by the user; set when the app opens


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
    for name in ("border_color", "border_color2", "border_background"):
        cfg[name] = valid_color(cfg[name], DEFAULTS[name])
    if cfg["border_shape"] not in SHAPES:
        cfg["border_shape"] = DEFAULTS["border_shape"]
    cfg["border_glow"] = min(max(cfg["border_glow"], 0.0), 1.0)
    if Path(cfg["border_image"]).name != cfg["border_image"]:  # only files of the folder
        cfg["border_image"] = ""


class NoTransparency(ValueError):
    """The image would hide the camera."""


def _decode(path):
    """BGRA image, or ValueError."""
    img = cv2.imdecode(np.fromfile(path, np.uint8), cv2.IMREAD_UNCHANGED)  # cv2.imread does not accept accents
    if img is None:
        raise ValueError
    if img.dtype == np.uint16:
        img = (img // 257).astype(np.uint8)
    if img.dtype != np.uint8:
        raise ValueError
    if img.ndim != 3 or img.shape[2] != 4 or img[..., 3].min() > 250:
        raise NoTransparency
    img[img[..., 3] == 0] = 0  # what is invisible must not leak its color when resized
    return img


def add_image(path):
    """Copy a frame image to the user's folder and return its name there."""
    path = Path(path)
    try:
        _decode(path)
    except cv2.error:
        raise ValueError from None
    USER_FOLDER.mkdir(parents=True, exist_ok=True)
    target, n = USER_FOLDER / path.name, 2
    while target.exists():
        if target.samefile(path) or target.read_bytes() == path.read_bytes():
            return target.name
        target, n = USER_FOLDER / f"{path.stem} ({n}){path.suffix}", n + 1
    shutil.copyfile(path, target)
    return target.name


@functools.lru_cache(2)
def _image(name):
    """Frame image, or None if the file was removed."""
    try:
        return _decode(USER_FOLDER / name) if name and USER_FOLDER else None
    except (OSError, ValueError, cv2.error):
        return None


def _outline(shape):
    """Points of a shape, from -1 to 1 with Y pointing down."""
    if shape == "heart":
        t = np.linspace(0, 2 * np.pi, 160, endpoint=False)
        points = np.stack([16 * np.sin(t) ** 3,
                           -(13 * np.cos(t) - 5 * np.cos(2 * t) - 2 * np.cos(3 * t) - np.cos(4 * t))], 1)
    else:
        corners = 6 if shape == "hexagon" else 10
        t = np.arange(corners) * 2 * np.pi / corners
        size = np.where(np.arange(corners) % 2, 0.55, 1.0) if shape == "star" else 1.0
        points = np.stack([np.sin(t), -np.cos(t)], 1) * np.reshape(size, (-1, 1))
    low, high = points.min(0), points.max(0)
    return (points - (low + high) / 2) / ((high - low).max() / 2)


def _distance(width, height, shape, roundness):
    """Pixels from each point to the outline: negative inside, positive outside."""
    half_w, half_h, radius = width / 2, height / 2, 0.0
    if shape in ("straight", "rounded", "circle"):
        if shape == "circle":
            half_w = half_h = radius = min(half_w, half_h)
        elif shape == "rounded":
            radius = roundness * min(half_w, half_h)
        x = np.abs(np.arange(width, dtype=np.float32) + 0.5 - width / 2) - (half_w - radius)
        y = (np.abs(np.arange(height, dtype=np.float32) + 0.5 - height / 2) - (half_h - radius))[:, None]
        return np.hypot(np.maximum(x, 0), np.maximum(y, 0)) + np.minimum(np.maximum(x, y), 0) - radius
    points = _outline(shape) * (min(half_w, half_h) - 1) + (half_w, half_h)
    mask = np.zeros((height, width), np.uint8)
    cv2.fillPoly(mask, [np.round(points * 16).astype(np.int32)], 255, cv2.LINE_8, shift=4)
    outside = cv2.distanceTransform(255 - mask, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    inside = cv2.distanceTransform(mask, cv2.DIST_L2, cv2.DIST_MASK_PRECISE)
    return cv2.GaussianBlur(outside - inside, (0, 0), 1)  # the mask has no half pixels: smooth its steps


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
            if cfg["border"] == "custom":
                self._prepare_custom(width, height, cfg)
            else:
                self._prepare(width, height, cfg)
            self.key = key
        if cfg["border"] == "custom":
            return cv2.blendLinear(img, self.paint, self.keep, self.cover)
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

    def _prepare_custom(self, width, height, cfg):
        """Color of the border on each pixel and how much it covers the camera."""
        scale = min(1.0, 1080 / min(width, height))  # large images do not need every pixel
        w, h = round(width * scale), round(height * scale)
        unit = min(w, h) / 1080
        thickness = cfg["border_thickness"] * unit
        distance = _distance(w, h, cfg["border_shape"], cfg["border_radius"])
        shape = np.clip(0.5 - distance, 0, 1) if cfg["border_shape"] != "straight" else np.ones_like(distance)
        inside = np.clip(0.5 - distance - thickness, 0, 1) if thickness > 0 else shape

        first, second = (rgb(cfg[k])[::-1] for k in ("border_color", "border_color2"))
        x = np.linspace(0, 0.5, w, dtype=np.float32)
        y = np.linspace(0, 0.5, h, dtype=np.float32)[:, None]
        blend = x + y  # from one corner to the other
        line = cv2.merge([blend * (b - a) + a for a, b in zip(first, second)])

        cover = (1 - shape).astype(np.float32)
        paint = cv2.merge([cover * n for n in rgb(cfg["border_background"])[::-1]])

        def add(color, strength):
            nonlocal paint, cover
            strength = strength.astype(np.float32)
            paint = cv2.blendLinear(color, paint, strength, 1 - strength)
            cover = strength + cover * (1 - strength)

        if cfg["border_glow"]:
            away = np.maximum(np.maximum(distance, -distance - thickness), 0)
            add(line, 0.9 * cv2.exp(away * (-4 / (cfg["border_glow"] * GLOW_REACH * unit))))
        add(line, np.clip(shape - inside, 0, 1))
        image = _image(cfg["border_image"])
        if image is not None:
            image = cv2.resize(image, (w, h), interpolation=cv2.INTER_AREA).astype(np.float32)
            add(image[..., :3].copy(), image[..., 3] / 255)
        if scale < 1:
            paint, cover = (cv2.resize(m, (width, height), interpolation=cv2.INTER_LINEAR) for m in (paint, cover))
        self.cover = np.clip(cover, 0, 1).astype(np.float32)
        self.keep = 1 - self.cover
        solid = np.maximum(self.cover, 1e-4)
        self.paint = cv2.divide(paint, cv2.merge([solid] * 3), dtype=cv2.CV_8U)
