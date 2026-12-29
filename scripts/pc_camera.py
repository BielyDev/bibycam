# SPDX-License-Identifier: GPL-3.0-or-later
"""Cameras connected to the computer: webcams, capture cards and virtual cameras of other programs."""
import json
import re
import sys
import threading
import time

import av
import av.logging

import paths
from device import FPS_MAX, QUALITIES, ZOOM_MAX, Camera, CameraError, Device
from i18n import tr

WINDOWS = sys.platform == "win32"
FORMAT = "dshow" if WINDOWS else "v4l2"
CACHE_FILE = paths.USER / "pc_cameras.json"  # some cameras take seconds to tell what they support
OBS_CAMERA = "{A3FCE0F5-3493-419F-958A-ABA1250EC20B}"  # where this app sends its image
COMMON = ((1920, 1080), (1280, 720), (640, 480))  # until the camera tells its own
PREFERRED = ("mjpeg", "nv12", "yuyv422")  # raw images are often slow at large sizes
WAIT = 10  # seconds without an image


def _list():
    """(id, name) of each camera."""
    try:
        found = av.enumerate_input_devices(FORMAT)
    except (av.FFmpegError, OSError, ValueError):
        return []
    if WINDOWS:
        return [(d.name, d.description) for d in found
                if "video" in d.media_types and OBS_CAMERA not in d.name.upper()]
    import linux_webcam
    virtual = {path for path, _ in linux_webcam.find_devices()}
    return [(d.name, d.description) for d in found if d.name not in virtual]


def parse(text):
    """[codec, width, height, lowest fps, highest fps] of each format in the messages of FFmpeg."""
    modes = []

    def add(*mode):
        if list(mode) not in modes:
            modes.append(list(mode))

    for m in re.finditer(r"(?:vcodec|pixel_format)=(\S+)\s+min s=(\d+)x(\d+) fps=([\d.]+) "
                         r"max s=(\d+)x(\d+) fps=([\d.]+)", text):
        codec, low, high = m[1], (int(m[2]), int(m[3])), (int(m[5]), int(m[6]))
        slow, fast = sorted((float(m[4]), float(m[7])))
        add(codec, *high, slow, fast)
        if low != high:  # any size in between
            for w, h in {q[:2] for q in QUALITIES.values()} | set(COMMON):
                if low[0] <= w <= high[0] and low[1] <= h <= high[1]:
                    add(codec, w, h, slow, fast)
    for m in re.finditer(r"(?:Compressed|Raw)\s*:\s*(\S+) :[^\n]* :((?: \d+x\d+)+)", text):  # Linux
        for size in m[2].split():
            add(m[1], *map(int, size.split("x")), 0.0, 1000.0)  # it does not tell the fps
    return [m for m in modes if m[0] != "unknown"]


_log_lock = threading.Lock()


def _ask(id_):
    """What the camera supports, without starting its image."""
    with _log_lock:
        before = av.logging.get_level()
        av.logging.set_level(av.logging.INFO)
        try:
            with av.logging.Capture() as lines:
                try:
                    av.open(_address(id_), format=FORMAT, options={
                        "list_options": "true"} if WINDOWS else {"list_formats": "all"}).close()
                except (av.FFmpegError, OSError):
                    pass  # it always ends like this
        finally:
            av.logging.set_level(before)
    return parse("".join(line[2] for line in lines))


def _address(id_):
    return f"video={id_}" if WINDOWS else id_


def _read_cache():
    try:
        data = json.loads(CACHE_FILE.read_text("utf-8"))
        return {k: [m for m in v if len(m) == 5] for k, v in data.items()}
    except (OSError, ValueError, TypeError, AttributeError):
        return {}


def forget():
    CACHE_FILE.unlink(missing_ok=True)


