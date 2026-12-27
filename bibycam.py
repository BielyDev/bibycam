# SPDX-License-Identifier: GPL-3.0-or-later
"""BiByCam: user interface."""
import ctypes
import functools
import os
import sys
import threading

import cv2
from PySide6.QtCore import QByteArray, QPointF, QRectF, QSize, Qt, QTimer, QUrl, Signal
from PySide6.QtGui import QColor, QDesktopServices, QIcon, QImage, QPainter, QPainterPath, QPen, QPixmap
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QColorDialog, QComboBox, QDialog, QFrame, QHBoxLayout,
    QLabel, QLineEdit, QMenu, QMessageBox, QPushButton, QScrollArea, QSizePolicy, QSlider,
    QToolButton, QVBoxLayout, QWidget)

import device as devices
import border
import effects
from capture import (
    ADJUSTMENTS, CONFIG, LIVE_LOOK, PROFILE_KEYS, PROFILES, WIFI_MBPS, CameraError, Engine, Output, Phone,
    Webcam, load_config, load_profiles, output_size, set_up_wifi, wifi_address, write_json)

NAME = "BiByCam"
VERSION = "1.0.0"
WEBSITE = "https://bielydev.itch.io/bibycam"
BACKGROUND, SIDEBAR, CENTER, HIGHLIGHT = "#1e1f22", "#2b2d31", "#313338", "#404249"
TEXT, MUTED, ACCENT = "#dbdee1", "#949ba4", "#5865f2"
GREEN, YELLOW, RED = "#23a55a", "#f0b232", "#da373c"

# built-in profiles: the original keeps the current camera, quality, fps and mirroring
NEUTRAL = dict(rotation="0", zoom=0, effects=[], **border.DEFAULTS)
BUILTIN = {
    "Live": {**NEUTRAL, **LIVE_LOOK},
    "Natural": {**NEUTRAL, **dict.fromkeys(ADJUSTMENTS, 0.0)},
}

STYLE = f"""
* {{ font-family: "Segoe UI"; font-size: 14px; color: {TEXT}; }}
QToolTip {{ background: #111214; color: {TEXT}; border: none; padding: 6px 8px; }}
#root, #center {{ background: {CENTER}; }}
#sidebar, #panel, #content, #list, QDialog {{ background: {SIDEBAR}; }}
#footer {{ background: #232428; }}
#title {{ font-size: 16px; font-weight: 600; color: #f2f3f5; }}
#section {{ font-size: 12px; font-weight: 700; color: {MUTED}; }}
#muted {{ font-size: 12px; color: {MUTED}; }}
#value {{ font-size: 12px; color: {MUTED}; }}
#item {{ text-align: left; padding: 8px 10px; border: none; border-radius: 6px;
         background: transparent; color: {MUTED}; font-weight: 500; }}
#item:hover {{ background: #35373c; color: {TEXT}; }}
#item:checked {{ background: {HIGHLIGHT}; color: #ffffff; }}
#item:focus, #segment:focus, #round:focus, #iconButton:focus, #primary:focus {{ border: 2px solid #00a8fc; }}
#segment {{ background: {BACKGROUND}; border: none; border-radius: 6px; padding: 7px 0; color: {MUTED}; }}
#segment:hover {{ color: {TEXT}; }}
#segment:checked {{ background: {ACCENT}; color: #ffffff; font-weight: 600; }}
#round {{ background: {SIDEBAR}; border: none; border-radius: 24px; }}
#round:hover {{ background: {HIGHLIGHT}; }}
#round:checked {{ background: #ffffff; }}
#round:disabled {{ background: #2e3035; }}
#secondary {{ background: transparent; border: none; border-radius: 6px; padding: 9px 14px; }}
#secondary:hover {{ background: {HIGHLIGHT}; }}
#option {{ background: {HIGHLIGHT}; border: none; border-radius: 6px; padding: 7px 14px; }}
#option:hover {{ background: #4e5058; }}
#option:focus {{ border: 2px solid #00a8fc; padding: 5px 12px; }}
#danger {{ background: {RED}; color: #ffffff; border: none; border-radius: 6px;
           padding: 9px 18px; font-weight: 600; }}
#danger:hover {{ background: #a12828; }}
#error {{ font-size: 12px; color: #fa777c; }}
QLineEdit {{ background: {BACKGROUND}; border: 1px solid {BACKGROUND}; border-radius: 6px; padding: 9px 10px;
             selection-background-color: {ACCENT}; }}
QLineEdit:focus {{ border-color: {ACCENT}; }}
QMenu {{ background: #111214; border: 1px solid {BACKGROUND}; padding: 6px; }}
QMenu::item {{ padding: 8px 14px; border-radius: 4px; }}
QMenu::item:selected {{ background: {ACCENT}; color: #ffffff; }}
QMenu::separator {{ height: 1px; background: {HIGHLIGHT}; margin: 4px 6px; }}
#version {{ background: transparent; border: none; border-radius: 4px; padding: 4px 6px;
           font-size: 12px; color: {MUTED}; }}
#version:hover {{ color: #00a8fc; text-decoration: underline; }}
#version:focus {{ border: 2px solid #00a8fc; }}
#card {{ background: #232428; border-radius: 8px; }}
#virtual {{ background: #232428; border: 1px solid {HIGHLIGHT}; border-radius: 10px; }}
#virtual[active="true"] {{ border-color: {GREEN}; }}
#divider {{ background: #3a3c43; border: none; }}
#fold {{ text-align: left; background: transparent; border: none; border-radius: 6px;
          padding: 6px 4px; font-size: 12px; font-weight: 700; color: {MUTED}; }}
#fold:hover {{ color: {TEXT}; }}
#effectFold {{ text-align: left; background: transparent; border: none; border-radius: 6px;
                padding: 4px 0; font-weight: 600; }}
#effectFold:hover {{ color: #ffffff; }}
#fold:focus, #effectFold:focus {{ border: 2px solid #00a8fc; }}
#steps {{ color: {TEXT}; }}
#iconButton {{ background: transparent; border: none; border-radius: 6px; }}
#iconButton:hover {{ background: {HIGHLIGHT}; }}
#powerButton {{ background: {RED}; border: none; border-radius: 24px; }}
#powerButton:hover {{ background: #a12828; }}
#powerButton[off="true"] {{ background: #248046; }}
#powerButton[off="true"]:hover {{ background: #1a6334; }}
#primary {{ background: {ACCENT}; color: #ffffff; border: none; border-radius: 6px;
             padding: 9px 18px; font-weight: 600; }}
#primary:hover {{ background: #4752c4; }}
QComboBox {{ background: {BACKGROUND}; border: none; border-radius: 6px; padding: 8px 10px; }}
QComboBox::drop-down {{ border: none; width: 0; }}
QComboBox QAbstractItemView {{ background: {SIDEBAR}; border: 1px solid {BACKGROUND}; outline: none;
                               padding: 4px; selection-background-color: {HIGHLIGHT}; }}
QScrollArea {{ border: none; background: {SIDEBAR}; }}
QScrollBar:vertical {{ background: transparent; width: 8px; }}
QScrollBar::handle:vertical {{ background: {BACKGROUND}; border-radius: 4px; min-height: 30px; }}
QScrollBar::add-line, QScrollBar::sub-line {{ height: 0; }}
QScrollBar::add-page, QScrollBar::sub-page {{ background: transparent; }}
"""

