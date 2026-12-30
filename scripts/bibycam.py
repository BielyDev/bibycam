# SPDX-License-Identifier: GPL-3.0-or-later
"""BiByCam: user interface."""
import functools
import signal
import sys
import threading
import time
from html import escape
from pathlib import Path

import cv2
import numpy as np
from PySide6.QtCore import (
    QByteArray, QEvent, QLibraryInfo, QPoint, QPointF, QRectF, QRegularExpression, QSize, QStandardPaths, Qt, QTimer, QTranslator, QUrl,
    Signal)
from PySide6.QtGui import QColor, QDesktopServices, QFontDatabase, QIcon, QImage, QKeySequence, QPainter, QRegularExpressionValidator, QPainterPath, QPen, QPixmap, QShortcut
from PySide6.QtSvg import QSvgRenderer
from PySide6.QtWidgets import (
    QAbstractButton, QApplication, QButtonGroup, QColorDialog, QComboBox, QDialog, QFileDialog, QFrame,
    QHBoxLayout, QLabel, QLineEdit, QListView, QMenu, QMessageBox, QPlainTextEdit, QPushButton, QScrollArea, QSizePolicy, QSlider,
    QStackedWidget, QToolButton, QVBoxLayout, QWidget)

import border
import device as devices
import effect_drag
import effects
import history
import pc_camera
import hotkeys
import i18n
import paths
import qr
import theme
from capture import (
    ADJUSTMENTS, CONFIG, CROPS, DEFAULTS, LIVE_LOOK, MIN_CROP, OWN_CAMERAS, PROFILES, WIFI_MBPS, CameraError, Engine, Output, Phone,
    Webcam, crop_box, from_look, load_config, load_profiles, look, output_size, set_up_wifi, stop_included_adb, stop_lost_adb, switch_source, turn_area, valid_area, wifi_address,
    write_json)
from i18n import tr
from recorder import Recorder, save_photo
from system import WINDOWS, open_folder, paint_title_bar, set_up_process, show_in_folder
from theme import C

NAME = "BiByCam"
VERSION = "1.6.0"
WEBSITE = "https://bielydev.itch.io/bibycam"
SUPPORT = "https://ko-fi.com/biely"

# built-in profiles: the original keeps the current camera, quality, fps and mirroring
NEUTRAL = dict(rotation="0", zoom=0, effects=[], crop="none", crop_area=DEFAULTS["crop_area"], **border.DEFAULTS)
BUILTIN = {
    "Live": {**NEUTRAL, **LIVE_LOOK},
    "Natural": {**NEUTRAL, **dict.fromkeys(ADJUSTMENTS, 0.0)},
}

ICONS = {
    "usb": '<path d="M8 3h8v6H8zM6 9h12v4a6 6 0 0 1-12 0zM12 19v3"/>',
    "wifi": '<path d="M2 9a15 15 0 0 1 20 0M5.5 12.8a10 10 0 0 1 13 0M9 16.4a5 5 0 0 1 6 0M12 20h.01"/>',
    "browser": '<circle cx="12" cy="12" r="9"/><path d="M3 12h18M12 3c5 5 5 13 0 18M12 3c-5 5-5 13 0 18"/>',
    "pc": '<rect x="2" y="4" width="20" height="13" rx="2"/><path d="M8 21h8M12 17v4"/>',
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
    "settings": '<circle cx="12" cy="12" r="3.2"/>'
                '<path d="M12 2.5v3M12 18.5v3M2.5 12h3M18.5 12h3M5.3 5.3l2.1 2.1'
                'M16.6 16.6l2.1 2.1M5.3 18.7l2.1-2.1M16.6 7.4l2.1-2.1"/><circle cx="12" cy="12" r="6.6"/>',
    "photo": '<path d="M4 7h3.5L9.5 4h5l2 3H20a2 2 0 0 1 2 2v9a2 2 0 0 1-2 2H4'
             'a2 2 0 0 1-2-2V9a2 2 0 0 1 2-2z"/><circle cx="12" cy="13" r="3.6"/>',
    "record": '<circle cx="12" cy="12" r="7" fill="currentColor"/>',
    "stop": '<rect x="6" y="6" width="12" height="12" rx="2" fill="currentColor"/>',
    "keyboard": '<rect x="2" y="6" width="20" height="12" rx="2"/>'
                '<path d="M6 10h.01M10 10h.01M14 10h.01M18 10h.01M8 14h8"/>',
    "phone": '<rect x="6" y="2" width="12" height="20" rx="2.5"/><path d="M11 18h2"/>',
    "folder": '<path d="M3 19V6a2 2 0 0 1 2-2h4l2 3h8a2 2 0 0 1 2 2v10a2 2 0 0 1-2 2H5a2 2 0 0 1-2-2z"/>',
    "about": '<circle cx="12" cy="12" r="9"/><path d="M12 11v5M12 7.8h.01"/>',
    "image": '<rect x="3" y="4" width="18" height="16" rx="2"/><circle cx="8.5" cy="9.5" r="1.6"/>'
             '<path d="M21 16l-5-5L6 20"/>',
    "effects": '<path d="M10 4l1.9 5.1L17 11l-5.1 1.9L10 18l-1.9-5.1L3 11l5.1-1.9zM19 3v4M17 5h4M19 17v4M17 19h4"/>',
    "border": '<rect x="3" y="3" width="18" height="18" rx="4"/><rect x="7.5" y="7.5" width="9" height="9" rx="1.5"/>',
    "remove": '<path d="M6 6l12 12M18 6L6 18"/>',
    "power": '<path d="M12 2v10M18.4 6.6a9 9 0 1 1-12.8 0"/>',
}


def pixmap_svg(name, color, size=20, dpr=2):
    drawing = ICONS[name].replace("currentColor", color)
    svg = (f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 24 24" fill="none" stroke="{color}" '
           f'stroke-width="2" stroke-linecap="round" stroke-linejoin="round">{drawing}</svg>')
    pm = QPixmap(size * dpr, size * dpr)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    QSvgRenderer(QByteArray(svg.encode())).render(p)
    p.end()
    pm.setDevicePixelRatio(dpr)
    return pm


@functools.cache
def icon(name, color, active_color=None, disabled="#5c5e66"):
    ic = QIcon(pixmap_svg(name, color))
    ic.addPixmap(pixmap_svg(name, disabled), QIcon.Mode.Disabled)
    if active_color:
        ic.addPixmap(pixmap_svg(name, active_color), QIcon.Mode.Normal, QIcon.State.On)
    return ic


def app_icon():
    camera = QIcon(str(paths.APP / "images" / "BiByCam.ico"))
    if camera.availableSizes():
        return camera
    pm = QPixmap(64, 64)
    pm.fill(Qt.GlobalColor.transparent)
    p = QPainter(pm)
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(Qt.PenStyle.NoPen)
    p.setBrush(QColor("#ffa578"))
    p.drawRoundedRect(0, 0, 64, 64, 18, 18)
    p.drawPixmap(14, 14, pixmap_svg("camera", "#371b25", 36, 1))
    p.end()
    return QIcon(pm)


def media_folder(kind):
    """BiByCam folder inside the system's own "Pictures", "Movies" or "Documents", even if they were moved."""
    place = QStandardPaths.writableLocation(getattr(QStandardPaths.StandardLocation, f"{kind}Location"))
    return Path(place) / NAME


def open_media_folder(kind):
    folder = media_folder(kind)
    folder.mkdir(parents=True, exist_ok=True)
    open_folder(folder)


def label(text, name):
    r = QLabel(text)
    r.setObjectName(name)
    return r


