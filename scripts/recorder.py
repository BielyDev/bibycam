# SPDX-License-Identifier: GPL-3.0-or-later
"""Save photos and record videos of the finished image."""
import queue
import threading
import time
from datetime import datetime
from fractions import Fraction

import av
import cv2
import numpy as np

from webcam_errors import image_size

# the ones on the graphics card barely use the processor; the last one works on any computer
ENCODERS = (("h264_nvenc", {"preset": "p4"}), ("h264_amf", {}), ("h264_qsv", {}),
            ("libx264", {"preset": "veryfast"}))
BT709 = 1  # standard colors for HD video


def new_file(folder, extension):
    """Path with the date and time that does not exist yet."""
    folder.mkdir(parents=True, exist_ok=True)
    name = datetime.now().strftime("BiByCam %Y-%m-%d %H.%M.%S")
    path, n = folder / f"{name}.{extension}", 2
    while path.exists():
        path, n = folder / f"{name} ({n}).{extension}", n + 1
    return path


def save_photo(img, folder):
    done, data = cv2.imencode(".jpg", img, [cv2.IMWRITE_JPEG_QUALITY, 95])
    if not done:
        raise OSError("JPEG")
    path = new_file(folder, "jpg")
    path.write_bytes(data)  # cv2.imwrite does not accept accents in the path
    return path


def _set_up(ctx, size, fps):
    ctx.width, ctx.height = size
    ctx.pix_fmt = "yuv420p"
    ctx.framerate = fps
    ctx.time_base = Fraction(1, 90000)
    ctx.bit_rate = min(max(size[0] * size[1] * 6, 4_000_000), 40_000_000)
    ctx.gop_size = fps * 2
    ctx.max_b_frames = 0
    ctx.colorspace = ctx.color_primaries = ctx.color_trc = BT709
    ctx.color_range = 1  # limited, the usual for video


def _works(name, options, size, fps):
    """Whether this computer can encode with it: being in the list is not enough."""
    try:
        ctx = av.CodecContext.create(name, "w")
        _set_up(ctx, size, fps)
        ctx.options = dict(options)
        ctx.open()
        return True
    except Exception:
        return False


class Recorder:
    """Record frames to an MP4 file, in its own thread. Has no sound.

    Opening the encoder can take a second, so frames only count from `started` on.
    """

    def __init__(self, folder, size, fps):
        self.path, self.error, self.encoder = None, "", ""
        self.started = None  # when recording really began
        self.finished = False
        self._folder, self._fps = folder, fps
        self._size = size[0] // 2 * 2, size[1] // 2 * 2
        self._frames = queue.Queue(8)
        self._stopping = threading.Event()
        self._thread = threading.Thread(target=self._run, daemon=True)
        self._thread.start()

    @property
    def seconds(self):
        return int(time.monotonic() - self.started) if self.started else 0

    def send(self, img):
        """Queue a BGR or NV12 frame. If the computer cannot keep up, skip it instead of holding the image."""
        if self.started and not self._stopping.is_set():
            try:
                self._frames.put_nowait((time.monotonic(), img))
            except queue.Full:
                pass

    def stop(self):
        self._stopping.set()

    def wait(self, seconds):
        self._thread.join(seconds)

    def _run(self):
        try:
            self._record()
        except Exception as e:
            self.error = str(e) or type(e).__name__
        self._stopping.set()
        self.finished = True

    def _next(self):
        while True:
            try:
                return self._frames.get(timeout=0.1)
            except queue.Empty:
                if self._stopping.is_set():
                    return None

    def _record(self):
        size = self._size
        name, options = next((e for e in ENCODERS if _works(*e, size, self._fps)), ENCODERS[-1])
        self.encoder = name
        if self._stopping.is_set():
            return
        path = new_file(self._folder, "mp4")
        last = -1
        # the file stays playable if the computer turns off, and becomes a normal MP4 at the end
        with av.open(str(path), "w", format="mp4", options={"movflags": "hybrid_fragmented"}) as file:
            stream = file.add_stream(name, rate=self._fps, options=dict(options))
            _set_up(stream.codec_context, size, self._fps)
            file.start_encoding()
            self.started = time.monotonic()
            while item := self._next():
                moment, img = item
                if img.ndim == 2 and image_size(img) == size:
                    frame = av.VideoFrame.from_ndarray(img, format="nv12").reformat(
                        format="yuv420p", src_colorspace="ITU601", src_color_range="MPEG",
                        dst_colorspace="ITU709", dst_color_range="MPEG")
                else:
                    if img.ndim == 2:
                        img = cv2.cvtColor(img, cv2.COLOR_YUV2BGR_NV12)
                    frame = av.VideoFrame.from_ndarray(self._fit(img, size), format="bgr24").reformat(
                        format="yuv420p", dst_colorspace="ITU709", dst_color_range="MPEG")
                last = max(round((moment - self.started) * 90000), last + 1)
                frame.pts, frame.time_base = last, Fraction(1, 90000)
                file.mux(stream.encode(frame))
            if last >= 0:
                file.mux(stream.encode(None))
        if last < 0:
            path.unlink(missing_ok=True)  # stopped before the first frame
        else:
            self.path = path

    @staticmethod
    def _fit(img, size):
        """The video cannot change size midway: a new quality or rotation gets black bars."""
        width, height = size
        h, w = img.shape[:2]
        if (w // 2 * 2, h // 2 * 2) == size:
            return np.ascontiguousarray(img[:height, :width])
        scale = min(width / w, height / h)
        w, h = max(round(w * scale), 1), max(round(h * scale), 1)
        canvas = np.zeros((height, width, 3), np.uint8)
        x, y = (width - w) // 2, (height - h) // 2
        canvas[y:y + h, x:x + w] = cv2.resize(img, (w, h), interpolation=cv2.INTER_AREA)
        return canvas