def _camera(id_, name, modes):
    sizes = {(w, h) for _, w, h, *_ in modes if min(w, h) >= 240} or {(w, h) for _, w, h, *_ in modes} or set(COMMON)
    # any fps between the lowest and the highest; Linux does not tell them, and then the camera decides
    rates = {f for *_, low, high in modes for f in range(max(round(low), 1), min(round(high), FPS_MAX) + 1)}
    limits = {}
    for _, w, h, _, high in modes:
        limits[w, h] = max(limits.get((w, h), 1), min(round(high), FPS_MAX))
    return Camera(id_, name, tuple(sorted(sizes, key=lambda s: -s[0] * s[1])), tuple(map(str, sorted(rates))),
                  0, ZOOM_MAX, False, True, tuple((*size, fps) for size, fps in limits.items()))


class PcCamera:
    def __init__(self):
        self.stopping = threading.Event()
        self.container = None

    def detect(self, chosen):
        """The computer as a Device. Only the chosen camera is asked about its formats."""
        found = _list()
        if not found:
            raise CameraError(tr("Connect a camera to the computer and try again."), "pc")
        self.modes = _read_cache()
        chosen = chosen if chosen in dict(found) else found[0][0]
        if not self.modes.get(chosen) and (modes := _ask(chosen)):
            self.modes[chosen] = modes
            try:
                CACHE_FILE.write_text(json.dumps(self.modes, ensure_ascii=False, indent=1), "utf-8")
            except OSError:
                pass  # asks again next time
        cameras, names = [], set()
        for id_, name in found:
            unique, n = name, 2
            while unique in names:
                unique, n = f"{name} {n}", n + 1
            names.add(unique)
            cameras.append(_camera(id_, unique, self.modes.get(id_, [])))
        return Device("", "", tuple(cameras))

    def _options(self, camera, size, fps):
        """Ways to open the camera, from the best to whatever it gives."""
        size_text = "{}x{}".format(*size)
        ways = []
        modes = [m for m in self.modes.get(camera.id, []) if tuple(m[1:3]) == size]
        if modes:
            def rank(mode):
                fits = mode[3] <= fps <= mode[4] + 0.5
                return not fits, 0 if fits else -mode[4], \
                    PREFERRED.index(mode[0]) if mode[0] in PREFERRED else len(PREFERRED)
            codec, _, _, low, high = min(modes, key=rank)
            compressed = codec in ("mjpeg", "h264", "hevc")
            name = "input_format" if not WINDOWS else "vcodec" if compressed else "pixel_format"
            ways.append({"video_size": size_text, name: codec,
                         "framerate": f"{min(max(fps, low), high):g}"})
        return [*ways, {"video_size": size_text}, {}]

    def open(self, camera, size, fps):
        """Return the fps the camera was opened with, or None if it did not tell."""
        for options in self._options(camera, size, fps):
            if self.stopping.is_set():
                return
            try:
                # +4 is AVFMT_FLAG_NONBLOCK: without it, a camera that hangs could not be closed
                self.container = av.open(_address(camera.id), format=FORMAT, options={
                    **options, "fflags": "+4", **({"rtbufsize": "128M"} if WINDOWS else {})})
                self.stream = self.container.streams.video[0]
                self.stream.thread_type = "SLICE"  # by frame it would add delay
                rate = self.stream.average_rate or self.stream.guessed_rate
                return round(float(rate)) if rate and 1 <= rate <= 1000 else None
            except (av.FFmpegError, OSError, IndexError):
                self.close()
        raise CameraError(tr("Close other programs that may be using it, or connect it again."), "pc")

    def read(self):
        """The next images. Empty if it was asked to stop."""
        deadline = time.monotonic() + WAIT
        while not self.stopping.is_set():
            try:
                for packet in self.container.demux(self.stream):
                    if not packet.size:
                        raise CameraError(tr("The camera was disconnected."), "pc")
                    try:
                        if frames := packet.decode():
                            return frames
                    except av.error.InvalidDataError:
                        pass  # a damaged image; the next one is whole
                    if self.stopping.is_set():
                        return []
            except BlockingIOError:
                if time.monotonic() > deadline:
                    raise CameraError(tr("The camera stopped sending images."), "pc") from None
                time.sleep(0.002)
            except (av.FFmpegError, OSError):
                raise CameraError(tr("The camera was disconnected."), "pc") from None
        return []

    def interrupt(self):
        self.stopping.set()

    def close(self):
        if self.container:
            self.container.close()
            self.container = None
