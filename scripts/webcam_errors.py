# SPDX-License-Identifier: GPL-3.0-or-later
"""Problems shared by the virtual webcams of each system."""


class Busy(Exception):
    """Another program, such as OBS itself, is using the virtual webcam."""


class NotInstalled(Exception):
    """What creates the virtual webcam is missing: OBS on Windows, v4l2loopback on Linux."""
