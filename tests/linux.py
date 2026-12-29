# SPDX-License-Identifier: GPL-3.0-or-later
"""Checks that need a real Linux, without a phone. Run from the project folder, with a screen (or xvfb-run).

With "webcam" as an argument, also uses the v4l2loopback device named BiByCam.
"""
import os
import sys
import tempfile
import time
import traceback
from fractions import Fraction
from pathlib import Path

os.environ["XDG_CONFIG_HOME"] = tempfile.mkdtemp()  # do not touch the user's settings
sys.path.insert(0, "scripts")

import av
import cv2
import numpy as np
from PySide6.QtTest import QTest

import bibycam
import border
import capture
import effects
import paths
import picture as pictures
import recorder

failures = 0


def check(name, passed, detail=""):
    global failures
    failures += not passed
    print("ok  " if passed else "FAIL", name, detail, flush=True)


def picture(width, height):
    y, x = np.mgrid[0:height, 0:width]
    return np.dstack([x * 255 // width, y * 255 // height, np.full_like(x, 120)]).astype(np.uint8)


img = picture(1280, 720)
folder = Path(tempfile.mkdtemp())
effects.USER_FOLDER = folder / "Effects"
border.USER_FOLDER = folder / "Borders"
check("settings folder", str(paths.USER).startswith(os.environ["XDG_CONFIG_HOME"]))

renderer = effects.Renderer()
renderer.prepare()
check("graphics", renderer.ctx is not None, str(renderer.errors or renderer.ctx.info["GL_RENDERER"]))
for shader in effects.list_all():
    out = renderer.apply(img, [effects.new(shader)])
    check(shader.file, not renderer.errors and out.shape == img.shape, str(renderer.errors or ""))
for _ in range(100):  # the models load in the background
    if renderer.face._landmarks or renderer.face.error:
        break
    time.sleep(0.1)
renderer.find_face(img, [effects.new(effects.read("hair_color.glsl"))])
check("face model", bool(renderer.face._landmarks), renderer.face.error)
renderer.close()

capture.Decoder("h264")
video = recorder.Recorder(folder / "video", (1280, 720), 30)
for _ in range(150):
    video.send(img)
    time.sleep(1 / 30)
video.stop()
video.wait(20)
check("recording", bool(video.path) and not video.error, f"{video.encoder} {video.error}")

try:
    capture.Phone()
    check("no phone", False)
except capture.CameraError as e:
    check("no phone", "No phone found" in str(e) or "is not installed" in str(e), str(e))



def phone_page():
    """What the page of the phone does, without a browser: say hello and send video."""
    import http.client
    import json
    import ssl
    import struct
    from urllib.parse import urlsplit

    import browser_camera

    class Target:
        image = None

        def send(self, engine, image, cfg):
            self.image = image.bgr()
            engine.deliver({}, image.size)

    target = Target()
    engine = capture.Engine(dict(capture.DEFAULTS, connection="browser", quality="720p 16:9", mirror=False,
                                 **{k: 0.0 for k in capture.ADJUSTMENTS}), target)
    try:
        for _ in range(100):
            if engine.error or browser_camera.server.address:
                break
            time.sleep(0.1)
        url = urlsplit(browser_camera.server.address)
        trusted = ssl.create_default_context(cafile=str(browser_camera.CERTIFICATE))
        web = http.client.HTTPSConnection(url.hostname, url.port, timeout=10, context=trusted)

        def ask(method, path, *messages):
            web.request(method, path, b"".join(struct.pack(">I", len(m)) + m for m in messages))
            answer = web.getresponse()
            return answer.status, answer.read()

        status, page = ask("GET", url.path)
        check("page for the phone", status == 200 and b"VideoEncoder" in page, str(status))
        check("page needs its address", ask("GET", "/another")[0] == 404)
        hello = b"\0" + json.dumps({"type": "hello", "side": "back", "width": 1920, "height": 1080, "fps": 30}).encode()
        order = None
        for _ in range(100):
            orders = json.loads(ask("POST", url.path + "/send/test", hello)[1])
            if order := next((o for o in orders if o["type"] == "open"), None):
                break
            time.sleep(0.05)
        encoder = av.CodecContext.create("libx264", "w")
        encoder.width, encoder.height, encoder.pix_fmt = 1280, 720, "yuv420p"
        encoder.time_base, encoder.options = Fraction(1, 30), {"tune": "zerolatency", "preset": "ultrafast"}
        for i in range(90):
            frame = av.VideoFrame.from_ndarray(img, format="bgr24").reformat(format="yuv420p")
            frame.pts = i
            for packet in encoder.encode(frame):
                kind = 1 if packet.is_keyframe else 2
                ask("POST", url.path + "/send/test", bytes([kind, order["number"], 0]) + bytes(packet))
            if engine.number > 5:
                break
            time.sleep(1 / 30)
        same = target.image is not None and target.image.shape == img.shape
        error = np.abs(target.image.astype(int) - img).mean() if same else -1
        check("video from the browser", same and error < 8, f"{engine.output} {error:.1f} {engine.error}")
    finally:
        engine.stop()
        engine.wait()


try:
    phone_page()
except Exception:
    traceback.print_exc()
    check("browser connection", False)

if "webcam" in sys.argv:
    import linux_webcam
    print("     devices:", linux_webcam.find_devices())
    try:  # by itself, to show the exact problem
        for size in ((1280, 720), (720, 1280), (1280, 720)):  # it must be free again after closing
            camera = linux_webcam.LinuxWebcam(*size)
            for _ in range(3):
                camera.send(cv2.resize(img, size))
                camera.send(np.full((size[1] * 3 // 2, size[0]), 128, np.uint8))  # NV12
            camera.close()
        check("webcam alone", True)
    except Exception:
        traceback.print_exc()
        check("webcam alone", False)


class FakeEngine(capture.Engine):
    def _run(self):
        frame = av.VideoFrame.from_ndarray(img, format="bgr24").reformat(format="nv12")
        while not self.stopping.wait(1 / 30):
            cfg = self.cfg
            size = pictures.output_size(1280, 720, cfg["rotation"])
            self.target.send(self, pictures.Picture(frame, cfg, self.adjustment, (0, 0, *size)), cfg)


bibycam.Engine = FakeEngine
app = bibycam.QApplication([])
app.setStyle("Fusion")
window = bibycam.MainWindow()
window.show()
QTest.qWait(3000)
check("window on air", window.engine.number > 10, f"{window.engine.fps} fps, {app.platformName()}")
check("no errors in the image", not window.output.errors, str(window.output.errors or ""))
if "webcam" in sys.argv:
    check("virtual webcam", window.webcam.state == "active", f"{window.webcam.state} {window.webcam.name}")
    from linux_webcam import find_devices
    reader = cv2.VideoCapture(int(find_devices()[0][0].removeprefix("/dev/video")), cv2.CAP_V4L2)
    done, seen = False, None
    for _ in range(60):
        QTest.qWait(50)
        done, seen = reader.read()
        if done:
            break
    size = seen.shape[1::-1] if done else None
    check("another app reads the webcam", size == window.engine.output, f"{size} {window.engine.output}")
    if done:
        shown = window.engine.frame  # in the size of the window
        seen = cv2.resize(seen, shown.shape[1::-1], interpolation=cv2.INTER_AREA)
        error = np.abs(seen[50:-50, 50:-50].astype(int) - shown[50:-50, 50:-50]).mean()
        check("same colors", error < 6, f"{error:.1f}")
    window.change("rotation", "90")
    QTest.qWait(1500)
    print("     size changed while watched:", window.webcam.state)
    window.change("rotation", "0")
    reader.release()
    QTest.qWait(2500)
    check("webcam comes back", window.webcam.state == "active", window.webcam.state)
else:
    check("explains the webcam", "v4l2loopback" in window.l_webcam.text(), window.webcam.state)
window.change_many({"border": "custom", "effects": [effects.new(effects.read("bloom.glsl"))]})
QTest.qWait(1000)
window.edit_effect(effects.create("Test", effects.TEMPLATES["Color"]).file)
QTest.qWait(500)
window.grab().save("window.png")
window.close()
check("settings saved", (paths.USER / "config.json").exists())
print("failures:", failures)
sys.exit(bool(failures))