ICONS = {
    "opened": '<path d="M6 9l6 6 6-6"/>',
    "closed": '<path d="M9 6l6 6-6 6"/>',
    "help": '<circle cx="12" cy="12" r="9"/>'
            '<path d="M9.2 9a2.9 2.9 0 0 1 5.6 1c0 2-2.8 2.4-2.8 4M12 17.2h.01"/>',
    "add": '<path d="M12 5v14M5 12h14"/>',
    "more": '<path d="M5 12h.01M12 12h.01M19 12h.01"/>',
    "profile": '<path d="M19 21l-7-5-7 5V5a2 2 0 0 1 2-2h10a2 2 0 0 1 2 2z"/>',
    "zoom_out": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-5-5M8 11h6"/>',
    "zoom_in": '<circle cx="11" cy="11" r="7"/><path d="M21 21l-5-5M8 11h6M11 8v6"/>',
    "camera": '<path d="M23 7l-7 5 7 5V7z"/><rect x="1" y="5" width="15" height="14" rx="2"/>',
    "look": '<path d="M4 21v-7M4 10V3M12 21v-9M12 8V3M20 21v-5M20 12V3M1 14h6M9 8h6M17 16h6"/>',
    "mirror": '<path d="M12 3v18M8 7l-6 10h6V7zM16 7l6 10h-6V7z"/>',
    "rotation": '<path d="M21 3v6h-6"/><path d="M20.5 13a9 9 0 1 1-2.2-7.4L21 9"/>',
    "torch": '<path d="M13 2L4 14h7l-1 8 9-12h-7l1-8z"/>',
    "window": '<path d="M14 3h7v7M21 3l-9 9M19 14v5a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2V7a2 2 0 0 1 2-2h5"/>',
    "settings": '<circle cx="12" cy="12" r="3.2"/><path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1'
                'M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/><circle cx="12" cy="12" r="6.6"/>',
    "power": '<path d="M12 2v10M18.4 6.6a9 9 0 1 1-12.8 0"/>',
}


def pixmap_svg(name, color, size=20, dpr=2):
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{ICONS[name]}</svg>')
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


@functools.cache
def icon(name, color=TEXT, active_color=None):
    ic = QIcon(pixmap_svg(name, color))
    ic.addPixmap(pixmap_svg(name, "#5c5e66"), QIcon.Mode.Disabled)
    if active_color:
        ic.addPixmap(pixmap_svg(name, active_color), QIcon.Mode.Normal, QIcon.State.On)
    return ic


def app_icon():
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor(ACCENT))
    p.drawRoundedRect(0, 0, 64, 64, 18, 18)
    p.drawPixmap(14, 14, pixmap_svg("camera", "#ffffff", 36, 1))
    p.end()
    return QIcon(pm)


def label(text, name):
    r = QLabel(text)
    r.setObjectName(name)
    return r


def dark_title_bar(window):
    """Paint the title bar (the exact color only works on Windows 11)."""
    c = QColor(BACKGROUND)
    dwm = ctypes.windll.dwmapi
    for attribute, value in ((20, 1), (35, c.red() | c.green() << 8 | c.blue() << 16)):
        v = ctypes.c_int(value)
        dwm.DwmSetWindowAttribute(ctypes.c_void_p(int(window.winId())), attribute, ctypes.byref(v), 4)


class Video(QWidget):
    """Show the latest frame, keeping its aspect ratio."""

    def __init__(self, radius=0, parent=None):
        super().__init__(parent)
        self.radius, self.frame = radius, None

    def display(self, frame):
        self.frame = frame
        self.update()

    def paintEvent(self, _e):
        with QPainter(self) as p:
            p.setRenderHints(QPainter.RenderHint.Antialiasing | QPainter.RenderHint.SmoothPixmapTransform)
            if self.radius:
                path = QPainterPath()
                path.addRoundedRect(QRectF(self.rect()), self.radius, self.radius)
                p.setClipPath(path)
            p.fillRect(self.rect(), QColor("#111214" if self.radius else "#000000"))
            if self.frame is None:
                return
            img, dpr = self.frame, self.devicePixelRatioF()
            h, w = img.shape[:2]
            lw, lh = self.width() * dpr, self.height() * dpr
            scale = min(lw / w, lh / h)
            nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
            if (nw, nh) != (w, h):
                img = cv2.resize(img, (nw, nh),
                                 interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
            qimg = QImage(img.data, nw, nh, nw * 3, QImage.Format.Format_BGR888)
            qimg.setDevicePixelRatio(dpr)
            p.drawImage(QPointF((lw - nw) / 2 / dpr, (lh - nh) / 2 / dpr), qimg)


class CleanWindow(Video):
    """Just the image, for OBS to capture."""

    def __init__(self):
        super().__init__()
        self.setWindowTitle(f"{NAME} - clean")

    def fit(self, size):
        screen = self.screen().availableGeometry()
        dpr = self.devicePixelRatioF()
        w, h = size[0] / dpr, size[1] / dpr
        scale = min(1, screen.width() / w, (screen.height() - 40) / h)
        self.resize(int(w * scale), int(h * scale))


class Switch(QAbstractButton):
    def __init__(self):
        super().__init__()
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFixedSize(40, 24)

    def paintEvent(self, _e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#00a8fc"), 2) if self.hasFocus() else Qt.PenStyle.NoPen)
            p.setBrush(QColor(GREEN if self.isChecked() else "#80848e"))
            p.drawRoundedRect(QRectF(1, 1, 38, 22), 11, 11)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QRectF(20 if self.isChecked() else 4, 4, 16, 16))


class Slider(QSlider):
    """Bar filled from zero; double-click restores the default."""

    MARGIN = 8

    def __init__(self, minimum, maximum, page_step=10, default=0):
        super().__init__(Qt.Orientation.Horizontal)
        self.default = default
        self.setRange(minimum, maximum)
        self.setPageStep(page_step)
        self.setFixedHeight(22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip("Double-click to restore the default")

    def _x(self, value):
        fraction = (value - self.minimum()) / (self.maximum() - self.minimum())
        return self.MARGIN + fraction * (self.width() - 2 * self.MARGIN)

    def _go_to(self, x):
        fraction = (x - self.MARGIN) / (self.width() - 2 * self.MARGIN)
        self.setValue(round(self.minimum() + fraction * (self.maximum() - self.minimum())))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            self._go_to(e.position().x())

    def mouseMoveEvent(self, e):
        if e.buttons() & Qt.MouseButton.LeftButton:
            self._go_to(e.position().x())

    def mouseReleaseEvent(self, e):
        e.accept()

    def mouseDoubleClickEvent(self, _e):
        self.setValue(self.default)

    def wheelEvent(self, e):
        e.ignore()  # let the panel scroll without changing the setting

    def paintEvent(self, _e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(Qt.PenStyle.NoPen)
            middle, x, zero = self.height() / 2, self._x(self.value()), self._x(max(self.minimum(), 0))
            p.setBrush(QColor("#4e5058"))
            p.drawRoundedRect(QRectF(self.MARGIN, middle - 3, self.width() - 2 * self.MARGIN, 6), 3, 3)
            p.setBrush(QColor(ACCENT))
            p.drawRoundedRect(QRectF(min(x, zero), middle - 3, abs(x - zero), 6), 3, 3)
            if self.hasFocus():
                p.setPen(QPen(QColor("#00a8fc"), 2))
            p.setBrush(QColor("#ffffff"))
            p.drawEllipse(QPointF(x, middle), 7, 7)


class Picker(QComboBox):
    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        super().paintEvent(e)
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(MUTED), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                          Qt.PenJoinStyle.RoundJoin))
            x, y = self.width() - 18, self.height() / 2
            p.drawPolyline([QPointF(x - 4, y - 2), QPointF(x, y + 2), QPointF(x + 4, y - 2)])


class ColorButton(QAbstractButton):
    """Color swatch; clicking opens the picker, which previews the result live."""

    changed = Signal(str)

    def __init__(self, title):
        super().__init__()
        self.title, self.color = title, "#ffffff"
        self.setFixedSize(92, 28)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setAccessibleName(title)
        self.setToolTip("Choose color")
        self.clicked.connect(self.choose)

    def display(self, color):
        self.color = color
        self.update()

    def choose(self):
        before = self.color
        d = QColorDialog(QColor(before), self.window())
        d.setWindowTitle(self.title)
        d.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog)
        d.currentColorChanged.connect(lambda c: self.changed.emit(c.name()))
        dark_title_bar(d)
        if not d.exec():
            self.changed.emit(before)

    def paintEvent(self, _e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor("#00a8fc" if self.hasFocus() else "#4e5058"), 1.5))
            p.setBrush(QColor(BACKGROUND))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)
            p.setPen(QPen(QColor("#6d6f78"), 1))
            p.setBrush(QColor(self.color))
            p.drawRoundedRect(QRectF(6, 6, 16, 16), 4, 4)
            p.setPen(QColor(TEXT))
            font = p.font()
            font.setPixelSize(12)
            p.setFont(font)
            p.drawText(QRectF(28, 0, 60, 28), Qt.AlignmentFlag.AlignVCenter, self.color)


