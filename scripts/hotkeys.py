# SPDX-License-Identifier: GPL-3.0-or-later
"""Keyboard shortcuts. On Windows they work with any program in front; on Linux, with this app in front."""
import threading

from PySide6.QtCore import QObject, Qt, Signal
from PySide6.QtGui import QKeySequence, QShortcut

from system import WINDOWS

if WINDOWS:
    import ctypes
    from ctypes import wintypes

ACTIONS = {  # name: label, in the order of the settings
    "camera": "Turn the camera on or off",
    "webcam": "Turn the virtual camera on or off",
    "photo": "Take a photo",
    "record": "Start or stop recording",
    "mirror": "Mirror image",
    "crop": "Next crop",
    "profile": "Next profile",
}
_Key, _Modifier = Qt.Key, Qt.KeyboardModifier
CTRL, ALT, SHIFT = _Modifier.ControlModifier, _Modifier.AltModifier, _Modifier.ShiftModifier
_CODES = {  # Windows codes of the keys that are not letters, numbers or F1 to F24
    _Key.Key_Pause: 0x13, _Key.Key_ScrollLock: 0x91, _Key.Key_Space: 0x20, _Key.Key_PageUp: 0x21,
    _Key.Key_PageDown: 0x22, _Key.Key_End: 0x23, _Key.Key_Home: 0x24, _Key.Key_Left: 0x25, _Key.Key_Up: 0x26,
    _Key.Key_Right: 0x27, _Key.Key_Down: 0x28, _Key.Key_Insert: 0x2D, _Key.Key_Delete: 0x2E,
}
_ALONE = _Key.Key_Pause, _Key.Key_ScrollLock  # nobody types with them
_EDITING = {_Key.Key_A, _Key.Key_C, _Key.Key_V, _Key.Key_X, _Key.Key_Y, _Key.Key_Z}
_NO_REPEAT, _WM_HOTKEY, _WM_QUIT = 0x4000, 0x0312, 0x0012


def _split(text):
    sequence = QKeySequence.fromString(text, QKeySequence.SequenceFormat.PortableText)
    if sequence.count() != 1:
        return None, _Modifier.NoModifier
    return sequence[0].key(), sequence[0].keyboardModifiers()


def _code(key):
    """Windows code of a key, or None if it cannot be a shortcut."""
    if key is None:
        return None
    if _Key.Key_F1.value <= key.value <= _Key.Key_F24.value:
        return 0x70 + key.value - _Key.Key_F1.value
    if _Key.Key_A.value <= key.value <= _Key.Key_Z.value or _Key.Key_0.value <= key.value <= _Key.Key_9.value:
        return key.value
    return _CODES.get(key)


def _down(code):
    return ctypes.windll.user32.GetKeyState(code) < 0


def _alt_gr_types(code):
    """Whether the right Alt writes a character with this key, such as the / of AltGr+Q in some keyboards."""
    user32 = ctypes.windll.user32
    user32.GetKeyboardLayout.restype = ctypes.c_void_p
    layout = ctypes.c_void_p(user32.GetKeyboardLayout(0))
    state, text = (ctypes.c_ubyte * 256)(), ctypes.create_unicode_buffer(8)
    for held in (0x11, 0x12, 0xA2, 0xA5):  # Ctrl, Alt, left Ctrl and right Alt
        state[held] = 0x80
    scan = user32.MapVirtualKeyExW(code, 0, layout)
    return user32.ToUnicodeEx(code, scan, state, text, 8, 4, layout) != 0  # 4: leaves the keyboard as it is


def valid(text):
    """Whether the keys can be reserved without getting in the way of typing, copying and pasting."""
    key, modifiers = _split(text)
    if _code(key) is None or "Num+" in text or modifiers & (_Modifier.MetaModifier | _Modifier.KeypadModifier):
        return False
    if key in _ALONE or _Key.Key_F1.value <= key.value <= _Key.Key_F24.value:
        return not (key == _Key.Key_F4 and modifiers & ALT)  # closes windows
    if modifiers == CTRL and key in _EDITING:
        return False
    return bool(modifiers & (CTRL | ALT))


