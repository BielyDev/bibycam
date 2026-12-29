# SPDX-License-Identifier: GPL-3.0-or-later
"""Find each phone's cameras and what each one supports."""
import json
import math
import re
from dataclasses import asdict, dataclass

import paths

CACHE_FILE = paths.USER / "devices.json"  # avoids querying the phone every time
VERSION = 2  # change it when the stored format changes

# Sizes offered when the camera supports them: name -> (width, height, bitrate)
QUALITIES = {
    "4K 16:9": (3840, 2160, 60_000_000),
    "1440p 16:9": (2560, 1440, 45_000_000),
    "1080p 16:9": (1920, 1080, 30_000_000),
    "720p 16:9": (1280, 720, 15_000_000),
    "1440p 4:3": (1920, 1440, 40_000_000),
    "1080p 4:3": (1440, 1080, 25_000_000),
    "720p 4:3": (960, 720, 12_000_000),
}
FPS = ("24", "30")  # with a button of their own; any other can be typed
FPS_MIN, FPS_MAX = 5, 240
ZOOM_STEP = 1 + 1 / 16  # the scrcpy server moves in these steps
ZOOM_MAX = 23  # steps; about 4x


class CameraError(Exception):
    """kind tells the interface which help to show: "usb", "authorize", "wifi", "pc" or ""."""

    def __init__(self, text, kind=""):
        super().__init__(text)
        self.kind = kind


@dataclass(frozen=True)
class Camera:
    id: str
    name: str
    sizes: tuple  # ((width, height), ...)
    fps: tuple  # what it can open with, from the lowest; empty = let the phone choose
    zoom_min: int  # in steps
    zoom_max: int
    torch: bool
    on_pc: bool = False  # connected to the computer: the zoom is made by the app
    limits: tuple = ()  # ((width, height, highest fps), ...), if it depends on the size

    def qualities(self):
        """Name -> (width, height, bitrate), only with what the camera supports."""
        usable = {n: q for n, q in QUALITIES.items() if q[:2] in self.sizes}
        if self.on_pc:
            named = {q[:2] for q in usable.values()}
            usable.update({f"{w}x{h}": (w, h, 0) for w, h in self.sizes if (w, h) not in named})
        if not usable:  # unusual device: offer its largest sizes
            for w, h in sorted(self.sizes, key=lambda t: -t[0] * t[1])[:4]:
                usable[f"{w}x{h}"] = w, h, max(8_000_000, min(60_000_000, w * h * 14))
        return usable

    def max_fps(self, quality):
        """The highest fps in this quality."""
        size = self.qualities().get(quality, (0, 0))[:2]
        best = [fps for *s, fps in self.limits if tuple(s) == size]
        return best[0] if best else int(self.fps[-1]) if self.fps else FPS_MAX

    def opening_fps(self, wanted):
        """What to ask of the camera: the closest it has from the wanted up. The app drops the extra frames."""
        return next((f for f in self.fps if int(f) >= int(wanted)), self.fps[-1] if self.fps else wanted)


@dataclass(frozen=True)
class Device:
    model: str
    codec: str  # h265 or h264
    cameras: tuple

    def camera(self, id_):
        return next((c for c in self.cameras if c.id == id_), self.cameras[0])


def _lenses(dumpsys):
    """id -> (relative field of view, has flashlight), from whatever Android reports."""
    lenses = {}
    parts = re.split(r"== Camera HAL device \S*/(\w+) \(v[\d.]+\) static information", dumpsys)
    for id_, block in zip(parts[1::2], parts[2::2]):
        def field(name):
            m = re.search(rf"android\.{name} \(\w+\): \w+\[\d+\]\s*\[([^\]]*)\]", block)
            return m.group(1).split() if m else []
        try:
            focal = min(float(f) for f in field(r"lens\.info\.availableFocalLengths"))
            width, height = (float(x) for x in field(r"sensor\.info\.physicalSize")[:2])
            view = math.hypot(width, height) / (2 * focal)
        except (ValueError, ZeroDivisionError):
            view = None
        flash = field(r"flash\.info\.available")
        lenses.setdefault(id_, (view, flash[0] == "TRUE" if flash else None))
    return lenses