class Section(QWidget):
    """Title with an arrow that shows or hides its content."""

    def __init__(self, title, on_toggle, action=None):
        super().__init__()
        outer = QVBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        top = QHBoxLayout()
        self.button = QPushButton(title, objectName="fold")
        self.button.setCheckable(True)
        self.button.setIconSize(QSize(16, 16))
        self.button.setCursor(Qt.CursorShape.PointingHandCursor)
        self.button.clicked.connect(on_toggle)
        top.addWidget(self.button, 1)
        if action:
            top.addWidget(action)
        outer.addLayout(top)
        self.body = QWidget(objectName="content")
        self.inner = QVBoxLayout(self.body)
        self.inner.setContentsMargins(4, 8, 4, 6)
        self.inner.setSpacing(8)
        outer.addWidget(self.body)

    def set_open(self, is_open):
        self.button.setChecked(is_open)
        self.button.setIcon(icon("opened" if is_open else "closed", MUTED))
        self.button.setToolTip("Hide" if is_open else "Show")
        self.body.setVisible(is_open)


class UsbDialog(QDialog):
    """USB debugging, step by step."""

    STEPS = (
        "Open <b>Settings &gt; About phone</b> and tap <b>Build number</b> 7 times. "
        "On Samsung phones it is under <b>Software information</b>.",
        "Go back to Settings and open <b>Developer options</b>. On some phones, "
        "it is under <b>System</b>.",
        "Turn on <b>USB debugging</b>.",
        "Plug in the cable, unlock the phone and tap <b>Allow</b>.",
    )

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle("USB debugging")
        self.setFixedWidth(460)
        d = QVBoxLayout(self)
        d.setContentsMargins(24, 22, 24, 18)
        d.setSpacing(12)
        d.addWidget(label("How to turn on USB debugging", "title"))
        for n, step in enumerate(self.STEPS, 1):
            t = label(f"{n}. {step}", "steps")
            t.setWordWrap(True)
            d.addWidget(t)
        note = label("Some cables only charge: if the phone does not show up, try another one. "
                      "Only allow computers you trust, because debugging gives broad "
                      "access to the phone.", "muted")
        note.setWordWrap(True)
        d.addWidget(note)
        ok = QPushButton("Got it", objectName="primary")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        d.addWidget(ok, 0, Qt.AlignmentFlag.AlignRight)
        dark_title_bar(self)


class WifiDialog(QDialog):
    """Choose the phone's network address, found over the cable or typed in."""

    ready = Signal(str, str)  # address, error

    def __init__(self, parent, address, before):
        super().__init__(parent)
        self.before = before  # turns the camera off before touching the phone's adb
        self.setWindowTitle("Wi-Fi connection")
        self.setFixedWidth(460)
        d = QVBoxLayout(self)
        d.setContentsMargins(24, 22, 24, 18)
        d.setSpacing(10)
        d.addWidget(label("Connect over Wi-Fi", "title"))
        self._add_text(d, "The phone and the PC must be on the same network. The cable is only needed "
                       "for setup, and again whenever the phone restarts.")
        self.b_cable = QPushButton("Set up over the USB cable", objectName="primary")
        self.b_cable.clicked.connect(self.by_cable)
        d.addWidget(self.b_cable)
        d.addSpacing(6)
        self._add_text(d, "Or, if it is already set up, type the phone's address:")
        row = QHBoxLayout()
        self.field = QLineEdit(address)
        self.field.setPlaceholderText("192.168.0.10:5555")
        self.field.setAccessibleName("Phone address")
        self.b_use = QPushButton("Connect", objectName="secondary")
        self.b_use.clicked.connect(self.by_address)
        row.addWidget(self.field, 1)
        row.addWidget(self.b_use)
        d.addLayout(row)
        self.notice = label("", "error")
        self.notice.setWordWrap(True)
        d.addWidget(self.notice)
        self._add_text(d, "Only use this on networks you trust: while active, the phone accepts debugging "
                       "requests over the network. Restarting the phone turns it off.")
        for b in (self.b_cable, self.b_use):
            b.setAutoDefault(False)
        self.field.returnPressed.connect(self.by_address)
        self.ready.connect(self._finished)
        dark_title_bar(self)

    def _add_text(self, d, text):
        t = label(text, "muted")
        t.setWordWrap(True)
        d.addWidget(t)

    def by_address(self):
        self.address = wifi_address(self.field.text())
        if self.address:
            self.accept()
        else:
            self.notice.setText("Type an address like 192.168.0.10:5555.")

    def by_cable(self):
        self.setEnabled(False)
        self.notice.setText("")
        self.b_cable.setText("Setting up...")
        wait = self.before()

        def work():
            try:
                wait()
                self.ready.emit(set_up_wifi(), "")
            except CameraError as e:
                self.ready.emit("", str(e))
            except Exception as e:
                self.ready.emit("", f"Unexpected error: {e}")
        threading.Thread(target=work, daemon=True).start()

    def _finished(self, address, error):
        self.setEnabled(True)
        self.b_cable.setText("Set up over the USB cable")
        self.notice.setText(error)
        if address:
            self.address = address
            self.accept()

    def reject(self):
        if self.isEnabled():  # do not close in the middle of the setup
            super().reject()


class Dialog(QDialog):
    """Short prompt. With `validate` it asks for a name; without it, it only confirms."""

    def __init__(self, parent, title, action, text="", value="", validate=None):
        super().__init__(parent)
        self.validate = validate
        self.setWindowTitle(title)
        self.setFixedWidth(380)
        d = QVBoxLayout(self)
        d.setContentsMargins(20, 20, 20, 16)
        d.setSpacing(10)
        d.addWidget(label(title, "title"))
        if text:
            t = label(text, "muted")
            t.setWordWrap(True)
            d.addWidget(t)
        self.field = QLineEdit(value)
        self.field.setMaxLength(24)
        self.field.setPlaceholderText("Profile name")
        self.field.setAccessibleName("Profile name")
        self.field.selectAll()
        self.error = label("", "error")
        self.field.textChanged.connect(lambda _: self.error.setText(""))
        if validate:
            d.addWidget(self.field)
            d.addWidget(self.error)
        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton("Cancel", objectName="secondary")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        ok = QPushButton(action, objectName="primary" if validate else "danger")
        ok.setDefault(True)
        ok.clicked.connect(self.confirm)
        row.addWidget(cancel)
        row.addWidget(ok)
        d.addLayout(row)
        dark_title_bar(self)

    def name(self):
        return " ".join(self.field.text().split())

    def confirm(self):
        error = self.validate(self.name()) if self.validate else ""
        if error:
            self.error.setText(error)
        else:
            self.accept()


