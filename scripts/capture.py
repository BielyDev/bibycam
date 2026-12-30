# SPDX-License-Identifier: GPL-3.0-or-later
"""Phone camera capture (USB or Wi-Fi), image adjustments and virtual webcam.

Uses the scrcpy server on the phone. The virtual webcam is optional: it needs OBS Studio on Windows
and v4l2loopback on Linux.
"""
import functools
import json
import os
import random
import re
import shutil
import signal
import socket
import subprocess
import sys
import threading
import time
from pathlib import Path

import av
import cv2
import numpy as np
from av.codec.hwaccel import HWAccel

import device as devices
import border
import effects
import hair
import hotkeys
import i18n
import legacy
import paths
import theme
from browser_camera import BrowserCamera
from device import CameraError
from i18n import tr
from pc_camera import PcCamera
from picture import Picture, build_adjustment, output_size
from webcam_errors import Busy, NotInstalled, image_size
from workload import Workload

WINDOWS = sys.platform == "win32"
if WINDOWS:
    from obs_webcam import ObsWebcam as VirtualWebcam
else:
    from linux_webcam import LinuxWebcam as VirtualWebcam

CONFIG = paths.USER / "config.json"
PROFILES = paths.USER / "profiles.json"
NO_WINDOW = subprocess.CREATE_NO_WINDOW if WINDOWS else 0
EXE = ".exe" if WINDOWS else ""
WIFI_MBPS = (10, 20, 30, 40)  # many networks stutter above 20

CROPS = {"none": None, "square": (1, 1), "vertical": (9, 16), "custom": None}  # name: proportion
MIN_CROP = 0.1  # of each side
ADJUSTMENTS = {  # name: (label, minimum, maximum)
    "brightness": ("Brightness", -0.5, 0.5),
    "gamma": ("Gamma", -1.0, 1.0),
    "contrast": ("Contrast", -0.5, 1.0),
    "saturation": ("Saturation", -1.0, 1.0),
    "temperature": ("Temperature", -1.0, 1.0),
}
LIVE_LOOK = dict(brightness=0.0, gamma=-0.10, contrast=0.15, saturation=-0.35, temperature=0.0)
DEFAULTS = dict(
    camera="0", quality="1080p 16:9", fps="30", zoom=0, rotation="0", mirror=True, torch=False,
    profile="Live", effects=[], webcam=True, connection="usb", wifi="", wifi_mbps=20,
    other_source={},  # SOURCE_KEYS of the phone while a camera of the PC is used, and the opposite
    crop="none", crop_area=[0.0, 0.0, 1.0, 1.0],  # left, top, width and height, as parts of the image
    shortcuts={}, start_camera=True, on_top=False, collapsed=[], panel_tab="image", language="en", theme=theme.DEFAULT_THEME,
    hair_search="balanced", light_mode=False,
    **border.DEFAULTS, **LIVE_LOOK,
)
# what a saved profile keeps; flashlight, webcam and connection are left out on purpose
PROFILE_KEYS = ("camera", "quality", "fps", "rotation", "mirror", "zoom", "effects", "crop", "crop_area",
                *border.DEFAULTS, *ADJUSTMENTS)
OWN_CAMERAS = ("pc", "browser")  # connections that do not use the cameras a phone tells by adb
SOURCE_KEYS = ("camera", "quality", "fps", "zoom")  # these only make sense for one phone or PC


def look(cfg):
    """What a profile keeps. The camera, quality, fps and zoom are always the ones of the phone."""
    source = {**DEFAULTS, **cfg["other_source"]} if cfg["connection"] in OWN_CAMERAS else cfg
    return {k: source[k] if k in SOURCE_KEYS else cfg[k] for k in PROFILE_KEYS}


def from_look(cfg, values):
    """The opposite: the settings to change to get the values of a profile."""
    if cfg["connection"] not in OWN_CAMERAS:
        return values
    phone = {k: v for k, v in values.items() if k in SOURCE_KEYS}
    return {**{k: v for k, v in values.items() if k not in SOURCE_KEYS},
            "other_source": {**cfg["other_source"], **phone}}


