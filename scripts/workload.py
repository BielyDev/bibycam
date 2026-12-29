# SPDX-License-Identifier: GPL-3.0-or-later
"""Measure whether the computer keeps up with the camera, and choose how much work to do.

The models spend several times more processor on many cores to finish only a little sooner, so they
start with one core and only get more if the face search cannot follow the camera.

The light mode is optional. While the computer is overloaded it takes one step at a time: first
faces and hair are looked for with less detail, then only every other frame is used, which looks
better than frames lost at random. It goes back when there is room again.
"""
import os
import time

import cv2

WINDOW = 2.0  # seconds of each measurement
CORES = min(4, os.cpu_count() or 1)
BUSY, FREE = 0.95, 0.6  # part of the time between two frames taken by the slowest step
LOST = 0.15  # part of the frames that may be dropped
LEVELS = 2


class Workload:
    def __init__(self):
        self.level = 0  # of the light mode: 0 is the normal quality
        self.cores = 1
        cv2.setNumThreads(self.cores)
        self._patience = 10.0  # seconds with room before going back one level
        self._free_since = self._raised = None
        self._restart(time.monotonic())

    def _restart(self, now):
        self._start, self._last = now, now
        self._arrived = self._used = self._done = 0
        self._face = self._draw = 0.0

    def arrived(self):
        """A frame came from the camera. Returns whether to use it."""
        now = time.monotonic()
        if now - self._last > 1:  # the camera was stopped
            self._restart(now)
        self._last = now
        self._arrived += 1
        use = self.level < 2 or self._arrived % 2 == 0
        self._used += use
        return use

    def searched(self, seconds):
        self._face += seconds

    def drawn(self, seconds):
        self._draw += seconds
        self._done += 1

    def review(self, light_mode):
        """Decide again at the end of each measurement. Called after each frame is drawn."""
        now = time.monotonic()
        if not light_mode:
            self.level = 0
        if now - self._start < WINDOW or self._done < 5:
            return
        rate = self._arrived / (now - self._start)
        face, draw = self._face / self._done * rate, self._draw / self._done * rate
        lost = 1 - self._done / max(self._used, 1)
        self._restart(now)
        if face > 0.9 and self.cores < CORES:
            self.cores = CORES
            cv2.setNumThreads(self.cores)
        elif face < 0.5 and self.cores > 1:
            self.cores = 1
            cv2.setNumThreads(self.cores)
        elif light_mode:
            self._choose(max(face, draw), lost, now)

    def _choose(self, load, lost, now):
        if load > BUSY and self.level < LEVELS or lost > LOST:
            if self._raised and now - self._raised < 30:  # going back was too soon: wait longer next time
                self._patience = min(self._patience * 2, 120.0)
            self.level = min(self.level + 1, LEVELS)
            self._free_since = None
        elif load > FREE or not self.level:
            self._free_since = None
        elif self._free_since is None:
            self._free_since = now
        elif now - self._free_since >= self._patience:
            self.level -= 1
            self._free_since, self._raised = None, now