class SettingsDialog(QDialog):
    """App settings. Every change applies and is saved right away."""

    def __init__(self, main):
        super().__init__(main)
        self.main = main
        self.setWindowTitle("Settings")
        self.setFixedWidth(480)
        self.d = QVBoxLayout(self)
        self.d.setContentsMargins(24, 22, 24, 18)
        self.d.setSpacing(12)
        self.d.addWidget(label("Settings", "title"))

        self._group("GENERAL")
        self.i_start = self._switch("Start the camera when the app opens", "start_camera")
        self.i_top = self._switch("Keep the window on top", "on_top", main.keep_on_top)

        self._group("PHONE")
        self.c_mbps = Picker()
        for n in WIFI_MBPS:
            self.c_mbps.addItem(f"{n} Mbps", n)
        self.c_mbps.setCurrentIndex(self.c_mbps.findData(main.cfg["wifi_mbps"]))
        self.c_mbps.activated.connect(lambda _: main.change(
            "wifi_mbps", self.c_mbps.currentData(), main.engine and main.cfg["connection"] == "wifi"))
        self._row("Wi-Fi quality", self.c_mbps, "Higher looks better, but needs a stronger network.")
        self._button("Wi-Fi connection", "Set up", self._then(main.open_wifi))
        self._button("USB debugging", "How to turn on", main.usb_help)
        self._button("Detect the cameras again", "Detect", self._then(main.detect_again),
                     "Use it if a camera or quality is missing.")

        self._group("ABOUT")
        self._button("Shaders folder", "Open", main.open_folder)
        self._button(f"{NAME} {VERSION}", "Website", lambda: QDesktopServices.openUrl(QUrl(WEBSITE)),
                     "Free and open source, GPL v3 or later.")
        dark_title_bar(self)

    def _then(self, function):
        """Close the settings before running something that shows its result in the main window."""
        def run():
            self.accept()
            function()
        return run

    def _group(self, title):
        line = QFrame(objectName="divider")
        line.setFixedHeight(1)
        self.d.addWidget(line)
        self.d.addWidget(label(title, "section"))

    def _row(self, text, widget, detail=""):
        row, texts = QHBoxLayout(), QVBoxLayout()
        texts.setSpacing(2)
        texts.addWidget(QLabel(text))
        if detail:
            texts.addWidget(label(detail, "muted"))
        row.addLayout(texts, 1)
        row.addWidget(widget)
        widget.setAccessibleName(text)
        self.d.addLayout(row)

    def _switch(self, text, key, apply=None):
        s = Switch()
        s.setChecked(self.main.cfg[key])
        s.clicked.connect(lambda on: (self.main.change(key, on), apply and apply(on)))
        self._row(text, s)
        return s

    def _button(self, text, action, function, detail=""):
        b = QPushButton(action, objectName="option")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setAutoDefault(False)
        b.clicked.connect(lambda: function())
        self._row(text, b, detail)