def switch_source(cfg, values):
    """Exchange the camera settings when `values` goes from the phone to the PC, or back."""
    old, new = cfg["connection"], values.get("connection", cfg["connection"])
    if (old in OWN_CAMERAS) == (new in OWN_CAMERAS):
        return values if old == new or new not in OWN_CAMERAS else {"camera": "", "zoom": 0, **values}
    return {"camera": "", "fps": "30", "zoom": 0, **cfg["other_source"], **values,
            "other_source": {k: cfg[k] for k in SOURCE_KEYS}}


def wifi_address(text):
    """Check and complete "ip" or "ip:port". None if invalid."""
    m = re.fullmatch(r"\s*(\d{1,3}(?:\.\d{1,3}){3})(?::(\d{1,5}))?\s*", text)
    if not m or any(int(n) > 255 for n in m[1].split(".")) or not 0 < int(m[2] or 5555) < 65536:
        return None
    return f"{m[1]}:{m[2] or 5555}"


def valid_area(area):
    """Keep the crop area inside the image and not too small."""
    if len(area) != 4 or not all(type(n) in (int, float) and np.isfinite(n) for n in area):
        return list(DEFAULTS["crop_area"])
    width, height = (min(max(float(n), MIN_CROP), 1.0) for n in area[2:])
    return [min(max(float(area[0]), 0.0), 1 - width), min(max(float(area[1]), 0.0), 1 - height), width, height]


def turn_area(area, clockwise):
    """The same crop area after the image is rotated 90 degrees."""
    x, y, width, height = area
    return [1 - y - height, x, height, width] if clockwise else [y, 1 - x - width, height, width]


def crop_box(width, height, cfg):
    """(left, top, width, height) of the crop, in pixels. The size is a multiple of 4, for the video and the webcam."""
    if proportion := CROPS[cfg["crop"]]:
        across, down = proportion
        w, h = min(width, height * across / down), min(height, width * down / across)
        x, y = (width - w) / 2, (height - h) / 2
    elif cfg["crop"] == "custom":
        x, y, w, h = (part * side for part, side in zip(cfg["crop_area"], (width, height) * 2))
    else:
        return 0, 0, width, height
    w, h = (min(max(round(n / 4) * 4, 64), side) for n, side in ((w, width), (h, height)))
    return min(round(x), width - w), min(round(y), height - h), w, h


def validate(saved):
    """Fill in the defaults and fix values that do not suit any phone.

    Whatever depends on the camera is adjusted later, by device.adapt().
    """
    cfg = dict(DEFAULTS)
    cfg.update({k: v for k, v in saved.items() if k in DEFAULTS and type(v) is type(DEFAULTS[k])})
    cfg["quality"] = cfg["quality"].strip() or DEFAULTS["quality"]
    cfg["fps"] = devices.valid_fps(cfg["fps"]) or "30"
    if cfg["rotation"] not in ("0", "90", "180", "270"):
        cfg["rotation"] = "0"
    cfg["zoom"] = min(max(cfg["zoom"], -40), devices.ZOOM_MAX)
    cfg["effects"] = effects.validate(cfg["effects"])
    border.validate(cfg)
    if cfg["crop"] not in CROPS:
        cfg["crop"] = "none"
    cfg["crop_area"] = valid_area(cfg["crop_area"])
    cfg["shortcuts"] = hotkeys.validate(cfg["shortcuts"])
    cfg["wifi"] = wifi_address(cfg["wifi"]) or ""
    if cfg["connection"] not in ("wifi", *OWN_CAMERAS) or (cfg["connection"] == "wifi" and not cfg["wifi"]):
        cfg["connection"] = "usb"
    other = {k: v for k, v in cfg["other_source"].items() if k in SOURCE_KEYS and type(v) is type(DEFAULTS[k])}
    if "fps" in other:
        other["fps"] = devices.valid_fps(other["fps"]) or "30"
    cfg["other_source"] = other
    if cfg["language"] not in i18n.available():
        cfg["language"] = "en"
    if cfg["theme"] not in theme.THEMES:
        cfg["theme"] = DEFAULTS["theme"]
    if cfg["hair_search"] not in hair.PACE:
        cfg["hair_search"] = DEFAULTS["hair_search"]
    if cfg["wifi_mbps"] not in WIFI_MBPS:
        cfg["wifi_mbps"] = 20
    if cfg["panel_tab"] not in ("image", "effects", "border"):
        cfg["panel_tab"] = "image"
    cfg["collapsed"] = [x for x in cfg["collapsed"] if isinstance(x, str)]
    for name, (_, minimum, maximum) in ADJUSTMENTS.items():
        cfg[name] = min(max(cfg[name], minimum), maximum)
    return cfg