def from_event(event):
    """Text of the keys being pressed, as in the settings; "" while only Ctrl, Alt or Shift are down."""
    key = Qt.Key(event.key())
    if key in (_Key.Key_Control, _Key.Key_Shift, _Key.Key_Alt, _Key.Key_AltGr, _Key.Key_Meta, _Key.Key_unknown):
        return ""
    native = event.nativeVirtualKey()
    if WINDOWS and (0x30 <= native <= 0x39 or 0x41 <= native <= 0x5A):
        key = Qt.Key(native)  # Shift+1 is still the 1 key
    modifiers = event.modifiers() & (CTRL | ALT | SHIFT | _Modifier.MetaModifier | _Modifier.KeypadModifier)
    if WINDOWS and modifiers & CTRL and modifiers & ALT and _down(0xA5) and not _down(0xA3):
        # many keyboards send the right Alt as Ctrl+Alt
        if (code := _code(key)) is not None and not _alt_gr_types(code):
            modifiers ^= CTRL
    return QKeySequence(event.keyCombination().fromCombined(key.value | modifiers.value)).toString(
        QKeySequence.SequenceFormat.PortableText)


def display(text):
    return QKeySequence.fromString(text).toString(QKeySequence.SequenceFormat.NativeText)


def validate(saved):
    """Keep only known actions with good keys, and one action for each key."""
    result = {}
    for action in ACTIONS:
        text = saved.get(action)
        if isinstance(text, str) and valid(text) and text not in result.values():
            result[action] = text
    return result


class Shortcuts(QObject):
    """Reserve the keys and tell when one is pressed."""

    pressed = Signal(str)  # the action

    def __init__(self, window):
        super().__init__(window)
        self.window = window
        self.failed = set()  # actions whose keys belong to another program
        self._thread = None
        self._local = []

    def apply(self, keys):
        """Replace all the shortcuts. The ones that could not be reserved are left in `failed`."""
        self.release()
        self.failed = set()
        if WINDOWS:
            if keys:
                ready = threading.Event()
                self._thread = threading.Thread(target=self._listen, args=(dict(keys), ready), daemon=True)
                self._thread.start()
                ready.wait(3)
            return
        for action, text in keys.items():
            shortcut = QShortcut(QKeySequence.fromString(text), self.window)
            shortcut.setContext(Qt.ShortcutContext.ApplicationShortcut)
            shortcut.setAutoRepeat(False)
            shortcut.activated.connect(lambda a=action: self.pressed.emit(a))
            self._local.append(shortcut)

    def release(self):
        """Give the keys back to the other programs."""
        if self._thread:
            ctypes.windll.user32.PostThreadMessageW(self._thread.native_id, _WM_QUIT, 0, 0)
            self._thread.join(3)
            self._thread = None
        for shortcut in self._local:
            shortcut.setEnabled(False)
            shortcut.deleteLater()
        self._local = []

    def _listen(self, keys, ready):
        # Windows sends the keys to the thread that reserved them
        user32, message = ctypes.windll.user32, wintypes.MSG()
        user32.PeekMessageW(ctypes.byref(message), None, 0, 0, 0)  # creates the queue release() writes to
        actions, right_alt = {}, []
        for n, (action, text) in enumerate(keys.items(), 1):
            key, modifiers = _split(text)
            flags = _NO_REPEAT | bool(modifiers & ALT) | bool(modifiers & CTRL) << 1 | bool(modifiers & SHIFT) << 2
            if user32.RegisterHotKey(None, n, flags, _code(key)):
                actions[n] = action
                if modifiers & ALT and not modifiers & CTRL and not _alt_gr_types(_code(key)):
                    right_alt.append((action, flags | 2, _code(key)))
            else:
                self.failed.add(action)
        # the same keys with the right Alt; after the others, which may use Ctrl+Alt on purpose
        for n, (action, flags, code) in enumerate(right_alt, len(keys) + 1):
            if user32.RegisterHotKey(None, n, flags, code):
                actions[n] = action
        ready.set()
        while user32.GetMessageW(ctypes.byref(message), None, 0, 0) > 0:
            if message.message == _WM_HOTKEY and message.wParam in actions:
                self.pressed.emit(actions[message.wParam])
        for n in actions:
            user32.UnregisterHotKey(None, n)
