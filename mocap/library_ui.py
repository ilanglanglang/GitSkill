"""Left-hand library: source clips, exported takes and recent projects.

Visual language: dark panel, a two-tab header (materials / projects), a quiet
search field, one paste-link row, then flat two-line rows with a small
thumbnail tile. No borders between rows; selection is a single accent bar.
"""
from pathlib import Path

from PySide6.QtCore import Qt, QSize, QPoint, Signal
from PySide6.QtGui import QIcon, QPixmap, QPainter, QColor, QImage
from PySide6.QtWidgets import (QWidget, QFrame, QLabel, QPushButton, QLineEdit,
    QListWidget, QListWidgetItem, QVBoxLayout, QHBoxLayout, QSizePolicy, QMenu)

from .paths import ROOT
from .theme import ui_px


def _thumb_tile(size=QSize(72, 40)):
    """A dark film tile used when the source frame is not decoded yet."""
    pixmap = QPixmap(size)
    pixmap.fill(QColor('#2c2c30'))
    painter = QPainter(pixmap)
    icon = QIcon(str(ROOT / 'assets/icons/film.svg'))
    if not icon.isNull():
        icon.paint(painter, 0, 0, size.width(), size.height(), Qt.AlignCenter)
    painter.end()
    return pixmap


def _poster(path, size):
    """First frame of the clip as a 72x40 tile; falls back to the film tile."""
    try:
        import cv2
        capture = cv2.VideoCapture(str(path))
        ok, frame = capture.read()
        capture.release()
        if ok and frame is not None:
            frame = cv2.resize(frame, (size.width(), size.height()))
            rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
            image = QImage(rgb.data, size.width(), size.height(), 3 * size.width(),
                           QImage.Format_RGB888).copy()
            return QPixmap.fromImage(image)
    except Exception:
        pass
    return _thumb_tile(size)


class SectionLabel(QWidget):
    """Group header: small chevron + uppercase label, 28px tall like the design."""

    def __init__(self, text, parent=None):
        super().__init__(parent)
        self.setObjectName('sectionRow')
        self.setFixedHeight(ui_px(28))
        row = QHBoxLayout(self)
        row.setContentsMargins(ui_px(16), 0, ui_px(16), 0)
        row.setSpacing(ui_px(6))
        chevron = QLabel()
        chevron.setPixmap(QIcon(str(ROOT / 'assets/icons/chevron.svg')).pixmap(ui_px(12), ui_px(12)))
        row.addWidget(chevron)
        self.label = QLabel(text)
        self.label.setObjectName('sectionTitle')
        row.addWidget(self.label, 1)


class LibraryRow(QWidget):
    """One two-line library row: thumbnail, name, meta."""

    def __init__(self, title, meta='', parent=None, poster=None):
        super().__init__(parent)
        self.setObjectName('libraryRow')
        layout = QHBoxLayout(self)
        layout.setContentsMargins(ui_px(16), ui_px(6), ui_px(16), ui_px(6))
        layout.setSpacing(ui_px(12))
        self.thumb = QLabel()
        self.thumb.setObjectName('libraryThumb')
        self.thumb.setFixedSize(ui_px(72), ui_px(40))
        self.thumb.setPixmap(poster or _thumb_tile(QSize(ui_px(72), ui_px(40))))
        self.thumb.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.thumb)
        text = QVBoxLayout()
        text.setContentsMargins(0, 0, 0, 0)
        text.setSpacing(1)
        self.name = QLabel(title)
        self.name.setObjectName('libraryName')
        self.meta = QLabel(meta)
        self.meta.setObjectName('libraryMeta')
        text.addWidget(self.name)
        if meta:
            text.addWidget(self.meta)
        layout.addLayout(text, 1)


class LibraryList(QListWidget):
    """A list whose items carry a LibraryRow widget."""

    pathActivated = Signal(object)

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('libraryList')
        self.setFrameShape(QFrame.NoFrame)
        self.setVerticalScrollMode(QListWidget.ScrollPerPixel)
        self.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Expanding)
        self.itemActivated.connect(self._activated)
        self.currentRowChanged.connect(self._sync_selection)

    def _sync_selection(self, _row=0):
        """Selected row shows the design's single 2px accent bar."""
        for index in range(self.count()):
            widget = self.itemWidget(self.item(index))
            if widget is not None:
                widget.setProperty('selected', index == self.currentRow())
                widget.style().unpolish(widget)
                widget.style().polish(widget)

    def _activated(self, item):
        path = item.data(Qt.UserRole)
        if path is not None:
            self.pathActivated.emit(Path(path))

    def set_rows(self, rows):
        self.clear()
        for title, meta, path in rows:
            item = QListWidgetItem(self)
            item.setData(Qt.UserRole, str(path))
            item.setToolTip(str(path))
            widget = LibraryRow(title, meta, poster=_poster(path, QSize(ui_px(72), ui_px(40))))
            item.setSizeHint(widget.sizeHint())
            self.setItemWidget(item, widget)
        self.setFixedHeight(min(ui_px(300), max(ui_px(56), len(rows) * ui_px(54) + ui_px(8))))
        self._sync_selection()