def _read(file):
    try:
        data = json.loads(file.read_text("utf-8"))
        if isinstance(data, dict):
            return data
    except FileNotFoundError:
        return {}
    except (OSError, ValueError):
        pass
    try:  # keep the broken file instead of overwriting it
        file.replace(file.with_suffix(".broken.json"))
    except OSError:
        pass
    return {}


def write_json(file, data):
    """Write to a temporary file and swap, so it is never left half-written."""
    temporary = file.with_suffix(".tmp")
    temporary.write_text(json.dumps(data, indent=2, ensure_ascii=False), "utf-8")
    temporary.replace(file)


def _keep_old(file):
    """Keep a copy of a converted file. The profiles one is removed, so it is only converted once."""
    try:
        shutil.copyfile(file, file.with_suffix(".old.json"))
        if file != CONFIG:
            file.unlink()
    except OSError:
        pass


def load_config():
    data = _read(CONFIG)
    if legacy.is_old(data):
        _keep_old(CONFIG)
        data = legacy.convert(data)
    return validate(data)


def load_profiles():
    stored = _read(PROFILES)
    old = PROFILES.with_name(legacy.PROFILES_FILE)
    if old.exists():
        stored.update({n: legacy.convert(p) for n, p in _read(old).items() if isinstance(p, dict)})
        try:
            write_json(PROFILES, stored)
            _keep_old(old)
        except OSError:
            pass  # tries again next time
    profiles = {}
    for name, data in stored.items():
        if isinstance(data, dict):
            cfg = validate(data)
            profiles[name] = {k: cfg[k] for k in PROFILE_KEYS}
    return profiles


# ---------------------------------------------------------------- image

class Decoder:
    def __init__(self, codec="h265"):
        name = {"h265": "hevc"}.get(codec, codec)
        try:
            self.ctx = av.CodecContext.create(name, "r", hwaccel=HWAccel("d3d11va" if WINDOWS else "vaapi"))
        except Exception:
            self.ctx = av.CodecContext.create(name, "r")

    def feed(self, data):
        frames = []
        for packet in self.ctx.parse(data):
            try:
                frames += self.ctx.decode(packet)
            except av.error.InvalidDataError:
                pass
        return frames


# ---------------------------------------------------------------- phone

@functools.cache
def find_scrcpy():
    """Return (adb, server, version), from the package or from an installed scrcpy."""
    included = paths.APP / "scrcpy"
    if (included / "VERSION").exists():
        adb = included / f"adb{EXE}"  # the Linux .tar.gz has no adb, the AppImage has
        adb = str(adb) if adb.exists() else shutil.which("adb")
        if not adb:
            raise CameraError(tr("adb is not installed. The README explains how to install it."))
        return (adb, str(included / "scrcpy-server"),
                (included / "VERSION").read_text("utf-8").strip())
    folders = [Path.home() / "scoop/apps/scrcpy/current"] if WINDOWS else []
    exe = shutil.which("scrcpy")
    if exe:
        folders.append(Path(exe).resolve().parent)
    for folder in folders:
        adb, server, prog = folder / f"adb{EXE}", folder / "scrcpy-server", folder / f"scrcpy{EXE}"
        if not WINDOWS:  # Linux distributions keep each part in its own place
            adb = adb if adb.exists() else Path(shutil.which("adb") or adb)
            server = server if server.exists() else folder.parent / "share/scrcpy/scrcpy-server"
        if adb.exists() and server.exists() and prog.exists():
            text = subprocess.run([prog, "--version"], capture_output=True, text=True,
                                   creationflags=NO_WINDOW, timeout=15).stdout
            version = re.search(r"scrcpy (\S+)", text)
            if version:
                return str(adb), str(server), version.group(1)
    raise CameraError(tr("scrcpy is not installed."))


def stop_lost_adb():
    """Stop an adb server left by an AppImage that was killed: its files are gone and it stops working.

    Only those whose program no longer exists: a working adb of the system or of another program stays.
    """
    if WINDOWS:
        return
    for process in Path("/proc").glob("[0-9]*"):
        try:
            if process.joinpath("comm").read_text().strip() != "adb":
                continue
            program = os.readlink(process / "exe")
        except OSError:
            continue  # of another user, or it has just closed
        if program.endswith(" (deleted)") or not Path(program).exists():
            try:
                os.kill(int(process.name), signal.SIGTERM)
            except OSError:
                pass


