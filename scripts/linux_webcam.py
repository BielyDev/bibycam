# SPDX-License-Identifier: GPL-3.0-or-later
"""Send images to a virtual webcam created by the v4l2loopback module.

Tells the module the size of the image and then writes each frame to its /dev/video file.
"""
import ctypes
import errno
import fcntl
import os
from pathlib import Path

import cv2
import numpy as np

from webcam_errors import Busy, NotInstalled

DEVICES = Path("/sys/devices/virtual/video4linux")  # only the ones that are not real hardware
DRIVER = b"v4l2 loopback"
QUERY_CAPABILITIES, SET_FORMAT = 0x80685600, 0xC0D05605  # VIDIOC_QUERYCAP and VIDIOC_S_FMT
START = 0x40045612  # VIDIOC_STREAMON
VIDEO_OUTPUT = 2  # V4L2_BUF_TYPE_VIDEO_OUTPUT
YUYV = int.from_bytes(b"YUYV", "little")  # the format most programs accept
PROGRESSIVE, BT601 = 1, 1  # V4L2_FIELD_NONE and V4L2_COLORSPACE_SMPTE170M


class Capability(ctypes.Structure):
    _fields_ = [("driver", ctypes.c_char * 16), ("card", ctypes.c_char * 32), ("bus", ctypes.c_char * 32),
                ("version", ctypes.c_uint32), ("capabilities", ctypes.c_uint32),
                ("device_caps", ctypes.c_uint32), ("reserved", ctypes.c_uint32 * 3)]


class PixelFormat(ctypes.Structure):
    _fields_ = [(name, ctypes.c_uint32) for name in (
        "width", "height", "pixelformat", "field", "bytesperline", "sizeimage", "colorspace", "priv", "flags",
        "ycbcr_enc", "quantization", "xfer_func")]


class _Union(ctypes.Union):
    # the pointer is not used, but the original has one, which changes the alignment
    _fields_ = [("pix", PixelFormat), ("raw", ctypes.c_uint8 * 200), ("pointer", ctypes.c_void_p)]


class Format(ctypes.Structure):
    _fields_ = [("type", ctypes.c_uint32), ("fmt", _Union)]


def find_devices():
    """(path, name) of each virtual camera, with the one meant for this app first."""
    found = []
    for folder in DEVICES.glob("video*"):
        try:
            name = (folder / "name").read_text("utf-8", "replace").strip()
        except OSError:
            continue
        found.append((f"/dev/{folder.name}", name))
    return sorted(found, key=lambda d: ("bibycam" not in d[1].lower(), len(d[0]), d[0]))


class LinuxWebcam:
    def __init__(self, width, height):
        if width % 2 or height % 2:
            raise ValueError("width and height must be even")
        self.width, self.height = width, height
        self._file = None
        problem = NotInstalled()
        for path, name in find_devices():
            try:
                self._open(path)
                self.name = name
                return
            except NotInstalled:
                self.close()
            except (Busy, OSError) as e:
                self.close()
                problem = e
        raise problem

    def _open(self, path):
        self._file = os.open(path, os.O_RDWR)
        capability = Capability()
        fcntl.ioctl(self._file, QUERY_CAPABILITIES, capability)
        if capability.driver != DRIVER:
            raise NotInstalled
        wanted = Format(type=VIDEO_OUTPUT)
        pix = wanted.fmt.pix
        pix.width, pix.height, pix.pixelformat, pix.field = self.width, self.height, YUYV, PROGRESSIVE
        pix.bytesperline, pix.sizeimage, pix.colorspace = self.width * 2, self.width * self.height * 2, BT601
        try:
            fcntl.ioctl(self._file, SET_FORMAT, wanted)
        except OSError as e:
            if e.errno in (errno.EBUSY, errno.EINVAL):  # with exclusive_caps, EINVAL while another one sends
                raise Busy from None
            raise
        if (pix.width, pix.height, pix.pixelformat) != (self.width, self.height, YUYV):
            raise Busy  # a program that is watching keeps the previous size
        try:
            # without this, v4l2loopback 0.12 stays busy after the webcam is closed
            fcntl.ioctl(self._file, START, ctypes.c_int(VIDEO_OUTPUT))
        except OSError:
            pass  # newer versions start by themselves on the first write

    def send(self, img):
        """Take a BGR or NV12 image of the agreed size."""
        if img.ndim == 2:  # the colors of each row of NV12 are used in two rows
            img = cv2.merge([img[:self.height], np.repeat(img[self.height:], 2, axis=0)])
        else:
            img = cv2.cvtColor(img, cv2.COLOR_BGR2YUV_YUY2)
        data = memoryview(np.ascontiguousarray(img)).cast("B")
        try:
            os.write(self._file, data)
        except OSError as e:
            if e.errno == errno.EBUSY:
                raise Busy from None
            if e.errno != errno.EAGAIN:  # otherwise only this frame is lost
                raise

    def close(self):
        if self._file is not None:
            os.close(self._file)
            self._file = None
