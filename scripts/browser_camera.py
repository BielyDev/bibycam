# SPDX-License-Identifier: GPL-3.0-or-later
"""The camera of a phone, through a page opened in its browser: nothing to install, on Android or iPhone.

This computer serves the page on the local network. The page compresses the video by itself and sends
it by WebSocket or, if the browser refuses that, by normal requests. The server only exists while this
connection is in use, and only answers to the address in the QR code, which changes every time the app
opens.

Each message of the page starts with one byte: 0 is JSON; 1 (whole image) and 2 (only what changed)
are video, followed by the number of the settings it was made with. The server only writes in reply to
a message, because one TLS connection cannot be used by two threads at once.
"""
import base64
import hashlib
import json
import queue
import secrets
import socket
import ssl
import struct
import threading
import time
from urllib.parse import urlsplit

import av
import numpy as np

import certificate
import paths
from device import FPS_MAX, QUALITIES, ZOOM_MAX, Camera, CameraError, Device
from i18n import tr

PAGE = paths.APP / "web" / "phone.html"
CERTIFICATE = paths.USER / "browser.pem"
PORT = 48765  # or any other, if it is taken
LARGEST = 16 << 20  # bytes of one message
SILENCE = 6.0  # seconds without messages: the phone is gone
CODECS = {"avc1": "h264", "vp8": "vp8", "vp09": "vp9"}
SIDES = {"back": "Rear", "front": "Front"}


def local_address():
    """The address of this computer in the network. Sends nothing: only asks which way it would go."""
    with socket.socket(socket.AF_INET, socket.SOCK_DGRAM) as s:
        try:
            s.connect(("192.0.2.1", 9))
            return s.getsockname()[0]
        except OSError:
            raise CameraError(tr("This computer is not connected to a network."), "browser") from None


class Client:
    """One page. Its messages arrive in the thread of the connection."""

    def __init__(self):
        self.info = None  # what the page told about its camera
        self.closed = self.paused = False
        self.switch = ""  # side chosen in the page, until the interface takes it
        self.video = queue.Queue(60)  # (number of the settings, whole image, data)
        self.seen = time.monotonic()
        self._orders = queue.SimpleQueue()

    def order(self, **what):
        self._orders.put(what)

    def orders(self):
        found = []
        while not self._orders.empty():
            found.append(self._orders.get())
        return found

    def receive(self, data):
        self.seen = time.monotonic()
        if not data:
            return
        if data[0] == 0:
            message = json.loads(bytes(data[1:]))
            if message.get("type") == "hello":
                self.info = _check(message)
            elif message.get("type") == "switch" and message.get("side") in SIDES:
                self.switch = message["side"]
            self.paused = bool(message.get("paused"))
        elif data[0] in (1, 2) and len(data) > 2:
            try:
                self.video.put_nowait((data[1], data[0] == 1, bytes(data[2:])))
            except queue.Full:  # the computer stopped for a while: start again from a whole image
                while not self.video.empty():
                    self.video.get_nowait()
                self.order(type="key")

    @property
    def gone(self):
        return self.closed or time.monotonic() - self.seen > SILENCE


def _check(message):
    """Only what is expected, because it comes from the network."""
    def number(name, low, high, default):
        value = message.get(name)
        return min(max(int(value), low), high) if type(value) in (int, float) and value == value else default
    side = message.get("side")
    return {"side": side if side in SIDES else "back", "width": number("width", 320, 8192, 1920),
            "height": number("height", 240, 8192, 1080), "fps": number("fps", 5, FPS_MAX, 30),
            "torch": message.get("torch") is True}