def stop_included_adb():
    """Stop the adb server started from the AppImage, which cannot keep running after the app closes."""
    adb = paths.APP / "scrcpy/adb"
    if not WINDOWS and paths.PACKAGED and adb.exists():
        try:
            _run_adb(str(adb), "kill-server", timeout=5)
        except (OSError, subprocess.TimeoutExpired):
            pass


def _run_adb(adb, *args, timeout=20):
    return subprocess.run([adb, *args], capture_output=True, text=True, encoding="utf-8",
                          errors="replace", creationflags=NO_WINDOW, timeout=timeout)


def set_up_wifi():
    """With the phone on the cable, turn on adb over Wi-Fi and return the address.

    Restarts the phone's adb: the camera must be off. Lasts until the phone restarts.
    """
    phone = Phone()
    network = phone._adb("shell", "ip -f inet addr show wlan0")
    ip = re.search(r"inet (\d+(?:\.\d+){3})", network)
    if not ip:
        raise CameraError(tr("The phone is not connected to a Wi-Fi network."))
    address = wifi_address(ip[1])
    phone._adb("tcpip", "5555")
    deadline = time.monotonic() + 15
    while True:
        time.sleep(1)
        try:
            phone._find_wifi(address)
            return address
        except CameraError as e:
            if time.monotonic() > deadline:
                if e.kind == "authorize":
                    raise
                raise CameraError(tr("The phone did not answer over Wi-Fi. Check that it and the PC are on the "
                                    "same network and that the router does not isolate devices.")) from None