class MainWindow(QWidget):
    def __init__(self, options=None):
        super().__init__()
        self.options = options
        self.cfg = load_config()
        self.device = devices.recall()  # the last phone, until one connects
        if self.device:
            self.cfg = devices.adapt(self.cfg, self.device)
        self.profiles = load_profiles()
        self.profiles_changed = False
        if self.cfg["profile"] not in {**BUILTIN, **self.profiles}:
            self.cfg["profile"] = ""
        self.store_active()  # the last state wins over the stored profile
        self.webcam = Webcam()
        self.webcam.switch(self.cfg["webcam"])
        self.output = Output(self.webcam)
        # engine: the latest request; on_air: the one currently providing images
        self.engine = self.last_engine = self.on_air = None
        self.seen = -1
        self.clean_window = CleanWindow()
        self.setObjectName("root")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle(f"{NAME} {VERSION}")
        self.resize(1240, 760)
        self.setMinimumSize(1000, 540)

        base = QHBoxLayout(self)
        base.setContentsMargins(0, 0, 0, 0)
        base.setSpacing(0)
        base.addWidget(self._build_sidebar())
        base.addWidget(self._build_center(), 1)
        base.addWidget(self._build_panel())

        self.save_later = QTimer(self, singleShot=True, interval=500)
        self.save_later.timeout.connect(self.save)
        self.clock = QTimer(self, interval=10)
        self.clock.setTimerType(Qt.TimerType.PreciseTimer)
        self.clock.timeout.connect(self.tick)
        # focus outline only for keyboard (Tab) navigation
        for b in self.findChildren(QAbstractButton):
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setFocus()
        self.watcher = QTimer(self, interval=700)  # notices shaders edited elsewhere
        self.watcher.timeout.connect(self.show_effects)
        self.sync()
        self.keep_on_top(self.cfg["on_top"])
        if self.cfg["start_camera"]:
            self.start()
        else:
            self.show_state()
        self.clock.start()
        self.watcher.start()

    # ---- layout

    def _icon_button(self, icon_name, tip, on_click=None):
        b = QToolButton(objectName="iconButton")
        b.setFixedSize(30, 30)
        b.setIconSize(QSize(18, 18))
        b.setIcon(icon(icon_name, MUTED))
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        if on_click:
            b.clicked.connect(lambda: on_click())
        return b

    def rebuild_profiles(self):
        """Rebuild the sidebar list."""
        for b in self.b_profiles.values():
            self.items.removeWidget(b)
            b.hide()
            b.deleteLater()
        self.b_profiles = {}
        self.profile_divider.setVisible(any(n not in BUILTIN for n in self.profiles))
        for i, name in enumerate([*BUILTIN, *(n for n in self.profiles if n not in BUILTIN)]):
            b = QPushButton(objectName="item")
            b.setCheckable(True)
            b.setIcon(icon("look" if name in BUILTIN else "profile", MUTED, "#ffffff"))
            b.setIconSize(QSize(18, 18))
            b.setMinimumHeight(38)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            b.clicked.connect(lambda _=0, n=name: self.apply_profile(n))
            inner = QHBoxLayout(b)
            inner.setContentsMargins(0, 0, 4, 0)
            inner.addStretch()
            more = self._icon_button("more", f"Options for {name}")
            more.clicked.connect(lambda _=0, n=name, m=more: self.profile_menu(n).popup(
                m.mapToGlobal(m.rect().bottomLeft())))
            inner.addWidget(more)
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(
                lambda p, n=name, o=b: self.profile_menu(n).popup(o.mapToGlobal(p)))
            self.b_profiles[name] = b
            self.items.insertWidget(i if name in BUILTIN else i + 1, b)  # +1: the divider

    def profile_menu(self, name):
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        if name in BUILTIN:
            menu.addAction("Reset profile", lambda: self.reset_profile(name)).setEnabled(
                name in self.profiles)
        else:
            menu.addAction("Rename", lambda: self.rename_profile(name))
            menu.addSeparator()
            menu.addAction("Delete", lambda: self.delete_profile(name))
        return menu

    def _build_sidebar(self):
        w = QFrame(objectName="sidebar")
        w.setFixedWidth(220)
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)
        upper = QVBoxLayout()
        upper.setContentsMargins(10, 18, 10, 10)
        upper.setSpacing(3)
        top = QHBoxLayout()
        top.setContentsMargins(8, 0, 2, 4)
        top.addWidget(label("PROFILES", "section"))
        top.addStretch()
        top.addWidget(self._icon_button("add", "Save the current settings as a new profile", self.new_profile))
        upper.addLayout(top)

        scroll_area = QScrollArea()
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        items = QWidget(objectName="list")
        scroll_area.setWidget(items)
        self.items = QVBoxLayout(items)
        self.items.setContentsMargins(0, 0, 0, 0)
        self.items.setSpacing(3)
        self.profile_divider = QWidget()
        divider = QVBoxLayout(self.profile_divider)
        divider.setContentsMargins(8, 6, 8, 6)
        line = QFrame(objectName="divider")
        line.setFixedHeight(1)
        divider.addWidget(line)
        self.items.addWidget(self.profile_divider)
        self.items.addStretch()
        self.b_profiles = {}
        self.rebuild_profiles()
        upper.addWidget(scroll_area, 1)
        outer.addLayout(upper, 1)

        footer = QFrame(objectName="footer")
        r = QHBoxLayout(footer)
        r.setContentsMargins(16, 10, 8, 10)
        r.setSpacing(8)
        self.dot = QLabel()
        self.dot.setFixedSize(10, 10)
        texts = QVBoxLayout()
        texts.setSpacing(0)
        self.l_state = QLabel()
        self.l_state.setStyleSheet("font-weight: 600;")
        self.l_detail = label("", "muted")
        texts.addWidget(self.l_state)
        texts.addWidget(self.l_detail)
        r.addWidget(self.dot)
        r.addLayout(texts, 1)
        version = QPushButton(f"v{VERSION}", objectName="version")
        version.setToolTip(f"Open the web page of {NAME}")
        version.setCursor(Qt.CursorShape.PointingHandCursor)
        version.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(WEBSITE)))
        r.addWidget(version)
        self.b_version = version
        self.b_settings = self._icon_button("settings", "Settings", self.open_settings)
        r.addWidget(self.b_settings)
        outer.addWidget(footer)
        return w

    def _round_button(self, icon_name, tip, on_click, checkable=False):
        b = QToolButton(objectName="round")
        b.setFixedSize(48, 48)
        b.setIconSize(QSize(20, 20))
        b.setIcon(icon(icon_name, TEXT, BACKGROUND))
        b.setCheckable(checkable)
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(on_click)
        return b

    def _build_center(self):
        w = QFrame(objectName="center")
        c = QVBoxLayout(w)
        c.setContentsMargins(16, 16, 16, 16)
        c.setSpacing(12)
        top = QHBoxLayout()
        self.c_camera = Picker()
        self.c_camera.setAccessibleName("Camera")
        self.c_camera.setFixedWidth(230)
        self.c_camera.setPlaceholderText("Connect the phone")
        self.c_camera.setIconSize(QSize(18, 18))
        self.c_camera.activated.connect(lambda _: self.switch_camera(self.c_camera.currentData()))
        top.addWidget(self.c_camera)
        top.addStretch()
        self.connection_group = QButtonGroup(self)
        self.b_connection = {}
        for kind, text, tip in (("usb", "USB", "USB cable: best quality and lowest delay"),
                                  ("wifi", "Wi-Fi", "No cable, with slightly lower quality")):
            b = QPushButton(text, objectName="segment")
            b.setCheckable(True)
            b.setFixedWidth(68)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=0, t=kind: self.switch_connection(t))
            self.connection_group.addButton(b)
            self.b_connection[kind] = b
            top.addWidget(b)
        top.addWidget(self._icon_button("help", "How to turn on USB debugging", self.usb_help))
        c.addLayout(top)

        self.video = Video(radius=10)
        self.video.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        c.addWidget(self.video, 1)

        notice = QVBoxLayout(self.video)
        notice.setSpacing(6)
        notice.addStretch()
        self.l_notice = label("", "title")
        self.l_help = label("", "muted")
        for l in (self.l_notice, self.l_help):
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            l.setWordWrap(True)
            notice.addWidget(l)
        self.b_retry = QPushButton("Try again", objectName="primary")
        self.b_retry.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_retry.clicked.connect(self.start)
        self.b_help = QPushButton(objectName="secondary")
        self.b_help.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_help.clicked.connect(lambda: self.open_wifi() if self.engine and self.engine.error_kind == "wifi"
                                     else self.usb_help())
        notice.addSpacing(8)
        notice.addWidget(self.b_retry, 0, Qt.AlignmentFlag.AlignCenter)
        notice.addWidget(self.b_help, 0, Qt.AlignmentFlag.AlignCenter)
        notice.addStretch()

        zoom = QHBoxLayout()
        zoom.setSpacing(8)
        zoom.addStretch(1)
        self.s_zoom = Slider(0, devices.ZOOM_MAX, 3)
        self.s_zoom.setAccessibleName("Zoom")
        self.s_zoom.setToolTip("Camera zoom. Double-click to go back to 1×")
        self.s_zoom.setMinimumWidth(260)
        self.s_zoom.valueChanged.connect(lambda v: self.change("zoom", v))
        for name, tip, step in (("zoom_out", "Zoom out", -1), ("zoom_in", "Zoom in", 1)):
            b = self._icon_button(name, tip)
            b.setAutoRepeat(True)
            b.clicked.connect(lambda _=0, p=step: self.s_zoom.setValue(self.s_zoom.value() + p))
            zoom.addWidget(b)
            if step < 0:
                zoom.addWidget(self.s_zoom, 3)
        self.l_zoom = label("", "value")
        self.l_zoom.setFixedWidth(34)
        zoom.addWidget(self.l_zoom)
        zoom.addStretch(1)
        c.addLayout(zoom)

        bar = QHBoxLayout()
        bar.setSpacing(12)
        bar.addStretch()
        self.b_mirror = self._round_button("mirror", "Mirror image",
                                        lambda v: self.change("mirror", v), True)
        self.b_rotate = self._round_button("rotation", "Rotate 90°", self.rotate)
        self.b_torch = self._round_button("torch", "Flashlight",
                                        lambda v: self.change("torch", v), True)
        self.b_window = self._round_button("window", "Open a clean window for OBS", self.open_clean_window)
        self.b_power = self._round_button("power", "Turn camera off", self.toggle_camera)
        self.b_power.setObjectName("powerButton")
        for b in (self.b_mirror, self.b_rotate, self.b_torch, self.b_window, self.b_power):
            bar.addWidget(b)
        bar.addStretch()
        c.addLayout(bar)
        return w

    def _section(self, title, action=None):
        """Collapsible section of the right panel; remembers whether it was closed."""
        s = self.sections[title] = Section(title, lambda: self.toggle_section(title), action)
        row = QFrame(objectName="divider")
        row.setFixedHeight(1)
        self.panel.addWidget(row)
        self.panel.addWidget(s)
        return s.inner

    def _virtual_card(self):
        card = self.q_virtual = QFrame(objectName="virtual")
        c = QVBoxLayout(card)
        c.setContentsMargins(16, 14, 14, 14)
        c.setSpacing(8)
        top = QHBoxLayout()
        top.setSpacing(10)
        drawing = QLabel()
        drawing.setPixmap(pixmap_svg("camera", "#ffffff", 22))
        top.addWidget(drawing)
        top.addWidget(label("Virtual camera", "title"), 1)
        self.i_webcam = Switch()
        self.i_webcam.setAccessibleName("Virtual camera")
        self.i_webcam.clicked.connect(self.toggle_webcam)
        top.addWidget(self.i_webcam)
        c.addLayout(top)
        self.l_webcam = label("", "muted")
        self.l_webcam.setWordWrap(True)
        c.addWidget(self.l_webcam)
        return card

    def _build_panel(self):
        scroll_area = QScrollArea(objectName="panel")
        scroll_area.setFixedWidth(328)
        scroll_area.setWidgetResizable(True)
        scroll_area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        w = QWidget(objectName="content")
        scroll_area.setWidget(w)
        self.sections = {}
        a = self.panel = QVBoxLayout(w)
        a.setContentsMargins(16, 16, 16, 20)
        a.setSpacing(12)
        a.addWidget(self._virtual_card())

        v = self._section("VIDEO")
        v.addWidget(QLabel("Quality"))
        self.c_quality = Picker()
        self.c_quality.setAccessibleName("Quality")
        self.c_quality.activated.connect(
            lambda _: self.change("quality", self.c_quality.currentText(), True))
        v.addWidget(self.c_quality)
        v.addSpacing(8)
        v.addWidget(QLabel("Frames per second"))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.fps_group = QButtonGroup(self)
        self.b_fps = {}
        for f in devices.FPS:
            b = QPushButton(f, objectName="segment")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=0, v=f: self.change("fps", v, True))
            self.fps_group.addButton(b)
            self.b_fps[f] = b
            row.addWidget(b)
        v.addLayout(row)

        v = self._section("IMAGE")
        v.setSpacing(16)
        self.bars, self.values = {}, {}
        for name, (text, minimum, maximum) in ADJUSTMENTS.items():
            s = self.bars[name] = Slider(round(minimum * 100), round(maximum * 100))
            s.setAccessibleName(text)
            s.valueChanged.connect(lambda v, n=name: self.change(n, v / 100))
            self.values[name] = label("", "value")
            v.addLayout(self._control_row(QLabel(text), self.values[name], s))

        self.b_effect = self._icon_button("add", "Add effect")
        self.b_effect.clicked.connect(lambda: self.effects_menu().popup(
            self.b_effect.mapToGlobal(self.b_effect.rect().bottomLeft())))
        v = self._section("EFFECTS", self.b_effect)
        self.l_effects = label("", "muted")
        self.l_effects.setWordWrap(True)
        v.addWidget(self.l_effects)
        self.effects_list = QVBoxLayout()
        self.effects_list.setSpacing(10)
        v.addLayout(self.effects_list)
        self.cards, self._effects_shape = [], None

        v = self._section("BORDER")
        v.setSpacing(14)
        self.c_border = Picker()
        self.c_border.setAccessibleName("Border type")
        for kind, text in border.TYPES.items():
            self.c_border.addItem(text, kind)
        self.c_border.activated.connect(lambda _: self.change("border", self.c_border.currentData()))
        v.addWidget(self.c_border)
        self.border_rows, self.border_bars, self.border_colors = {}, {}, {}
        for name, text, maximum in (("border_radius", "Roundness", 100),
                                    ("border_thickness", "Thickness", round(border.MAX_THICKNESS))):
            scale = 100 if name == "border_radius" else 1
            bar = Slider(0, maximum, default=round(border.DEFAULTS[name] * scale))
            bar.setAccessibleName(text)
            bar.valueChanged.connect(lambda n, k=name, e=scale: self.change(k, n / e))
            number = label("", "value")
            self.border_bars[name] = bar, number, scale
            self.border_rows[name] = w = QWidget()
            w.setLayout(self._control_row(QLabel(text), number, bar))
            w.layout().setContentsMargins(0, 0, 0, 0)
            v.addWidget(w)
        for name, text in (("border_color", "Border color"), ("border_background", "Background color")):
            b = self.border_colors[name] = ColorButton(text)
            b.changed.connect(lambda c, k=name: self.change(k, c))
            self.border_rows[name] = w = QWidget()
            row = QHBoxLayout(w)
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(QLabel(text), 1)
            row.addWidget(b)
            v.addWidget(w)
        self.l_border = label("For a transparent background in OBS, pick a strong green and use the "
                              "Chroma Key filter.", "muted")
        self.l_border.setWordWrap(True)
        v.addWidget(self.l_border)
        a.addStretch()
        return scroll_area

    def _control_row(self, name, value, bar):
        """Name and value on top, slider below."""
        block = QVBoxLayout()
        block.setSpacing(6)
        top = QHBoxLayout()
        top.addWidget(name)
        top.addStretch()
        top.addWidget(value)
        block.addLayout(top)
        block.addWidget(bar)
        return block

    def toggle_section(self, name):
        closed = self.cfg["collapsed"]
        self.change("collapsed", [n for n in closed if n != name] if name in closed
                   else [*closed, name])

    # ---- settings

    def sync(self):
        """Push the current settings to the controls without triggering changes."""
        c = self.cfg
        cam = self.device.camera(c["camera"]) if self.device else None
        self.c_camera.clear()
        for other in self.device.cameras if cam else ():
            self.c_camera.addItem(icon("camera", TEXT), other.name, other.id)
        self.c_camera.setCurrentIndex(self.c_camera.findData(c["camera"]))
        self.c_camera.setEnabled(bool(cam))
        self.c_camera.setToolTip(self.device.model if cam else "")
        self.c_quality.clear()
        self.c_quality.addItems(list(cam.qualities()) if cam else [c["quality"]])
        self.c_quality.setCurrentText(c["quality"])
        for f, b in self.b_fps.items():
            b.setVisible(not cam or f in cam.fps)
        self.b_fps[c["fps"]].setChecked(True)
        self.b_mirror.setChecked(c["mirror"])
        self.b_connection[c["connection"]].setChecked(True)
        for name, section in self.sections.items():
            section.set_open(name not in c["collapsed"])
        has_torch = bool(cam and cam.torch)
        self.b_torch.setEnabled(has_torch)
        self.b_torch.setChecked(has_torch and c["torch"])
        self.b_torch.setToolTip("Flashlight" if has_torch else "This camera has no flashlight")
        self.i_webcam.setChecked(c["webcam"])
        self.s_zoom.blockSignals(True)
        if cam:
            self.s_zoom.setRange(cam.zoom_min, cam.zoom_max)
        self.s_zoom.setEnabled(not cam or cam.zoom_max > cam.zoom_min)
        self.s_zoom.setValue(c["zoom"])
        self.s_zoom.blockSignals(False)
        self.l_zoom.setText(f"{devices.ZOOM_STEP ** c['zoom']:.1f}×")
        for name, bar in self.bars.items():
            bar.blockSignals(True)
            bar.setValue(round(c[name] * 100))
            bar.blockSignals(False)
            self.values[name].setText(f"{c[name]:+.2f}" if c[name] else "0")
        self.show_border()
        self.show_effects()
        for name, b in self.b_profiles.items():
            b.setChecked(name == c["profile"])
            b.setText(f"  {name}")

    def change(self, name, value, restart=False):
        self.change_many({name: value}, restart)

    def change_many(self, values, restart=False):
        new = {**self.cfg, **values}
        if self.device:
            new = devices.adapt(new, self.device)
        changed, self.cfg = new != self.cfg, new
        if changed and "profile" not in values:
            self.store_active()
        self.sync()
        if not changed:
            return
        self.save_later.start()
        if not self.engine:
            return
        if restart:
            self.start()
        else:
            self.engine.update(self.cfg)
            if self.on_air and self.on_air is not self.engine:
                self.on_air.update(self.cfg)

    def toggle_webcam(self, on):
        self.change("webcam", on)
        self.webcam.switch(on)

    def switch_camera(self, id_):
        if id_ != self.cfg["camera"]:
            self.change_many({"camera": id_, "zoom": 0}, True)

    def device_found(self, device):
        """The engine found the phone: show its cameras."""
        self.device = device
        self.cfg = devices.adapt(self.cfg, device)
        self.sync()
        self.save_later.start()

    # ---- app settings

    def open_settings(self):
        SettingsDialog(self).exec()

    def keep_on_top(self, on):
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)
        if visible:  # changing the flag hides the window
            self.show()
        dark_title_bar(self)

    def detect_again(self):
        """Forget what each phone supports and query it again."""
        devices.forget()
        Phone.known.clear()
        self.start()

    # ---- connection

    def usb_help(self):
        UsbDialog(self).exec()

    def switch_connection(self, kind):
        if kind == "wifi" and not self.cfg["wifi"]:
            self.open_wifi()
        elif kind != self.cfg["connection"]:
            self.change("connection", kind, True)
        self.sync()  # undo the click if the user cancelled

    def open_wifi(self):
        stopped = False

        def before():
            nonlocal stopped
            stopped, engine = True, self.last_engine
            if self.engine:
                self.turn_off()
            return engine.wait if engine else lambda: None

        d = WifiDialog(self, self.cfg["wifi"], before)
        if d.exec():
            self.change_many({"connection": "wifi", "wifi": d.address})
            self.start()
        elif stopped:
            self.start()  # back to how it was

    # ---- effects

    def effects_menu(self):
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        for shader in effects.list_all():
            menu.addAction(shader.name, lambda s=shader: self.change(
                "effects", [*self.cfg["effects"], effects.new(s)]))
        menu.addSeparator()
        menu.addAction("Open shaders folder", self.open_folder)
        return menu

    def open_folder(self):
        effects.FOLDER.mkdir(exist_ok=True)
        os.startfile(effects.FOLDER)

    def change_effect(self, i, **values):
        items = list(self.cfg["effects"])
        items[i] = {**items[i], **values}
        self.change("effects", items)

    def move_effect(self, i, to):
        items = list(self.cfg["effects"])
        items.insert(to, items.pop(i))
        self.change("effects", items)

    def effect_menu(self, i):
        items = self.cfg["effects"]
        shader = effects.read(items[i]["file"])
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        menu.addAction("Move up", lambda: self.move_effect(i, i - 1)).setEnabled(i > 0)
        menu.addAction("Move down", lambda: self.move_effect(i, i + 1)).setEnabled(i < len(items) - 1)
        if shader:
            menu.addAction("Restore defaults", lambda: self.change_effect(
                i, values=effects.new(shader)["values"]))
        menu.addSeparator()
        menu.addAction("Remove", lambda: self.change(
            "effects", [e for n, e in enumerate(self.cfg["effects"]) if n != i]))
        return menu

    def show_border(self):
        c, kind = self.cfg, self.cfg["border"]
        self.c_border.setCurrentIndex(self.c_border.findData(kind))
        uses = {"none": (), "straight": ("border_thickness", "border_color")}.get(
            kind, ("border_thickness", "border_color", "border_background"))
        for name, row in self.border_rows.items():
            row.setVisible(name in uses or (name == "border_radius" and kind == "rounded"))
        self.l_border.setVisible("border_background" in uses)
        for name, (bar, number, scale) in self.border_bars.items():
            bar.blockSignals(True)
            bar.setValue(round(c[name] * scale))
            bar.blockSignals(False)
            number.setText(f"{c[name] * 100:.0f}%" if scale == 100 else f"{c[name]:.0f} px")
        for name, b in self.border_colors.items():
            b.display(c[name])

    def show_effects(self):
        """Update the cards; only rebuild them when the list or a file changes."""
        items = self.cfg["effects"]
        shaders = [effects.read(e["file"]) for e in items]
        shape = [(e["file"], s and s.name, s and s.controls) for e, s in zip(items, shaders)]
        if shape != self._effects_shape:
            self._effects_shape = shape
            for card, *_ in self.cards:
                self.effects_list.removeWidget(card)
                card.hide()
                card.deleteLater()
            self.cards = [self._effect_card(i, e, s) for i, (e, s) in enumerate(zip(items, shaders))]
            for card, *_ in self.cards:
                self.effects_list.addWidget(card)
        for e, (_, fold, body, switch, bars, _error) in zip(items, self.cards):
            switch.setChecked(e["enabled"])
            is_open = "effect:" + e["file"] not in self.cfg["collapsed"]
            body.setVisible(is_open and bool(bars))
            fold.setIcon(icon("opened" if is_open else "closed", MUTED))
            for control, bar, number in bars:
                v = effects.value(e, control)
                if control.color:
                    bar.display(v)
                    continue
                bar.blockSignals(True)
                bar.setValue(round((v - control.minimum) / (control.maximum - control.minimum) * 100))
                bar.blockSignals(False)
                number.setText(f"{v:.0f}" if control.maximum - control.minimum > 10 else f"{v:.2f}")
        self.show_effect_errors()

    def _effect_card(self, i, effect, shader):
        card = QFrame(objectName="card")
        c = QVBoxLayout(card)
        c.setContentsMargins(10, 8, 8, 10)
        c.setSpacing(6)
        top = QHBoxLayout()
        name = QPushButton(shader.name if shader else effect["file"], objectName="effectFold")
        name.setIconSize(QSize(16, 16))
        name.setMinimumWidth(40)
        name.setToolTip("Show or hide the controls")
        name.setCursor(Qt.CursorShape.PointingHandCursor)
        name.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        name.clicked.connect(lambda: self.toggle_section("effect:" + effect["file"]))
        switch = Switch()
        switch.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        switch.setAccessibleName(f"Enable {name.text()}")
        switch.clicked.connect(lambda v: self.change_effect(i, enabled=v))
        more = self._icon_button("more", f"Options for {name.text()}")
        more.clicked.connect(lambda: self.effect_menu(i).popup(more.mapToGlobal(more.rect().bottomLeft())))
        top.addWidget(name, 1)
        top.addWidget(switch)
        top.addWidget(more)
        c.addLayout(top)
        error = label("", "error")
        error.setWordWrap(True)
        error.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        c.addWidget(error)
        body = QWidget()
        inner = QVBoxLayout(body)
        inner.setContentsMargins(6, 4, 6, 2)
        inner.setSpacing(12)
        bars = []
        for control in shader.controls if shader else ():
            if control.color:
                b = ColorButton(f"{name.text()}: {control.label}")
                b.changed.connect(lambda v, k=control: self.change_effect(i, values={
                    **self.cfg["effects"][i]["values"], k.name: v}))
                row = QHBoxLayout()
                row.addWidget(label(control.label, "muted"), 1)
                row.addWidget(b)
                inner.addLayout(row)
                bars.append((control, b, None))
                continue
            number = label("", "value")
            span = control.maximum - control.minimum
            bar = Slider(0, 100, default=round((control.default - control.minimum) / span * 100))
            bar.setAccessibleName(f"{name.text()}: {control.label}")
            bar.valueChanged.connect(lambda v, k=control, f=span: self.change_effect(i, values={
                **self.cfg["effects"][i]["values"], k.name: round(k.minimum + v / 100 * f, 4)}))
            inner.addLayout(self._control_row(label(control.label, "muted"), number, bar))
            bars.append((control, bar, number))
        c.addWidget(body)
        return card, name, body, switch, bars, error

    def show_effect_errors(self):
        errors = self.output.errors
        general = errors.get("", "")
        self.l_effects.setText(general or ("" if self.cfg["effects"] else "Click + to add one."))
        self.l_effects.setVisible(bool(self.l_effects.text()))
        for e, (*_, error) in zip(self.cfg["effects"], self.cards):
            text = errors.get(e["file"], "") if e["enabled"] else ""
            if error.text() != text or error.isHidden() == bool(text):
                error.setText(text)
                error.setVisible(bool(text))

    # ---- profiles

    def store_active(self):
        """Copy the current settings to the selected profile. save() writes the file."""
        name, current = self.cfg["profile"], {k: self.cfg[k] for k in PROFILE_KEYS}
        if not name or current == self.profiles.get(name):
            return
        original = BUILTIN.get(name)
        if original and name not in self.profiles and all(current[k] == v for k, v in original.items()):
            return  # untouched built-in profile
        self.profiles = {**self.profiles, name: current}
        self.profiles_changed = True

    def apply_profile(self, name):
        self.apply_values({**(self.profiles.get(name) or BUILTIN[name]), "profile": name})

    def apply_values(self, values):
        reopens = any(k in values and values[k] != self.cfg[k] for k in ("camera", "quality", "fps"))
        self.change_many(values, reopens)

    def reset_profile(self, name):
        if Dialog(self, f"Reset “{name}”?", "Reset",
                   "The colors go back to the original, and this profile's zoom, rotation, border and effects "
                   "are removed.").exec():
            if self.write_profiles({n: v for n, v in self.profiles.items() if n != name}, self.cfg["profile"]) \
                    and self.cfg["profile"] == name:
                self.apply_profile(name)

    def name_error(self, name, current=None):
        used = {n.casefold() for n in (*BUILTIN, *self.profiles) if n != current}
        if not name:
            return "Type a name."
        return "A profile with this name already exists." if name.casefold() in used else ""

    def new_profile(self):
        d = Dialog(self, "New profile", "Create",
                    "It starts with the current image. After that, everything you change is saved "
                    "to it automatically.",
                    validate=self.name_error)
        if d.exec():
            self.create_profile(d.name())

    def create_profile(self, name):
        self.write_profiles({**self.profiles, name: {k: self.cfg[k] for k in PROFILE_KEYS}}, name)

    def rename_profile(self, name):
        d = Dialog(self, "Rename profile", "Save", value=name,
                    validate=lambda n: self.name_error(n, name))
        if d.exec():
            new_profiles = {d.name() if n == name else n: v for n, v in self.profiles.items()}
            self.write_profiles(new_profiles, d.name() if self.cfg["profile"] == name else self.cfg["profile"])

    def delete_profile(self, name):
        if Dialog(self, f"Delete “{name}”?", "Delete",
                   "The profile will be deleted." + (" The app goes back to Live."
                                               if self.cfg["profile"] == name else "")).exec():
            new_profiles = {n: v for n, v in self.profiles.items() if n != name}
            was_active = self.cfg["profile"] == name
            if self.write_profiles(new_profiles, "" if was_active else self.cfg["profile"]) and was_active:
                self.apply_profile("Live")

    def write_profiles(self, new_profiles, active):
        try:
            write_json(PROFILES, new_profiles)
        except OSError as e:
            QMessageBox.warning(self, NAME, f"Could not save the profiles: {e}")
            return False
        self.profiles, self.profiles_changed = new_profiles, False
        self.cfg["profile"] = active
        self.rebuild_profiles()
        self.sync()
        self.save_later.start()
        return True

    def rotate(self):
        self.change("rotation", str((int(self.cfg["rotation"]) + 90) % 360))

    def save(self):
        try:
            write_json(CONFIG, self.cfg)
            if self.profiles_changed:
                write_json(PROFILES, self.profiles)
                self.profiles_changed = False
        except OSError:
            self.l_detail.setText("Could not save the settings")

    # ---- camera

    def start(self):
        # the new engine stops the previous one when ready, without freezing the window
        self.engine = self.last_engine = Engine(self.cfg, self.output, self.last_engine, self.options)
        self.show_state()

    def turn_off(self):
        self.engine.stop()
        self.engine = self.on_air = None
        self.webcam.pause()
        self.show_state()

    def toggle_camera(self):
        if self.engine and not self.engine.error:
            self.turn_off()
        else:
            self.start()

    def open_clean_window(self):
        if not self.clean_window.isVisible():
            if self.on_air:
                size = self.on_air.output
            elif self.device:
                cam = self.device.camera(self.cfg["camera"])
                size = output_size(*cam.qualities()[self.cfg["quality"]][:2], self.cfg["rotation"])
            else:
                size = 1920, 1080
            self.clean_window.fit(size)
        self.clean_window.showNormal()
        self.clean_window.raise_()

    def tick(self):
        if self.engine and self.engine.device and self.engine.device != self.device:
            self.device_found(self.engine.device)
        if self.engine and self.engine.number and self.on_air is not self.engine:
            self.on_air, self.seen = self.engine, -1
        m = self.on_air
        if m and m.number != self.seen:
            self.seen = m.number
            for v in (self.video, self.clean_window):
                if v.isVisible() and not v.window().isMinimized():
                    v.display(m.frame)
        self.show_state()

    def show_state(self):
        m = self.engine
        notice = help_text = detail = extra = ""
        by_usb = self.cfg["connection"] == "usb"
        if not m:
            color, state, notice = "#80848e", "Off", "Camera is off"
            help_text = "Use the green button to turn it on."
        elif m.error:
            self.on_air = None
            self.webcam.pause()
            color, state, help_text = RED, "No image", m.error
            notice = {"usb": "Connect the phone with the USB cable", "authorize": "Authorize this computer",
                     "wifi": "Phone not found on Wi-Fi"}.get(m.error_kind, "Could not open the camera")
            if m.error_kind == "usb":
                help_text = "To use the cable, USB debugging must be turned on in the phone."
                extra = "How to turn on USB debugging"
            elif m.error_kind == "wifi":
                help_text += " If it was restarted, set it up again over the cable."
                extra = "Set up Wi-Fi"
        elif m.number == 0 and self.on_air:
            color, state, detail = YELLOW, "Switching...", "The image will be right back"
        elif m.number == 0:
            color, state, notice = YELLOW, "Connecting", "Connecting to the phone..."
            help_text = "USB debugging must be turned on in the phone." if by_usb else self.cfg["wifi"]
        else:
            color, state = GREEN, "Live"
            detail = f"{m.output[0]}×{m.output[1]}" + (f"  •  {m.fps} fps" if m.fps else "")
        on_air = self.webcam.state == "active"
        if not self.cfg["webcam"]:
            webcam = "Off. Turn it on to use the image in Discord, Zoom, OBS, etc."
        elif self.webcam.state == "busy":
            webcam = "Busy. Stop the virtual camera in OBS."
        elif self.webcam.state == "missing":
            webcam = "OBS webcam not found. Install OBS Studio."
        elif self.webcam.state == "failed":
            webcam = "Windows blocked the virtual camera. Trying again..."
        elif on_air:
            webcam = "On air. In other apps, choose <b>OBS Virtual Camera</b>."
        else:
            webcam = "Starts as soon as the phone's image arrives."

        current = (color, state, detail, notice, help_text, extra, webcam, on_air)
        if current == getattr(self, "_state", None):
            return
        self._state = current
        self.dot.setStyleSheet(f"background: {color}; border-radius: 5px;")
        self.l_state.setText(state)
        self.l_detail.setText(detail)
        self.l_detail.setVisible(bool(detail))
        self.l_notice.setText(notice)
        self.l_help.setText(help_text)
        self.l_notice.setVisible(bool(notice))
        self.l_help.setVisible(bool(help_text))
        self.b_retry.setVisible(bool(m and m.error))
        self.b_help.setVisible(bool(extra))
        self.b_help.setText(extra)
        self.l_webcam.setText(webcam)
        self.q_virtual.setProperty("active", on_air)
        self.q_virtual.style().polish(self.q_virtual)
        if notice:
            self.video.display(None)
            self.clean_window.display(None)
        turn_on = not m or bool(m.error)
        self.b_power.setProperty("off", turn_on)
        self.b_power.setToolTip("Turn camera on" if turn_on else "Turn camera off")
        self.b_power.style().polish(self.b_power)

    def closeEvent(self, e):
        self.clock.stop()
        self.watcher.stop()
        self.save()
        self.hide()
        self.clean_window.close()
        if self.last_engine:
            self.last_engine.stop()
            self.last_engine.wait(8)
        self.output.close()
        self.webcam.close()
        e.accept()
        QApplication.quit()


def main():
    # group the window under its own icon in the taskbar
    ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID(NAME)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setStyleSheet(STYLE)
    app.setWindowIcon(app_icon())
    window = MainWindow()
    dark_title_bar(window)
    dark_title_bar(window.clean_window)
    window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