class Server:
    def __init__(self):
        self.token = secrets.token_urlsafe(9)
        self.address = ""  # of the page
        self._port = PORT  # the last one used, so an open page finds its way back
        self.client = None  # the last page that connected
        self.limits = {}  # side -> what the page told about it
        self._users = 0
        self._lock = threading.Lock()
        self._socket = None
        self._posting = {}  # pages that use normal requests
        self._slots = threading.BoundedSemaphore(16)

    def enter(self):
        with self._lock:
            if not self._users:
                self._open()
            self._users += 1

    def leave(self):
        with self._lock:
            self._users -= 1
            if not self._users:
                self._socket.close()
                self._socket = None
                for client in {self.client, *self._posting.values()} - {None}:
                    client.closed = True
                self.client, self._posting = None, {}

    def _open(self):
        ip = local_address()
        self._context = certificate.context(CERTIFICATE, ip)
        for port in (self._port, 0):
            s = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            try:
                if hasattr(socket, "SO_EXCLUSIVEADDRUSE"):
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_EXCLUSIVEADDRUSE, 1)
                else:
                    s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
                s.bind((ip, port))
                s.listen(8)
                break
            except OSError:
                s.close()
                if not port:
                    raise CameraError(tr("Could not open the page for the phone."), "browser") from None
        self._socket = s
        self._port = s.getsockname()[1]
        self.address = f"https://{ip}:{self._port}/{self.token}"
        threading.Thread(target=self._accept, args=(s,), daemon=True).start()

    def _accept(self, listener):
        while True:
            try:
                s, _ = listener.accept()
            except OSError:
                return  # closed
            if self._slots.acquire(blocking=False):
                threading.Thread(target=self._serve, args=(s, listener), daemon=True).start()
            else:
                s.close()

    def _serve(self, raw, listener):
        try:
            raw.settimeout(SILENCE)
            raw.setsockopt(socket.IPPROTO_TCP, socket.TCP_NODELAY, 1)
            with self._context.wrap_socket(raw, server_side=True) as s, s.makefile("rb") as reader:
                while self._answer(s, reader, listener):
                    pass
        except (OSError, ValueError, EOFError, struct.error):
            pass  # the phone left, or it is not a page of ours
        finally:
            raw.close()
            self._slots.release()

    def _answer(self, s, reader, listener):
        """Answer one request. Returns whether the connection continues."""
        first = reader.readline(4096).decode("latin-1").split()
        if len(first) != 3:
            return False
        headers = {}
        for _ in range(100):
            line = reader.readline(8192).decode("latin-1").strip()
            if not line:
                break
            name, _, value = line.partition(":")
            headers[name.lower()] = value.strip()
        size = int(headers.get("content-length", 0))
        if not 0 <= size <= LARGEST:
            return False
        body = reader.read(size) if size else b""
        if self._socket is not listener:  # the camera was turned off meanwhile
            return False
        method, path = first[0], urlsplit(first[1]).path
        token, _, action = path.strip("/").partition("/")
        if not secrets.compare_digest(token.encode(), self.token.encode()):
            return self._reply(s, "404 Not Found", b"")
        if method == "GET" and not action:
            return self._reply(s, "200 OK", self._page(), "text/html; charset=utf-8")
        if method == "GET" and action == "ws" and "sec-websocket-key" in headers:
            self._web_socket(s, reader, headers["sec-websocket-key"])
            return False
        if method == "POST" and action.startswith("send/") and len(action) < 60:
            return self._reply(s, "200 OK", self._posted(action, body), "application/json")
        return self._reply(s, "404 Not Found", b"")

    @staticmethod
    def _reply(s, status, body, kind="text/plain"):
        s.sendall((f"HTTP/1.1 {status}\r\nContent-Type: {kind}\r\nContent-Length: {len(body)}\r\n"
                   "Cache-Control: no-store\r\nReferrer-Policy: no-referrer\r\nX-Content-Type-Options: nosniff\r\n"
                   "\r\n").encode() + body)
        return True

    @staticmethod
    def _page():
        texts = {
            "intro": tr("Use this phone as the camera of BiByCam."), "start": tr("Start the camera"),
            "switch": tr("Switch camera"), "live": tr("Sending the image to the computer"),
            "waiting": tr("Waiting for BiByCam on the computer..."), "keep": tr(
                "Keep this page open and the screen on."),
            "denied": tr("Allow the camera in the browser to continue."),
            "old": tr("This browser cannot send video. Update it, or use another one."),
            "busy": tr("Could not open the camera. Close other apps that may be using it."),
        }
        data = json.dumps(texts, ensure_ascii=False).replace("<", "\\u003c")
        return PAGE.read_text("utf-8").replace("/*TEXTS*/{}", data).encode()

    def _adopt(self, client):
        """The page that says hello last is the camera."""
        if client.info and self.client is not client:
            old, self.client = self.client, client
            if old:
                old.order(type="replaced")
        if client.info:
            self.limits[client.info["side"]] = client.info

    def _posted(self, page, body):
        """Several messages in one request, each one after its size. The answer has the orders."""
        client = self._posting.get(page)
        if not client or client.closed:
            for old in [k for k, c in self._posting.items() if c.gone]:
                del self._posting[old]
            if len(self._posting) > 8:
                return b"[]"
            client = self._posting[page] = Client()
        at = 0
        while at + 4 <= len(body):
            size, = struct.unpack_from(">I", body, at)
            client.receive(body[at + 4:at + 4 + size])
            at += 4 + size
        self._adopt(client)
        return json.dumps(client.orders()).encode()

    def _web_socket(self, s, reader, key):
        accept = base64.b64encode(hashlib.sha1(
            (key + "258EAFA5-E914-47DA-95CA-C5AB0DC85B11").encode(), usedforsecurity=False).digest()).decode()
        s.sendall(("HTTP/1.1 101 Switching Protocols\r\nUpgrade: websocket\r\nConnection: Upgrade\r\n"
                   f"Sec-WebSocket-Accept: {accept}\r\n\r\n").encode())
        client, message = Client(), b""

        def send(kind, data):
            size = len(data)
            s.sendall((bytes([128 | kind, size]) if size < 126 else struct.pack(">BBH", 128 | kind, 126, size)) + data)
        try:
            while not client.closed:
                first, second = reader.read(2)
                size = second & 127
                if size > 125:
                    size = int.from_bytes(reader.read(2 if size == 126 else 8), "big")
                if size + len(message) > LARGEST or not second & 128:
                    return
                mask, data = reader.read(4), reader.read(size)
                if len(data) < size:
                    return
                full = np.frombuffer(mask * (size // 4 + 1), np.uint8)[:size]
                data = (np.frombuffer(data, np.uint8) ^ full).tobytes()
                kind = first & 15
                if kind == 8:
                    return
                if kind == 9:
                    send(10, data)
                if kind > 2:
                    continue
                message += data
                if first & 128:
                    client.receive(message)
                    message = b""
                    self._adopt(client)
                for order in client.orders():
                    send(1, json.dumps(order).encode())
        finally:
            client.closed = True


server = Server()


class BrowserCamera:
    """The same steps as PcCamera, waiting for the page as long as it takes."""

    numbers = 0  # of the settings sent to the page, from 0 to 255

    def __init__(self, mbps, torch=False):
        self.stopping = threading.Event()
        self.mbps = mbps
        self.torch = torch
        self.waiting = True  # for the page: the interface shows the QR code
        self.inside = False
        self.client = self.decoder = None

    @property
    def address(self):
        return server.address

    def detect(self, _chosen):
        server.enter()
        self.inside = True
        self._wait()
        return self.describe()

    def describe(self):
        """What the page told so far. It can change: a side is only known after it is opened."""
        cameras = []
        info = self.client.info if self.client else {"side": "back", "width": 1920, "height": 1080, "fps": 30,
                                                            "torch": False}
        for side, name in SIDES.items():
            known = server.limits.get(side, info)
            longer, shorter = max(known["width"], known["height"]), min(known["width"], known["height"])
            sizes = tuple(q[:2] for q in QUALITIES.values() if q[0] <= longer and q[1] <= shorter) or ((640, 480),)
            cameras.append(Camera(side, name, sizes, tuple(map(str, range(5, known["fps"] + 1))),
                                  0, ZOOM_MAX, known["torch"] and (side in server.limits or side == info["side"]), True))
        return Device("", "", tuple(cameras))

    def _wait(self):
        """Until there is a page sending its camera."""
        while not self.stopping.is_set():
            client = server.client
            if client and client.info and not client.gone:
                self.client, self.waiting = client, False
                return
            self.waiting = True
            self.stopping.wait(0.1)

    def open(self, camera, size, fps):
        self.settings = camera.id, size, fps
        self._configure()

    def _configure(self):
        side, (width, height), fps = self.settings
        BrowserCamera.numbers = self.number = (BrowserCamera.numbers + 1) % 256
        self.decoder = None
        if self.client:
            bitrate = min(self.mbps * 1_000_000, width * height * fps // 4)
            self.client.order(type="open", number=self.number, side=side, width=width, height=height, fps=fps,
                              bitrate=bitrate, torch=self.torch)

    def set_torch(self, on):
        self.torch = on
        if self.client:
            self.client.order(type="torch", on=on)

    def read(self):
        """The next images. Empty if it was asked to stop, or while the page is not there."""
        if self.stopping.is_set():
            return []
        if server.client is not self.client or self.client.gone:
            self._wait()
            if not self.stopping.is_set():
                self._configure()
            return []
        try:
            number, whole, data = self.client.video.get(timeout=0.25)
        except queue.Empty:
            self.waiting = self.waiting or self.client.paused
            return []
        if number != self.number or not (whole or self.decoder):
            return []
        try:
            if whole and (not self.decoder or self.decoder[0] != data[0]):
                self._start_decoder(data[0])
            frames = self.decoder[1].decode(av.Packet(data[1:]))
        except av.error.InvalidDataError:
            self.client.order(type="key")
            return []
        if frames:
            self.waiting = False
        return frames

    def _start_decoder(self, codec):
        name = tuple(CODECS.values())[min(codec, len(CODECS) - 1)]
        context = av.CodecContext.create(name, "r")
        context.thread_type = "SLICE"  # by frame it would add delay
        self.decoder = codec, context

    def take_switch(self):
        """The side the person chose in the page, once."""
        client = self.client
        if not client or not client.switch:
            return ""
        side, client.switch = client.switch, ""
        return side

    def interrupt(self):
        self.stopping.set()

    def close(self):
        self.stopping.set()
        if self.inside:
            self.inside = False
            server.leave()
