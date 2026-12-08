# -*- coding: utf-8 -*-
"""Paste-a-link import dialog for Twins.

Thin Qt shell around tools.url_import: one link box, metadata preview, quality
choice, progress and cancel. The dialog hands back a local path only.
"""
from __future__ import annotations

from pathlib import Path

from PySide6.QtCore import QThread, Qt, Signal
from PySide6.QtWidgets import (QComboBox, QDialog, QHBoxLayout, QLabel, QLineEdit,
                               QProgressBar, QPushButton, QVBoxLayout, QWidget)

from .paths import ROOT


class _Probe(QThread):
    done = Signal(dict)
    failed = Signal(str)

    def __init__(self, url, parent=None):
        super().__init__(parent)
        self.url = url

    def run(self):
        try:
            from tools.url_import import probe
            self.done.emit(probe(self.url))
        except Exception as error:  # noqa: BLE001 - shown to the user as-is
            self.failed.emit(str(error))


class _Download(QThread):
    progress = Signal(int)
    done = Signal(str)
    failed = Signal(str)

    def __init__(self, url, height, parent=None):
        super().__init__(parent)
        self.url = url
        self.height = height
        self._cancel = False

    def cancel(self):
        self._cancel = True

    def run(self):
        try:
            from tools.url_import import download
            target = ROOT / "downloads"
            path = download(self.url, target, height=self.height,
                            progress=lambda _s, v: self.progress.emit(int(v * 100)),
                            should_cancel=lambda: self._cancel)
            self.done.emit(str(path))
        except Exception as error:  # noqa: BLE001
            self.failed.emit(str(error))


class LinkImportDialog(QDialog):
    """Modal dialog: returns the downloaded file path via .path."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.path: Path | None = None
        self._probe: _Probe | None = None
        self._download: _Download | None = None
        self.setWindowTitle("从链接导入视频")
        self.setModal(True)
        self.setMinimumWidth(520)

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 16, 18, 14)
        root.setSpacing(10)

        hint = QLabel("粘贴哔哩哔哩、抖音或 YouTube 的视频链接，解析后下载为本地素材。")
        hint.setWordWrap(True)
        hint.setStyleSheet("color:#9a9aa0;")
        root.addWidget(hint)

        row = QHBoxLayout()
        row.setSpacing(8)
        self.edit = QLineEdit()
        self.edit.setPlaceholderText("粘贴视频链接…")
        self.edit.setClearButtonEnabled(True)
        self.edit.returnPressed.connect(self.start_probe)
        row.addWidget(self.edit, 1)
        self.fetch = QPushButton("获取")
        self.fetch.setDefault(True)
        self.fetch.clicked.connect(self.start_probe)
        row.addWidget(self.fetch)
        root.addLayout(row)

        self.card = QWidget()
        card = QVBoxLayout(self.card)
        card.setContentsMargins(12, 10, 12, 10)
        card.setSpacing(8)
        self.card.setStyleSheet(
            "QWidget{background:#232327;border:1px solid #303036;border-radius:6px;}")
        self.title = QLabel("")
        self.title.setWordWrap(True)
        self.title.setStyleSheet("border:0;font-size:12px;color:#e9e9ec;")
        self.meta = QLabel("")
        self.meta.setStyleSheet("border:0;font-size:11px;color:#8a8a92;")
        self.quality = QComboBox()
        self.quality.setMinimumWidth(120)
        qrow = QHBoxLayout()
        qrow.setSpacing(8)
        qrow.addWidget(QLabel("清晰度"))
        qrow.addWidget(self.quality)
        qrow.addStretch(1)
        card.addWidget(self.title)
        card.addWidget(self.meta)
        card.addLayout(qrow)
        self.card.setVisible(False)
        root.addWidget(self.card)

        self.bar = QProgressBar()
        self.bar.setRange(0, 100)
        self.bar.setValue(0)
        self.bar.setTextVisible(True)
        self.bar.setVisible(False)
        root.addWidget(self.bar)

        self.status = QLabel("")
        self.status.setWordWrap(True)
        self.status.setStyleSheet("font-size:11px;color:#8a8a92;")
        root.addWidget(self.status)

        foot = QHBoxLayout()
        foot.addStretch(1)
        self.cancel = QPushButton("取消")
        self.cancel.clicked.connect(self.reject)
        self.go = QPushButton("下载并导入")
        self.go.setDefault(True)
        self.go.setEnabled(False)
        self.go.clicked.connect(self.start_download)
        foot.addWidget(self.cancel)
        foot.addWidget(self.go)
        root.addLayout(foot)

    # ── probe ───────────────────────────────────────────────
    def start_probe(self):
        url = self.edit.text().strip()
        if not url or self._probe is not None or self._download is not None:
            return
        from tools.url_import import looks_like_url
        if not looks_like_url(url):
            self.status.setText("这不是一个可识别的视频链接。")
            return
        self.fetch.setEnabled(False)
        self.status.setText("正在解析链接…")
        self.bar.setVisible(True)
        self.bar.setRange(0, 0)
        self._probe = _Probe(url, self)
        self._probe.done.connect(self._probed)
        self._probe.failed.connect(self._probe_failed)
        self._probe.start()

    def _probed(self, info):
        self._probe = None
        self.bar.setVisible(False)
        self.bar.setRange(0, 100)
        self.fetch.setEnabled(True)
        self.card.setVisible(True)
        self.title.setText(info.get("title") or "未命名视频")
        seconds = float(info.get("duration") or 0)
        stamp = f"{int(seconds // 60):02d}:{int(seconds % 60):02d}"
        bits = [b for b in (info.get("platform"), stamp,
                            info.get("uploader")) if b]
        self.meta.setText(" · ".join(bits))
        self.quality.clear()
        heights = info.get("heights") or []
        for value in reversed(heights):
            self.quality.addItem(f"{value}P", value)
        if not heights:
            self.quality.addItem("源画质", 0)
        self.status.setText("")
        self.go.setEnabled(True)
        self.edit.setEnabled(False)

    def _probe_failed(self, message):
        self._probe = None
        self.bar.setVisible(False)
        self.bar.setRange(0, 100)
        self.fetch.setEnabled(True)
        self.status.setText(message)

    # ── download ────────────────────────────────────────────
    def start_download(self):
        if self._download is not None:
            return
        height = self.quality.currentData() or 0
        self.go.setEnabled(False)
        self.fetch.setEnabled(False)
        self.bar.setVisible(True)
        self.bar.setValue(0)
        self.status.setText("正在下载…")
        self._download = _Download(self.edit.text().strip(), height or None, self)
        self._download.progress.connect(self.bar.setValue)
        self._download.done.connect(self._finished)
        self._download.failed.connect(self._failed)
        self._download.start()

    def _finished(self, path):
        self._download = None
        self.path = Path(path)
        self.accept()

    def _failed(self, message):
        self._download = None
        self.bar.setVisible(False)
        self.go.setEnabled(True)
        self.status.setText(message)

    # ── lifecycle ───────────────────────────────────────────
    def reject(self):
        if self._download is not None:
            self._download.cancel()
            self._download.wait(4000)
            self._download = None
        super().reject()
