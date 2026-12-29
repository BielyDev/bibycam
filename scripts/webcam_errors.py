# SPDX-License-Identifier: GPL-3.0-or-later
"""Problems shared by the virtual webcams of each system."""


class Busy(Exception):
    """Another program, such as OBS itself, is using the virtual webcam."""


class NotInstalled(Exception):
    """What creates the virtual webcam is missing: OBS on Windows, v4l2loopback on Linux."""


def image_size(img):
    """(width, height) of a BGR image, or of an NV12 one, which has the colors in extra rows."""
    return (img.shape[1], img.shape[0] * 2 // 3) if img.ndim == 2 else (img.shape[1], img.shape[0])
