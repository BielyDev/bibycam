# SPDX-License-Identifier: GPL-3.0-or-later
"""Drag the effects of the panel to change their order and to put them in folders or take them out."""
from PySide6.QtCore import QEvent, QObject, QPoint, QRect, Qt, QTimer
from PySide6.QtWidgets import QAbstractButton, QApplication, QFrame, QGraphicsOpacityEffect, QLabel

import effects

EDGE = 9  # pixels at the top and bottom of a folder that still mean outside of it
SCROLL_ZONE = 44  # near the top and bottom of the panel, where dragging scrolls it


class EffectDrag(QObject):
    """Watches the cards. A press that does not move is still a normal click."""

    def __init__(self, main, area):
        super().__init__(area)
        self.main, self.area = main, area
        self.content = area.widget()
        self.pressed = None  # (card, what it is, where the mouse was)
        self.active = False
        self.target = None  # (index in the list, folder), or None where it cannot be dropped
        self.line = QFrame(self.content, objectName="dropLine")
        self.line.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.line.hide()
        self.ghost = QLabel(main)
        self.ghost.setAttribute(Qt.WidgetAttribute.WA_TransparentForMouseEvents)
        self.ghost.hide()
        self.scroller = QTimer(self, interval=25)
        self.scroller.timeout.connect(self._scroll)

    def watch(self, card, handle, what):
        """`what` is the index of an effect or the name of a folder. The handle is its title."""
        for w in (card, handle):
            w.setProperty("dragged", what)
            w.card = card
            w.installEventFilter(self)
        card.setCursor(Qt.CursorShape.OpenHandCursor)

    def eventFilter(self, w, e):
        kind = e.type()
        if self.active and kind == QEvent.Type.KeyPress and e.key() == Qt.Key.Key_Escape:
            self.cancel()
            return True
        if not hasattr(w, "card"):
            return False
        button = isinstance(w, QAbstractButton)
        if kind == QEvent.Type.MouseButtonPress and e.button() == Qt.MouseButton.LeftButton:
            self.pressed = w.card, w.property("dragged"), e.globalPosition().toPoint()
            return not button  # the title still gets its click
        if kind == QEvent.Type.MouseMove and self.pressed:
            at = e.globalPosition().toPoint()
            if not e.buttons() & Qt.MouseButton.LeftButton:
                self.cancel()
            elif not self.active and (at - self.pressed[2]).manhattanLength() >= QApplication.startDragDistance():
                if button:
                    w.setDown(False)
                self._start()
            if self.active:
                self._move(at)
                return True
            return not button
        if kind == QEvent.Type.MouseButtonRelease and e.button() == Qt.MouseButton.LeftButton and self.pressed:
            if self.active:
                self._drop()
                return True
            self.pressed = None
        return False

    def _start(self):
        card, _, at = self.pressed
        self.active = True
        corner = card.mapToGlobal(QPoint(0, 0))
        self.offset = at - corner
        picture = card.grab(QRect(0, 0, card.width(), min(card.height(), 46)))
        self.ghost.setPixmap(picture)
        self.ghost.resize(card.width(), min(card.height(), 46))
        for w, opacity in ((self.ghost, 0.9), (card, 0.35)):
            effect = QGraphicsOpacityEffect(w)
            effect.setOpacity(opacity)
            w.setGraphicsEffect(effect)
        self.ghost.show()
        self.ghost.raise_()
        QApplication.setOverrideCursor(Qt.CursorShape.ClosedHandCursor)
        QApplication.instance().installEventFilter(self)  # for Esc
        self.scroller.start()

    def _move(self, at):
        self.at = at
        self.ghost.move(self.main.mapFromGlobal(at - QPoint(self.offset.x(), min(self.offset.y(), 40))))
        self.target, line, folder = self._find(at)
        if line:
            self.line.setGeometry(line)
            self.line.raise_()
        self.line.setVisible(bool(line))
        self._highlight(folder)

    def _highlight(self, folder):
        for name, (card, *_) in self.main.folder_cards.items():
            if bool(card.property("target")) != (name == folder):
                card.setProperty("target", name == folder)
                card.style().polish(card)

    def _box(self, w):
        return QRect(w.mapTo(self.content, QPoint(0, 0)), w.size())

    def _find(self, at):
        """(target, line to draw, folder to highlight) for a point of the screen."""
        view = self.area.viewport()
        inside = view.rect().adjusted(-30, -30, 30, 30).contains(view.mapFromGlobal(at))
        items, what = self.main.cfg["effects"], self.pressed[1]
        if not inside or not items:
            return None, None, None
        y = self.content.mapFromGlobal(at).y()

        def line(box, below, margin=0):
            return QRect(box.x() + margin, (box.bottom() + 4 if below else box.y() - 7), box.width() - 2 * margin, 3)

        # each loose effect and each folder, with the indexes it takes in the list
        blocks = []
        for i, e in enumerate(items):
            name = effects.folder_of(e)
            if name and blocks and blocks[-1][0] == name:
                blocks[-1][2].append(i)
            else:
                blocks.append((name, self._box(self.main.folder_cards[name][0] if name else self.main.cards[i][0]), [i]))
        for name, box, indexes in blocks:
            last = indexes is blocks[-1][2]
            if y > box.bottom() + 5 and not last:
                continue
            if name and not isinstance(what, str) and box.y() + EDGE <= y <= box.bottom() - EDGE:
                body = self.main.folder_cards[name][2]
                if not body.isVisible():
                    return (indexes[-1] + 1, name), None, name
                for i in indexes:
                    card = self._box(self.main.cards[i][0])
                    if y < card.center().y():
                        return (i, name), line(card, False, 4), name
                return (indexes[-1] + 1, name), line(card, True, 4), name
            below = y > box.center().y()
            return (indexes[-1] + 1 if below else indexes[0], ""), line(box, below), None

    def _scroll(self):
        view = self.area.viewport()
        y = view.mapFromGlobal(self.at).y()
        near = min(y, SCROLL_ZONE) - SCROLL_ZONE if y < SCROLL_ZONE else max(y - view.height() + SCROLL_ZONE, 0)
        if near:
            bar = self.area.verticalScrollBar()
            before = bar.value()
            bar.setValue(before + round(max(min(near / 3, 14), -14)))
            if bar.value() != before:
                self._move(self.at)

    def _drop(self):
        what, target = self.pressed[1], self.target
        self.cancel()
        if target is None:
            return
        items = self.main.cfg["effects"]
        at, folder = target
        if isinstance(what, str):
            moved = effects.place(items, [i for i, e in enumerate(items) if effects.folder_of(e) == what], at)
        else:
            moved = effects.place(items, [what], at, folder)
        # after this event: the cards are created again, and one of them is still receiving the mouse
        QTimer.singleShot(0, lambda: self.main.change("effects", moved))

    def cancel(self):
        """Put everything back as it was."""
        card = self.pressed[0] if self.pressed else None
        self.pressed = self.target = None
        if not self.active:
            return
        self.active = False
        self.scroller.stop()
        QApplication.instance().removeEventFilter(self)
        QApplication.restoreOverrideCursor()
        self.line.hide()
        self.ghost.hide()
        self._highlight(None)
        card.setGraphicsEffect(None)