class Phone:
    """A video stream from the phone, read from a local socket.

    The server only opens the camera after both sockets connect. That makes it possible
    to prepare a new stream while the previous one still uses the camera.
    """

    REMOTE_PATH = "/data/local/tmp/bibycam-server.jar"
    sent = set()  # phones that already received the server in this run
    known = {}  # serial -> Device

    def __init__(self, wifi=""):
        self.adb, self.server, self.version = find_scrcpy()
        self.wifi = wifi
        self.serial = self._find_wifi(wifi) if wifi else self._find_usb()
        self.log = []
        self.port = self.proc = self.sock = self.control = None
        if self.serial not in self.sent:
            self._adb("push", self.server, self.REMOTE_PATH)
            self.sent.add(self.serial)

    def _command(self, **args):
        return (f"CLASSPATH={self.REMOTE_PATH} app_process / com.genymobile.scrcpy.Server {self.version} "
                + " ".join(f"{k}={v}" for k, v in args.items()))

    def detect(self):
        """Find the phone's cameras. Only queries it the first time or after an update."""
        if self.serial in self.known:
            return self.known[self.serial]
        sdk, model, system = (self._adb(
            "shell", "getprop ro.build.version.sdk; getprop ro.product.model; getprop ro.build.fingerprint"
        ).splitlines() + [""] * 3)[:3]
        if sdk.strip().isdigit() and int(sdk) < 31:
            raise CameraError(tr("This phone has an old Android version. Android 12 or newer is required."))
        system = f"{system.strip()} scrcpy-{self.version}"
        found = devices.recall(self.serial, system)
        if not found:
            listing = self._adb("shell", self._command(
                list_encoders="true", list_camera_sizes="true", cleanup="false") + " 2>&1")
            found = devices.parse(listing, self._adb("shell", "dumpsys media.camera"), model.strip())
            if not found:
                self.sent.discard(self.serial)
                raise CameraError(tr("The phone did not report any camera this app can use."))
        devices.store(self.serial, system, found)
        self.known[self.serial] = found
        return found

    def start(self, codec, options):
        """Start the server on the phone, without opening the camera yet."""
        scid = f"{random.getrandbits(31):08x}"
        self.port = int(self._adb("forward", "tcp:0", f"localabstract:scrcpy_{scid}").strip())
        command = self._command(
            scid=scid, log_level="info", tunnel_forward="true", audio="false", control="true",
            clipboard_autosync="false", power_on="false", cleanup="false", raw_stream="true",
            send_dummy_byte="true", video_codec=codec, **options)
        self.proc = subprocess.Popen(
            [self.adb, "-s", self.serial, "shell", command], stdin=subprocess.DEVNULL,
            stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
            encoding="utf-8", errors="replace", creationflags=NO_WINDOW)
        threading.Thread(target=self._read_log, daemon=True).start()

    def _find_usb(self):
        output = _run_adb(self.adb, "devices", "-l").stdout
        lines = [l.split() for l in output.splitlines()[1:] if l.strip()]
        # phones on Wi-Fi are listed as ip:port or adb-...._adb-tls-connect
        cable = [l for l in lines if len(l) > 1 and ":" not in l[0] and "_adb-tls" not in l[0]]
        for l in cable:
            if l[1] == "device":
                return l[0]
        if any(l[1] == "unauthorized" for l in cable):
            raise CameraError(tr("Unlock the phone and tap Allow on the USB debugging prompt."), "authorize")
        if any(l[1] == "no" for l in cable):  # "no permissions", only on Linux
            raise CameraError(tr("Linux blocked access to the phone. Install the Android udev rules, as the README "
                                 "explains, and reconnect the cable."))
        raise CameraError(tr("No phone found on the USB cable."), "usb")

    def _find_wifi(self, address):
        try:
            output = _run_adb(self.adb, "connect", address, timeout=8).stdout
            state = _run_adb(self.adb, "-s", address, "get-state", timeout=5)
        except subprocess.TimeoutExpired:
            output, state = "", None
        if state and state.returncode == 0 and state.stdout.strip() == "device":
            return address
        if "authenticate" in output or (state and "unauthorized" in state.stderr):
            raise CameraError(tr("Unlock the phone and tap Allow on the debugging prompt."), "authorize")
        raise CameraError(tr("Phone not found at {address}.").format(address=address), "wifi")

    def _adb(self, *args):
        r = _run_adb(self.adb, "-s", self.serial, *args)
        if r.returncode:
            raise CameraError(tr("adb failed: {error}").format(error=(r.stderr or r.stdout).strip()[:150]))
        return r.stdout

    def _read_log(self):
        for line in self.proc.stdout:
            self.log.append(line.rstrip())
            del self.log[:-60]

    def prepare(self, stopping):
        """Connect the video socket. adb accepts the connection before the server exists,
        so keep trying until the byte that confirms the link arrives."""
        deadline = time.monotonic() + 12
        while time.monotonic() < deadline and not stopping.is_set():
            if self.proc.poll() is not None:
                break
            s = None
            try:
                s = socket.create_connection(("127.0.0.1", self.port), timeout=2)
                if s.recv(1):
                    self.sock = s
                    return
            except OSError:
                pass
            if s:
                s.close()
            time.sleep(0.05)
        if not stopping.is_set():
            raise self.error()

    def open_camera(self):
        """Connect the control socket, which lets the server open the camera."""
        self.control = socket.create_connection(("127.0.0.1", self.port), timeout=2)
        self.control.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
        self.sock.settimeout(8)

    def set_torch(self, on):
        self.control.sendall(bytes([18, on]))

    def change_zoom(self, steps):
        self.control.sendall(bytes([19 if steps > 0 else 20]) * abs(steps))

    def error(self):
        time.sleep(0.3)  # let the rest of the log arrive
        self.sent.discard(self.serial)  # push the server again on the next try
        text = "\n".join(self.log)
        if "CAMERA_IN_USE" in text or "Higher-priority" in text or "Camera error" in text:
            return CameraError(tr("The camera is in use. Close scrcpy, DroidCam or Phone Link."))
        errors = [l for l in self.log if "ERROR" in l]
        return CameraError(errors[0][:160] if errors else tr("The phone stream stopped."))

    def interrupt(self):
        """Unblock a read in progress, from another thread."""
        if self.sock:
            try:
                self.sock.shutdown(socket.SHUT_RDWR)
            except OSError:
                pass

    def close(self):
        for s in (self.sock, self.control):
            if s:
                s.close()
        if self.proc and self.proc.poll() is None:
            try:
                self.proc.wait(1.5)
            except subprocess.TimeoutExpired:
                self.proc.terminate()
        if self.port:
            subprocess.run([self.adb, "-s", self.serial, "forward", "--remove", f"tcp:{self.port}"],
                           capture_output=True, creationflags=NO_WINDOW)