def code_picture(text):
    code = np.pad(1 - qr.matrix(text), 3, constant_values=1).astype(np.uint8) * 255
    side = 190 // len(code) * len(code)
    code = np.ascontiguousarray(np.kron(code, np.ones((side // len(code),) * 2, np.uint8)))
    return QPixmap.fromImage(QImage(code.data, side, side, side, QImage.Format.Format_Grayscale8).copy())


class Video(QWidget):
    """Show the latest frame, keeping its aspect ratio."""

    def __init__(self, radius=0, parent=None):
        super().__init__(parent)
        self.radius, self.frame, self.flash = radius, None, 0.0
        self.margin = 0  # free space above and below the image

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
            p.fillRect(self.rect(), QColor(C.video if self.radius else "#000000"))
            if self.frame is not None:
                self._paint_frame(p)
            left = self.flash - time.monotonic()
            if left > 0:  # a photo was just taken
                p.fillRect(self.rect(), QColor(255, 255, 255, round(min(left / 0.2, 1) * 170)))
            if self.radius and C.video_border:
                p.setClipping(False)
                p.setPen(QPen(QColor(C.video_border), 3))
                p.setBrush(Qt.BrushStyle.NoBrush)
                p.drawRoundedRect(QRectF(self.rect()).adjusted(1.5, 1.5, -1.5, -1.5), self.radius, self.radius)

    def room(self):
        """Largest size the image can have here, in pixels of the screen."""
        dpr = self.devicePixelRatioF()
        return self.width() * dpr, max(self.height() - 2 * self.margin, 40) * dpr

    def _paint_frame(self, p):
        img, dpr = self.frame, self.devicePixelRatioF()
        h, w = img.shape[:2]
        lw, lh = self.room()
        scale = min(lw / w, lh / h)
        nw, nh = max(1, round(w * scale)), max(1, round(h * scale))
        if (nw, nh) != (w, h):
            img = cv2.resize(img, (nw, nh),
                             interpolation=cv2.INTER_AREA if scale < 1 else cv2.INTER_LINEAR)
        qimg = QImage(img.data, nw, nh, nw * 3, QImage.Format.Format_BGR888)
        qimg.setDevicePixelRatio(dpr)
        p.drawImage(QPointF((lw - nw) / 2 / dpr, (lh - nh) / 2 / dpr + self.margin), qimg)

    def image_rect(self):
        """Where the image is drawn, in the same units as the mouse."""
        if self.frame is None:
            return QRectF()
        h, w = self.frame.shape[:2]
        space = max(self.height() - 2 * self.margin, 40)
        scale = min(self.width() / w, space / h)
        return QRectF((self.width() - w * scale) / 2, (space - h * scale) / 2 + self.margin, w * scale, h * scale)


class CropEditor(QWidget):
    """Rectangle over the image to choose the crop: drag the sides and corners, or the middle to move it."""

    chosen = Signal(list)  # when the mouse is released
    REACH = 14  # how close to a side the mouse has to be

    def __init__(self, video):
        super().__init__(video)
        self.video = video
        self.area = [0.0, 0.0, 1.0, 1.0]
        self.grip = None  # (sides being dragged, where it started, the area then)
        self.setMouseTracking(True)
        self.setAccessibleName(tr("Crop"))
        self.hide()

    def box(self):
        r, (x, y, w, h) = self.video.image_rect(), self.area
        return QRectF(r.x() + x * r.width(), r.y() + y * r.height(), w * r.width(), h * r.height())

    def _sides(self, p):
        """(-1, 0 or 1 across, the same down), (0, 0) in the middle, or None outside."""
        b, reach = self.box(), self.REACH
        if not b.adjusted(-reach, -reach, reach, reach).contains(p):
            return None

        def side(value, low, high):
            near = min(reach, (high - low) / 3) if low <= value <= high else reach
            return -1 if value - low <= near else 1 if high - value <= near else 0
        return side(p.x(), b.left(), b.right()), side(p.y(), b.top(), b.bottom())

    def _show_cursor(self, sides):
        shape = Qt.CursorShape
        self.setCursor(shape.ArrowCursor if sides is None else shape.SizeAllCursor if sides == (0, 0) else
                       shape.SizeHorCursor if not sides[1] else shape.SizeVerCursor if not sides[0] else
                       shape.SizeFDiagCursor if sides[0] == sides[1] else shape.SizeBDiagCursor)

    def mousePressEvent(self, e):
        sides = self._sides(e.position())
        if e.button() == Qt.MouseButton.LeftButton and sides is not None:
            self.grip = sides, e.position(), list(self.area)

    def mouseMoveEvent(self, e):
        if not self.grip:
            self._show_cursor(self._sides(e.position()))
            return
        r = self.video.image_rect()
        if r.isEmpty():
            return
        sides, start, area = self.grip
        moved = e.position() - start
        for i, (side, change) in enumerate(zip(sides, (moved.x() / r.width(), moved.y() / r.height()))):
            low, high = area[i], area[i] + area[i + 2]
            if sides == (0, 0):
                low = min(max(low + change, 0.0), 1 - area[i + 2])
                high = low + area[i + 2]
            elif side < 0:
                low = min(max(low + change, 0.0), high - MIN_CROP)
            elif side > 0:
                high = max(min(high + change, 1.0), low + MIN_CROP)
            self.area[i], self.area[i + 2] = low, high - low
        self.update()

    def mouseReleaseEvent(self, e):
        if self.grip and e.button() == Qt.MouseButton.LeftButton:
            self.grip = None
            self.chosen.emit(valid_area(self.area))

    def paintEvent(self, _e):
        r, b = self.video.image_rect(), self.box()
        if r.isEmpty():
            return
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            outside = QPainterPath()
            outside.setFillRule(Qt.FillRule.OddEvenFill)
            outside.addRect(r)
            outside.addRect(b)
            p.fillPath(outside, QColor(0, 0, 0, 150))
            p.setPen(QPen(QColor(255, 255, 255, 70), 1))
            for n in (1, 2):
                x, y = b.x() + b.width() * n / 3, b.y() + b.height() * n / 3
                p.drawLine(QPointF(x, b.top()), QPointF(x, b.bottom()))
                p.drawLine(QPointF(b.left(), y), QPointF(b.right(), y))
            p.setPen(QPen(QColor(C.fill), 2))
            p.drawRect(b)
            p.setPen(QPen(QColor("#000000"), 1))
            p.setBrush(QColor("#ffffff"))
            middle = b.center()
            for x in (b.left(), middle.x(), b.right()):
                for y in (b.top(), middle.y(), b.bottom()):
                    if (x, y) != (middle.x(), middle.y()):
                        p.drawEllipse(QPointF(x, y), 5.5, 5.5)


class Preview(Video):
    """The image in the main window, with controls over it: neither the webcam nor the files show them."""

    def __init__(self):
        super().__init__(radius=10)
        self.above = None  # widget at the top
        self.editor = CropEditor(self)

    def arrange(self):
        self.editor.setGeometry(self.rect())
        if self.above:
            size = self.above.sizeHint()
            self.above.setGeometry(round((self.width() - size.width()) / 2), 12, size.width(), size.height())

    def resizeEvent(self, e):
        super().resizeEvent(e)
        self.arrange()


class KeyButton(QPushButton):
    """Shows the keys of an action. After a click, the next keys pressed become the new ones."""

    def __init__(self, main, action):
        super().__init__(objectName="key")
        self.main, self.action = main, action
        self.listening = False
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAutoDefault(False)
        self.clicked.connect(self._clicked)
        self.show_keys()

    def show_keys(self):
        keys = self.main.cfg["shortcuts"].get(self.action)
        self.setText(tr("Press the keys...") if self.listening else hotkeys.display(keys) if keys else tr("None"))
        self.setProperty("listening", self.listening)
        self.setProperty("empty", not keys)
        self.style().polish(self)

    def _clicked(self):
        if self.listening:
            self.stop()
            return
        self.listening = True
        self.main.shortcuts.release()  # or the current keys would run their action
        self.setFocus()
        self.grabKeyboard()
        self.show_keys()

    def stop(self, keys=None):
        """Stop listening. "" removes the keys and None keeps the ones there were."""
        if not self.listening:
            return
        self.listening = False
        self.releaseKeyboard()
        if keys is None:
            self.main.apply_shortcuts()
        else:
            error = self.main.set_shortcut(self.action, keys)
            self.window().show_key_help(error)
        self.show_keys()

    def event(self, e):
        if self.listening and e.type() in (QEvent.Type.ShortcutOverride, QEvent.Type.KeyPress):
            e.accept()
            if e.type() == QEvent.Type.KeyPress and not e.isAutoRepeat():
                self._pressed(e)
            return True
        return super().event(e)

    def _pressed(self, e):
        if e.modifiers() == Qt.KeyboardModifier.NoModifier and e.key() == Qt.Key.Key_Escape:
            self.stop()
        elif e.modifiers() == Qt.KeyboardModifier.NoModifier and e.key() in (Qt.Key.Key_Backspace, Qt.Key.Key_Delete):
            self.stop("")
        elif keys := hotkeys.from_event(e):
            self.stop(keys)

    def focusOutEvent(self, e):
        self.stop()
        super().focusOutEvent(e)

    def hideEvent(self, e):
        self.stop()
        super().hideEvent(e)


class Center(QFrame):
    """Background of the middle area; some themes draw a grid on it."""

    def paintEvent(self, e):
        super().paintEvent(e)
        if C.grid:
            with QPainter(self) as p:
                p.setPen(QPen(QColor(C.grid), 3))
                for x in range(60, self.width(), 100):
                    p.drawLine(x, 0, x, self.height())
                for y in range(60, self.height(), 100):
                    p.drawLine(0, y, self.width(), y)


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
            p.setPen(QPen(QColor(C.focus), 2) if self.hasFocus() else Qt.PenStyle.NoPen)
            p.setBrush(QColor(C.switch_on if self.isChecked() else C.switch_off))
            p.drawRoundedRect(QRectF(1, 1, 38, 22), 11, 11)
            p.setPen(Qt.PenStyle.NoPen)
            p.setBrush(QColor(C.switch_on_knob if self.isChecked() else "#ffffff"))
            p.drawEllipse(QRectF(20 if self.isChecked() else 4, 4, 16, 16))


class NumberField(QLineEdit):
    """A number to type beside the buttons with the usual ones. Highlighted while it is the one in use."""

    chosen = Signal(str)

    def __init__(self, text):
        super().__init__(objectName="segmentField")
        self.number = ""
        self.setPlaceholderText(text)
        self.setAlignment(Qt.AlignmentFlag.AlignCenter)
        self.setMaxLength(4)
        self.setMinimumWidth(0)
        self.setValidator(QRegularExpressionValidator(QRegularExpression("[0-9]*"), self))
        self.returnPressed.connect(self.clearFocus)  # which applies it

    def show_number(self, number):
        self.number = number
        if not self.hasFocus():  # otherwise the person is typing
            self.setText(number)
        self.setProperty("used", bool(number))
        self.style().unpolish(self)
        self.style().polish(self)

    def focusInEvent(self, e):
        super().focusInEvent(e)
        QTimer.singleShot(0, self.selectAll)  # after the click, which would undo it

    def focusOutEvent(self, e):
        super().focusOutEvent(e)
        if self.text() != self.number:
            self.chosen.emit(self.text())

    def keyPressEvent(self, e):
        if e.key() == Qt.Key.Key_Escape:
            self.setText(self.number)
            self.clearFocus()
        else:
            super().keyPressEvent(e)


class Slider(QSlider):
    """Bar filled from zero; double-click restores the default."""

    MARGIN = 8
    presses = 0  # of all the bars: each one starts a new step to undo

    def __init__(self, minimum, maximum, page_step=10, default=0):
        super().__init__(Qt.Orientation.Horizontal)
        self.default = default
        self.setRange(minimum, maximum)
        self.setPageStep(page_step)
        self.setFixedHeight(22)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.setToolTip(tr("Double-click to restore the default"))

    def _x(self, value):
        fraction = (value - self.minimum()) / (self.maximum() - self.minimum())
        return self.MARGIN + fraction * (self.width() - 2 * self.MARGIN)

    def _go_to(self, x):
        fraction = (x - self.MARGIN) / (self.width() - 2 * self.MARGIN)
        self.setValue(round(self.minimum() + fraction * (self.maximum() - self.minimum())))

    def mousePressEvent(self, e):
        if e.button() == Qt.MouseButton.LeftButton:
            Slider.presses += 1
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
            p.setBrush(QColor(C.track))
            p.drawRoundedRect(QRectF(self.MARGIN, middle - 3, self.width() - 2 * self.MARGIN, 6), 3, 3)
            p.setBrush(QColor(C.fill))
            p.drawRoundedRect(QRectF(min(x, zero), middle - 3, abs(x - zero), 6), 3, 3)
            if self.hasFocus() or C.handle_border:
                p.setPen(QPen(QColor(C.focus if self.hasFocus() else C.handle_border), 2.5 if C.cards else 2))
            p.setBrush(QColor(C.handle))
            p.drawEllipse(QPointF(x, middle), 7, 7)


class Picker(QComboBox):
    def __init__(self, parent=None):
        super().__init__(parent)
        self.setView(QListView())  # the default view ignores the item style

    def wheelEvent(self, e):
        e.ignore()

    def paintEvent(self, e):
        super().paintEvent(e)
        with QPainter(self) as p:
            paint_arrow(p, self)


class SourceRow(QPushButton):
    """One way to connect a camera: icon, name and what it is for."""

    def __init__(self, picture, name, detail):
        super().__init__(objectName="source")
        self.picture = picture
        self.setCheckable(True)
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setAccessibleName(name)
        self.setAccessibleDescription(detail)
        self.icon_label, self.name, self.detail = QLabel(), QLabel(name), QLabel(detail)
        self.detail.setWordWrap(True)
        self.detail.setFixedWidth(270)
        texts = QVBoxLayout()
        texts.setSpacing(1)
        texts.addWidget(self.name)
        texts.addWidget(self.detail)
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 9, 12, 9)
        row.setSpacing(12)
        row.addWidget(self.icon_label)
        row.addLayout(texts, 1)
        for l in (self.icon_label, self.name, self.detail):
            l.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)

    def sizeHint(self):
        return self.layout().sizeHint()

    def mark(self, on):
        self.setChecked(on)
        color = C.menu_selected_text if on else C.menu_text
        self.icon_label.setPixmap(pixmap_svg(self.picture, color, 22))
        self.name.setStyleSheet(f"color: {color}; font-weight: 600;")
        self.detail.setStyleSheet(f"color: {color}; font-size: 12px;")

    def nextCheckState(self):
        pass  # only mark() changes it


class SourceButton(QPushButton):
    """Shows how the camera is connected, and opens the list to choose another way."""

    def __init__(self, choose):
        super().__init__(objectName="sourceButton")
        self.setCursor(Qt.CursorShape.PointingHandCursor)
        self.setIconSize(QSize(18, 18))
        self.list = QFrame(self, Qt.WindowType.Popup, objectName="sourceList")
        self.list.setAttribute(Qt.WidgetAttribute.WA_NoMouseReplay)  # a click on the button closes it, and only that
        box = QVBoxLayout(self.list)
        box.setContentsMargins(8, 8, 8, 8)
        box.setSpacing(3)
        self.rows = {}
        for kind, picture, name, detail in (
                ("", "", tr("PHONE"), ""),
                ("usb", "usb", tr("USB cable"), tr("Android. Best quality and lowest delay.")),
                ("wifi", "wifi", "Wi-Fi", tr("Android. Without the cable, after setting it up once.")),
                ("browser", "browser", tr("Browser"), tr("Scan a code with the phone, with nothing to set up. "
                                                          "Experimental.")),
                ("", "", tr("COMPUTER"), ""),
                ("pc", "pc", tr("Camera of the PC"), tr("Webcam, capture card or another virtual camera."))):
            if not kind:
                title = label(name, "section")
                title.setContentsMargins(12, 6, 0, 2)
                box.addWidget(title)
                continue
            row = self.rows[kind] = SourceRow(picture, name, detail)
            row.clicked.connect(lambda _=0, k=kind: (self.list.hide(), choose(k)))
            box.addWidget(row)
        self.clicked.connect(self.open)

    def show_kind(self, kind):
        for k, row in self.rows.items():
            row.mark(k == kind)
        row = self.rows[kind]
        self.setText(f"  {row.name.text()}")
        self.setIcon(icon(row.picture, C.field_text))
        self.setAccessibleName(f"{tr('Connection')}: {row.name.text()}")
        self.setToolTip(row.detail.text())
        self.kind = kind

    def open(self):
        self.list.adjustSize()
        self.list.move(self.mapToGlobal(QPoint(0, self.height() + 6)))
        self.list.show()
        self.rows[self.kind].setFocus()

    def sizeHint(self):
        return super().sizeHint() + QSize(20, 0)  # the arrow

    def paintEvent(self, e):
        super().paintEvent(e)
        with QPainter(self) as p:
            paint_arrow(p, self)


def paint_arrow(p, widget):
    p.setRenderHint(QPainter.RenderHint.Antialiasing)
    p.setPen(QPen(QColor(C.field_muted), 2, Qt.PenStyle.SolidLine, Qt.PenCapStyle.RoundCap,
                  Qt.PenJoinStyle.RoundJoin))
    x, y = widget.width() - 18, widget.height() / 2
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
        self.setToolTip(tr("Choose color"))
        self.clicked.connect(self.choose)

    def display(self, color):
        self.color = color
        self.update()

    def choose(self):
        before = self.color
        Slider.presses += 1
        d = QColorDialog(QColor(before), self.window())
        d.setWindowTitle(self.title)
        d.setOption(QColorDialog.ColorDialogOption.DontUseNativeDialog)
        d.currentColorChanged.connect(lambda c: self.changed.emit(c.name()))
        paint_title_bar(d)
        if not d.exec():
            self.changed.emit(before)

    def paintEvent(self, _e):
        with QPainter(self) as p:
            p.setRenderHint(QPainter.RenderHint.Antialiasing)
            p.setPen(QPen(QColor(C.focus if self.hasFocus() else C.field_border), 1.5))
            p.setBrush(QColor(C.field))
            p.drawRoundedRect(QRectF(self.rect()).adjusted(1, 1, -1, -1), 6, 6)
            p.setPen(QPen(QColor(C.field_border), 1))
            p.setBrush(QColor(self.color))
            p.drawRoundedRect(QRectF(6, 6, 16, 16), 4, 4)
            p.setPen(QColor(C.field_text))
            font = p.font()
            font.setPixelSize(12)
            p.setFont(font)
            p.drawText(QRectF(28, 0, 60, 28), Qt.AlignmentFlag.AlignVCenter, self.color)


class Section(QFrame):
    """A group of controls in the right panel, with an optional title."""

    def __init__(self, title=""):
        super().__init__(objectName="sectionCard")
        margin = 14 if C.cards else 0
        self.inner = QVBoxLayout(self)
        self.inner.setContentsMargins(margin, margin, margin, margin)
        self.inner.setSpacing(10)
        if title:
            self.inner.addWidget(label(title, "section"))


class UsbDialog(QDialog):
    """USB debugging, step by step."""

    STEPS = (
        "Open <b>Settings &gt; About phone</b> and tap <b>Build number</b> 7 times. "
        "On some phones it is under <b>Software information</b>.",
        "Go back to Settings and open <b>Developer options</b>. On some phones, "
        "it is under <b>System</b>.",
        "Turn on <b>USB debugging</b>.",
        "Plug in the cable, unlock the phone and tap <b>Allow</b>.",
    )

    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle(tr("USB debugging"))
        self.setFixedWidth(460)
        d = QVBoxLayout(self)
        d.setContentsMargins(24, 22, 24, 18)
        d.setSpacing(12)
        d.addWidget(label(tr("How to turn on USB debugging"), "title"))
        for n, step in enumerate(self.STEPS, 1):
            t = label(f"{n}. {tr(step)}", "steps")
            t.setWordWrap(True)
            d.addWidget(t)
        note = label(tr("Some cables only charge: if the phone does not show up, try another one. "
                         "Only allow computers you trust, because debugging gives broad "
                         "access to the phone."), "muted")
        note.setWordWrap(True)
        d.addWidget(note)
        ok = QPushButton(tr("Got it"), objectName="primary")
        ok.setDefault(True)
        ok.clicked.connect(self.accept)
        d.addWidget(ok, 0, Qt.AlignmentFlag.AlignRight)
        paint_title_bar(self)


class WifiDialog(QDialog):
    """Choose the phone's network address, found over the cable or typed in."""

    ready = Signal(str, str)  # address, error

    def __init__(self, parent, address, before):
        super().__init__(parent)
        self.before = before  # turns the camera off before touching the phone's adb
        self.setWindowTitle(tr("Wi-Fi connection"))
        self.setFixedWidth(460)
        d = QVBoxLayout(self)
        d.setContentsMargins(24, 22, 24, 18)
        d.setSpacing(10)
        d.addWidget(label(tr("Connect over Wi-Fi"), "title"))
        self._add_text(d, tr("The phone and the PC must be on the same network. The cable is only needed "
                          "for setup, and again whenever the phone restarts."))
        self.b_cable = QPushButton(tr("Set up over the USB cable"), objectName="primary")
        self.b_cable.clicked.connect(self.by_cable)
        d.addWidget(self.b_cable)
        d.addSpacing(6)
        self._add_text(d, tr("Or, if it is already set up, type the phone's address:"))
        row = QHBoxLayout()
        self.field = QLineEdit(address)
        self.field.setPlaceholderText("192.168.0.10:5555")
        self.field.setAccessibleName(tr("Phone address"))
        self.b_use = QPushButton(tr("Connect"), objectName="secondary")
        self.b_use.clicked.connect(self.by_address)
        row.addWidget(self.field, 1)
        row.addWidget(self.b_use)
        d.addLayout(row)
        self.notice = label("", "error")
        self.notice.setWordWrap(True)
        d.addWidget(self.notice)
        self._add_text(d, tr("Only use this on networks you trust: while active, the phone accepts debugging "
                          "requests over the network. Restarting the phone turns it off."))
        for b in (self.b_cable, self.b_use):
            b.setAutoDefault(False)
        self.field.returnPressed.connect(self.by_address)
        self.ready.connect(self._finished)
        paint_title_bar(self)

    def _add_text(self, d, text):
        t = label(text, "muted")
        t.setWordWrap(True)
        d.addWidget(t)

    def by_address(self):
        self.address = wifi_address(self.field.text())
        if self.address:
            self.accept()
        else:
            self.notice.setText(tr("Type an address like 192.168.0.10:5555."))

    def by_cable(self):
        self.setEnabled(False)
        self.notice.setText("")
        self.b_cable.setText(tr("Setting up..."))
        wait = self.before()

        def work():
            try:
                wait()
                self.ready.emit(set_up_wifi(), "")
            except CameraError as e:
                self.ready.emit("", str(e))
            except Exception as e:
                self.ready.emit("", tr("Unexpected error: {error}").format(error=e))
        threading.Thread(target=work, daemon=True).start()

    def _finished(self, address, error):
        self.setEnabled(True)
        self.b_cable.setText(tr("Set up over the USB cable"))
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
        self.field.setPlaceholderText(tr("Profile name"))
        self.field.setAccessibleName(tr("Profile name"))
        self.field.selectAll()
        self.error = label("", "error")
        self.field.textChanged.connect(lambda _: self.error.setText(""))
        if validate:
            d.addWidget(self.field)
            d.addWidget(self.error)
        row = QHBoxLayout()
        row.addStretch()
        cancel = QPushButton(tr("Cancel"), objectName="secondary")
        cancel.setAutoDefault(False)
        cancel.clicked.connect(self.reject)
        ok = QPushButton(action, objectName="primary" if validate else "danger")
        ok.setDefault(True)
        ok.clicked.connect(self.confirm)
        row.addWidget(cancel)
        row.addWidget(ok)
        d.addLayout(row)
        paint_title_bar(self)

    def name(self):
        return " ".join(self.field.text().split())

    def confirm(self):
        error = self.validate(self.name()) if self.validate else ""
        if error:
            self.error.setText(error)
        else:
            self.accept()


class NewEffectDialog(Dialog):
    """Name and starting point of an effect."""

    def __init__(self, parent):
        super().__init__(parent, tr("Create effect"), tr("Create"),
                         tr("Effects are small programs in GLSL. Start from a ready-made one and change it: "
                            "the camera shows the result while you type."),
                         validate=lambda name: "" if name else tr("Type a name."))
        self.field.setPlaceholderText(tr("Effect name"))
        self.field.setAccessibleName(tr("Effect name"))
        self.start = Picker()
        self.start.setAccessibleName(tr("Start from: {name}").format(name=""))
        for name in effects.TEMPLATES:
            self.start.addItem(tr("Start from: {name}").format(name=tr(name)), name)
        self.layout().insertWidget(self.layout().indexOf(self.error), self.start)


class FolderDialog(Dialog):
    """Name of a folder and the effects that go in it."""

    def __init__(self, parent, items, chosen, validate):
        super().__init__(parent, tr("New folder"), tr("Create"), tr("Choose the effects that go in it."),
                         validate=validate)
        self.field.setPlaceholderText(tr("Folder name"))
        self.field.setAccessibleName(tr("Folder name"))
        self.boxes = []
        for i, name in items:
            box = QPushButton(name.replace("&", "&&"), objectName="segment")
            box.setCheckable(True)
            box.setChecked(i in chosen)
            box.setAutoDefault(False)
            box.setCursor(Qt.CursorShape.PointingHandCursor)
            box.toggled.connect(lambda _: self.error.setText(""))
            self.boxes.append((i, box))
            self.layout().insertWidget(self.layout().indexOf(self.error), box)

    def chosen(self):
        return [i for i, box in self.boxes if box.isChecked()]

    def confirm(self):
        if self.name() and not self.chosen():
            self.error.setText(tr("Choose at least one effect."))
        else:
            super().confirm()


class EffectEditor(QDialog):
    """Code of one of the user's effects. Everything typed is saved, and the camera shows it."""

    def __init__(self, main, file):
        super().__init__(main)
        self.main, self.file = main, file
        self.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.setWindowTitle(effects.read(file).name)
        self.resize(640, 560)
        d = QVBoxLayout(self)
        d.setContentsMargins(16, 16, 16, 14)
        d.setSpacing(10)
        self.code = QPlainTextEdit(effects.read(file).code, objectName="code")
        font = QFontDatabase.systemFont(QFontDatabase.SystemFont.FixedFont)
        font.setPixelSize(14)
        self.code.setFont(font)
        self.code.setTabStopDistance(self.code.fontMetrics().horizontalAdvance(" ") * 4)
        self.code.setLineWrapMode(QPlainTextEdit.LineWrapMode.NoWrap)
        self.code.setAccessibleName(tr("Effect code"))
        d.addWidget(self.code, 1)
        self.state = label("", "muted")
        self.state.setWordWrap(True)
        self.state.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
        d.addWidget(self.state)
        hint = label(tr("Lines that start with “uniform” and have a comment become controls in the panel. "
                        "The format is the same as Shadertoy."), "muted")
        hint.setWordWrap(True)
        row = QHBoxLayout()
        row.setSpacing(12)
        row.addWidget(hint, 1)
        done = QPushButton(tr("Done"), objectName="primary")
        done.setAutoDefault(False)
        done.clicked.connect(self.close)
        row.addWidget(done, 0, Qt.AlignmentFlag.AlignBottom)
        d.addLayout(row)
        self.problem = ""
        self.save_later = QTimer(self, singleShot=True, interval=500)
        self.save_later.timeout.connect(self.save)
        self.code.textChanged.connect(self.save_later.start)
        self.clock = QTimer(self, interval=300)
        self.clock.timeout.connect(self.show_state)
        self.clock.start()
        self.show_state()
        paint_title_bar(self)

    def save(self):
        self.save_later.stop()
        try:
            effects.save(self.file, self.code.toPlainText())
            self.problem = ""
        except OSError as e:
            self.problem = tr("Could not save the effect: {error}").format(error=e)

    def show_state(self):
        errors = self.main.output.errors
        error = self.problem or errors.get(self.file) or errors.get("", "")
        if not any(e["file"] == self.file and e["enabled"] for e in self.main.cfg["effects"]):
            text, error = tr("Add this effect to the list, or turn it on, to see the result."), self.problem
        elif not self.main.on_air:
            text = tr("Turn the camera on to see the result.")
        else:
            text = tr("The effect is working.")
        text = error or text
        if text != self.state.text():
            self.state.setText(text)
            self.state.setObjectName("error" if error else "muted")
            self.state.style().polish(self.state)

    def reject(self):
        self.close()  # Esc must also save

    def closeEvent(self, e):
        self.clock.stop()
        if self.save_later.isActive():
            self.save()
        super().closeEvent(e)


class SettingsDialog(QDialog):
    """App settings, in pages. Every change applies and is saved right away."""

    REOPEN = 2  # the theme or language changed: show it again with the new look

    def __init__(self, main, page=0):
        super().__init__(main)
        self.main = main
        self.setWindowTitle(tr("Settings"))
        outer = QHBoxLayout(self)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        side = QFrame(objectName="sidebar")
        side.setFixedWidth(210)
        self.nav = QVBoxLayout(side)
        self.nav.setContentsMargins(10, 18, 10, 14)
        self.nav.setSpacing(3)
        self.nav.addWidget(label(tr("Settings").upper(), "section"))
        self.nav.addSpacing(6)
        outer.addWidget(side)
        self.pages, self.b_pages = QStackedWidget(), QButtonGroup(self)
        outer.addWidget(self.pages, 1)

        self._page("settings", tr("General"))
        self._group(tr("APPEARANCE"))
        self.c_language = self._picker(tr("Language"), "language", i18n.available().items(), self._rebuild)
        self.c_theme = self._picker(tr("Theme"), "theme", ((k, tr(t["name"])) for k, t in theme.THEMES.items()),
                                    self._rebuild)
        self._group(tr("WINDOW"))
        self.i_start = self._switch(tr("Start the camera when the app opens"), "start_camera")
        self.i_top = self._switch(tr("Keep the window on top"), "on_top", main.keep_on_top)
        self._group(tr("PERFORMANCE"))
        self.c_hair = self._picker(
            tr("Hair effects"), "hair_search",
            (("light", tr("Economical")), ("balanced", tr("Balanced")), ("best", tr("Best"))), lambda: None,
            tr("How often the hair is looked for. Best follows fast movement, but uses more of the processor."))
        self.i_light = self._switch(
            tr("Automatic light mode"), "light_mode", detail=tr(
                "When the computer is overloaded, lowers the detail of the face search and then the fps, "
                "instead of stuttering."))

        self._page("keyboard", tr("Shortcuts"),
                   tr("They work even with another program in front, such as a game or a call.") if WINDOWS else
                   tr("They work while this window is in front."))
        self._group()
        self.b_keys = {}
        for action, text in hotkeys.ACTIONS.items():
            self.b_keys[action] = KeyButton(main, action)
            self.b_keys[action].setMinimumWidth(150)
            self._row(tr(text), self.b_keys[action],
                      tr("Another program is using these keys.") if action in main.shortcuts.failed else "")
        self.l_keys = label("", "muted")
        self.l_keys.setWordWrap(True)
        self.d.addWidget(self.l_keys)
        self.show_key_help()

        self._page("phone", tr("Phone"))
        self._group(tr("CONNECTION"))
        self._button(tr("USB debugging"), tr("How to turn on"), main.usb_help)
        self._button(tr("Wi-Fi connection"), tr("Set up"), self._then(main.open_wifi))
        self.c_mbps = self._picker(
            tr("Wi-Fi quality"), "wifi_mbps", ((n, f"{n} Mbps") for n in WIFI_MBPS),
            lambda: main.engine and main.cfg["connection"] == "wifi" and main.start(),
            tr("Higher looks better, but needs a stronger network."))
        self._group(tr("CAMERAS"))
        self._button(tr("Detect the cameras again"), tr("Detect"), self._then(main.detect_again),
                     tr("Use it if a camera or quality is missing."))

        self._page("folder", tr("Files"))
        self._group(tr("PHOTOS AND VIDEOS"))
        self._button(tr("Photos folder"), tr("Open"), lambda: open_media_folder("Pictures"))
        self._button(tr("Videos folder"), tr("Open"), lambda: open_media_folder("Movies"))
        self._group(tr("EFFECTS"))
        self._button(tr("My effects"), tr("Open"), main.open_my_effects,
                     tr("Effects you create or download. Updates do not touch them."))
        self._button(tr("Shaders folder"), tr("Open"), main.open_folder)

        self._page("about", tr("About"))
        self._group()
        self._button(f"{NAME} {VERSION}", tr("Website"), lambda: QDesktopServices.openUrl(QUrl(WEBSITE)),
                     tr("Free and open source, GPL v3 or later."))
        self._button(tr("Support the project"), "Ko-fi", lambda: QDesktopServices.openUrl(QUrl(SUPPORT)),
                     tr("BiByCam is free. If you like it, you can support me:"))

        self.nav.addStretch()
        for layout in self.layouts:
            layout.addStretch(1)
        self.b_pages.button(page).click()
        self.setFixedWidth(760)
        # small screens get a scroll bar; 60: title bar and a margin
        self.resize(760, min(590, main.screen().availableGeometry().height() - 60))
        paint_title_bar(self)

    def _then(self, function):
        """Close the settings before running something that shows its result in the main window."""
        def run():
            self.accept()
            function()
        return run

    def _page(self, icon_name, title, detail=""):
        """Start a page: the next groups and rows go in it."""
        area = QScrollArea(objectName="settings")
        area.setWidgetResizable(True)
        area.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        content = QWidget(objectName="content")
        area.setWidget(content)
        self.d = QVBoxLayout(content)
        self.d.setContentsMargins(24, 20, 24, 18)
        self.d.setSpacing(8)
        self.d.addWidget(label(title, "title"))
        if detail:
            text = label(detail, "muted")
            text.setWordWrap(True)
            self.d.addWidget(text)
        self.layouts = [*getattr(self, "layouts", []), self.d]
        n = self.pages.addWidget(area)
        b = QPushButton(f"  {title}", objectName="item")
        b.setCheckable(True)
        b.setAutoDefault(False)
        b.setIcon(icon(icon_name, C.muted, C.item_selected_text))
        b.setIconSize(QSize(18, 18))
        b.setMinimumHeight(38)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda: self.pages.setCurrentIndex(n))
        self.b_pages.addButton(b, n)
        self.nav.addWidget(b)

    def _group(self, title=""):
        """Start a card: the next rows go in it."""
        if title:
            self.d.addSpacing(8)
            self.d.addWidget(label(title, "section"))
        card = QFrame(objectName="card")
        self.rows = QVBoxLayout(card)
        self.rows.setContentsMargins(14, 4, 14, 4)
        self.rows.setSpacing(0)
        self.d.addWidget(card)

    def _row(self, text, widget, detail=""):
        if self.rows.count():
            line = QFrame(objectName="cardDivider")
            line.setFixedHeight(1)
            self.rows.addWidget(line)
        holder = QWidget()
        row, texts = QHBoxLayout(holder), QVBoxLayout()
        row.setContentsMargins(0, 8, 0, 8)
        row.setSpacing(12)
        holder.setMinimumHeight(50)
        texts.setSpacing(2)
        texts.addStretch()
        name = QLabel(text)
        name.setWordWrap(True)  # some languages need two lines
        texts.addWidget(name)
        if detail:
            text_below = label(detail, "muted")
            text_below.setWordWrap(True)
            texts.addWidget(text_below)
        texts.addStretch()
        row.addLayout(texts, 1)
        row.addWidget(widget)
        widget.setAccessibleName(text)
        self.rows.addWidget(holder)

    def show_key_help(self, error=""):
        self.l_keys.setObjectName("error" if error else "muted")
        self.l_keys.setText(error or tr("Click a shortcut and press one key, such as F9, or a combination, such as Alt+G. "
                                         "Esc cancels and Backspace removes it."))
        self.l_keys.style().polish(self.l_keys)

    def _picker(self, text, key, options, apply, detail=""):
        c = Picker()
        c.setMinimumWidth(170)
        for value, name in options:
            c.addItem(name, value)
        c.setCurrentIndex(c.findData(self.main.cfg[key]))

        def chosen():
            if c.currentData() != self.main.cfg[key]:
                self.main.change(key, c.currentData())
                apply()
        c.activated.connect(lambda _: chosen())
        self._row(text, c, detail)
        return c

    def _rebuild(self):
        self.main.build()
        self.done(self.REOPEN)

    def _switch(self, text, key, apply=None, detail=""):
        s = Switch()
        s.setChecked(self.main.cfg[key])
        s.clicked.connect(lambda on: (self.main.change(key, on), apply and apply(on)))
        self._row(text, s, detail)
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
        # the last phone, until one connects; the cameras of the PC are only known by looking for them
        self.devices = {"phone": devices.recall()}  # the last one of each kind of connection
        self.device = self.devices.get(self.kind())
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
        self.recorder = None  # the current recording, until its file is ready
        self.clean_window = CleanWindow()
        self.history = history.History()
        for keys, back in (("Ctrl+Z", True), ("Ctrl+Y", False), ("Ctrl+Shift+Z", False)):
            QShortcut(QKeySequence(keys), self).activated.connect(lambda b=back: self.travel(b))
        self.setObjectName("root")
        self.setAttribute(Qt.WidgetAttribute.WA_StyledBackground)
        self.setWindowTitle(f"{NAME} {VERSION}")
        self.resize(1320, 780)
        self.setMinimumSize(1000, 540)

        base = QVBoxLayout(self)
        base.setContentsMargins(0, 0, 0, 0)
        self.page = None
        self.save_later = QTimer(self, singleShot=True, interval=500)
        self.save_later.timeout.connect(self.save)
        self.clock = QTimer(self, interval=10)
        self.clock.setTimerType(Qt.TimerType.PreciseTimer)
        self.clock.timeout.connect(self.tick)
        self.message_path = None
        self.message_timer = QTimer(self, singleShot=True, interval=5000)
        self.message_timer.timeout.connect(lambda: self.b_message.hide())
        self.setFocusPolicy(Qt.FocusPolicy.ClickFocus)
        self.setFocus()
        self.watcher = QTimer(self, interval=700)  # notices shaders edited elsewhere
        self.watcher.timeout.connect(self.show_effects)
        self.watcher.timeout.connect(self.show_border_effect)
        self.shortcuts = hotkeys.Shortcuts(self)
        self.shortcuts.pressed.connect(self.run_shortcut, Qt.ConnectionType.QueuedConnection)
        self.apply_shortcuts()
        self.qt_texts = QTranslator(self)
        self.build()
        self.keep_on_top(self.cfg["on_top"])
        if self.cfg["start_camera"]:
            self.start()
        self.clock.start()
        self.watcher.start()

    # ---- layout

    def build(self):
        """Create the widgets with the current theme and language, replacing the previous ones."""
        i18n.use(self.cfg["language"])
        theme.use(self.cfg["theme"])
        app = QApplication.instance()
        app.removeTranslator(self.qt_texts)  # Qt's own texts, such as the color picker's
        if self.qt_texts.load(f"qtbase_{self.cfg['language']}",
                              QLibraryInfo.path(QLibraryInfo.LibraryPath.TranslationsPath)):
            app.installTranslator(self.qt_texts)
        app.setStyleSheet(theme.stylesheet(i18n.font()))

        old, self.page = self.page, QWidget()
        base = QHBoxLayout(self.page)
        base.setContentsMargins(0, 0, 0, 0)
        base.setSpacing(0)
        base.addWidget(self._build_sidebar())
        base.addWidget(self._build_center(), 1)
        base.addWidget(self._build_panel())
        # focus outline only for keyboard (Tab) navigation
        for b in self.page.findChildren(QAbstractButton):
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        self.layout().addWidget(self.page)
        self.page.show()
        if old:
            self.layout().removeWidget(old)
            old.hide()
            old.deleteLater()
        self.seen, self._state, self._capture = -1, None, None  # draw everything again
        self.sync()
        self.show_state()
        for _ in range(4):  # settle the nested layouts now, so they do not show squeezed for a moment
            app.sendPostedEvents(None, QEvent.Type.LayoutRequest.value)
        paint_title_bar(self)
        paint_title_bar(self.clean_window)

    def _icon_button(self, icon_name, tip, on_click=None, color=None):
        b = QToolButton(objectName="iconButton")
        b.setFixedSize(30, 30)
        b.setIconSize(QSize(18, 18))
        b.setIcon(icon(icon_name, color or C.muted))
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
            b.setIcon(icon("look" if name in BUILTIN else "profile", C.muted, C.item_selected_text))
            b.setIconSize(QSize(18, 18))
            b.setMinimumHeight(38)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.setFocusPolicy(Qt.FocusPolicy.TabFocus)
            b.clicked.connect(lambda _=0, n=name: self.apply_profile(n))
            inner = QHBoxLayout(b)
            inner.setContentsMargins(0, 0, 4, 0)
            inner.addStretch()
            more = self._icon_button("more", tr("Options for {name}").format(name=name))
            more.clicked.connect(lambda _=0, n=name, m=more: self.profile_menu(n).popup(
                m.mapToGlobal(m.rect().bottomLeft())))
            inner.addWidget(more)
            b.setContextMenuPolicy(Qt.ContextMenuPolicy.CustomContextMenu)
            b.customContextMenuRequested.connect(
                lambda p, n=name, o=b: self.profile_menu(n).popup(o.mapToGlobal(p)))
            b.more = more
            self.b_profiles[name] = b
            self.items.insertWidget(i if name in BUILTIN else i + 1, b)  # +1: the divider

    def profile_menu(self, name):
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        if name in BUILTIN:
            menu.addAction(tr("Reset profile"), lambda: self.reset_profile(name)).setEnabled(
                name in self.profiles)
        else:
            menu.addAction(tr("Rename"), lambda: self.rename_profile(name))
            menu.addSeparator()
            menu.addAction(tr("Delete"), lambda: self.delete_profile(name))
        return menu

    def _build_sidebar(self):
        w = QFrame(objectName="sidebar")
        w.setFixedWidth(200)
        outer = QVBoxLayout(w)
        outer.setContentsMargins(0, 0, 0, 0)
        upper = QVBoxLayout()
        upper.setContentsMargins(10, 18, 10, 10)
        upper.setSpacing(3)
        top = QHBoxLayout()
        top.setContentsMargins(8, 0, 2, 4)
        top.addWidget(label(tr("PROFILES"), "section"))
        top.addStretch()
        top.addWidget(self._icon_button(
            "add", tr("Save the current settings as a new profile"), self.new_profile))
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
        rows = QVBoxLayout(footer)
        rows.setContentsMargins(14, 8, 6, 10)
        rows.setSpacing(0)
        r = QHBoxLayout()
        r.setSpacing(8)
        self.dot = QLabel()
        self.dot.setFixedSize(10, 10)
        self.l_state = QLabel()
        self.l_state.setStyleSheet("font-weight: 600;")
        r.addWidget(self.dot)
        r.addWidget(self.l_state, 1)
        self.b_settings = self._icon_button("settings", tr("Settings"),
                                             lambda: QTimer.singleShot(0, self.open_settings))
        r.addWidget(self.b_settings)
        rows.addLayout(r)
        r = QHBoxLayout()
        self.l_detail = label("", "muted")
        self.l_detail.setWordWrap(True)
        r.addWidget(self.l_detail, 1)
        r.addStretch()  # keeps the version at the right while there is no detail
        version = self.b_version = QPushButton(f"v{VERSION}", objectName="version")
        version.setToolTip(tr("Open the web page of {name}").format(name=NAME))
        version.setCursor(Qt.CursorShape.PointingHandCursor)
        version.clicked.connect(lambda: QDesktopServices.openUrl(QUrl(WEBSITE)))
        r.addWidget(version)
        rows.addLayout(r)
        outer.addWidget(footer)
        return w

    def _round_button(self, icon_name, tip, on_click, checkable=False):
        b = QToolButton(objectName="round")
        b.setFixedSize(48, 48)
        b.setIconSize(QSize(20, 20))
        b.setIcon(icon(icon_name, C.round_icon, C.round_selected_icon, C.disabled))
        b.setCheckable(checkable)
        b.setToolTip(tip)
        b.setAccessibleName(tip)
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(on_click)
        return b

    def _build_center(self):
        w = Center(objectName="center")
        c = QVBoxLayout(w)
        c.setContentsMargins(16, 16, 16, 16)
        c.setSpacing(12)
        margin = 8 if C.cards else 0
        top_strip = QFrame(objectName="strip")
        top = QHBoxLayout(top_strip)
        top.setContentsMargins(margin, margin, margin, margin)
        self.b_source = SourceButton(self.switch_connection)
        self.b_connection = self.b_source.rows
        top.addWidget(self.b_source)
        self.c_camera = Picker()
        self.c_camera.setAccessibleName(tr("Camera"))
        self.c_camera.setMinimumWidth(130)
        self.c_camera.setMaximumWidth(230)
        self.c_camera.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Fixed)
        self.c_camera.setPlaceholderText(tr("Connect the phone"))
        self.c_camera.setIconSize(QSize(18, 18))
        self.c_camera.activated.connect(lambda _: self.switch_camera(self.c_camera.currentData()))
        top.addWidget(self.c_camera, 1)
        top.addStretch()
        top.addWidget(self._icon_button(
            "help", tr("How to turn on USB debugging"), self.usb_help, C.card_muted))
        c.addWidget(top_strip)

        self.video = Preview()
        self.video.editor.chosen.connect(lambda area: self.change("crop_area", area))
        self.video.setSizePolicy(QSizePolicy.Policy.Expanding, QSizePolicy.Policy.Expanding)
        c.addWidget(self.video, 1)

        notice = QVBoxLayout(self.video)
        notice.setSpacing(6)
        notice.addStretch()
        self.l_code = QLabel()  # QR code of the page for the phone
        self.l_code.hide()
        notice.addWidget(self.l_code, 0, Qt.AlignmentFlag.AlignCenter)
        self.l_notice = label("", "videoTitle")
        self.l_help = label("", "videoMuted")
        self.l_help.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)  # to copy the address
        for l in (self.l_notice, self.l_help):
            l.setAlignment(Qt.AlignmentFlag.AlignCenter)
            l.setWordWrap(True)
            notice.addWidget(l)
        self.b_retry = QPushButton(tr("Try again"), objectName="primary")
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

        # over the image, only in this window: neither the webcam nor the files show it
        self.b_message = QPushButton(objectName="message")
        self.b_message.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_message.clicked.connect(self._message_clicked)
        self.b_message.hide()
        self.l_recording = label("", "recording")
        self.b_photo = self._round_button("photo", tr("Take a photo"), self.take_photo)
        self.b_record = self._round_button("record", tr("Record video"), self.toggle_recording)
        for b in (self.b_photo, self.b_record):
            b.setObjectName("capture")
            b.setIconSize(QSize(24, 24))
        self.b_photo.setIcon(icon("photo", "#ffffff"))
        self.capture_bar = QWidget()
        buttons = QHBoxLayout(self.capture_bar)
        buttons.setContentsMargins(0, 0, 0, 0)
        buttons.setSpacing(12)
        buttons.addWidget(self.b_photo)
        buttons.addWidget(self.b_record)
        for x in (self.b_message, self.l_recording, self.capture_bar):
            notice.addWidget(x, 0, Qt.AlignmentFlag.AlignCenter)

        self.crop_bar = QFrame(self.video, objectName="overlay")
        options = QHBoxLayout(self.crop_bar)
        options.setContentsMargins(4, 4, 4, 4)
        options.setSpacing(2)
        self.crop_group = QButtonGroup(self.page)
        self.b_crop = {}
        for kind, text, tip in (("none", tr("Whole"), tr("Whole image, without a crop")),
                                ("square", "1:1", tr("Square crop")),
                                ("vertical", "9:16", tr("Vertical crop, as in short videos")),
                                ("custom", tr("Custom crop"), tr("Choose which part of the image appears"))):
            b = QPushButton(text, objectName="overlayOption")
            b.setCheckable(True)
            b.setToolTip(tip)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=0, k=kind: self.choose_crop(k))
            self.crop_group.addButton(b)
            self.b_crop[kind] = b
            options.addWidget(b)
        self.b_crop_edit = QPushButton(objectName="overlayAction")
        self.b_crop_edit.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_crop_edit.clicked.connect(lambda: self.edit_crop(not self.video.editor.isVisible()))
        options.addWidget(self.b_crop_edit)
        self.crop_bar.hide()
        self.video.above = self.crop_bar

        strip = QFrame(objectName="strip")
        controls = QVBoxLayout(strip)
        controls.setContentsMargins(margin, margin, margin, margin)
        controls.setSpacing(12)
        zoom = QHBoxLayout()
        zoom.setSpacing(8)
        zoom.addStretch(1)
        self.s_zoom = Slider(0, devices.ZOOM_MAX, 3)
        self.s_zoom.setAccessibleName(tr("Zoom"))
        self.s_zoom.setToolTip(tr("Camera zoom. Double-click to go back to 1×"))
        self.s_zoom.setMinimumWidth(260)
        self.s_zoom.valueChanged.connect(lambda v: self.change("zoom", v))
        for name, tip, step in (("zoom_out", tr("Zoom out"), -1), ("zoom_in", tr("Zoom in"), 1)):
            b = self._icon_button(name, tip, color=C.card_muted)
            b.setAutoRepeat(True)
            b.clicked.connect(lambda _=0, p=step: self.s_zoom.setValue(self.s_zoom.value() + p))
            zoom.addWidget(b)
            if step < 0:
                zoom.addWidget(self.s_zoom, 3)
        self.l_zoom = label("", "value")
        self.l_zoom.setFixedWidth(34)
        zoom.addWidget(self.l_zoom)
        zoom.addStretch(1)
        controls.addLayout(zoom)

        bar = QHBoxLayout()
        bar.setSpacing(12)
        bar.addStretch()
        self.b_mirror = self._round_button("mirror", tr("Mirror image"),
                                        lambda: self.mirror(), True)
        self.b_rotate = self._round_button("rotation", tr("Rotate 90°"), self.rotate)
        self.b_torch = self._round_button("torch", tr("Flashlight"),
                                        lambda v: self.change("torch", v), True)
        self.b_window = self._round_button("window", tr("Open a clean window for OBS"), self.open_clean_window)
        self.b_power = self._round_button("power", tr("Turn camera off"), self.toggle_camera)
        self.b_power.setObjectName("powerButton")
        self.b_power.setIcon(icon("power", "#ffffff"))
        for b in (self.b_mirror, self.b_rotate, self.b_torch, self.b_window, self.b_power):
            bar.addWidget(b)
        bar.addStretch()
        controls.addLayout(bar)
        c.addWidget(strip)
        return w

    def _tab(self, name, title, icon_name):
        """New page of the right panel, with its own scrolling."""
        b = QPushButton(" " + title, objectName="tab")
        b.setCheckable(True)
        b.setIcon(icon(icon_name, C.field_muted, C.selected_text))
        b.setIconSize(QSize(18, 18))
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.clicked.connect(lambda: self.change("panel_tab", name))
        self.tab_group.addButton(b)
        self.b_tabs[name] = b
        self.tab_bar.addWidget(b, 1)
        page = QScrollArea(objectName="panelPage")
        page.setWidgetResizable(True)
        page.setHorizontalScrollBarPolicy(Qt.ScrollBarPolicy.ScrollBarAlwaysOff)
        w = QWidget(objectName="content")
        page.setWidget(w)
        self.panel = QVBoxLayout(w)
        self.panel.setContentsMargins(18, 6, 18, 20)
        self.panel.setSpacing(14)
        self.tab_pages[name] = page
        self.pages.addWidget(page)
        return page

    def _section(self, name, titled=True):
        """New group of controls in the page being built."""
        s = self.sections[name] = Section(tr(name) if titled else "")
        if self.panel.count() and not C.cards:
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
        drawing.setPixmap(pixmap_svg("camera", C.card_strong, 22))
        top.addWidget(drawing)
        top.addWidget(label(tr("Virtual camera"), "title"), 1)
        self.i_webcam = Switch()
        self.i_webcam.setAccessibleName(tr("Virtual camera"))
        self.i_webcam.clicked.connect(self.toggle_webcam)
        top.addWidget(self.i_webcam)
        c.addLayout(top)
        self.l_webcam = label("", "muted")
        self.l_webcam.setWordWrap(True)
        c.addWidget(self.l_webcam)
        return card

    def _build_panel(self):
        side = self.side = QFrame(objectName="panel")
        side.setFixedWidth(self._panel_width())
        outer = QVBoxLayout(side)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(12)
        fixed = QVBoxLayout()  # stays in place while the pages scroll
        fixed.setContentsMargins(18, 16, 18, 0)
        fixed.setSpacing(12)
        fixed.addWidget(self._virtual_card())
        tabs = QFrame(objectName="tabs")
        self.tab_bar = QHBoxLayout(tabs)
        self.tab_bar.setContentsMargins(4, 4, 4, 4)
        self.tab_bar.setSpacing(4)
        fixed.addWidget(tabs)
        outer.addLayout(fixed)
        self.pages = QStackedWidget()
        outer.addWidget(self.pages, 1)
        self.tab_group = QButtonGroup(self.page)
        self.b_tabs, self.tab_pages, self.sections = {}, {}, {}

        self._tab("image", tr("IMAGE").capitalize(), "image")
        v = self._section("VIDEO")
        v.addWidget(QLabel(tr("Quality")))
        self.c_quality = Picker()
        self.c_quality.setAccessibleName(tr("Quality"))
        self.c_quality.activated.connect(
            lambda _: self.change("quality", self.c_quality.currentText(), True))
        v.addWidget(self.c_quality)
        v.addSpacing(8)
        v.addWidget(QLabel(tr("Frames per second")))
        row = QHBoxLayout()
        row.setSpacing(6)
        self.fps_group = QButtonGroup(self.page)
        self.b_fps = {}
        for f in devices.FPS:
            b = QPushButton(f, objectName="segment")
            b.setCheckable(True)
            b.setCursor(Qt.CursorShape.PointingHandCursor)
            b.clicked.connect(lambda _=0, v=f: self.change("fps", v, True))
            self.fps_group.addButton(b)
            self.b_fps[f] = b
            row.addWidget(b, 1)
        self.i_fps = NumberField(tr("Another"))
        self.i_fps.setAccessibleName(tr("Frames per second"))
        self.i_fps.chosen.connect(self.choose_fps)
        row.addWidget(self.i_fps, 1)
        v.addLayout(row)
        self.l_fps = label("", "muted")
        self.l_fps.setWordWrap(True)
        self.l_fps.hide()
        self.fps_limited = None  # what the message is about
        v.addWidget(self.l_fps)

        v = self._section("IMAGE")
        v.setSpacing(16)
        self.bars, self.values = {}, {}
        for name, (text, minimum, maximum) in ADJUSTMENTS.items():
            text = tr(text)
            s = self.bars[name] = Slider(round(minimum * 100), round(maximum * 100))
            s.setAccessibleName(text)
            s.valueChanged.connect(lambda v, n=name: self.change(n, v / 100))
            self.values[name] = label("", "value")
            v.addLayout(self._control_row(QLabel(text), self.values[name], s))

        self.panel.addStretch()

        page = self._tab("effects", tr("EFFECTS").capitalize(), "effects")
        self.drag = effect_drag.EffectDrag(self, page)
        self.b_effect = QPushButton(" " + tr("Add effect"), objectName="add")
        self.b_effect.setIcon(icon("add", C.option_text))
        self.b_effect.setIconSize(QSize(18, 18))
        self.b_effect.setCursor(Qt.CursorShape.PointingHandCursor)
        self.b_effect.clicked.connect(lambda: self.effects_menu().popup(
            self.b_effect.mapToGlobal(self.b_effect.rect().bottomLeft())))
        v = self._section("EFFECTS", titled=False)
        v.addWidget(self.b_effect)
        self.l_effects = label("", "muted")
        self.l_effects.setWordWrap(True)
        v.addWidget(self.l_effects)
        self.effects_list = QVBoxLayout()
        self.effects_list.setSpacing(10)
        v.addLayout(self.effects_list)
        self.cards, self.folder_cards, self._effects_shape = [], {}, None

        self.panel.addStretch()

        self._tab("border", tr("BORDER").capitalize(), "border")
        v = self._section("BORDER", titled=False)
        v.setSpacing(14)
        self.c_border = Picker()
        self.c_border.setAccessibleName(tr("Border type"))
        for kind, text in border.TYPES.items():
            self.c_border.addItem(tr(text), kind)
        self.c_border.activated.connect(lambda _: self.change("border", self.c_border.currentData()))
        v.addWidget(self.c_border)
        self.c_shape = Picker()
        self.c_shape.setAccessibleName(tr("Border shape"))
        for shape, text in border.SHAPES.items():
            self.c_shape.addItem(tr("Shape: {name}").format(name=tr(text)), shape)
        self.c_shape.activated.connect(lambda _: self.change("border_shape", self.c_shape.currentData()))
        v.addWidget(self.c_shape)
        self.c_border_effect = Picker()
        self.c_border_effect.setAccessibleName(tr("Border animation"))
        self.c_border_effect.activated.connect(lambda _: self.choose_border_effect(self.c_border_effect.currentData()))
        v.addWidget(self.c_border_effect)
        self.border_effect = QFrame(objectName="card")  # its controls, made by show_border_effect()
        QVBoxLayout(self.border_effect).setContentsMargins(0, 0, 0, 0)
        v.addWidget(self.border_effect)
        self._border_shape = self._border_list = None
        self.border_effect_bars = []
        self.border_rows, self.border_bars, self.border_colors = {}, {}, {}
        for name, text, maximum in (("border_radius", tr("Roundness"), 100),
                                    ("border_thickness", tr("Thickness"), round(border.MAX_THICKNESS)),
                                    ("border_glow", tr("Neon glow"), 100)):
            scale = 1 if name == "border_thickness" else 100
            bar = Slider(0, maximum, default=round(border.DEFAULTS[name] * scale))
            bar.setAccessibleName(text)
            bar.valueChanged.connect(lambda n, k=name, e=scale: self.change(k, n / e))
            number = label("", "value")
            self.border_bars[name] = bar, number, scale
            self.border_rows[name] = w = QWidget()
            w.setLayout(self._control_row(QLabel(text), number, bar))
            w.layout().setContentsMargins(0, 0, 0, 0)
            v.addWidget(w)
        for name, text in (("border_color", tr("Border color")), ("border_color2", tr("Second color")),
                           ("border_background", tr("Background color"))):
            b = self.border_colors[name] = ColorButton(text)
            b.changed.connect(lambda c, k=name: self.change(k, c))
            self.border_rows[name] = w = QWidget()
            row = QHBoxLayout(w)
            row.setContentsMargins(0, 0, 0, 0)
            row.addWidget(QLabel(text), 1)
            row.addWidget(b)
            v.addWidget(w)
        self.border_rows["border_image"] = w = QWidget()
        row = QHBoxLayout(w)
        row.setContentsMargins(0, 0, 0, 0)
        self.l_image = QLabel()
        row.addWidget(self.l_image, 1)
        self.b_no_image = self._icon_button("remove", tr("Remove the image"), color=C.card_muted,
                                            on_click=lambda: self.change("border_image", ""))
        row.addWidget(self.b_no_image)
        b = QPushButton(tr("Choose"), objectName="option")
        b.setCursor(Qt.CursorShape.PointingHandCursor)
        b.setToolTip(tr("PNG or WebP image with a transparent part, where the camera shows"))
        b.clicked.connect(lambda: self.choose_border_image())
        row.addWidget(b)
        v.addWidget(w)
        self.l_border = label(tr("For a transparent background in OBS, pick a strong green and use the "
                                 "Chroma Key filter."), "muted")
        self.l_border.setWordWrap(True)
        v.addWidget(self.l_border)
        self.panel.addStretch()
        return side

    def _panel_width(self):
        """The right panel takes more room in a larger window."""
        return min(max(round(self.width() * 0.31), 340), 440)

    def resizeEvent(self, e):
        super().resizeEvent(e)
        if self.page:
            self.side.setFixedWidth(self._panel_width())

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

    def choose_fps(self, text):
        """Use the fps typed, or the highest of the camera."""
        fps = devices.valid_fps(text)
        cam = self.device.camera(self.cfg["camera"]) if self.device else None
        highest = cam.max_fps(self.cfg["quality"]) if cam else devices.FPS_MAX
        if fps:
            self.change("fps", str(min(int(fps), highest)), True)
        else:
            self.sync()
        limited = bool(fps) and int(text) > highest
        self.fps_limited = self.cfg["camera"], self.cfg["quality"], self.cfg["fps"]
        self.l_fps.setText(tr("The limit of this camera in this quality is {n} fps.").format(n=highest))
        self.l_fps.setVisible(limited)

    def toggle_section(self, name):
        """Open or close the card of an effect or folder."""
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
            name = tr(other.name)
            short = name[:14].rstrip() + "…" if other.on_pc and len(name) > 15 else name
            self.c_camera.addItem(icon("camera", C.field_text), short, other.id)
            self.c_camera.setItemData(self.c_camera.count() - 1, name, Qt.ItemDataRole.ToolTipRole)
        self.c_camera.setCurrentIndex(self.c_camera.findData(c["camera"]))
        self.c_camera.setPlaceholderText(tr("Connect the phone") if c["connection"] not in OWN_CAMERAS else tr("Camera"))
        self.c_camera.setEnabled(bool(cam))
        self.c_camera.setToolTip((self.device.model or cam.name) if cam else "")
        self.c_quality.clear()
        self.c_quality.addItems(list(cam.qualities()) if cam else [c["quality"]])
        self.c_quality.setCurrentText(c["quality"])
        highest = cam.max_fps(c["quality"]) if cam else devices.FPS_MAX
        self.fps_group.setExclusive(False)  # none of them when another number was typed
        for f, b in self.b_fps.items():
            b.setVisible(int(f) <= highest)
            b.setChecked(f == c["fps"])
        self.fps_group.setExclusive(True)
        self.i_fps.show_number("" if c["fps"] in self.b_fps else c["fps"])
        if self.l_fps.isVisible() and (c["camera"], c["quality"], c["fps"]) != self.fps_limited:
            self.l_fps.hide()
        self.b_mirror.setChecked(c["mirror"])
        self.b_source.show_kind(c["connection"])
        self.b_crop[c["crop"]].setChecked(True)
        if not self.video.editor.grip:
            self.video.editor.area = list(c["crop_area"])
            self.video.editor.update()
        if c["crop"] != "custom" and self.video.editor.isVisible():
            self.edit_crop(False)
        self.show_crop()
        self.b_tabs[c["panel_tab"]].setChecked(True)
        self.pages.setCurrentWidget(self.tab_pages[c["panel_tab"]])
        has_torch = bool(cam and cam.torch)
        self.b_torch.setEnabled(has_torch)
        self.b_torch.setChecked(has_torch and c["torch"])
        self.b_torch.setToolTip(tr("Flashlight") if has_torch else tr("This camera has no flashlight"))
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
            b.more.setIcon(icon("more", C.item_selected_text if b.isChecked() else C.muted))

    def change(self, name, value, restart=False):
        self.change_many({name: value}, restart)

    def change_many(self, values, restart=False, record=True):
        values = switch_source(self.cfg, values)
        new = {**self.cfg, **values}
        if self.kind(new) != self.kind():
            self.devices[self.kind()] = self.device
            self.device = self.devices.get(self.kind(new))
        if self.device:
            new = devices.adapt(new, self.device)
        changed = new != self.cfg
        if changed and record:
            held = bool(QApplication.mouseButtons()) or isinstance(QApplication.activeModalWidget(), QColorDialog)
            self.history.record(self.cfg, new, Slider.presses, held)
        self.cfg = new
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

    def kind(self, cfg=None):
        """Whose cameras are listed: of the phone on adb, of the PC or of the page in the browser."""
        connection = (cfg or self.cfg)["connection"]
        return connection if connection in OWN_CAMERAS else "phone"

    def travel(self, back):
        """Undo or redo one step, and show the tab with what changed."""
        while (new := self.history.step(self.cfg, back)) is not None:
            old = history.state(self.cfg)
            tab = history.tab(old, new)
            self.apply_values({**new, **({"panel_tab": tab} if tab else {})}, record=False)
            self.store_active()
            if history.state(self.cfg) != old:  # another phone may not have what it asks for
                break
        self.sync()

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
        page = 0
        while (d := SettingsDialog(self, page)).exec() == SettingsDialog.REOPEN:
            page = d.pages.currentIndex()

    def keep_on_top(self, on):
        visible = self.isVisible()
        self.setWindowFlag(Qt.WindowType.WindowStaysOnTopHint, on)
        if visible:  # changing the flag hides the window
            self.show()
        paint_title_bar(self)

    def detect_again(self):
        """Forget what each phone supports and query it again."""
        devices.forget()
        pc_camera.forget()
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
        for category, shaders in effects.by_category():
            group = menu.addMenu(tr(category))
            for shader in shaders:
                group.addAction(tr(shader.name), lambda s=shader: self.change(
                    "effects", [*self.cfg["effects"], effects.new(s)]))
        menu.addSeparator()
        menu.addAction(tr("Create effect..."), self.create_effect)
        menu.addAction(tr("New folder..."), self.new_folder).setEnabled(bool(self.cfg["effects"]))
        menu.addAction(tr("Open my effects folder"), self.open_my_effects)
        return menu

    def open_my_effects(self):
        effects.USER_FOLDER.mkdir(parents=True, exist_ok=True)
        open_folder(effects.USER_FOLDER)

    def open_folder(self):
        effects.FOLDER.mkdir(exist_ok=True)
        open_folder(effects.FOLDER)

    def change_effect(self, i, **values):
        items = list(self.cfg["effects"])
        items[i] = {**items[i], **values}
        self.change("effects", items)

    def add_move_actions(self, menu, i, whole_folder=False):
        for text, step in ((tr("Move up"), -1), (tr("Move down"), 1)):
            moved = effects.move(self.cfg["effects"], i, step, whole_folder)
            menu.addAction(text, lambda m=moved: self.change("effects", m)).setEnabled(bool(moved))

    # the user's own effects

    def create_effect(self):
        d = NewEffectDialog(self)
        if d.exec():
            self.add_own_effect(d.name(), effects.TEMPLATES[d.start.currentData()])

    def add_own_effect(self, name, code, values=None):
        try:
            shader = effects.create(name, code)
        except OSError as e:
            self.message(tr("Could not save the effect: {error}").format(error=e))
            return
        effect = effects.new(shader)
        effect["values"].update(values or {})
        self.change("effects", [*self.cfg["effects"], effect])
        self.edit_effect(shader.file)

    def edit_effect(self, file):
        """Open the code, or bring its window to the front."""
        for d in self.findChildren(EffectEditor):
            if d.file == file and d.isVisible():
                d.raise_()
                d.activateWindow()
                return
        EffectEditor(self, file).show()

    # folders of effects

    def effect_name(self, i):
        shader = effects.read(self.cfg["effects"][i]["file"])
        return tr(shader.name) if shader else self.cfg["effects"][i]["file"]

    def folder_error(self, name, current=None):
        if not name:
            return tr("Type a name.")
        used = {n.casefold() for n in effects.folders(self.cfg["effects"]) if n != current}
        return tr("A folder with this name already exists.") if name.casefold() in used else ""

    def new_folder(self, chosen=()):
        items = self.cfg["effects"]
        d = FolderDialog(self, [(i, self.effect_name(i)) for i, e in enumerate(items)
                                if not effects.folder_of(e) or i in chosen], chosen, self.folder_error)
        if d.exec():
            self.change("effects", effects.put_in_folder(items, d.chosen(), d.name()))

    def rename_folder(self, name):
        d = Dialog(self, tr("Rename folder"), tr("Save"), value=name,
                   validate=lambda n: self.folder_error(n, name))
        d.field.setPlaceholderText(tr("Folder name"))
        if d.exec():
            new = d.name()
            self.change_many({
                "effects": [{**e, "folder": new} if effects.folder_of(e) == name else e for e in self.cfg["effects"]],
                "collapsed": ["folder:" + new if n == "folder:" + name else n for n in self.cfg["collapsed"]]})

    def folder_menu(self, name):
        items = self.cfg["effects"]
        inside = [i for i, e in enumerate(items) if effects.folder_of(e) == name]
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.add_move_actions(menu, inside[0], True)
        menu.addAction(tr("Rename"), lambda: self.rename_folder(name))
        menu.addSeparator()
        menu.addAction(tr("Undo folder"), lambda: self.change("effects", effects.put_in_folder(items, inside, "")))
        menu.addAction(tr("Remove with its effects"), lambda: self.change(
            "effects", [e for i, e in enumerate(items) if i not in inside]))
        return menu

    def turn_folder(self, name, on):
        self.change("effects", [{**e, "enabled": on} if effects.folder_of(e) == name else e
                                for e in self.cfg["effects"]])

    def effect_menu(self, i):
        items = self.cfg["effects"]
        shader = effects.read(items[i]["file"])
        menu = QMenu(self)
        menu.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
        self.add_move_actions(menu, i)
        folder = effects.folder_of(items[i])
        group = menu.addMenu(tr("Move to folder"))
        for name in effects.folders(items):
            if name != folder:
                group.addAction(name.replace("&", "&&"), lambda n=name: self.change(
                    "effects", effects.put_in_folder(items, [i], n)))
        group.addAction(tr("New folder..."), lambda: self.new_folder([i]))
        if folder:
            menu.addAction(tr("Take out of the folder"), lambda: self.change(
                "effects", effects.put_in_folder(items, [i], "")))
        menu.addSeparator()
        if effects.is_users(items[i]["file"]):
            menu.addAction(tr("Edit code"), lambda: self.edit_effect(items[i]["file"]))
        if shader:
            menu.addAction(tr("Duplicate and edit"), lambda: self.add_own_effect(
                tr("{name} (copy)").format(name=tr(shader.name)), shader.code, items[i]["values"]))
            menu.addAction(tr("Restore defaults"), lambda: self.change_effect(
                i, values=effects.new(shader)["values"]))
        menu.addSeparator()
        menu.addAction(tr("Remove"), lambda: self.change(
            "effects", [e for n, e in enumerate(self.cfg["effects"]) if n != i]))
        return menu

    def show_border(self):
        c, kind = self.cfg, self.cfg["border"]
        self.c_border.setCurrentIndex(self.c_border.findData(kind))
        custom = kind == "custom"
        shape = c["border_shape"] if custom else kind
        uses = {"none": (), "straight": ("border_thickness", "border_color")}.get(
            shape, ("border_thickness", "border_color", "border_background"))
        if custom:
            uses = (*uses, "border_glow", "border_color2", "border_image")
        for name, row in self.border_rows.items():
            row.setVisible(name in uses or (name == "border_radius" and shape == "rounded"))
        self.c_shape.setVisible(custom)
        self.c_shape.setCurrentIndex(self.c_shape.findData(c["border_shape"]))
        image = c["border_image"]
        short = image if len(image) < 19 else image[:16] + "..."
        self.l_image.setText(short or tr("Frame image"))
        self.l_image.setToolTip(image)
        self.b_no_image.setVisible(bool(image))
        self.l_border.setVisible("border_background" in uses)
        for name, (bar, number, scale) in self.border_bars.items():
            bar.blockSignals(True)
            bar.setValue(round(c[name] * scale))
            bar.blockSignals(False)
            number.setText(f"{c[name] * 100:.0f}%" if scale == 100 else f"{c[name]:.0f} px")
        for name, b in self.border_colors.items():
            b.display(c[name])
        self.show_border_effect()

    def choose_border_effect(self, file):
        shader = effects.read(effects.BORDER + file) if file else None
        self.change_many({"border_effect": file, "border_values": effects.new(shader)["values"] if shader else {}})

    def show_border_effect(self):
        """Update the animation of the border; only rebuild its controls when it or its file changes."""
        file, on = self.cfg["border_effect"], self.cfg["border"] != "none"
        options = [("", tr("None")), *((Path(s.file).name, tr(s.name)) for s in effects.list_borders())]
        if file and file not in dict(options):
            options.append((file, file))
        if options != self._border_list:
            self._border_list = options
            self.c_border_effect.clear()
            for name, text in options:
                self.c_border_effect.addItem(tr("Animation: {name}").format(name=text), name)
        self.c_border_effect.setCurrentIndex(self.c_border_effect.findData(file))
        self.c_border_effect.setVisible(on)
        shader = effects.read(effects.BORDER + file) if file else None
        shape = file, shader and shader.controls
        if shape != self._border_shape:
            self._border_shape = shape
            layout = self.border_effect.layout()
            if old := layout.takeAt(0):
                old.widget().hide()
                old.widget().deleteLater()
            body = QWidget()
            inner = QVBoxLayout(body)
            inner.setContentsMargins(14, 12, 14, 12)
            inner.setSpacing(12)
            self.l_border_error = label("", "error")
            self.l_border_error.setWordWrap(True)
            inner.addWidget(self.l_border_error)
            self.border_effect_bars = self._shader_controls(
                inner, shader, tr(shader.name) if shader else file,
                lambda k, v: self.change("border_values", {**self.cfg["border_values"], k: v}))
            layout.addWidget(body)
        self._show_controls(self.border_effect_bars, {"values": self.cfg["border_values"]})
        error = self.output.errors.get(effects.BORDER + file, "") or self.output.errors.get("", "") if file else ""
        self.l_border_error.setText(error)
        self.l_border_error.setVisible(bool(error))
        self.border_effect.setVisible(on and bool(file) and bool(error or self.border_effect_bars))

    def choose_border_image(self):
        path, _ = QFileDialog.getOpenFileName(self, tr("Frame image"), str(media_folder("Pictures").parent),
                                              tr("Images") + " (*.png *.webp)")
        if path:
            self.use_border_image(path)

    def use_border_image(self, path):
        try:
            self.change("border_image", border.add_image(path))
        except border.NoTransparency:
            self.message(tr("This image has no transparent part, so it would hide the camera."))
        except (OSError, ValueError):
            self.message(tr("Could not open this image."))

    def show_effects(self):
        """Update the cards; only rebuild them when the list or a file changes."""
        items = self.cfg["effects"]
        shaders = [effects.read(e["file"]) for e in items]
        shape = [(e["file"], effects.folder_of(e), s and s.name, s and s.controls) for e, s in zip(items, shaders)]
        if shape != self._effects_shape:
            self._effects_shape = shape
            self.drag.cancel()
            while self.effects_list.count():
                card = self.effects_list.takeAt(0).widget()
                card.hide()
                card.deleteLater()
            self.cards = [self._effect_card(i, e, s) for i, (e, s) in enumerate(zip(items, shaders))]
            self.folder_cards = {name: self._folder_card(name) for name in effects.folders(items)}
            for e, (card, *_) in zip(items, self.cards):
                if folder := effects.folder_of(e):
                    self.folder_cards[folder][2].layout().addWidget(card)
                    card = self.folder_cards[folder][0]
                if self.effects_list.indexOf(card) < 0:
                    self.effects_list.addWidget(card)
            for what, (card, handle, *_) in [*enumerate(self.cards), *self.folder_cards.items()]:
                self.drag.watch(card, handle, what)
        for name, (_, fold, body, switch) in self.folder_cards.items():
            inside = [e for e in items if effects.folder_of(e) == name]
            is_open = "folder:" + name not in self.cfg["collapsed"]
            body.setVisible(is_open)
            fold.setIcon(icon("opened" if is_open else "closed", C.card_muted))
            fold.setText(f"{name.replace('&', '&&')} ({len(inside)})")
            switch.setChecked(any(e["enabled"] for e in inside))
        for e, (_, fold, body, switch, bars, _error) in zip(items, self.cards):
            switch.setChecked(e["enabled"])
            is_open = "effect:" + e["file"] not in self.cfg["collapsed"]
            body.setVisible(is_open and bool(bars))
            fold.setIcon(icon("opened" if is_open else "closed", C.card_muted))
            self._show_controls(bars, e)
        self.show_effect_errors()

    def _folder_card(self, name):
        card = QFrame(objectName="folder")
        c = QVBoxLayout(card)
        c.setContentsMargins(6, 4, 6, 6)
        c.setSpacing(6)
        top = QHBoxLayout()
        fold = QPushButton(name, objectName="effectFold")
        fold.setIconSize(QSize(16, 16))
        fold.setMinimumWidth(40)
        fold.setToolTip(tr("Show or hide the effects. Drag to move the folder"))
        fold.setCursor(Qt.CursorShape.PointingHandCursor)
        fold.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        fold.clicked.connect(lambda: self.toggle_section("folder:" + name))
        switch = Switch()
        switch.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        switch.setAccessibleName(tr("Enable {name}").format(name=name))
        switch.setToolTip(tr("Turn all of its effects on or off"))
        switch.clicked.connect(lambda on: self.turn_folder(name, on))
        more = self._icon_button("more", tr("Options for {name}").format(name=name), color=C.card_muted)
        more.clicked.connect(lambda: self.folder_menu(name).popup(more.mapToGlobal(more.rect().bottomLeft())))
        top.addWidget(fold, 1)
        top.addWidget(switch)
        top.addWidget(more)
        c.addLayout(top)
        body = QWidget()
        inner = QVBoxLayout(body)
        inner.setContentsMargins(0, 0, 0, 0)
        inner.setSpacing(6)
        c.addWidget(body)
        return card, fold, body, switch

    def _effect_card(self, i, effect, shader):
        card = QFrame(objectName="card")
        c = QVBoxLayout(card)
        c.setContentsMargins(10, 8, 8, 10)
        c.setSpacing(6)
        top = QHBoxLayout()
        name = QPushButton(tr(shader.name) if shader else effect["file"], objectName="effectFold")
        name.setIconSize(QSize(16, 16))
        name.setMinimumWidth(40)
        name.setToolTip(tr("Show or hide the controls. Drag to move the effect"))
        name.setCursor(Qt.CursorShape.PointingHandCursor)
        name.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        name.clicked.connect(lambda: self.toggle_section("effect:" + effect["file"]))
        switch = Switch()
        switch.setFocusPolicy(Qt.FocusPolicy.TabFocus)
        switch.setAccessibleName(tr("Enable {name}").format(name=name.text()))
        switch.clicked.connect(lambda v: self.change_effect(i, enabled=v))
        more = self._icon_button("more", tr("Options for {name}").format(name=name.text()), color=C.card_muted)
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
        bars = self._shader_controls(inner, shader, name.text(), lambda k, v: self.change_effect(
            i, values={**self.cfg["effects"][i]["values"], k: v}))
        c.addWidget(body)
        return card, name, body, switch, bars, error

    def _shader_controls(self, layout, shader, name, change):
        """One control for each uniform of the shader. change(uniform, value) is called when it moves."""
        bars = []
        for control in shader.controls if shader else ():
            if control.color:
                b = ColorButton(f"{name}: {tr(control.label)}")
                b.changed.connect(lambda v, k=control: change(k.name, v))
                row = QHBoxLayout()
                row.addWidget(label(tr(control.label), "muted"), 1)
                row.addWidget(b)
                layout.addLayout(row)
                bars.append((control, b, None))
                continue
            number = label("", "value")
            span = control.maximum - control.minimum
            bar = Slider(0, 100, default=round((control.default - control.minimum) / span * 100))
            bar.setAccessibleName(f"{name}: {tr(control.label)}")
            bar.valueChanged.connect(lambda v, k=control, f=span: change(k.name, round(k.minimum + v / 100 * f, 4)))
            layout.addLayout(self._control_row(label(tr(control.label), "muted"), number, bar))
            bars.append((control, bar, number))
        return bars

    @staticmethod
    def _show_controls(bars, effect):
        for control, bar, number in bars:
            v = effects.value(effect, control)
            if control.color:
                bar.display(v)
                continue
            bar.blockSignals(True)
            bar.setValue(round((v - control.minimum) / (control.maximum - control.minimum) * 100))
            bar.blockSignals(False)
            number.setText(f"{v:.0f}" if control.maximum - control.minimum > 10 else f"{v:.2f}")

    def show_effect_errors(self):
        errors = self.output.errors
        general = errors.get("", "")
        self.l_effects.setText(general or ("" if self.cfg["effects"] else tr("Click + to add one.")))
        self.l_effects.setVisible(bool(self.l_effects.text()))
        for e, (*_, error) in zip(self.cfg["effects"], self.cards):
            text = errors.get(e["file"], "") if e["enabled"] else ""
            if error.text() != text or error.isHidden() == bool(text):
                error.setText(text)
                error.setVisible(bool(text))

    # ---- profiles

    def store_active(self):
        """Copy the current settings to the selected profile. save() writes the file."""
        name, current = self.cfg["profile"], look(self.cfg)
        if not name or current == self.profiles.get(name):
            return
        original = BUILTIN.get(name)
        if original and name not in self.profiles and all(current[k] == v for k, v in original.items()):
            return  # untouched built-in profile
        self.profiles = {**self.profiles, name: current}
        self.profiles_changed = True

    def apply_profile(self, name):
        self.apply_values({**(self.profiles.get(name) or BUILTIN[name]), "profile": name})

    def apply_values(self, values, record=True):
        values = from_look(self.cfg, values)
        reopens = any(k in values and values[k] != self.cfg[k] for k in ("camera", "quality", "fps"))
        self.change_many(values, reopens, record)

    def reset_profile(self, name):
        if Dialog(self, tr("Reset “{name}”?").format(name=name), tr("Reset"),
                   tr("The colors go back to the original, and this profile's zoom, rotation, border and "
                      "effects are removed.")).exec():
            if self.write_profiles({n: v for n, v in self.profiles.items() if n != name}, self.cfg["profile"]) \
                    and self.cfg["profile"] == name:
                self.apply_profile(name)

    def name_error(self, name, current=None):
        used = {n.casefold() for n in (*BUILTIN, *self.profiles) if n != current}
        if not name:
            return tr("Type a name.")
        return tr("A profile with this name already exists.") if name.casefold() in used else ""

    def new_profile(self):
        d = Dialog(self, tr("New profile"), tr("Create"),
                    tr("It starts with the current image. After that, everything you change is saved "
                       "to it automatically."),
                    validate=self.name_error)
        if d.exec():
            self.create_profile(d.name())

    def create_profile(self, name):
        self.write_profiles({**self.profiles, name: look(self.cfg)}, name)

    def rename_profile(self, name):
        d = Dialog(self, tr("Rename profile"), tr("Save"), value=name,
                    validate=lambda n: self.name_error(n, name))
        if d.exec():
            new_profiles = {d.name() if n == name else n: v for n, v in self.profiles.items()}
            self.write_profiles(new_profiles, d.name() if self.cfg["profile"] == name else self.cfg["profile"],
                                (name, d.name()))

    def delete_profile(self, name):
        if Dialog(self, tr("Delete “{name}”?").format(name=name), tr("Delete"),
                   tr("The profile will be deleted.") + (tr(" The app goes back to Live.")
                                               if self.cfg["profile"] == name else "")).exec():
            new_profiles = {n: v for n, v in self.profiles.items() if n != name}
            was_active = self.cfg["profile"] == name
            if self.write_profiles(new_profiles, "" if was_active else self.cfg["profile"]) and was_active:
                self.apply_profile("Live")

    def write_profiles(self, new_profiles, active, renamed=None):
        try:
            write_json(PROFILES, new_profiles)
        except OSError as e:
            QMessageBox.warning(self, NAME, tr("Could not save the profiles: {error}").format(error=e))
            return False
        self.profiles, self.profiles_changed = new_profiles, False
        self.cfg["profile"] = active
        self.history.profiles_changed({*BUILTIN, *new_profiles}, renamed)
        self.rebuild_profiles()
        self.sync()
        self.save_later.start()
        return True

    def rotate(self):
        # the crop goes along with what it shows; a mirrored image turns the other way
        self.change_many({"rotation": str((int(self.cfg["rotation"]) + 90) % 360),
                          "crop_area": valid_area(turn_area(self.cfg["crop_area"], not self.cfg["mirror"]))})

    def mirror(self):
        x, y, width, height = self.cfg["crop_area"]
        self.change_many({"mirror": not self.cfg["mirror"], "crop_area": valid_area([1 - x - width, y, width, height])})

    # ---- crop

    def choose_crop(self, kind):
        values = {"crop": kind}
        if kind == "custom" and self.cfg["crop_area"] == DEFAULTS["crop_area"]:
            values["crop_area"] = self._first_area()
        self.change_many(values)
        self.edit_crop(kind == "custom")

    def _first_area(self):
        """Where the custom crop starts: at the crop in use, or a little inside the image."""
        whole = self.on_air.source if self.on_air else None
        if not whole or self.cfg["crop"] == "none":
            return [0.1, 0.1, 0.8, 0.8]
        x, y, width, height = crop_box(*whole, self.cfg)
        return valid_area([x / whole[0], y / whole[1], width / whole[0], height / whole[1]])

    def edit_crop(self, on):
        """Show the whole image with the rectangle over it. The webcam goes on with the cropped one."""
        on = on and bool(self.on_air) and self.cfg["crop"] == "custom"
        editor = self.video.editor
        editor.grip = None
        editor.setVisible(on)
        editor.lower()  # under the buttons
        self.video.margin = 58 if on else 0
        self.seen, self._capture = -1, None
        self.show_crop()

    def show_crop(self):
        editing = self.video.editor.isVisibleTo(self.video)
        self.crop_bar.setVisible(bool(self.on_air))
        self.b_crop_edit.setVisible(self.cfg["crop"] == "custom")
        self.b_crop_edit.setText(tr("Done") if editing else tr("Adjust"))
        self.crop_bar.layout().activate()
        self.video.arrange()

    # ---- keyboard shortcuts

    def apply_shortcuts(self):
        self.shortcuts.apply(self.cfg["shortcuts"])

    def set_shortcut(self, action, keys):
        """Change the keys of an action; "" removes them. A problem is shown over the image and returned."""
        others = {a: k for a, k in self.cfg["shortcuts"].items() if a != action}
        error = ""
        if keys and not hotkeys.valid(keys):
            error = tr("Use F1 to F24, or Ctrl or Alt with another key.")
        elif keys and keys in others.values():
            used = next(a for a, k in others.items() if k == keys)
            error = tr("{keys} is already used in “{action}”.").format(
                keys=hotkeys.display(keys), action=tr(hotkeys.ACTIONS[used]))
        elif keys:
            self.shortcuts.apply({**others, action: keys})
            if action in self.shortcuts.failed:
                error = tr("Another program already uses {keys}.").format(keys=hotkeys.display(keys))
        if error:
            self.apply_shortcuts()
            self.message(error)
        else:
            self.change("shortcuts", {**others, **({action: keys} if keys else {})})
            self.apply_shortcuts()
        return error

    def run_shortcut(self, action):
        if action == "camera":
            self.toggle_camera()
        elif action == "webcam":
            self.toggle_webcam(not self.cfg["webcam"])
        elif action == "photo":
            self.take_photo()
        elif action == "record":
            if self.b_record.isEnabled():
                self.toggle_recording()
        elif action == "mirror":
            self.mirror()
        elif action == "crop":
            kinds = list(CROPS)
            if self.cfg["crop_area"] == DEFAULTS["crop_area"]:
                kinds.remove("custom")  # never chosen
            at = kinds.index(self.cfg["crop"]) if self.cfg["crop"] in kinds else -1
            self.change("crop", kinds[(at + 1) % len(kinds)])
        elif action == "profile":
            names = list(self.b_profiles)
            at = names.index(self.cfg["profile"]) if self.cfg["profile"] in names else -1
            self.apply_profile(names[(at + 1) % len(names)])

    def save(self):
        try:
            write_json(CONFIG, self.cfg)
            if self.profiles_changed:
                write_json(PROFILES, self.profiles)
                self.profiles_changed = False
        except OSError:
            self.l_detail.setText(tr("Could not save the settings"))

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
                size = crop_box(*output_size(*cam.qualities()[self.cfg["quality"]][:2], self.cfg["rotation"]),
                                self.cfg)[2:]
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
        editing = self.video.editor.isVisible()
        if m:
            m.keep_whole = editing
        shown = {name: v for name, v in (("video", self.video), ("clean", self.clean_window))
                 if v.isVisible() and not v.window().isMinimized()}
        # the graphics card makes each image in the size it is shown, and none for a hidden window
        self.output.views = {name: v.room() for name, v in shown.items()}
        if side := getattr(self.engine and self.engine.phone, "take_switch", str)():  # chosen in the page
            self.switch_camera(side)
        if self.output.photo is not None:
            photo, self.output.photo = self.output.photo, None
            self.save_photo(photo)
        if m and m.number != self.seen:
            self.seen = m.number
            for name, v in shown.items():
                whole = m.whole if editing and v is self.video else None
                img = m.views.get(name) if whole is None else whole
                if img is not None:
                    v.display(img)
        self.show_state()
        self.show_capture()

    # ---- photo and video

    def take_photo(self):
        if self.on_air:
            self.output.ask_photo()  # it comes in full size with the next image; see tick()

    def save_photo(self, img):
        try:
            path = save_photo(img, media_folder("Pictures"))
        except OSError as e:
            self.message(tr("Could not save the photo: {error}").format(error=e))
            return
        self.video.flash = time.monotonic() + 0.25
        self.message(tr("Photo saved. Click to see it"), path)

    def toggle_recording(self):
        if self.recorder:
            self.stop_recording()
        elif self.on_air and self.on_air.output:
            self.recorder = self.output.recorder = Recorder(
                media_folder("Movies"), self.on_air.output, int(self.cfg["fps"]))
            self.b_message.hide()
        self.show_capture()

    def stop_recording(self):
        self.output.recorder = None
        self.recorder.stop()

    def message(self, text, path=None):
        """Notice over the image; clicking it shows the file."""
        self.message_path = path
        self.b_message.setText(text)
        self.b_message.show()
        self.message_timer.start()

    def _message_clicked(self):
        self.b_message.hide()
        if self.message_path:
            show_in_folder(self.message_path)

    def show_capture(self):
        """Buttons and time of the recording; also ends it when there is no more image."""
        r = self.recorder
        if r and not self.on_air and self.output.recorder:
            self.stop_recording()
        if r and r.finished:
            self.recorder = self.output.recorder = None
            if r.error:
                self.message(tr("Could not record: {error}").format(error=r.error))
            elif r.path:
                self.message(tr("Video saved. Click to see it"), r.path)
            r = None
        saving = bool(r) and not self.output.recorder
        text = ""
        if saving:
            text = tr("Saving...")
        elif r and not r.started:
            text = tr("Preparing...")
        elif r:
            minutes, seconds = divmod(r.seconds, 60)
            text = f"● {minutes:02}:{seconds:02}"
        current = bool(self.on_air), bool(r), saving, text
        if current == self._capture:
            return
        self._capture = current
        self.capture_bar.setVisible(bool(self.on_air) and not self.video.editor.isVisible())
        self.l_recording.setText(text)
        self.l_recording.setVisible(bool(text))
        self.b_record.setEnabled(not saving)
        self.b_record.setIcon(icon("stop" if r else "record", "#ff5a5f", disabled="#8a8a8a"))
        tip = tr("Stop recording") if r else tr("Record video")
        self.b_record.setToolTip(tip)
        self.b_record.setAccessibleName(tip)

    def show_state(self):
        m = self.engine
        notice = help_text = detail = extra = ""
        by_usb, on_pc = (self.cfg["connection"] == kind for kind in ("usb", "pc"))
        page = m.phone.address if m and not m.error and getattr(m.phone, "waiting", False) else ""
        if not m:
            color, state, notice = C.idle, tr("Off"), tr("Camera is off")
            help_text = tr("Use the green button to turn it on.")
        elif m.error:
            self.on_air = None
            self.webcam.pause()
            color, state, help_text = C.red, tr("No image"), m.error
            notice = {"usb": tr("Connect the phone with the USB cable"),
                     "authorize": tr("Authorize this computer"),
                     "wifi": tr("Phone not found on Wi-Fi")}.get(m.error_kind, tr("Could not open the camera"))
            if m.error_kind == "usb":
                help_text = tr("To use the cable, USB debugging must be turned on in the phone.")
                extra = tr("How to turn on USB debugging")
            elif m.error_kind == "wifi":
                help_text += tr(" If it was restarted, set it up again over the cable.")
                extra = tr("Set up Wi-Fi")
        elif page:
            color, state, notice = C.yellow, tr("Waiting for the phone"), tr("Scan with the phone's camera")
            help_text = tr("Both must be on the same network. The browser will warn about the connection: "
                           "choose to continue, because the page comes from this computer.") + f"\n\n{page}"
        elif m.number == 0 and self.on_air:
            color, state, detail = C.yellow, tr("Switching..."), tr("The image will be right back")
        elif m.number == 0:
            color, state, notice = C.yellow, tr("Connecting"), tr("Connecting to the phone...")
            help_text = tr("USB debugging must be turned on in the phone.") if by_usb else self.cfg["wifi"]
            if on_pc:
                notice, help_text = tr("Opening the camera..."), tr("The first time can take a few seconds.")
        else:
            color, state = C.green, tr("On air")
            detail = f"{m.output[0]}×{m.output[1]}" + (f" • {m.fps} fps" if m.fps else "")
            if self.output.workload.level:
                detail += " • " + tr("light mode")
        on_air = self.webcam.state == "active"
        if not self.cfg["webcam"]:
            webcam = tr("Off. Turn it on to use the image in Discord, Zoom, etc.")
        elif self.webcam.state == "busy":
            webcam = tr("Busy. Another program is using the virtual camera.")
        elif self.webcam.state == "missing":
            webcam = (tr("Optional: to appear as a webcam in other apps, install OBS Studio.") if WINDOWS else
                      tr("Optional: to appear as a webcam in other apps, install v4l2loopback. "
                         "The README explains how."))
        elif self.webcam.state == "failed":
            webcam = (tr("Windows blocked the virtual camera. Trying again...") if WINDOWS else
                      tr("Linux blocked the virtual camera. Trying again..."))
        elif on_air:
            webcam = (tr("On air. In other apps, choose <b>OBS Virtual Camera</b>.") if WINDOWS else
                      tr("On air. In other apps, choose <b>{name}</b>.").format(name=escape(self.webcam.name)))
        else:
            webcam = tr("Starts as soon as the camera's image arrives.")

        current = (color, state, detail, notice, help_text, extra, webcam, on_air, page)
        if current == self._state:
            return
        self._state = current
        self.dot.setStyleSheet(f"background: {color}; border-radius: 5px;")
        self.l_state.setText(state)
        self.l_detail.setText(detail)
        self.l_detail.setVisible(bool(detail))
        if page:
            self.l_code.setPixmap(code_picture(page))
        self.l_code.setVisible(bool(page))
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
            self.edit_crop(False)
            self.video.display(None)
        self.show_crop()
        if notice:
            self.clean_window.display(None)
        turn_on = not m or bool(m.error)
        self.b_power.setProperty("off", turn_on)
        self.b_power.setToolTip(tr("Turn camera on") if turn_on else tr("Turn camera off"))
        self.b_power.style().polish(self.b_power)

    def closeEvent(self, e):
        self.clock.stop()
        self.watcher.stop()
        self.shortcuts.release()
        self.save()
        self.hide()
        self.clean_window.close()
        for d in self.findChildren(EffectEditor):
            d.close()  # saves what was just typed
        if self.recorder:
            self.stop_recording()
            self.recorder.wait(10)  # finish the file
        if self.last_engine:
            self.last_engine.stop()
            self.last_engine.wait(8)
        self.output.close()
        self.webcam.close()
        stop_included_adb()
        e.accept()
        QApplication.quit()


def close_on_signal(window):
    """When the system asks the app to close, close the window as the user would, which also stops adb."""
    if sys.platform == "win32":
        return
    for number in (signal.SIGTERM, signal.SIGINT, signal.SIGHUP):
        signal.signal(number, lambda *_: QTimer.singleShot(0, window.close))
    # Python only sees a signal when it runs: without this, it waits for the next click
    window._signal_clock = QTimer(window, interval=300)
    window._signal_clock.timeout.connect(lambda: None)
    window._signal_clock.start()


def main():
    set_up_process(NAME)
    app = QApplication(sys.argv)
    app.setStyle("Fusion")
    app.setWindowIcon(app_icon())
    effects.USER_FOLDER = media_folder("Documents") / "Effects"
    border.USER_FOLDER = media_folder("Documents") / "Borders"
    stop_lost_adb()
    window = MainWindow()
    window.show()
    close_on_signal(window)

    def resend_icon():
        """If the app is still busy opening, the taskbar gives up and keeps a generic icon until it changes."""
        app.setWindowIcon(QIcon())
        app.setWindowIcon(app_icon())
    QTimer.singleShot(1500, resend_icon)
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
