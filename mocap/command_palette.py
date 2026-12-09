"""Ctrl+K command palette: fuzzy-filtered list of workspace commands."""
from PySide6.QtCore import Qt, QSize
from PySide6.QtGui import QIcon, QColor
from PySide6.QtWidgets import (QDialog, QLineEdit, QListWidget, QListWidgetItem, QHBoxLayout,
                               QVBoxLayout, QLabel, QFrame, QSizePolicy, QWidget,
                               QGraphicsDropShadowEffect)


class _PaletteRow(QWidget):
    """One row: command name on the left, shortcut in mono on the right."""

    def __init__(self, title, shortcut):
        super().__init__()
        self.setObjectName("paletteRow")
        row = QHBoxLayout(self)
        row.setContentsMargins(12, 7, 12, 7)
        row.setSpacing(12)
        self.name = QLabel(title)
        self.name.setObjectName("paletteName")
        row.addWidget(self.name, 1)
        self.key = QLabel(shortcut or '')
        self.key.setObjectName("paletteKey")
        row.addWidget(self.key, 0)


class CommandPalette(QDialog):
    """Popup list of actions; type to filter, Enter runs the highlighted row."""

    def __init__(self, parent, entries):
        super().__init__(parent, Qt.Popup | Qt.FramelessWindowHint)
        self.setObjectName("commandPalette")
        self.setMinimumWidth(520)
        self._entries = entries
        layout = QVBoxLayout(self)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)

        self.input = QLineEdit()
        self.input.setObjectName("paletteInput")
        self.input.setPlaceholderText("搜索命令与素材…")
        self.input.textChanged.connect(self._filter)
        self.input.returnPressed.connect(self._accept_current)
        layout.addWidget(self.input)

        line = QFrame()
        line.setObjectName("hairline")
        line.setFixedHeight(1)
        layout.addWidget(line)

        self.list = QListWidget()
        self.list.setObjectName("paletteList")
        self.list.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.list.itemActivated.connect(lambda _item: self._accept_current())
        layout.addWidget(self.list)
        self.resize(QSize(560, 400))
        shadow = QGraphicsDropShadowEffect(self)
        shadow.setBlurRadius(40)
        shadow.setOffset(0, 16)
        shadow.setColor(QColor(0, 0, 0, 140))
        self.setGraphicsEffect(shadow)
        self._populate(entries)

    def _populate(self, entries):
        self.list.clear()
        for title, shortcut, callback in entries:
            text = f"{title}    {shortcut}" if shortcut else title
            item = QListWidgetItem(text)
            item.setData(Qt.UserRole, callback)
            item.setSizeHint(QSize(0, 30))
            self.list.addItem(item)
        if self.list.count():
            self.list.setCurrentRow(0)

    def _filter(self, text):
        needle = text.strip().lower()
        rows = []
        for title, shortcut, callback in self._entries:
            haystack = f"{title} {shortcut}".lower()
            if not needle or all(part in haystack for part in needle.split()):
                rows.append((title, shortcut, callback))
        self._populate(rows)

    def _accept_current(self):
        item = self.list.currentItem()
        if item is None:
            return
        callback = item.data(Qt.UserRole)
        self.accept()
        if callable(callback):
            callback()

    def showEvent(self, event):
        super().showEvent(event)
        self.input.clear()
        self.input.setFocus(Qt.OtherFocusReason)
        parent = self.parentWidget()
        if parent is not None:
            geometry = parent.geometry()
            self.move(geometry.center().x() - self.width() // 2,
                      geometry.top() + max(48, geometry.height() // 6))