def parse(listing, dumpsys="", model=""):
    """Build the Device from scrcpy's listing. None if there is no camera."""
    lenses = _lenses(dumpsys)
    raw_cameras, current = [], None
    for line in listing.splitlines():
        m = re.search(r"--camera-id=(\S+)\s+\((\w+),\s*\d+x\d+(.*)\)\s*$", line)
        if m:
            rest = m.group(3)
            fps = re.search(r"fps=[{\[]([^}\]]*)", rest)
            zoom = re.search(r"zoom-range=\[([\d.]+),\s*([\d.]+)\]", rest)
            current = {"id": m.group(1), "facing": m.group(2), "sizes": [],
                     "fps": re.findall(r"\d+", fps.group(1)) if fps else [],
                     "zoom": (float(zoom.group(1)), float(zoom.group(2))) if zoom else (1.0, 1.0)}
            raw_cameras.append(current)
        elif "High speed" in line:
            current = None  # slow-motion sizes are not suitable for normal use
        elif current is not None and (t := re.match(r"\s+- (\d+)x(\d+)\s*$", line)):
            current["sizes"].append((int(t.group(1)), int(t.group(2))))
    order = {"back": 0, "front": 1}
    raw_cameras = sorted((b for b in raw_cameras if b["sizes"]), key=lambda b: order.get(b["facing"], 2))
    if not raw_cameras:
        return None

    cameras, main_views, names = [], {}, set()
    for b in raw_cameras:
        base = {"back": "Back", "front": "Front"}.get(b["facing"], "External")
        view, flash = lenses.get(b["id"], (None, None))
        if b["facing"] not in main_views:
            main_views[b["facing"]] = view
            name = "Back main" if base == "Back" else base
            flash = base == "Back" if flash is None else flash
        else:
            name, ref = base, main_views[b["facing"]]
            if view and ref:
                name += " wide" if view / ref > 1.3 else " tele" if view / ref < 0.7 else ""
        unique, n = name, 2
        while unique in names or unique == "Back":
            unique, n = f"{name} {n}", n + 1
        names.add(unique)
        low, high = b["zoom"]
        step = math.log(ZOOM_STEP)
        cameras.append(Camera(
            b["id"], unique, tuple(b["sizes"]),
            tuple(map(str, sorted({int(f) for f in b["fps"] if 15 <= int(f) <= FPS_MAX}))),
            min(0, math.ceil(math.log(max(low, 0.1)) / step)),
            max(0, min(ZOOM_MAX, math.floor(math.log(max(high, 1)) / step))), bool(flash)))
    codec = "h264" if "--video-codec=h264" in listing and "--video-codec=h265" not in listing else "h265"
    return Device(model, codec, tuple(cameras))


def valid_fps(text):
    """The number typed, as text and within the limits. None if it is not a number."""
    text = str(text).strip()
    return str(min(max(int(text), FPS_MIN), FPS_MAX)) if re.fullmatch(r"[0-9]{1,4}", text) else None


def adapt(cfg, device):
    """Fit the settings to what the chosen camera supports."""
    cam = device.camera(cfg["camera"])
    quality, options = cfg["quality"], list(cam.qualities())
    if quality not in options:  # the best in the same aspect ratio, or the best available
        ratio = quality.split()[-1]
        quality = next((q for q in options if q.endswith(ratio)), options[0])
    return {**cfg, "camera": cam.id, "quality": quality,
            "fps": str(min(int(cfg["fps"]), cam.max_fps(quality))),
            "zoom": min(max(cfg["zoom"], cam.zoom_min), cam.zoom_max)}


# ---------------------------------------------------------------- stored on disk

def _read():
    try:
        data = json.loads(CACHE_FILE.read_text("utf-8"))
        return data if isinstance(data, dict) else {}
    except (OSError, ValueError):
        return {}


def _build(d):
    cams = tuple(Camera(**{**c, "sizes": tuple(map(tuple, c["sizes"])), "fps": tuple(c["fps"]), "limits": ()})
                 for c in d["cameras"])
    return Device(d["model"], d["codec"], cams) if cams else None


def recall(serial=None, system=None):
    """The stored device; without arguments, the last one used."""
    data = _read()
    item = data.get(serial) if serial else next(reversed(data.values()), None)
    try:
        if item["version"] == VERSION and system in (None, item["system"]):
            return _build(item["device"])
    except (TypeError, KeyError):
        pass
    return None


def forget():
    """Drop every stored device, so the next connection queries the phone again."""
    CACHE_FILE.unlink(missing_ok=True)


def store(serial, system, device):
    data = _read()
    data.pop(serial, None)  # move to the end: the last one used
    data[serial] = {"version": VERSION, "system": system, "device": asdict(device)}
    try:
        CACHE_FILE.write_text(json.dumps(data, indent=1, ensure_ascii=False), "utf-8")
    except OSError:
        pass  # only the cache is lost; it queries again next time
