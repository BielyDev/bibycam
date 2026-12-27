# SPDX-License-Identifier: GPL-3.0-or-later
"""Send images to the "OBS Virtual Camera".

The filter installed by OBS reads frames from shared memory with this layout:
a header and three NV12 frames, each preceded by 32 bytes holding the timestamp.
"""
import ctypes
import time
import winreg
from ctypes import wintypes

import cv2
import numpy as np

NAME = "OBSVirtualCamVideo"
FILTER_KEY = r"CLSID\{A3FCE0F5-3493-419F-958A-ABA1250EC20B}"
STARTING, READY, STOPPING = 1, 2, 3
_FRAME_HEADER = 32
_READ, _ALL_ACCESS, _READ_WRITE, _ALREADY_EXISTS = 0x4, 0xF001F, 0x4, 183

_k32 = ctypes.WinDLL("kernel32", use_last_error=True)
_k32.OpenFileMappingW.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.LPCWSTR]
_k32.OpenFileMappingW.restype = wintypes.HANDLE
_k32.CreateFileMappingW.argtypes = (
    [wintypes.HANDLE, ctypes.c_void_p] + [wintypes.DWORD] * 3 + [wintypes.LPCWSTR])
_k32.CreateFileMappingW.restype = wintypes.HANDLE
_k32.MapViewOfFile.argtypes = [wintypes.HANDLE] + [wintypes.DWORD] * 3 + [ctypes.c_size_t]
_k32.MapViewOfFile.restype = ctypes.c_void_p
_k32.UnmapViewOfFile.argtypes = [ctypes.c_void_p]
_k32.CloseHandle.argtypes = [wintypes.HANDLE]


class Header(ctypes.Structure):
    _fields_ = [("write_index", ctypes.c_uint32), ("read_index", ctypes.c_uint32), ("state", ctypes.c_uint32),
                ("offsets", ctypes.c_uint32 * 3), ("kind", ctypes.c_uint32),
                ("width", ctypes.c_uint32), ("height", ctypes.c_uint32),
                ("interval", ctypes.c_uint64), ("reserved", ctypes.c_uint32 * 8)]


class Busy(Exception):
    """Another program, such as OBS itself, is using the virtual webcam."""


class NotInstalled(Exception):
    """OBS is not installed."""


def is_installed():
    try:
        winreg.CloseKey(winreg.OpenKey(winreg.HKEY_CLASSES_ROOT, FILTER_KEY, 0,
                                       winreg.KEY_READ | winreg.KEY_WOW64_64KEY))
        return True
    except OSError:
        return False


class ObsWebcam:
    def __init__(self, width, height, fps=30, name=NAME):
        if width % 2 or height % 2:
            raise ValueError("width and height must be even")
        if not is_installed():
            raise NotInstalled
        self.width, self.height = width, height
        block = _FRAME_HEADER + width * height * 3 // 2
        total, offsets = (ctypes.sizeof(Header) + 31) & ~31, []
        for _ in range(3):
            offsets.append(total)
            total = (total + block + 31) & ~31

        existing = _k32.OpenFileMappingW(_READ, False, name)
        if existing:
            _k32.CloseHandle(existing)
            raise Busy
        self._handle = _k32.CreateFileMappingW(wintypes.HANDLE(-1), None, _READ_WRITE, 0, total, name)
        error = ctypes.get_last_error()
        if not self._handle:
            raise OSError(error, "could not create the virtual webcam")
        if error == _ALREADY_EXISTS:  # another program created it at the same moment
            _k32.CloseHandle(self._handle)
            raise Busy
        self._base = _k32.MapViewOfFile(self._handle, _ALL_ACCESS, 0, 0, 0)
        if not self._base:
            _k32.CloseHandle(self._handle)
            raise OSError(ctypes.get_last_error(), "could not open the virtual webcam")

        self._header = Header.from_address(self._base)
        self._header.width, self._header.height = width, height
        self._header.interval = 10_000_000 // fps  # in units of 100 ns
        self._header.offsets[:] = offsets
        self._header.state = STARTING
        self._i420 = np.empty((height * 3 // 2, width), np.uint8)

    def send(self, bgr):
        """Take a BGR image of the agreed size."""
        width, height = self.width, self.height
        i420 = cv2.cvtColor(bgr, cv2.COLOR_BGR2YUV_I420, dst=self._i420).reshape(-1)
        y, quarter = width * height, width * height // 4
        next_index = (self._header.write_index + 1) & 0xFFFFFFFF
        self._header.write_index = next_index
        slot = self._base + self._header.offsets[next_index % 3]
        ctypes.c_uint64.from_address(slot).value = time.perf_counter_ns()
        target = np.ctypeslib.as_array((ctypes.c_uint8 * (y * 3 // 2)).from_address(slot + _FRAME_HEADER))
        target[:y] = i420[:y]
        middle = height // 2, width // 2  # interleave the two color planes
        cv2.merge([i420[y:y + quarter].reshape(middle), i420[y + quarter:].reshape(middle)],
                  target[y:].reshape(*middle, 2))
        self._header.read_index = next_index
        self._header.state = READY

    def close(self):
        if self._base:
            self._header.state = STOPPING
            self._header = None
            _k32.UnmapViewOfFile(self._base)
            _k32.CloseHandle(self._handle)
            self._base = None