# ---------------------------------------------------------------- webcam

class Webcam:
    """Virtual webcam that stays on air while the phone camera is switched."""

    def __init__(self):
        self.state = "off"  # off | active | busy | missing | failed
        self.on = False
        self.name = ""  # how other apps list it; only on Linux, where it varies
        self._cam = self._last = None
        self._sent_at = self._retry_at = 0.0
        self._lock = threading.Lock()
        self._stopping = threading.Event()
        threading.Thread(target=self._repeat, daemon=True).start()

    def switch(self, on):
        with self._lock:
            self.on, self._retry_at = on, 0.0
            if not on:
                self._release()

    def send(self, img):
        with self._lock:
            self._last = img
            self._send(img)

    def pause(self):
        """Camera is off: release the webcam until another image arrives."""
        with self._lock:
            self._release()

    def close(self):
        self._stopping.set()
        self.switch(False)

    def _send(self, img):
        """Take a BGR or an NV12 image."""
        now = time.monotonic()
        if not self.on:
            return
        width, height = image_size(img)
        if self._cam and (self._cam.width, self._cam.height) != (width, height):
            self._cam.close()
            self._cam = None
        if not self._cam and now < self._retry_at:
            return
        try:
            if not self._cam:
                self._cam = VirtualWebcam(width, height)
                self.name = getattr(self._cam, "name", "")
            self._cam.send(img)
        except (Busy, NotInstalled, OSError) as e:
            if self._cam:
                self._cam.close()
                self._cam = None
            self.state = {Busy: "busy", NotInstalled: "missing"}.get(type(e), "failed")
            self._retry_at = now + 1
            return
        self.state = "active"
        self._sent_at = now

    def _repeat(self):
        """Send the last frame again when the camera is slow, so the call does not drop."""
        while not self._stopping.wait(0.1):
            with self._lock:
                if self._cam and self._last is not None and time.monotonic() - self._sent_at > 0.15:
                    self._send(self._last)

    def _release(self):
        if self._cam:
            self._cam.close()
        self._cam = self._last = None
        self.state = "off"


# ---------------------------------------------------------------- output

FULL = (1 << 16, 1 << 16)


class Output:
    """Apply effects and border and deliver the image. Lives as long as the app is open.

    Finding the face is a step of its own: it works on the next frame while this one is drawn.
    """

    def __init__(self, webcam):
        self.webcam = webcam
        self.errors = {}  # shader errors, by file
        self.recorder = None  # receives the finished images while recording
        self.views = {"video": FULL}  # who shows the image: the size available to each one
        self.photo = None  # the last one asked for with ask_photo(), until someone takes it
        self._photo_until = 0.0  # when the request for a photo expires, if the camera stops
        self.workload = Workload()
        self._gpu = effects.Renderer()
        self._pending, self._arrived, self._stopping = None, threading.Event(), False
        self._ready, self._ready_arrived = None, threading.Event()
        self._threads = [threading.Thread(target=t, daemon=True) for t in (self._run, self._find_faces)]
        for t in self._threads:
            t.start()

    def ask_photo(self):
        self.photo, self._photo_until = None, time.monotonic() + 3

    def _wants(self):
        return effects.Wants(self.webcam.on or bool(self.recorder), dict(self.views),
                             time.monotonic() < self._photo_until)

    def send(self, engine, picture, cfg):
        if not self.workload.arrived():
            return
        self._pending = engine, picture, cfg  # only the latest: avoids building up delay
        self._arrived.set()

    def close(self):
        self._stopping = True
        self._arrived.set()
        self._ready_arrived.set()
        for t in self._threads:
            t.join(3)

    def _find_faces(self):
        while True:
            self._arrived.wait()
            self._arrived.clear()
            if self._stopping:
                break
            engine, picture, cfg = self._pending
            if engine.stopping.is_set():
                continue
            light, start = self.workload.level > 0, time.perf_counter()
            self._gpu.search_size = effects.LIGHT_SEARCH_SIZE if light else effects.SEARCH_SIZE
            self._gpu.hair.pace = hair.PACE["light" if light else cfg["hair_search"]]
            try:
                face = self._gpu.look_for_face(picture, cfg["effects"]) if self._wants().anything else (None, {})
            except Exception as e:
                self._gpu.face.error = str(e) or type(e).__name__
                face = None, {}
            self.workload.searched(time.perf_counter() - start)
            self._ready = engine, picture, cfg, face
            self._ready_arrived.set()

    def _run(self):
        gpu, painter = self._gpu, border.BorderPainter()
        gpu.prepare()
        while True:
            self._ready_arrived.wait()
            self._ready_arrived.clear()
            if self._stopping:
                break
            engine, picture, cfg, face = self._ready
            if engine.stopping.is_set():
                continue
            wants, start = self._wants(), time.perf_counter()
            done = gpu.draw(picture, cfg, face, painter, wants)
            self.errors = gpu.errors
            if not engine.stopping.is_set():
                if done.video is not None:
                    self.webcam.send(done.video)
                    if recorder := self.recorder:
                        recorder.send(done.video)
                engine.deliver(done.views, picture.size)
                if wants.photo:
                    self.photo, self._photo_until = done.photo, 0.0
            self.workload.drawn(time.perf_counter() - start)
            self.workload.review(cfg["light_mode"])
        gpu.close()


