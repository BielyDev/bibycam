# SPDX-License-Identifier: GPL-3.0-or-later
"""What changes between Windows and Linux."""
import ctypes
import subprocess
import sys

from PySide6.QtCore import QUrl
from PySide6.QtGui import QColor, QDesktopServices

from theme import C

WINDOWS = sys.platform == "win32"


def open_folder(folder):
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(folder)))


def show_in_folder(path):
    if WINDOWS:
        subprocess.Popen(f'explorer /select,"{path}"')
    else:
        open_folder(path.parent)


def paint_title_bar(window):
    """Paint the title bar with the theme (the exact color only works on Windows 11)."""
    if not WINDOWS:
        return  # each desktop draws its own
    c = QColor(C.title_bar)
    dwm = ctypes.windll.dwmapi
    for attribute, value in ((20, int(C.dark)), (35, c.red() | c.green() << 8 | c.blue() << 16)):
        v = ctypes.c_int(value)
        dwm.DwmSetWindowAttribute(ctypes.c_void_p(int(window.winId())), attribute, ctypes.byref(v), 4)


def set_up_process(name):
    if not WINDOWS:
        return  # Linux only lets administrators raise the priority
    # group the window under its own icon in the taskbar
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(f"BielyDev.{name}")
    # keep the camera smooth while a game or a recording fills the processor
    kernel32 = ctypes.WinDLL("kernel32")
    kernel32.GetCurrentProcess.restype = ctypes.c_void_p
    kernel32.SetPriorityClass.argtypes = ctypes.c_void_p, ctypes.c_uint32
    kernel32.SetPriorityClass(kernel32.GetCurrentProcess(), 0x8000)  # above normal
