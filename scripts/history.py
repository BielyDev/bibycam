# SPDX-License-Identifier: GPL-3.0-or-later
"""Undo and redo for everything a profile keeps, including which profile is selected."""
import time

import border
import effects
from capture import ADJUSTMENTS, PROFILE_KEYS, look

KEYS = ("profile", *PROFILE_KEYS)
LIMIT = 100
PAUSE = 0.8  # seconds without changes that end a step
# controls that change many times in one gesture
GRADUAL = {"zoom", *ADJUSTMENTS, *(k for k, v in border.DEFAULTS.items() if type(v) is float or "color" in k),
           "border_background"}


def state(cfg):
    return {"profile": cfg["profile"], **look(cfg)}


def _changed(old, new):
    return {k for k in {**old, **new} if old.get(k) != new.get(k)}


def _gesture(old, new):
    """What a gradual change acts on, or None if the change is a step of its own."""
    keys = [k for k in KEYS if old[k] != new[k]]
    if len(keys) != 1:
        return None
    if keys[0] in GRADUAL:
        return keys[0]
    if keys[0] == "border_values":
        names = _changed(old["border_values"], new["border_values"])
        return ("border", *names) if len(names) == 1 else None
    if keys[0] == "effects" and len(old["effects"]) == len(new["effects"]):
        different = [(i, a, b) for i, (a, b) in enumerate(zip(old["effects"], new["effects"])) if a != b]
        if len(different) == 1:
            i, a, b = different[0]
            if {**a, "values": 0} == {**b, "values": 0}:
                names = _changed(a["values"], b["values"])
                return ("effect", i, a["file"], *names) if len(names) == 1 else None
    return None


class History:
    def __init__(self):
        self.before, self.after = [], []  # states to go back and forward to
        self._last, self._time = None, 0.0

    def record(self, old, new, press=0, held=False):
        """Remember a change. One press of the mouse, or one color being picked (`held`), is a single step."""
        old, new = state(old), state(new)
        if old == new:
            return
        gesture, now = _gesture(old, new), time.monotonic()
        gesture = gesture and (press, gesture)
        if not (gesture and gesture == self._last and self.before and (held or now - self._time < PAUSE)):
            self.before = [*self.before, old][-LIMIT:]
        elif self.before[-1] == new:  # back where it started, such as a canceled color
            self.before.pop()
            gesture = None
        self.after = []
        self._last, self._time = gesture, now

    def step(self, cfg, back):
        """The state to go to, or None at the end."""
        source, target = (self.before, self.after) if back else (self.after, self.before)
        self._last, now = None, state(cfg)
        while source:
            found = source.pop()
            if found != now:
                target.append(now)
                return found
        return None

    def profiles_changed(self, names, renamed=None):
        """Forget the states of deleted profiles and follow the renamed one."""
        old, new = renamed or (None, None)
        for name in ("before", "after"):
            states = [{**s, "profile": new} if old and s["profile"] == old else s for s in getattr(self, name)]
            setattr(self, name, [s for s in states if not s["profile"] or s["profile"] in names])
        self._last = None


def tab(old, new):
    """The tab of the side panel that shows the change, or None."""
    keys = {k for k in KEYS if old[k] != new[k]}
    if "profile" in keys:
        return None
    return ("effects" if "effects" in keys else "border" if keys & set(border.DEFAULTS) else
            "image" if keys & {*ADJUSTMENTS, "quality", "fps"} else None)