# ---------------------------------------------------------------- engine

class Engine:
    """Run the capture in a thread and keep the last finished images.

    Camera, quality and fps apply on opening; the rest changes live through update().
    The previous engine is only stopped when this one is ready to open the camera.
    """

    def __init__(self, cfg, target, previous=None, options=None):
        self.cfg, self.adjustment = dict(cfg), build_adjustment(cfg)
        self.target, self.previous, self.options = target, previous, options
        self.stopping = threading.Event()
        self.views, self.number = {}, 0  # finished images, by who shows them
        self.raw, self.arrived, self.adjust_error = None, threading.Event(), None
        self.source = None  # size before the crop
        self.keep_whole, self.whole = False, None  # the image before the crop, while it is being chosen
        self.error, self.error_kind, self.output, self.fps = None, "", None, 0
        self.count, self.started = 0, time.monotonic()
        self.interval = self.tolerance = self.due = 0.0  # seconds; see _set_pace()
        self.phone = self.device = self.camera = self.adjuster = None  # phone: or PcCamera
        self.thread = threading.Thread(target=self._run, daemon=True)
        self.thread.start()

    def update(self, cfg):
        self.adjustment = build_adjustment(cfg)
        self.cfg = dict(cfg)

    @property
    def frame(self):
        """The finished image, in the size of the main window."""
        return self.views.get("video")

    def deliver(self, views, size):
        """Receive the finished images back, effects included."""
        self.views, self.output = views, size
        self.number += 1
        self.count += 1
        now = time.monotonic()
        if now - self.started >= 1:
            self.fps = round(self.count / (now - self.started))
            self.count, self.started = 0, now

    def stop(self):
        self.stopping.set()
        self.arrived.set()
        if self.phone:
            self.phone.interrupt()
        if self.previous:
            self.previous.stop()

    def wait(self, timeout=10):
        self.thread.join(timeout)
        if self.previous:
            self.previous.wait(timeout)

    def _stop_previous(self):
        if self.previous:
            self.previous.stop()
            self.previous.wait()
            self.previous = None

    def _start_adjusting(self, source):
        self.adjuster = threading.Thread(target=self._adjust_loop, args=(source,), daemon=True)
        self.adjuster.start()

    def _received(self, frames):
        if self.adjust_error:
            raise self.adjust_error
        if frames and self._on_time():
            self.raw = frames[-1]  # only the latest: avoids building up delay
            self.arrived.set()

    def _set_pace(self, wanted, opened):
        """Drop frames when the camera has no mode as slow as the wanted fps."""
        self.interval = 1 / wanted if opened > wanted else 0.0
        self.tolerance = 0.5 / opened  # the frame closest to each moment

    def _on_time(self):
        now = time.monotonic()
        if now < self.due - self.tolerance:
            return False
        self.due = max(self.due, now - self.interval) + self.interval if self.interval else 0.0
        return True

    def _capture_from(self, source):
        self.phone = source
        device = source.detect(self.cfg["camera"])
        describe = getattr(source, "describe", None)
        if self.stopping.is_set():
            return
        cfg = devices.adapt(self.cfg, device)
        self.camera = device.camera(cfg["camera"])
        self.device = device
        self.torch = cfg["torch"] and self.camera.torch
        self._stop_previous()  # two programs, or engines, cannot open the same camera
        size = self.camera.qualities()[cfg["quality"]][:2]
        self._set_pace(int(cfg["fps"]), source.open(self.camera, size, int(cfg["fps"])) or int(cfg["fps"]))
        self._start_adjusting(source)
        while not self.stopping.is_set():
            self._received(source.read())
            if describe and (now := describe()) != self.device:
                self.camera = now.camera(self.camera.id)
                self.device = now

    def _capture_phone(self):
        wifi = self.cfg["wifi"] if self.cfg["connection"] == "wifi" else ""
        phone = self.phone = Phone(wifi)
        device = phone.detect()
        cfg = devices.adapt(self.cfg, device)
        self.camera = device.camera(cfg["camera"])
        self.device = device  # the interface adapts its settings when it sees this
        width, height, bitrate = self.camera.qualities()[cfg["quality"]]
        if wifi:
            bitrate = min(bitrate, self.cfg["wifi_mbps"] * 1_000_000)
        self.torch = cfg["torch"] and self.camera.torch
        self.zoom = cfg["zoom"]
        fps = self.camera.opening_fps(cfg["fps"])
        self._set_pace(int(cfg["fps"]), int(fps))
        phone.start(device.codec, self.options or dict(
            video_source="camera", camera_id=self.camera.id,
            camera_size=f"{width}x{height}", video_bit_rate=bitrate,
            **({"camera_fps": fps} if self.camera.fps else {}),
            camera_torch=str(self.torch).lower(),
            camera_zoom=f"{devices.ZOOM_STEP ** self.zoom:.4f}"))
        phone.prepare(self.stopping)
        if self.stopping.is_set():
            return
        self._stop_previous()
        phone.open_camera()
        dec = Decoder(device.codec)
        self._start_adjusting(phone)
        while not self.stopping.is_set():
            data = phone.sock.recv(1 << 20)
            if not data:
                if self.stopping.is_set():
                    break
                raise phone.error()
            self._received(dec.feed(data))

    def _run(self):
        try:
            if self.cfg["connection"] == "pc" and not self.options:
                self._capture_from(PcCamera())
            elif self.cfg["connection"] == "browser" and not self.options:
                self._capture_from(BrowserCamera(self.cfg["wifi_mbps"], self.cfg["torch"]))
            else:
                self._capture_phone()
        except Exception as e:
            if not self.stopping.is_set():
                self.error_kind = getattr(e, "kind", "")
                if isinstance(e, TimeoutError):
                    self.error = tr("The phone stopped sending images.")
                else:
                    self.error = (str(e) if isinstance(e, CameraError)
                                  else tr("Unexpected error: {error}").format(error=e))
        finally:
            if self.error:
                self._stop_previous()
            self.stopping.set()
            self.arrived.set()
            if self.adjuster:
                self.adjuster.join(3)
            if self.phone:
                self.phone.close()

    def _control_camera(self, phone, cfg):
        """Send zoom and flashlight to the camera. Only works after the first frame."""
        if self.options:
            return
        torch = cfg["torch"] and self.camera.torch
        if torch != self.torch:
            phone.set_torch(torch)
            self.torch = torch
        if self.camera.on_pc:
            return
        missing = min(max(cfg["zoom"], self.camera.zoom_min), self.camera.zoom_max) - self.zoom
        if missing:
            steps = max(-3, min(3, missing))  # a few per frame: the zoom glides
            phone.change_zoom(steps)
            self.zoom += steps

    def _adjust_loop(self, phone):
        """Send the frames to the output in parallel with decoding."""
        try:
            while True:
                self.arrived.wait()
                self.arrived.clear()
                if self.stopping.is_set():
                    return
                frame, cfg = self.raw, self.cfg
                self.source = output_size(frame.width, frame.height, cfg["rotation"])
                zoom = devices.ZOOM_STEP ** max(cfg["zoom"], 0) if self.camera.on_pc else 1.0
                # the crop comes before the effects and the border, so they fit it
                picture = Picture(frame, cfg, self.adjustment, crop_box(*self.source, cfg), zoom)
                self.whole = picture.bgr(720, whole=True) if self.keep_whole else None
                self.target.send(self, picture, cfg)
                self._control_camera(phone, cfg)
        except Exception as e:
            self.adjust_error = e