class LibraryPanel(QFrame):
    """Left column: 素材 / 项目 tabs, search, paste-link row, two sections."""

    openPath = Signal(object)
    linkSubmitted = Signal(str)
    importRequested = Signal()
    linkRequested = Signal()
    projectRequested = Signal()
    revealRequested = Signal()
    refreshRequested = Signal()

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setObjectName('library')
        self.setMinimumWidth(ui_px(280))
        self.setMaximumWidth(ui_px(360))
        panel = QVBoxLayout(self)
        panel.setContentsMargins(0, 0, 0, 0)
        panel.setSpacing(0)

        tabs = QWidget()
        tabs.setObjectName('libraryTabs')
        tabs.setFixedHeight(ui_px(36))
        tab_bar = QHBoxLayout(tabs)
        tab_bar.setContentsMargins(ui_px(10), 0, ui_px(10), 0)
        tab_bar.setSpacing(ui_px(14))
        self.material_tab = self._tab('素材', True)
        self.project_tab = self._tab('项目', False)
        self.material_tab.clicked.connect(self._clicked_material)
        self.project_tab.clicked.connect(self._clicked_project)
        tab_bar.addWidget(self.material_tab)
        tab_bar.addWidget(self.project_tab)
        tab_bar.addSpacing(ui_px(6))
        self.search = QLineEdit()
        self.search.setObjectName('librarySearch')
        self.search.setPlaceholderText('搜索媒体…')
        self.search.setClearButtonEnabled(True)
        self.search.setFixedHeight(ui_px(26))
        self.search.textChanged.connect(self._filter)
        tab_bar.addWidget(self.search, 1)
        panel.addWidget(tabs)

        link_row = QWidget()
        link_layout = QHBoxLayout(link_row)
        link_layout.setContentsMargins(ui_px(10), ui_px(6), ui_px(10), ui_px(4))
        link_layout.setSpacing(ui_px(6))
        self.link = QLineEdit()
        self.link.setObjectName('libraryLink')
        self.link.setPlaceholderText('粘贴视频链接…')
        self.link.returnPressed.connect(self._submit_link)
        link_layout.addWidget(self.link, 1)
        self.fetch = QPushButton('获取')
        self.fetch.setObjectName('libraryFetch')
        self.fetch.clicked.connect(self._submit_link)
        link_layout.addWidget(self.fetch)
        panel.addWidget(link_row)

        self.sources_label = SectionLabel('源视频')
        panel.addWidget(self.sources_label)
        self.sources = LibraryList()
        self.sources.pathActivated.connect(self.openPath)
        panel.addWidget(self.sources)

        self.exports_label = SectionLabel('导出片段')
        panel.addWidget(self.exports_label)
        self.exports = LibraryList()
        self.exports.pathActivated.connect(self.openPath)
        panel.addWidget(self.exports)

        self.projects = LibraryList()
        self.projects.pathActivated.connect(self.openPath)
        self.projects.hide()
        panel.addWidget(self.projects)

        self.empty = QLabel('把视频拖进来，或粘贴链接')
        self.empty.setObjectName('libraryEmpty')
        self.empty.setAlignment(Qt.AlignCenter)
        self.empty.setWordWrap(True)
        panel.addWidget(self.empty)
        panel.addStretch(1)

    def _tab(self, text, active):
        button = QPushButton(text)
        button.setObjectName('libraryTab')
        button.setCheckable(True)
        button.setChecked(active)
        button.setAutoExclusive(True)
        return button

    def _material_menu(self):
        """二级菜单：素材页的导入、链接、定位、刷新。"""
        menu = QMenu(self)
        menu.setObjectName('libraryMenu')
        for label, shortcut, signal in (
                ('导入视频…', 'Ctrl+O', self.importRequested),
                ('粘贴链接导入…', 'Ctrl+L', self.linkRequested),
                (None, None, None),
                ('在资源管理器中显示', '', self.revealRequested),
                ('刷新素材库', 'F5', self.refreshRequested)):
            if label is None:
                menu.addSeparator()
                continue
            action = menu.addAction(label)
            if shortcut:
                action.setShortcut(shortcut)
            action.triggered.connect(signal.emit)
        return menu

    def _project_menu(self):
        menu = QMenu(self)
        menu.setObjectName('libraryMenu')
        for label, signal in (('打开项目…', self.projectRequested),
                              ('刷新项目列表', self.refreshRequested)):
            menu.addAction(label).triggered.connect(signal.emit)
        return menu

    def _show_tab_menu(self, button, menu):
        menu.popup(button.mapToGlobal(QPoint(0, button.height() + ui_px(2))))

    def _clicked_material(self):
        self.set_page('materials')
        self._show_tab_menu(self.material_tab, self._material_menu())

    def _clicked_project(self):
        self.set_page('projects')
        self._show_tab_menu(self.project_tab, self._project_menu())

    def set_page(self, page):
        materials = page == 'materials'
        self.material_tab.setChecked(materials)
        self.project_tab.setChecked(not materials)
        for widget in (self.search, self.link, self.sources_label, self.sources,
                       self.exports_label, self.exports):
            widget.setVisible(materials)
        self.projects.setVisible(not materials)
        self._update_empty()

    def _submit_link(self):
        text = self.link.text().strip()
        if text:
            self.linkSubmitted.emit(text)
            self.link.clear()

    def set_link_enabled(self, enabled):
        self.link.setEnabled(enabled)
        self.fetch.setEnabled(enabled)

    def set_sources(self, rows):
        self.sources.set_rows(rows)
        self._update_empty()

    def set_exports(self, rows):
        self.exports.set_rows(rows)
        self._update_empty()

    def set_projects(self, rows):
        self.projects.set_rows(rows)

    def _filter(self, text):
        needle = text.strip().lower()
        for view in (self.sources, self.exports, self.projects):
            for index in range(view.count()):
                item = view.item(index)
                widget = view.itemWidget(item)
                title = widget.name.text().lower() if widget else item.text().lower()
                meta = widget.meta.text().lower() if widget else ''
                item.setHidden(bool(needle) and needle not in title and needle not in meta)

    def _update_empty(self):
        rows = self.sources.count() + self.exports.count()
        self.empty.setVisible(self.material_tab.isChecked() and rows == 0)
