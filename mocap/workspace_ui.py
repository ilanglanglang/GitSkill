"""Editor workspace layout; processing and playback live in MainWindow."""
from pathlib import Path

from .tooltips import tooltip_text, plain_tooltip
from .console_log import ConsoleLog
from PySide6.QtCore import Qt, QSize, QTimer, QEvent
from PySide6.QtGui import QIcon, QShortcut, QKeySequence
from PySide6.QtWidgets import (QWidget, QFrame, QLabel, QPushButton, QComboBox, QCheckBox,
    QVBoxLayout, QHBoxLayout, QGroupBox, QSplitter, QTabWidget,
    QSpinBox, QDoubleSpinBox, QProgressBar, QTextEdit, QMessageBox, QSizePolicy, QStackedWidget, QApplication, QDialog, QStyle, QMenu, QSlider)
from .viewer import VideoView, MotionView
from .timeline import TimelineSlider
from .motion_tools import MOTION_TOOLS
from .paths import ROOT
from .correction_settings import PRESETS
from .sidebar_scroll import SettingsScrollArea
from .library_ui import LibraryPanel
from .theme import AppearanceDialog, apply_appearance, current_appearance, ui_px
from .project_workspace_ui import DEFAULT_RESOURCE_MODE


class _ChipLayer(QWidget):
    """Transparent overlay that keeps viewer chips pinned to the picture edges."""

    def __init__(self, parent):
        super().__init__(parent)
        self.setObjectName("chipLayer")
        self.setAttribute(Qt.WA_TransparentForMouseEvents)
        self.setGeometry(parent.rect())
        parent.installEventFilter(self)

    def eventFilter(self, obj, event):
        if event.type() == QEvent.Resize:
            self.setGeometry(obj.rect())
        return False


class WrappedLabel(QLabel):
    """Reserve wrapped text height inside stacked, scrollable settings pages."""
    def __init__(self, text=''):
        super().__init__(text)
        self.setWordWrap(True)
        self.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Fixed)

    def setText(self, text):
        super().setText(text)
        self.fit_height()

    def resizeEvent(self, event):
        super().resizeEvent(event)
        self.fit_height()

    def fit_height(self):
        # The explicit height tracks resize events, so layouts need no second wrap calculation.
        policy = self.sizePolicy()
        if policy.hasHeightForWidth():
            policy.setHeightForWidth(False)
            self.setSizePolicy(policy)
        height=max(self.fontMetrics().height(),self.heightForWidth(max(1,self.width())))
        if self.minimumHeight()!=height or self.maximumHeight()!=height:self.setFixedHeight(height)


class TooltipHelp(WrappedLabel):
    """Keep dynamic help on its controls without occupying sidebar space."""
    def __init__(self,text='',*controls):
        super().__init__('')
        self.controls=controls
        for control in controls:
            if not hasattr(control,'_sidebar_tooltip_parts'):
                control._sidebar_tooltip_parts={'base':plain_tooltip(control.toolTip())}
        self.setText(text)
        self.hide()

    def setText(self,text):
        super().setText(text)
        for control in getattr(self,'controls',()):
            control._sidebar_tooltip_parts[id(self)]=text
            parts=dict.fromkeys(part for part in control._sidebar_tooltip_parts.values() if part)
            control.setToolTip(tooltip_text('\n\n'.join(parts)))

    def setVisible(self,visible):
        super().setVisible(False)


class SettingsStack(QStackedWidget):
    """Hidden model pages must not reserve their height in the sidebar."""
    def __init__(self):
        super().__init__()
        self.currentChanged.connect(lambda _: self.updateGeometry())

    def sizeHint(self):
        page=self.currentWidget()
        return page.sizeHint() if page else QSize(0,0)

    def minimumSizeHint(self):
        page=self.currentWidget()
        return page.minimumSizeHint() if page else QSize(0,0)


def fit_model_sidebar(window):
    scroll = window.settings_scroll
    sidebar = window.appearance_sidebar
    margins = sidebar.layout().contentsMargins()
    scroll_bar = max(scroll.verticalScrollBar().sizeHint().width(),
                     scroll.style().pixelMetric(QStyle.PM_ScrollBarExtent, None, scroll))
    content = scroll.widget()
    required = max(content.minimumWidth(), content.minimumSizeHint().width())
    required += margins.left() + margins.right() + scroll_bar + 2 * scroll.frameWidth()
    minimum = max(ui_px(235), required)
    sidebar.setMaximumWidth(max(ui_px(330), minimum))
    sidebar.setMinimumWidth(minimum)


def resize_appearance_controls(window):
    window.slider.refresh_appearance()
    window.fit_motion_fps_width()
    window.timeline_help_button.setFixedWidth(ui_px(26))
    window.play_button.setFixedWidth(ui_px(34))
    window.play_button.setIconSize(QSize(ui_px(16), ui_px(16)))
    window.frame_number.setMinimumWidth(ui_px(70))
    fit_model_sidebar(window)
    window.log.setMaximumHeight(ui_px(110))


def show_appearance_settings(window):
    old = current_appearance()
    dialog = AppearanceDialog(window)
    if dialog.exec() != QDialog.DialogCode.Accepted:
        return
    choices = dialog.theme.currentData(), dialog.scale.currentData()
    if choices == old:
        return
    apply_appearance(QApplication.instance(), *choices)
    resize_appearance_controls(window)
    if choices[1] > old[1] and not (window.isMaximized() or window.isFullScreen()):
        area = window.screen().availableGeometry()
        decorations = window.frameGeometry().size() - window.size()
        ratio = choices[1] / old[1]
        window.resize((window.size() * ratio).boundedTo(area.size() - decorations))
        frame = window.frameGeometry()
        window.move(max(area.left(), min(frame.left(), area.right() - frame.width() + 1)),
                    max(area.top(), min(frame.top(), area.bottom() - frame.height() + 1)))


class AccSection(QFrame):
    """Collapsible settings section: 28px chevron header plus an indented body."""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.caption = None

    def setTitle(self, text):
        if self.caption is not None:
            self.caption.setText(text)
        self.setAccessibleName(text)


def build_workspace(w):
    def button(text, callback, parent_layout):
        control = QPushButton(text)
        control.clicked.connect(callback)
        parent_layout.addWidget(control)
        return control

    def group(title, parent_layout):
        """Collapsible section matching the design's acc-head / acc-body."""
        frame = AccSection()
        frame.setObjectName("accGroup")
        frame.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Maximum)
        outer = QVBoxLayout(frame)
        outer.setContentsMargins(0, 0, 0, 0)
        outer.setSpacing(0)
        head = QWidget()
        head.setObjectName("accHead")
        head.setFixedHeight(ui_px(28))
        head.setCursor(Qt.PointingHandCursor)
        head_row = QHBoxLayout(head)
        head_row.setContentsMargins(0, 0, 0, 0)
        head_row.setSpacing(ui_px(6))
        chevron = QLabel()
        chevron.setObjectName("accChevron")
        chevron.setFixedSize(ui_px(12), ui_px(12))
        down = QIcon(str(ROOT / "assets/icons/chevron.svg")).pixmap(ui_px(12), ui_px(12))
        right = QIcon(str(ROOT / "assets/icons/chevron-right.svg")).pixmap(ui_px(12), ui_px(12))
        chevron.setPixmap(down)
        caption = QLabel(title.upper() if title.isascii() else title)
        caption.setObjectName("accTitle")
        frame.caption = caption
        head_row.addWidget(chevron)
        head_row.addWidget(caption)
        head_row.addStretch(1)
        outer.addWidget(head)
        body = QWidget()
        body.setObjectName("accBody")
        box = QVBoxLayout(body)
        box.setContentsMargins(ui_px(18), ui_px(4), 0, ui_px(4))
        box.setSpacing(ui_px(8))
        box.setAlignment(Qt.AlignTop)
        outer.addWidget(body)
        parent_layout.addWidget(frame)

        def toggle(_event=None):
            visible = not body.isVisible()
            body.setVisible(visible)
            chevron.setPixmap(down if visible else right)
        head.mousePressEvent = toggle
        return box

    def editor(title, widget):
        panel = QFrame()
        panel.setObjectName("editor")
        layout = QVBoxLayout(panel)
        layout.setContentsMargins(0, 0, 0, 0)
        layout.setSpacing(0)
        bar = QWidget()
        bar.setObjectName("editorHeader")
        bar.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
        header = QHBoxLayout(bar)
        header.setContentsMargins(9, 3, 6, 3)
        header.addWidget(QLabel(title))
        header.addStretch()
        layout.addWidget(bar)
        layout.addWidget(widget, 1)
        return panel, header

    central = QWidget()
    w.setCentralWidget(central)
    root = QVBoxLayout(central)
    root.setContentsMargins(4, 3, 4, 3)
    root.setSpacing(4)
    # 一条 38px 的标题栏：品牌 + 项目名 + 左侧 4 个动作 + 中间留白 + 右侧 4 个动作。
    top = QWidget()
    top.setObjectName("appHeader")
    top.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    top.setFixedHeight(ui_px(38))
    top_bar = QHBoxLayout(top)
    top_bar.setContentsMargins(8, 0, 6, 0)
    top_bar.setSpacing(2)
    brand = QLabel("Twins")
    brand.setObjectName("brand")
    top_bar.addWidget(brand)
    top_bar.addSpacing(8)
    w.filename = QLabel("未选择素材")
    w.filename.setObjectName("projectName")
    w.filename.setMinimumWidth(ui_px(120))
    w.filename.setMaximumWidth(ui_px(340))
    w.filename.setSizePolicy(QSizePolicy.Preferred, QSizePolicy.Preferred)
    w.filename.setToolTip('当前项目 / 素材')
    top_bar.addWidget(w.filename)
    top_bar.addSpacing(22)

    def header_button(icon_name, tip, callback, checkable=False):
        control = QPushButton("")
        control.setObjectName("headerButton")
        control.setIcon(QIcon(str(ROOT / f"assets/icons/{icon_name}.svg")))
        control.setIconSize(QSize(ui_px(16), ui_px(16)))
        control.setFixedSize(ui_px(28), ui_px(26))
        control.setCheckable(checkable)
        control.setToolTip(tip)
        if callback is not None:
            control.clicked.connect(callback)
        top_bar.addWidget(control)
        return control

    w.undo_button = header_button("undo", tooltip_text("撤销接触点编辑 (Ctrl+Z)"), w.undo_contact_edit)
    w.undo_button.setEnabled(False)
    w.redo_button = header_button("redo", tooltip_text("重做接触点编辑 (Ctrl+Shift+Z)"), w.redo_contact_edit)
    w.redo_button.setEnabled(False)
    w.import_button = header_button("import", tooltip_text("导入视频文件 (Ctrl+O)"), w.choose_video)
    w.folder_button = header_button("folder", tooltip_text("打开项目文件夹"), w.open_folder)
    top_bar.addStretch(1)
    w.layout_button = header_button("layout", tooltip_text("视图布局：仅 2D / 仅 3D / 双联"), None)
    w.layout_button.setMenu(QMenu(w.layout_button))
    w.inspector_button = header_button("inspector", tooltip_text("显示或隐藏检查器"), w.toggle_inspector, checkable=True)
    w.inspector_button.setChecked(True)
    w.export_button = header_button("export", tooltip_text("导出 FBX / BVH / Blender"), w.save_fbx)
    w.settings_button = header_button("settings", tooltip_text("设置"), lambda: show_appearance_settings(w))
    root.addWidget(top)

    main = QSplitter(Qt.Horizontal)
    main.setHandleWidth(4)
    w.body_split = main
    w.library = LibraryPanel()
    w.library.linkSubmitted.connect(lambda url: w.import_from_link(url))
    w.library.openPath.connect(w.open_library_path)
    w.library.importRequested.connect(w.choose_video)
    w.library.projectRequested.connect(w.choose_project)
    w.library.linkRequested.connect(lambda: (w.library.set_page('materials'), w.library.link.setFocus()))
    w.library.revealRequested.connect(w.open_folder)
    w.library.refreshRequested.connect(lambda: w.refresh_library())
    editors = QSplitter(Qt.Horizontal)
    # Allow the video and 3D editors to yield height to the expanded timeline.
    editors.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Ignored)
    editors.setHandleWidth(4)
    w.video_view = VideoView()
    w.motion_view = MotionView()
    w.video_view.frame_presented.connect(w.present_frame)
    w.video_view.metadata_ready.connect(w.video_ready)
    w.video_view.decode_error.connect(w.video_failed)
    video_panel, video_header = editor("", w.build_people_editor(w.video_view))
    w.video_panel = video_panel
    stage_area = video_panel.layout().itemAt(1).widget()
    if stage_area is not None:
        stage_area.setObjectName("stageArea")
        if stage_area.layout() is not None:
            stage_area.layout().setContentsMargins(ui_px(16), ui_px(16), ui_px(16), ui_px(12))
    transport = QWidget()
    transport.setObjectName("transportBar")
    transport.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    transport.setFixedHeight(ui_px(34))
    w.transport_bar = QHBoxLayout(transport)
    w.transport_bar.setContentsMargins(8, 4, 8, 4)
    w.transport_bar.setSpacing(2)
    video_panel.layout().insertWidget(2, transport)
    w.fps_label = QLabel("No clip loaded")
    w.fps_label.setObjectName("muted")
    w.fps_label.setMinimumWidth(0)
    w.fps_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    w.fps_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    video_header.addWidget(w.fps_label, 1)
    overlay = QCheckBox("叠加")
    overlay.setChecked(True)
    overlay.setToolTip(tooltip_text('Show tracked people, detected points and the reconstructed skeleton projected through the saved camera over the video. Display only.'))
    def toggle_overlay(enabled):
        w.video_view.show_observations = enabled
        if hasattr(w,'camera_tools'):w.camera_tools.sync()
        w.video_view.update()
    overlay.toggled.connect(toggle_overlay)
    w.video_overlay=overlay
    video_header.addWidget(overlay)
    w.video_pixelate=QCheckBox("像素化")
    w.video_pixelate.setChecked(w.video_view.obscure_video)
    w.video_pixelate.setToolTip(tooltip_text('Pixelate the Movie Clip, Camera Preview and source thumbnails for screen capture.'))
    w.video_block_size=QSpinBox()
    w.video_block_size.setRange(8,128)
    w.video_block_size.setValue(w.video_view.pixel_block)
    w.video_block_size.setToolTip(tooltip_text('Pixel block size in source pixels. Larger values hide more detail.'))
    w.video_block_size.setEnabled(w.video_view.obscure_video)
    w.video_hidden=QCheckBox("隐藏画面")
    w.video_hidden.setChecked(w.video_view.hide_video)
    w.video_hidden.setToolTip(tooltip_text('Hide source images in the Movie Clip, Camera Preview and thumbnail lists. Export Preview uses the original video and audio.'))
    def apply_video_privacy():
        mode='hidden' if w.video_hidden.isChecked() else ('pixelated' if w.video_pixelate.isChecked() else 'normal')
        block=int(w.video_block_size.value())
        for view in (w.video_view, w.camera_tools.canvas):
            view.obscure_video = mode == 'pixelated'
            view.hide_video = mode == 'hidden'
            view.pixel_block = block
            view.update()
        w.refresh_person_thumbnails()
        w.refresh_mamma_thumbnails()
        from .resource_safety import update
        try:update({'video_privacy':{'mode':mode,'block':block}})
        except (OSError,ValueError):pass
    def toggle_pixelate(enabled):
        if enabled and w.video_hidden.isChecked():
            w.video_hidden.blockSignals(True);w.video_hidden.setChecked(False);w.video_hidden.blockSignals(False)
        w.video_block_size.setEnabled(enabled)
        apply_video_privacy()
    def toggle_hidden(enabled):
        if enabled and w.video_pixelate.isChecked():
            w.video_pixelate.blockSignals(True);w.video_pixelate.setChecked(False);w.video_pixelate.blockSignals(False)
        apply_video_privacy()
    w.video_pixelate.toggled.connect(toggle_pixelate)
    w.video_hidden.toggled.connect(toggle_hidden)
    w.video_block_size.valueChanged.connect(apply_video_privacy)
    video_header.addWidget(w.video_pixelate)
    video_header.addWidget(w.video_block_size)
    video_header.addWidget(w.video_hidden)
    from PySide6.QtWidgets import QStackedWidget
    camera_stack=QStackedWidget()
    motion_panel, motion_header = editor("3D Viewport", camera_stack)
    w.motion_panel = motion_panel
    w.viewport_fps_label = QLabel()
    w.viewport_fps_label.setObjectName("muted")
    w.viewport_fps_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    w.viewport_fps_label.setToolTip(tooltip_text(
        'Motion timeline sample rate. Viewport playback follows the display refresh rate when the motion is faster.'))
    w.viewport_fps_label.hide()
    motion_header.insertWidget(1, w.viewport_fps_label, 1)
    motion_header.setStretch(2, 0)
    w.bone_overlay=QCheckBox('骨架叠加')
    w.bone_overlay.setChecked(True)
    w.bone_overlay.setToolTip(tooltip_text('Show the skeleton used for FBX export over the motion mesh. Display only.'))
    w.bone_overlay.toggled.connect(w.render_changed)
    motion_header.addWidget(w.bone_overlay)
    w.mano_overlay=QCheckBox('MANO 手部网格')
    w.mano_overlay.setChecked(True)
    w.mano_overlay.setToolTip(tooltip_text('Show MANO hand meshes driven by the tracked hand bones.'))
    w.mano_overlay.toggled.connect(w.motion_view.set_mano_visible)
    w.mano_overlay.hide()
    motion_header.addWidget(w.mano_overlay)
    w.face_overlay=QCheckBox('面部叠加')
    w.face_overlay.setChecked(w.motion_view.show_faces)
    w.face_overlay.setToolTip(tooltip_text('Show tracked facial landmarks on the motion mesh. Display only.'))
    w.face_overlay.toggled.connect(w.render_changed)
    motion_header.addWidget(w.face_overlay)
    w.view_choice = QComboBox()
    w.view_choice.setToolTip(tooltip_text('Choose a viewing direction. This changes the camera, not the motion.'))
    w.view_choice.addItems(["透视", "前", "后", "右", "左", "顶", "底", "相机预览"])
    from .camera_ui import CameraTools
    w.camera_tools=CameraTools(w,camera_stack,motion_header)
    w.view_choice.currentTextChanged.connect(w.camera_tools.set_view)
    def view_changed(name):
        w.view_choice.blockSignals(True)
        w.view_choice.setCurrentText(name)
        w.view_choice.blockSignals(False)
    w.motion_view.view_changed.connect(view_changed)
    motion_header.addWidget(w.view_choice)
    frame_view = button("Frame All", lambda:w.camera_tools.canvas.reset_view() if w.camera_tools.preview() else w.motion_view.frame_all(), motion_header)
    frame_view.setToolTip('Fit all visible people in the 3D view.')
    w.viewport_footer = QWidget()
    w.viewport_footer.setObjectName("editorHeader")
    w.viewport_footer.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    viewport_footer = QHBoxLayout(w.viewport_footer)
    viewport_footer.setContentsMargins(9, 3, 6, 3)
    w.viewport_checks={}
    for label, attribute in (("Floor Grid", "show_grid"), ("Correction Floor", "show_correction_floor"), ("Motion Path", "show_trajectory"),
                             ("Lock", "show_foot_locks"), ("Name", "show_names"), ("Camera", "show_cameras")):
        check = QCheckBox(label)
        w.viewport_checks[attribute]=check
        check.setChecked(getattr(w.motion_view, attribute))
        check.setToolTip(tooltip_text({'show_grid': 'Show the reference grid at height zero. Does not change ground contact.', 'show_correction_floor': 'Show the correction floor height as an orange plane. Display only.', 'show_trajectory': 'Show the path followed by the person.', 'show_foot_locks': '', 'show_names': 'Show each person\'s name above their mesh. Rename people by right-clicking their row in the Track tab. Display only.', 'show_cameras':'Show saved camera frustums and available camera motion. Display only; does not estimate or refit cameras.'}[attribute]))
        if attribute=='show_names':w.name_labels=check
        if attribute=='show_foot_locks':
            check.setToolTip(tooltip_text('Show active foot and hand contacts as colored discs. Body contacts use red points and floor discs. Display only; does not enable correction.'))
        def toggle(enabled, attr=attribute):
            setattr(w.motion_view, attr, enabled)
            if attr=='show_cameras':w.camera_tools.sync()
            w.motion_view.update()
        check.toggled.connect(toggle)
        viewport_footer.addWidget(check)
    w.follow_actor = QCheckBox('跟随角色')
    w.follow_actor.setToolTip(tooltip_text('Move the viewing camera with the person during playback. Does not change the animation.'))
    w.follow_actor.setChecked(True)
    w.follow_actor.toggled.connect(w.motion_view.set_follow)
    viewport_footer.addWidget(w.follow_actor)
    viewport_footer.addStretch()
    motion_panel.layout().addWidget(w.viewport_footer)
    object_tools = QHBoxLayout()
    object_tools.setContentsMargins(8, 0, 6, 0)
    w.build_object_edit_controls(object_tools)
    object_tools.addStretch()
    motion_panel.layout().addLayout(object_tools)
    editors.addWidget(video_panel)
    editors.addWidget(motion_panel)
    editors.setSizes([920, 0])

    # Viewer chrome: quiet chips floating on the picture, design style —
    # mode + take top-left, rate + frame count top-right.
    video_header.parentWidget().hide()
    chips = _ChipLayer(w.video_view)
    chip_column = QVBoxLayout(chips)
    chip_column.setContentsMargins(ui_px(12), ui_px(12), ui_px(12), ui_px(12))
    chip_column.setSpacing(0)
    chip_row = QHBoxLayout()
    chip_row.setSpacing(ui_px(8))
    left_chip = QWidget()
    left_chip.setObjectName("viewerChip")
    left_chip.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    left_row = QHBoxLayout(left_chip)
    left_row.setContentsMargins(ui_px(10), 0, ui_px(10), 0)
    left_row.setSpacing(ui_px(6))
    w.viewer_badge = QLabel("2D")
    w.viewer_badge.setObjectName("viewerBadge")
    w.viewer_name = QLabel("未选择素材")
    w.viewer_name.setObjectName("viewerName")
    left_row.addWidget(w.viewer_badge)
    left_row.addWidget(w.viewer_name)
    chip_row.addWidget(left_chip, 0, Qt.AlignTop)
    chip_row.addStretch(1)
    right_chip = QWidget()
    right_chip.setObjectName("viewerChip")
    right_chip.setSizePolicy(QSizePolicy.Maximum, QSizePolicy.Fixed)
    right_row = QHBoxLayout(right_chip)
    right_row.setContentsMargins(ui_px(10), 0, ui_px(10), 0)
    w.viewer_meta = QLabel("")
    w.viewer_meta.setObjectName("viewerMeta")
    right_row.addWidget(w.viewer_meta)
    right_chip.hide()
    chip_row.addWidget(right_chip, 0, Qt.AlignTop)
    chip_column.addLayout(chip_row)
    chip_column.addStretch(1)

    w.slider = TimelineSlider(Qt.Horizontal)
    w.motion_view.foot_lock_activity = w.slider.active_contacts
    w.motion_view.hand_lock_activity = w.slider.active_hand_contacts
    w.slider.contacts_preview_changed.connect(w.motion_view.update)
    w.slider.contacts_toggle.toggled.connect(w.motion_view.set_body_contact_labels_visible)
    w.slider.trim_started.connect(w.stop_playback)
    w.slider.clip_changed.connect(w.clip_changed)
    w.slider.contacts_edit_started.connect(w.stop_playback)
    w.slider.contacts_changed.connect(w.foot_contacts_changed)
    w.slider.contacts_reset.connect(w.reset_foot_contacts)
    timeline_panel, timeline_header = editor("时间线", w.slider)
    w.timeline_panel = timeline_panel
    w.timeline_help_dialog = QMessageBox(w)
    w.timeline_help_dialog.setWindowTitle("时间线帮助")
    w.timeline_help_dialog.setTextFormat(Qt.PlainText)
    w.timeline_help_dialog.setText(
        "Click or drag the frame ruler, or drag the blue frame-number box to seek.\n"
        "The thin playhead line does not capture clicks.\n"
        "Wheel: zoom | Shift + wheel or MMB: pan\n\n"
        "Video clip edges: trim the playback and reconstruction range.\n"
        "[ / ]: set the start / inclusive end at the current frame.\n"
        "Alt+[ / Alt+]: reset the start / end to the original clip edge.\n"
        "Loop: repeat the clip when enabled. Turn it off to hold the last frame.\n"
        "Frame All: fit the full timeline | Reset Trim: restore the full clip.\n\n"
        "Select a person for their foot, hand and body tracks.\n"
        "Select an object for its two hand contact tracks and choose the person under Contact with.\n"
        "Body: the red row combines the 12 body regions. Click it to seek.\n"
        "Use the arrow to the right of Body to expand its tracks, then scroll over them to see more. Ctrl+wheel zooms.\n"
        "In an enabled track, drag empty space to add a lock.\n"
        "Drag a lock to move it; drag its edges to resize it.\n"
        "Double-click empty space to add a short lock.\n"
        "Delete: remove selected lock | Ctrl+Z / Ctrl+Y: undo / redo\n"
        "Right-click: editing and reset-to-automatic commands.\n\n"
        "Apply Correction updates the preview motion and FBX after timing edits.")
    w.timeline_help_dialog.setStandardButtons(QMessageBox.Close)
    w.timeline_help_button = QPushButton("?")
    w.timeline_help_button.setAccessibleName("Timeline Help")
    w.timeline_help_button.setToolTip('Show how to seek, trim and edit contact timings.')
    w.timeline_help_button.clicked.connect(w.timeline_help_dialog.open)
    timeline_header.insertWidget(1, w.timeline_help_button)
    timeline_header.addStretch()
    zoom_box = QWidget()
    zoom_row = QHBoxLayout(zoom_box)
    zoom_row.setContentsMargins(0, 0, ui_px(8), 0)
    zoom_row.setSpacing(ui_px(6))
    w.zoom_slider = QSlider(Qt.Horizontal)
    w.zoom_slider.setObjectName("zoomSlider")
    w.zoom_slider.setRange(20, 800)
    w.zoom_slider.setValue(100)
    w.zoom_slider.setFixedWidth(ui_px(96))
    w.zoom_slider.setToolTip('缩放时间线。100% 为整段素材。')
    w.zoom_label = QLabel("100%")
    w.zoom_label.setObjectName("zoomPct")
    w.zoom_label.setFixedWidth(ui_px(42))
    w.zoom_label.setAlignment(Qt.AlignRight | Qt.AlignVCenter)

    def apply_zoom(value):
        w.zoom_label.setText(f"{value}%")
        w.slider.set_zoom_percent(value)

    w.zoom_slider.valueChanged.connect(apply_zoom)
    w.zoom_reset = QPushButton('')
    w.zoom_reset.setObjectName('transport')
    w.zoom_reset.setIcon(QIcon(str(ROOT / 'assets/icons/fullscreen.svg')))
    w.zoom_reset.setIconSize(QSize(ui_px(13), ui_px(13)))
    w.zoom_reset.setFixedSize(ui_px(24), ui_px(24))
    w.zoom_reset.setToolTip('适配整段素材')
    w.zoom_reset.clicked.connect(lambda: w.zoom_slider.setValue(100))
    zoom_row.addWidget(w.zoom_reset)
    zoom_row.addWidget(w.zoom_slider)
    zoom_row.addWidget(w.zoom_label)
    timeline_header.addWidget(zoom_box)
    bar = w.transport_bar
    bar.setContentsMargins(ui_px(16), 0, ui_px(16), 0)
    bar.setSpacing(0)
    bar.addStretch(1)

    def icon_button(icon_name, callback, parent_layout):
        control = QPushButton("")
        control.setObjectName("transport")
        control.setIcon(QIcon(str(ROOT / f"assets/icons/{icon_name}.svg")))
        control.setIconSize(QSize(ui_px(14), ui_px(14)))
        control.setFixedSize(ui_px(28), ui_px(28))
        control.clicked.connect(callback)
        parent_layout.addWidget(control)
        return control
    first = icon_button("first", lambda: w.step_frames(-w.slider.maximum()), bar)
    first.setToolTip(tooltip_text("First Frame (Home)"))
    w.previous_frame = icon_button("prev", lambda: w.step_frames(-1), bar)
    w.previous_frame.setToolTip(tooltip_text("Previous Frame (Left Arrow)"))
    w.play_button = QPushButton("")
    w.play_button.setObjectName("playButton")
    w.play_button.setFixedSize(ui_px(28), ui_px(28))
    w.play_button.setIconSize(QSize(ui_px(14), ui_px(14)))
    w.play_button.clicked.connect(w.toggle_play)
    bar.addWidget(w.play_button)
    w.play_icon = QIcon(str(ROOT / "assets/icons/play.svg"))
    w.pause_icon = QIcon(str(ROOT / "assets/icons/pause.svg"))
    w.set_playback_indicator(False)
    w.next_frame_button = icon_button("next", lambda: w.step_frames(1), bar)
    w.next_frame_button.setToolTip(tooltip_text("Next Frame (Right Arrow)"))
    last = icon_button("last", lambda: w.step_frames(w.slider.maximum()), bar)
    last.setToolTip(tooltip_text("Last Frame (End)"))

    divider = QFrame()
    divider.setObjectName("hairline")
    divider.setFixedSize(ui_px(1), ui_px(16))
    bar.addSpacing(ui_px(10))
    bar.addWidget(divider)
    bar.addSpacing(ui_px(10))

    w.time_label = QLabel("00:00:00:00")
    w.time_label.setObjectName("timecode")
    w.time_label.setToolTip('当前播放时间；鼠标悬停可看秒数。')
    bar.addWidget(w.time_label)
    w.frame_number = QSpinBox()
    w.frame_number.setObjectName("frameNumber")
    w.frame_number.setRange(1, 1)
    w.frame_number.setFixedWidth(ui_px(58))
    w.frame_number.setButtonSymbols(QSpinBox.NoButtons)
    w.frame_number.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    w.frame_number.setToolTip(tooltip_text("Enter a frame number to jump to it. The first frame is 1."))
    w.frame_number.valueChanged.connect(lambda value: w.slider.setValue(value - 1))
    bar.addSpacing(ui_px(10))
    bar.addWidget(w.frame_number)
    w.frame_total = QLabel("/ 0")
    w.frame_total.setObjectName("frameTotal")
    w.frame_total.setToolTip('当前帧 / 总帧数。')
    bar.addSpacing(ui_px(4))
    bar.addWidget(w.frame_total)

    bar.addStretch(1)
    w.loop_playback = QPushButton("")
    w.loop_playback.setObjectName("transport")
    w.loop_playback.setIcon(QIcon(str(ROOT / "assets/icons/loop.svg")))
    w.loop_playback.setIconSize(QSize(ui_px(14), ui_px(14)))
    w.loop_playback.setFixedSize(ui_px(28), ui_px(28))
    w.loop_playback.setAccessibleName("Loop Playback")
    w.loop_playback.setToolTip(tooltip_text("Repeat the clip. Turn off to play once and hold the last frame."))
    w.loop_playback.setCheckable(True)
    w.loop_playback.setChecked(True)
    w.loop_playback.toggled.connect(w.reset_play_clock)
    bar.addWidget(w.loop_playback)
    bar.addSpacing(ui_px(8))
    w.play_speed = QComboBox()
    w.play_speed.setObjectName("speedSelect")
    w.play_speed.setToolTip('Change preview playback speed. Exported timing stays unchanged.')
    for label, speed in [("0.25x", .25), ("0.5x", .5), ("1x", 1.), ("1.5x", 1.5), ("2x", 2.)]:
        w.play_speed.addItem(label, speed)
    w.play_speed.setCurrentIndex(2)
    w.play_speed.currentIndexChanged.connect(w.reset_play_clock)
    w.play_speed.setFixedWidth(ui_px(66))
    bar.addWidget(w.play_speed)
    actions = QWidget()
    actions.setObjectName("editorHeader")
    actions.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    action_bar = QHBoxLayout(actions)
    action_bar.setContentsMargins(9, 3, 6, 3)
    w.clip_label = QLabel("片段：无素材")
    w.clip_label.setMinimumWidth(0)
    w.clip_label.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    action_bar.addWidget(w.clip_label, 1)
    w.object_contact_controls = QWidget(actions)
    contact_controls = QHBoxLayout(w.object_contact_controls)
    contact_controls.setContentsMargins(0,0,0,0)
    contact_controls.addWidget(QLabel('Contact with'))
    w.object_contact_person = QComboBox()
    w.object_contact_person.setAccessibleName('Object contact person')
    w.object_contact_person.currentIndexChanged.connect(w.select_object_contact_person)
    contact_controls.addWidget(w.object_contact_person)
    w.object_contact_controls.hide()
    action_bar.addWidget(w.object_contact_controls)
    w.reset_footlocks_button=button('重置锁定',w.reset_foot_contacts,action_bar)
    w.reset_footlocks_button.setToolTip(tooltip_text('Restore automatic contact timings for this person. Click Apply Correction to update the motion.'))
    w.timeline_frame_all_button = button("全览", w.slider.frame_all, action_bar)
    w.timeline_frame_all_button.setToolTip('Fit the full clip in the timeline.')
    w.reset_trim_button = button("重置裁剪", w.slider.reset_trim, action_bar)
    w.reset_trim_button.setToolTip(tooltip_text("Restore the full clip for playback and reconstruction"))
    timeline_panel.layout().insertWidget(1, actions)
    def frame_range(_, maximum):
        w.frame_number.setMaximum(maximum + 1)
    w.slider.rangeChanged.connect(frame_range)
    w.slider.valueChanged.connect(w.seek)
    w.slider.setRange(0, 0)
    main.addWidget(editors)
    main.setStretchFactor(1, 1)

    # Inspector: five tabs, same shelves the design uses.
    sidebar = QFrame()
    sidebar.setObjectName("inspector")
    sidebar.setMinimumWidth(ui_px(300))
    sidebar.setMaximumWidth(ui_px(440))
    w.appearance_sidebar = sidebar
    side_layout = QVBoxLayout(sidebar)
    side_layout.setContentsMargins(0, 0, 0, 0)
    side_layout.setSpacing(0)
    tab_bar = QWidget()
    tab_bar.setObjectName("inspectorTabs")
    tab_bar.setFixedHeight(ui_px(36))
    tab_row = QHBoxLayout(tab_bar)
    tab_row.setContentsMargins(0, 0, 0, 0)
    tab_row.setSpacing(0)
    w.inspector_stack = QStackedWidget()
    w.inspector_stack.setObjectName("inspectorStack")
    tab_buttons = []
    for index, title in enumerate(("媒体", "跟踪", "模型", "骨骼", "导出")):
        control = QPushButton(title)
        control.setObjectName("inspectorTab")
        control.setCheckable(True)
        control.setAutoExclusive(True)
        control.clicked.connect(lambda _checked=False, i=index: w.inspector_stack.setCurrentIndex(i))
        tab_row.addWidget(control, 1)
        tab_buttons.append(control)
    w.inspector_tab_buttons = tab_buttons
    side_layout.addWidget(tab_bar)
    side_layout.addWidget(w.inspector_stack, 1)

    def inspector_page():
        page = QWidget()
        layout = QVBoxLayout(page)
        layout.setContentsMargins(ui_px(16), ui_px(16), ui_px(16), ui_px(12))
        layout.setSpacing(ui_px(12))
        w.inspector_stack.addWidget(page)
        return page, layout

    media_page, media_layout = inspector_page()
    track_page, track_layout = inspector_page()
    model_page, model_layout = inspector_page()
    bone_page, bone_layout = inspector_page()
    export_page, export_layout = inspector_page()
    tab_buttons[2].setChecked(True)
    w.inspector_stack.setCurrentIndex(2)

    scroll = SettingsScrollArea()
    scroll.setObjectName("modelSettings")
    scroll.viewport().setObjectName("modelSettingsViewport")
    scroll.setWidgetResizable(True)
    scroll.setHorizontalScrollBarPolicy(Qt.ScrollBarAsNeeded)
    content=QWidget();content_layout=QVBoxLayout(content)
    content_layout.setContentsMargins(4,4,4,8)
    content_layout.setSpacing(10)
    selector = group("AI 动作模型", content_layout)
    w.model_choice = QComboBox()
    w.model_choice.setToolTip(tooltip_text('Choose the AI model used to create motion. Open Model Guide for a comparison.'))
    for tool in MOTION_TOOLS.values():
        w.model_choice.addItem(tool.label, tool.key)
    from .local_choices import start_model
    w.model_choice.setCurrentIndex(w.model_choice.findData(start_model()))
    w.model_choice.setItemData(w.model_choice.findData('gvhmr'), tooltip_text('GVHMR: body tracking with optional hand and foot refinement. Sometimes better for unusual poses such as backflips in our subjective tests.'), Qt.ToolTipRole)
    selector.addWidget(w.model_choice)
    w.htd_refine = QCheckBox("HTD Refine")
    w.htd_refine.setChecked(True)
    w.htd_refine.setToolTip(tooltip_text("Improve body motion consistency over time. Uses a saved result when available; otherwise run Reconstruct 3D."))
    selector.addWidget(w.htd_refine)
    w.refine_description = TooltipHelp("",w.htd_refine)
    w.refine_description.setObjectName("muted")
    w.refine_description.setWordWrap(True)
    selector.addWidget(w.refine_description)
    w.footmr_refine = QCheckBox("FootMR")
    w.footmr_refine.setChecked(True)
    w.footmr_refine.setToolTip(tooltip_text("Improve foot angles using foot keypoints, after HTD if enabled. This does not lock feet to the floor. Run Reconstruct 3D if no saved result is available."))
    selector.addWidget(w.footmr_refine)
    w.footmr_description = TooltipHelp("",w.footmr_refine)
    w.footmr_description.setObjectName("muted")
    w.footmr_description.setWordWrap(True)
    selector.addWidget(w.footmr_description)
    w.handflow_refine = QCheckBox("HandFlow")
    w.handflow_refine.setChecked(True)
    w.handflow_refine.setToolTip(tooltip_text("Add finger tracking to GVHMR without changing body or wrist motion. Requires HandFlow and MANO files in Model Manager. Run Reconstruct 3D if no saved result is available."))
    selector.addWidget(w.handflow_refine)
    w.handflow_refine.toggled.connect(w.refinement_changed)
    w.refine_preview_note = WrappedLabel()
    w.refine_preview_note.setObjectName("muted")
    w.refine_preview_note.setWordWrap(True)
    w.refine_preview_note.setVisible(False)
    selector.addWidget(w.refine_preview_note)
    w.model_hint = QLabel('')
    w.model_hint.setObjectName('modelHint')
    w.model_hint.setWordWrap(True)
    model_hint_tips = {
        'gvhmr': '通用人体动作，可叠加手部与脚部精修；少见的极端姿态更稳。',
        'flowhmr': '相机在动的素材也能解出整体动作，默认推荐。',
        'exmr': '单人快速重建，显存占用更低。',
        'mamma': '多机位标记点重建，需要三段同步视频。',
        'prompthmr': '多人场景，适合人物交叉与互相遮挡。',
        'gemx': '单人动作，速度较快。',
        'vidihand2': '第一人称手部动作。',
    }

    def update_model_hint(*_):
        key = w.model_choice.currentData()
        text = model_hint_tips.get(key, '')
        w.model_hint.setText(text)
        w.model_choice.setToolTip(f'{w.model_choice.currentText()}\n{text}\n\nCtrl+K → 模型说明 可看完整对比')

    w.model_choice.currentIndexChanged.connect(update_model_hint)
    update_model_hint()
    selector.addWidget(w.model_hint)
    w.htd_refine.toggled.connect(w.refinement_changed)
    w.footmr_refine.toggled.connect(w.refinement_changed)
    w.model_pages = SettingsStack()
    w.model_pages.setObjectName("modelPages")
    w.model_pages.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Maximum)
    w.gvhmr_page = QWidget()
    w.gvhmr_page.setProperty("motion_tool", "gvhmr")
    gvhmr_settings=QVBoxLayout(w.gvhmr_page)
    gvhmr_settings.setContentsMargins(0,0,0,0)
    gvhmr_camera=group('Camera',gvhmr_settings)
    w.camera_tools.add_adjustment('gvhmr',gvhmr_camera)
    w.model_pages.addWidget(w.gvhmr_page)
    w.flow_page = QWidget()
    w.flow_page.setProperty('motion_tool', 'flowhmr')
    flow_settings = QVBoxLayout(w.flow_page)
    flow_settings.setContentsMargins(0, 0, 0, 0)
    flow_settings.setSpacing(10)
    flow_settings.setAlignment(Qt.AlignTop)
    flow_camera = group('FlowHMR 设置', flow_settings)
    w.fast_sam = QCheckBox('Fast SAM')
    w.fast_sam.setChecked(True)
    w.fast_sam.setToolTip(tooltip_text('Speed up image processing with the same model files. Small differences in motion and automatic contacts are possible. Applies next time you run Reconstruct 3D.'))
    flow_camera.addWidget(w.fast_sam)
    acceleration=group('Fast SAM 加速',flow_camera)
    w.flow_acceleration=acceleration.parentWidget().parentWidget()
    w.flow_batch4=QCheckBox('自适应批处理')
    w.flow_gpu_crop=QCheckBox('GPU 手部裁切')
    w.flow_hand_stride4=QCheckBox('4 帧手部采样')
    w.flow_hand_stride4.setToolTip(tooltip_text('Infer hands every 4 frames and interpolate the hand features between them. Faster and uses less VRAM, but finger accuracy may decrease. Body/wrist motion and automatic contact timing can also change. Tests: 41-49% less SAM feature time and allocated VRAM 5.43 to 4.21 GiB at batch 16. Off infers hands every frame. Applies on Reconstruct 3D.'))
    w.flow_batch4.setToolTip(tooltip_text('Automatic selects 1-16 frames from available VRAM/RAM and image size. Tests of 4 to 16 frames reduced warm SAM feature time by 16-23%, with allocated VRAM about 3.84 to 5.43 GiB. Low Memory and this option off use one frame. Small numerical motion differences are possible. Applies on Reconstruct 3D; whole-job gains vary.'))
    w.flow_gpu_crop.setToolTip(tooltip_text('Prepare hand crops on the GPU. Short tests: about 10-15% faster SAM features, with little extra VRAM beyond the selected batch size. Different image interpolation can change motion (about 1 mm at the 95th percentile; up to 5 mm in these tests). Model precision stays unchanged. Applies on Reconstruct 3D; results vary.'))
    for check in (w.flow_batch4,w.flow_gpu_crop,w.flow_hand_stride4):
        check.setChecked(True)
        acceleration.addWidget(check)
        check.toggled.connect(lambda _: w.update_readiness())
    w.fast_sam.toggled.connect(lambda _: w.update_readiness())
    w.flow_hamer=QCheckBox('HaMeR 手指精修')
    w.flow_hamer.setToolTip(tooltip_text('Use HaMeR for more accurate finger tracking with every-frame hand inference and ExMR crop/rotation smoothing. Accuracy varies; jitter can remain. Slower and uses additional VRAM. Keeps FlowHMR body, wrists and movement. Requires HaMeR and MANO files. Automatically enables Fast SAM and 4-Frame Hand Sampling. Applies on Reconstruct 3D.'))
    flow_camera.addWidget(w.flow_hamer)
    w.flow_hamer.toggled.connect(lambda _: w.update_readiness())
    camera_row = QWidget()
    camera_line = QHBoxLayout(camera_row)
    camera_line.setContentsMargins(0, 0, 0, 0)
    camera_line.setSpacing(ui_px(8))
    camera_label = QLabel('相机采样')
    camera_label.setObjectName('fieldLabel')
    camera_line.addWidget(camera_label)
    camera_line.addStretch(1)
    w.flow_sampling = QComboBox()
    for label, interval in [('移动 / 未知 - 自动', 0), ('静态相机', -1), ('逐帧', 1), ('每 2 帧', 2), ('每 5 帧', 5), ('每 10 帧', 10), ('每 30 帧', 30)]:
        w.flow_sampling.addItem(label, interval)
    w.flow_sampling.setToolTip(tooltip_text('Choose Static Camera only if the camera stays still without zooming. Otherwise start with Moving / Unknown - Auto. Frame intervals control camera analysis only; shorter intervals use more memory. Applies on Reconstruct 3D.'))
    w.flow_sampling.currentIndexChanged.connect(lambda _: w.update_readiness())
    w.flow_sampling.setFixedHeight(ui_px(28))
    w.flow_sampling.setMinimumWidth(ui_px(140))
    camera_line.addWidget(w.flow_sampling)
    flow_camera.addWidget(camera_row)
    w.camera_tools.add_adjustment('flowhmr',flow_camera)
    from .vggt_camera_opt import DEFAULT_ENABLED, HELP, LABEL
    w.flow_vggt_opt = QCheckBox(LABEL)
    w.flow_vggt_opt.setChecked(DEFAULT_ENABLED)
    w.flow_vggt_opt.setToolTip(tooltip_text(HELP))
    flow_camera.addWidget(w.flow_vggt_opt)
    from .camera_ui import BACKGROUND_HELP
    w.flowhmr_background=QCheckBox('精修相机旋转')
    w.flowhmr_background.setChecked(False);w.flowhmr_background.setToolTip(tooltip_text(BACKGROUND_HELP))
    w.flowhmr_background.toggled.connect(w.camera_tools.background_changed)
    flow_camera.addWidget(w.flowhmr_background)
    flow_help = QLabel('Native SMPL-H body and hands')
    flow_help.setToolTip(tooltip_text('FlowHMR: body and finger tracking. Slow, with the best overall motion quality in our subjective tests.'))
    flow_camera.addWidget(flow_help)
    flow_help.hide()
    w.model_choice.setItemData(w.model_choice.findData('flowhmr'),tooltip_text(flow_help.toolTip()),Qt.ToolTipRole)
    w.model_pages.addWidget(w.flow_page)
    w.exmr_page=QWidget()
    w.exmr_page.setProperty('motion_tool','exmr')
    exmr_settings=QVBoxLayout(w.exmr_page)
    exmr_settings.setContentsMargins(0,0,0,0)
    exmr_settings.setSpacing(10)
    exmr_settings.setAlignment(Qt.AlignTop)
    exmr=group('ExMR Settings',exmr_settings)
    exmr.addWidget(QLabel('Camera'))
    w.exmr_camera=QComboBox()
    w.exmr_camera.addItem('静态相机',True)
    w.exmr_camera.addItem('移动相机 / SimpleVO',False)
    w.exmr_camera.setToolTip(tooltip_text('Choose Static Camera if the camera stays still without zooming. Choose Moving Camera if it moves. Applies next time you run Reconstruct 3D.'))
    exmr.addWidget(w.exmr_camera)
    w.camera_tools.add_adjustment('exmr',exmr)
    from .camera_ui import BACKGROUND_HELP
    w.exmr_background=QCheckBox('精修相机旋转')
    w.exmr_background.setChecked(False);w.exmr_background.setToolTip(tooltip_text(BACKGROUND_HELP))
    w.exmr_background.toggled.connect(w.camera_tools.background_changed)
    exmr.addWidget(w.exmr_background)
    w.exmr_smoothing=QCheckBox('Smooth Motion')
    w.exmr_smoothing.setChecked(True)
    w.exmr_smoothing.setToolTip(tooltip_text('Reduce small changes between frames for smoother motion. Turn off to keep the unsmoothed result. Applies next time you run Reconstruct 3D.'))
    exmr.addWidget(w.exmr_smoothing)
    w.model_choice.setItemData(w.model_choice.findData('exmr'),tooltip_text('ExMR: body and finger tracking. Generally fast, with good motion quality in our subjective tests.'),Qt.ToolTipRole)
    w.model_pages.addWidget(w.exmr_page)
    w.build_mamma_settings()
    w.build_prompthmr_settings()
    w.build_gemx_settings()
    shared_settings=QWidget()
    settings = QVBoxLayout(shared_settings)
    settings.setContentsMargins(0, 0, 0, 0)
    settings.setSpacing(10)
    settings.setAlignment(Qt.AlignTop)
    correction=group('Motion Correction',settings)
    w.correction_group=correction.parentWidget().parentWidget()
    w.motion_correction=QCheckBox('Enable Correction')
    w.motion_correction.setChecked(True)
    w.motion_correction.setToolTip(tooltip_text('Use contact correction to reduce sliding. Off shows the uncorrected result. Click Apply Correction after changing settings or contact timings.'))
    correction.addWidget(w.motion_correction)
    w.correction_description=TooltipHelp('Only checked contact types are corrected.',w.motion_correction)
    w.correction_description.setObjectName('muted');w.correction_description.setWordWrap(True)
    correction.addWidget(w.correction_description)
    w.correction_controls=QWidget()
    w.correction_controls.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Maximum)
    correction.addWidget(w.correction_controls)
    contact=QVBoxLayout(w.correction_controls);contact.setContentsMargins(0,0,0,0);contact.setSpacing(7)
    from .correction_settings import MODES
    contact.addWidget(QLabel('Correction Mode'))
    w.correction_mode=QComboBox()
    for key,label in MODES.items():w.correction_mode.addItem(label,key)
    w.correction_mode.setToolTip(tooltip_text('Flat Ground uses one floor height. Multi Level keeps each contact at its inferred height for stairs or slopes. It does not reconstruct the surfaces. Apply Correction to update.'))
    contact.addWidget(w.correction_mode)
    locks=QHBoxLayout();contact.addLayout(locks)
    w.foot_lock=QCheckBox('Foot');w.foot_lock.setChecked(True)
    w.hand_lock=QCheckBox('Hand');w.hand_lock.setChecked(False)
    w.body_contact=QCheckBox('Body');w.body_contact.setChecked(False)
    for checkbox in (w.foot_lock,w.hand_lock,w.body_contact):
        locks.addWidget(checkbox);checkbox.toggled.connect(w.correction_settings_changed)
    w.foot_lock.setToolTip(tooltip_text('Reduce foot sliding during ground contact. Click Apply Correction to update. Turning this off keeps your saved contact timings.'))
    w.hand_lock.setToolTip(tooltip_text('Reduce hand sliding when resting on a floor or table by adjusting the arm. Review contact timings in the timeline, then click Apply Correction. Does not reposition the whole body for hanging poses.'))
    w.body_contact.setToolTip(tooltip_text('Use body contacts for kneeling, sitting, crawling and rolls on Flat Ground. Open Body in the timeline to review or edit the 12 regions. Head and shoulder clearance gives hand and foot locks priority. Click Apply Correction to update the motion.'))
    # Align the optional contact controls in a single column.
    contact_options=QVBoxLayout();contact_options.setContentsMargins(ui_px(18),0,0,0);contact_options.setSpacing(4);contact.addLayout(contact_options)
    w.hand_floor_guard=QCheckBox('Hand Floor Guard');w.hand_floor_guard.setChecked(False)
    w.knee_pin=QCheckBox('Knee Pin (Experimental)');w.knee_pin.setChecked(False)
    for checkbox in (w.hand_floor_guard,w.knee_pin):
        contact_options.addWidget(checkbox);checkbox.setEnabled(False);checkbox.toggled.connect(w.correction_settings_changed)
        w.body_contact.toggled.connect(checkbox.setEnabled)
    w.hand_floor_guard.setToolTip(tooltip_text('Body Contact option: keep free hands (palm and fingers) from sinking below the floor by bending the elbow. Hand Lock contacts are unchanged. The elbow correction is limited, so a deep penetration can leave a small residual. Click Apply Correction to update.'))
    w.knee_pin.setToolTip(tooltip_text('Experimental Body Contact option: hold each grounded knee or shin on one floor point while it rests, to reduce knee sliding. Only the hip and knee rotate; frames where the ankle would turn too far keep the Body Contact result. Can look stiff when the knee really slides. Click Apply Correction to update.'))
    w.stay_in_place=QCheckBox('Stay in Place (Experimental)')
    w.stay_in_place.setToolTip(tooltip_text('Shift the whole body horizontally to counter foot drift during timeline foot contacts. Intended for standing motion. Review or edit the contacts, then click Apply Correction.'))
    contact_options.addWidget(w.stay_in_place)
    w.foot_lock.toggled.connect(w.stay_in_place.setEnabled)
    w.stay_in_place.toggled.connect(w.correction_settings_changed)
    w.correction_preset_label=QLabel('锁定预设');contact.addWidget(w.correction_preset_label)
    w.correction_preset=QComboBox()
    for key in PRESETS:w.correction_preset.addItem({'weak':'偏弱','normal':'普通','strong':'偏强'}.get(key,key.title()),key)
    w.correction_preset.setCurrentIndex(w.correction_preset.findData('normal'))
    w.correction_preset.setToolTip(tooltip_text('Choose contact strength. Normal is the starting point. Apply Correction to update; manually edited timings stay unchanged.'))
    contact.addWidget(w.correction_preset)
    w.preset_description=TooltipHelp('',w.correction_preset,w.correction_preset_label);w.preset_description.setObjectName('muted');w.preset_description.setWordWrap(True)
    contact.addWidget(w.preset_description)
    contact.addWidget(QLabel('Ground Contact / Correction Floor'))
    w.auto_floor=QCheckBox('Auto Floor Height');w.auto_floor.setChecked(True)
    w.auto_floor.setToolTip(tooltip_text('Estimate floor height from the motion. Turn off to enter the height yourself.'))
    contact.addWidget(w.auto_floor)
    w.floor_height_label=QLabel('Floor Height (World Y)')
    contact.addWidget(w.floor_height_label)
    w.floor_height=QDoubleSpinBox();w.floor_height.setRange(-10000,10000);w.floor_height.setDecimals(3)
    w.floor_height.setSingleStep(.01);w.floor_height.setSuffix(' m');w.floor_height.setEnabled(False)
    w.floor_height.setToolTip(tooltip_text('Floor height in meters along the vertical Y axis. Turn off Auto Floor Height to edit. The gray reference grid stays at zero.'))
    contact.addWidget(w.floor_height)
    w.floor_description=TooltipHelp('Higher values raise the correction floor. Use the Correction Floor checkbox to preview it; Apply Correction updates the motion.',w.floor_height,w.floor_height_label,w.auto_floor)
    w.floor_description.setObjectName('muted');w.floor_description.setWordWrap(True);contact.addWidget(w.floor_description)
    w.pelvis_offset_label=QLabel('Pelvis Height Offset (from Auto)');contact.addWidget(w.pelvis_offset_label)
    w.pelvis_offset=QDoubleSpinBox();w.pelvis_offset.setRange(-.25,.25);w.pelvis_offset.setDecimals(3)
    w.pelvis_offset.setSingleStep(.005);w.pelvis_offset.setSuffix(' m');w.pelvis_offset.setSpecialValueText('')
    contact.addWidget(w.pelvis_offset)
    pelvis_description=TooltipHelp('0 keeps automatic hip height. Positive values undo some automatic lowering; negative values lower the hips further during contact. Raising can weaken foot locks. Apply Correction to update.',w.pelvis_offset,w.pelvis_offset_label)
    pelvis_description.setObjectName('muted');pelvis_description.setWordWrap(True);contact.addWidget(pelvis_description)
    w.pelvis_auto_note=TooltipHelp('Automatic lowering varies by frame.',w.pelvis_offset,w.pelvis_offset_label)
    w.pelvis_auto_note.setObjectName('muted');contact.addWidget(w.pelvis_auto_note)
    w.correction_button=button('Apply Correction',w.apply_correction,contact)
    w.correction_button.setToolTip(tooltip_text('Update contact correction using these settings and timeline timings. Rebuilds the preview and export without running the AI model again.'))
    w.preview_help=TooltipHelp('',w.motion_correction,w.correction_button)
    correction.addWidget(w.preview_help)
    w.correction_note=WrappedLabel();w.correction_note.setObjectName('muted');w.correction_note.setWordWrap(True)
    w.correction_note.hide();correction.addWidget(w.correction_note)
    w.motion_correction.toggled.connect(w.refinement_changed)
    w.correction_mode.currentIndexChanged.connect(w.correction_settings_changed)
    w.correction_preset.currentIndexChanged.connect(w.correction_settings_changed)
    w.auto_floor.toggled.connect(w.correction_settings_changed)
    w.floor_height.valueChanged.connect(w.correction_settings_changed)
    w.pelvis_offset.valueChanged.connect(w.correction_settings_changed)
    w.update_correction_description()
    w.track_face = QCheckBox('Track Face')
    w.track_face.setToolTip(tooltip_text('Track each checked person’s face with MediaPipe on CPU. First use downloads the optional runtime and model. Holds the last tracked expression through gaps.'))
    w.track_face.toggled.connect(w.track_face_toggled)
    face_row = QHBoxLayout()
    face_row.addWidget(w.track_face, 1)
    w.set_neutral_face = QPushButton('Set Neutral')
    w.set_neutral_face.setToolTip(tooltip_text('Use the current timeline frame as the selected person’s neutral face. Choose an eyes-open, mouth-relaxed frame with successful face tracking. Applies to preview, streaming and face export.'))
    w.set_neutral_face.clicked.connect(w.set_current_neutral_face)
    face_row.addWidget(w.set_neutral_face)
    settings.addLayout(face_row)
    neutral_row = QHBoxLayout()
    w.neutral_face_note = WrappedLabel('Neutral: Default')
    w.neutral_face_note.setObjectName('muted')
    neutral_row.addWidget(w.neutral_face_note, 1)
    w.reset_neutral_face = QPushButton('Reset')
    w.reset_neutral_face.setToolTip(tooltip_text('Clear the selected person’s neutral face calibration. Original captured data are preserved.'))
    w.reset_neutral_face.clicked.connect(w.reset_current_neutral_face)
    neutral_row.addWidget(w.reset_neutral_face)
    settings.addLayout(neutral_row)
    w.set_neutral_face.setEnabled(False)
    w.reset_neutral_face.setEnabled(False)
    processing = group("Processing Resources", settings)
    processing.addWidget(QLabel('Resource Mode'))
    w.compute_mode = QComboBox()
    w.compute_mode.addItem("自动", DEFAULT_RESOURCE_MODE)
    w.compute_mode.addItem("低内存", "low_memory")
    w.compute_mode.setToolTip(tooltip_text("Automatic uses the fast path when memory is available and switches supported stages to Low Memory when needed. Low Memory uses CPU loading and offloading; it can be slower and use more RAM. Model precision and video frames are unchanged."))
    processing.addWidget(w.compute_mode)
    from .resource_safety import ENV,HELP,load
    import os
    w.resource_safety=QCheckBox('Resource Safety')
    w.resource_safety.setChecked(load())
    os.environ[ENV]='1' if w.resource_safety.isChecked() else '0'
    w.resource_safety.setToolTip(tooltip_text(HELP))
    w.resource_safety.toggled.connect(w.resource_safety_changed)
    processing.addWidget(w.resource_safety)
    resource_description=TooltipHelp('',w.compute_mode)
    resource_description.setObjectName('muted');resource_description.setWordWrap(True);processing.addWidget(resource_description)
    setup = group("GVHMR Models", settings)
    w.models_group=setup.parentWidget().parentWidget()
    w.readiness = WrappedLabel()
    w.readiness.setWordWrap(True)
    w.readiness.setObjectName("muted")
    setup.addWidget(w.readiness)
    w.models_button = button("Model Manager", w.open_model_manager, setup)
    w.models_button.setToolTip('Download or import the files needed by the selected AI model.')
    shared_settings.setSizePolicy(QSizePolicy.Expanding,QSizePolicy.Maximum)
    first_person_page=QWidget()
    first_person_page.setProperty("motion_tool","vidihand2")
    first_person_layout=QVBoxLayout(first_person_page)
    first_person_group=group("First-Person Camera",first_person_layout)
    w.first_person_camera=QComboBox()
    for text,value in (("Automatic / Moving","automatic"),("Fixed Camera","fixed"),("Import Camera JSON","manual")):
        w.first_person_camera.addItem(text,value)
    w.first_person_camera.setToolTip("Automatic estimates camera motion with VGGT-Omega. A calibrated JSON can supply the camera path.")
    first_person_group.addWidget(w.first_person_camera)
    w.first_person_adjust_camera=QPushButton("调整相机")
    w.first_person_adjust_camera.setEnabled(False)
    w.first_person_adjust_camera.setToolTip("Edit the first camera pose in the 3D viewport.")
    w.first_person_adjust_camera.clicked.connect(w.start_first_person_camera_edit)
    first_person_group.addWidget(w.first_person_adjust_camera)
    w.first_person_edit_controls=QWidget()
    edit_layout=QVBoxLayout(w.first_person_edit_controls)
    edit_layout.setContentsMargins(0,0,0,0)
    edit_row=QHBoxLayout()
    for label, action in (("Apply", w.apply_first_person_camera_edit),
                          ("Reset", w.reset_first_person_camera_edit),
                          ("Cancel", w.cancel_first_person_camera_edit)):
        edit_button=QPushButton(label)
        edit_button.clicked.connect(action)
        edit_row.addWidget(edit_button)
    edit_layout.addLayout(edit_row)
    w.first_person_edit_controls.hide()
    first_person_group.addWidget(w.first_person_edit_controls)
    w.first_person_camera_path=None
    w.first_person_camera_file=QPushButton("Import Camera JSON...")
    w.first_person_camera_file.clicked.connect(w.choose_first_person_camera)
    first_person_group.addWidget(w.first_person_camera_file)
    w.first_person_camera.currentIndexChanged.connect(lambda _index: w.update_readiness())
    arm_group=group("Arm IK",first_person_layout)
    w.first_person_auto_arms=QCheckBox("Estimate Arms After Tracking")
    w.first_person_auto_arms.setToolTip("Best with a fixed or steady first-person camera.")
    arm_group.addWidget(w.first_person_auto_arms)
    w.first_person_auto_lengths=QCheckBox("Auto Arm Length")
    w.first_person_auto_lengths.setToolTip("Estimate one shared length for both arms from the camera and wrist tracks.")
    arm_group.addWidget(w.first_person_auto_lengths)
    from .first_person.motion import ARM_LENGTH_BOUNDS, ARM_LENGTHS

    length_fields = []
    for title, default in zip(("Upper Arm Length","Forearm Length"),ARM_LENGTHS):
        row=QHBoxLayout()
        label=QLabel(title)
        field=QDoubleSpinBox()
        field.setDecimals(1)
        field.setRange(*(bound*100. for bound in ARM_LENGTH_BOUNDS))
        field.setSingleStep(.5)
        field.setSuffix(" cm")
        field.setValue(default*100.)
        field.setToolTip("Use the same length for this segment on both arms.")
        label.setBuddy(field)
        row.addWidget(label,1)
        row.addWidget(field)
        arm_group.addLayout(row)
        length_fields.append(field)
    w.first_person_arm_lengths=tuple(length_fields)
    w.first_person_auto_lengths.toggled.connect(w.update_arm_length_controls)
    w.first_person_fit_arms=button("Apply Arm IK",w.apply_first_person_arms,arm_group)
    w.first_person_fit_arms.setEnabled(False)
    w.first_person_fit_arms.setToolTip("Estimate shoulders and elbows from the saved take without tracking the hands again.")
    w.model_pages.addWidget(first_person_page)
    content_layout.addWidget(w.model_pages)
    content_layout.addWidget(shared_settings)
    w.analyze_button = button("Analyze 2D", w.run_analysis, content_layout)
    w.analyze_button.setToolTip(tooltip_text("Find body points in the video for GVHMR refinement. Reconstruct 3D normally includes this step when needed."))
    content_layout.addStretch()
    scroll.setWidget(content)
    model_layout.addWidget(scroll, 1)
    w.model_actions = QFrame()
    w.model_actions.setObjectName("modelActions")
    action_buttons = QVBoxLayout(w.model_actions)
    action_buttons.setContentsMargins(4, 7, 4, 6)
    action_buttons.setSpacing(7)
    w.run_button = button("重建 3D", w.run_full, action_buttons)
    w.run_button.setToolTip(tooltip_text('Create 3D motion for checked people in the trimmed video range using the selected model and settings. Reuses valid completed steps.'))
    w.run_button.setObjectName("primary")
    w.mesh_button = button("生成预览", w.prepare_mesh, action_buttons)
    w.mesh_button.setToolTip(tooltip_text('Prepare the 3D mesh and skeleton from the selected motion result. Available after reconstruction; does not run AI inference again.'))
    w.cancel_button = button("取消任务", w.cancel_job, action_buttons)
    w.cancel_button.setToolTip('Stop the current processing queue. Completed results are kept.')
    w.cancel_button.setEnabled(False)
    w.model_actions.setSizePolicy(QSizePolicy.Expanding, QSizePolicy.Fixed)
    model_layout.addWidget(w.model_actions)
    w.settings_scroll=scroll
    scroll.contentLayoutChanged.connect(lambda: fit_model_sidebar(w))
    w.model_choice.currentIndexChanged.connect(w.select_model)
    # Connected after select_model so a refused pick is already reverted.
    w.model_choice.currentIndexChanged.connect(w.remember_model_pick)

    # Media tab: clip privacy and overlay switches, grouped as one quiet block.
    def field_row(label, widget, layout, indent=False):
        row = QWidget()
        row.setMinimumHeight(ui_px(28))
        line = QHBoxLayout(row)
        line.setContentsMargins(ui_px(18) if indent else 0, ui_px(2), 0, ui_px(2))
        line.setSpacing(ui_px(8))
        caption = QLabel(label)
        caption.setObjectName('fieldLabel')
        line.addWidget(caption)
        line.addStretch(1)
        line.addWidget(widget)
        layout.addWidget(row)
        return row

    def check_row(widget, layout, indent=False):
        widget.setMinimumHeight(ui_px(28))
        if indent:
            holder = QWidget()
            line = QHBoxLayout(holder)
            line.setContentsMargins(ui_px(18), 0, 0, 0)
            line.addWidget(widget)
            layout.addWidget(holder)
        else:
            layout.addWidget(widget)

    def value_row(label_text, layout):
        row = QWidget()
        row.setMinimumHeight(ui_px(28))
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(ui_px(8))
        caption = QLabel(label_text)
        caption.setObjectName('fieldLabel')
        value = QLabel('—')
        value.setObjectName('fieldValue')
        value.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
        line.addWidget(caption)
        line.addStretch(1)
        line.addWidget(value)
        layout.addWidget(row)
        return value

    source_props = group('源媒体', media_layout)
    w.prop_name = value_row('文件名', source_props)
    w.prop_size = value_row('分辨率', source_props)
    w.prop_fps = value_row('帧率', source_props)
    w.prop_time = value_row('时长', source_props)
    w.prop_codec = value_row('编码', source_props)
    range_props = group('片段范围', media_layout)
    w.prop_in = value_row('入点', range_props)
    w.prop_out = value_row('出点', range_props)
    w.prop_trim = value_row('裁剪余量', range_props)
    cast_props = group('角色', media_layout)
    w.prop_people = value_row('跟踪人数', cast_props)

    media_note = QLabel("画面")
    media_note.setObjectName("inspectorSection")
    media_layout.addWidget(media_note)
    check_row(w.video_overlay, media_layout)
    check_row(w.video_pixelate, media_layout)
    w.video_block_size.setFixedHeight(ui_px(28))
    w.video_block_size.setFixedWidth(ui_px(84))
    w.video_block_size.setButtonSymbols(QSpinBox.NoButtons)
    w.video_block_size.setAlignment(Qt.AlignRight | Qt.AlignVCenter)
    field_row('像素尺寸', w.video_block_size, media_layout, indent=True)
    check_row(w.video_hidden, media_layout)
    media_layout.addSpacing(ui_px(8))
    media_privacy = QLabel("预览叠加与隐私处理只影响显示，不改变重建与导出。")
    media_privacy.setObjectName("muted")
    media_privacy.setWordWrap(True)
    media_layout.addWidget(media_privacy)
    media_layout.addStretch(1)

    # Track tab: the people list keeps its own panel and behaviours.
    track_note = QLabel("人物与对象")
    track_note.setObjectName("inspectorSection")
    track_layout.addWidget(track_note)
    people_panel = getattr(w, 'people_panel', None)
    if people_panel is not None:
        people_panel.setMinimumWidth(0)
        people_panel.setMaximumWidth(16777215)
        track_layout.addWidget(people_panel, 1)
    movie_footer = getattr(w, 'movie_footer', None)
    if movie_footer is not None:
        movie_footer.hide()
    action_row = QWidget()
    action_line = QHBoxLayout(action_row)
    action_line.setContentsMargins(0, ui_px(8), 0, 0)
    action_line.setSpacing(ui_px(8))
    for action_button in (getattr(w, 'find_person_button', None), getattr(w, 'track_object_button', None)):
        if action_button is None:
            continue
        action_button.setParent(track_page)
        action_button.setMinimumHeight(ui_px(28))
        action_line.addWidget(action_button, 1)
    track_layout.addWidget(action_row)
    for label, widget in (('人物跟踪器', getattr(w, 'people_tracker', None)),
                          ('运动帧率', getattr(w, 'motion_fps', None))):
        if widget is None:
            continue
        widget.setParent(track_page)
        widget.setFixedHeight(ui_px(28))
        widget.setMinimumWidth(ui_px(120))
        field_row(label, widget, track_layout)
    rife = getattr(w, 'rife_interpolation', None)
    if rife is not None:
        rife.setParent(track_page)
        check_row(rife, track_layout)

    # Bone tab: skeleton display options.
    bone_note = QLabel("骨架与视口")
    bone_note.setObjectName("inspectorSection")
    bone_layout.addWidget(bone_note)
    for widget in (w.bone_overlay, w.mano_overlay, w.face_overlay):
        widget.setParent(bone_page)
        check_row(widget, bone_layout)
    w.view_choice.setParent(bone_page)
    w.view_choice.setFixedHeight(ui_px(28))
    w.view_choice.setMinimumWidth(ui_px(120))
    field_row('视图方向', w.view_choice, bone_layout)
    w.follow_actor.setParent(bone_page)
    check_row(w.follow_actor, bone_layout)
    bone_layout.addStretch(1)

    # Export tab: the same three exits as File > Export, one click each.
    export_note = QLabel("输出")
    export_note.setObjectName("inspectorSection")
    export_layout.addWidget(export_note)
    w.inspector_export = button("导出 FBX / BVH / Blender…", w.save_fbx, export_layout)
    w.inspector_export.setObjectName("primary")
    w.inspector_export_preview = button("导出预览 MP4…", w.save_preview, export_layout)
    w.inspector_folder = button("打开项目文件夹", w.open_folder, export_layout)
    export_layout.addStretch(1)

    # Property sheet conventions learned from FlowHMR: a switch per option plus
    # one quiet line of help underneath, instead of a bare list of checkboxes.
    switch_targets = []
    for name, hint in (('video_overlay', '在画面上叠加 3D 动作'),
                       ('video_pixelate', '录屏或分享时隐藏原片细节'),
                       ('video_hidden', '只保留 3D 视口，不显示原片'),
                       ('bone_overlay', '在模型上显示导出用的骨架'),
                       ('mano_overlay', '显示 MANO 手部网格'),
                       ('face_overlay', '显示面部关键点'),
                       ('follow_actor', '播放时相机跟随人物'),
                       ('rife_interpolation', '低于 30 fps 的素材先补帧再重建'),
                       ('fast_sam', '加速图像处理，动作与接触点可能有细微差异'),
                       ('flow_batch4', '按显存自动挑选批大小，通常更快'),
                       ('flow_gpu_crop', '在 GPU 上准备手部裁切，速度略快'),
                       ('flow_hand_stride4', '每 4 帧推断手部，中间帧用插值补齐'),
                       ('flow_hamer', '精修手指，生成耗时与显存都会增加'),
                       ('flow_vggt_opt', '用 VGGT 优化相机估计，需要更多显存'),
                       ('flowhmr_background', '进一步精修相机旋转'),
                       ('motion_correction', '稳定落脚，减轻脚滑')):
        widget = getattr(w, name, None)
        if widget is not None:
            switch_targets.append((widget, hint))
    for widget, hint in switch_targets:
        widget.setObjectName('switchCheck')
        parent = widget.parentWidget()
        if parent is None or parent.layout() is None:
            continue
        layout = parent.layout()
        caption_text = widget.text()
        widget.setText('')
        row = QWidget()
        row.setObjectName('settingRow')
        line = QHBoxLayout(row)
        line.setContentsMargins(0, 0, 0, 0)
        line.setSpacing(ui_px(8))
        caption = QLabel(caption_text)
        caption.setObjectName('settingLabel')
        line.addWidget(caption, 1)
        layout.replaceWidget(widget, row)
        line.addWidget(widget, 0)
        label = QLabel(hint)
        label.setObjectName('settingHelp')
        label.setWordWrap(True)
        layout.insertWidget(layout.indexOf(row) + 1, label)

    def property_timecode(frame):
        fps = float((getattr(w, 'info', None) or {}).get('fps') or 30)
        seconds = float(frame) / max(1.0, fps)
        whole = int(seconds)
        frames = int(round((seconds - whole) * fps)) % max(1, int(round(fps)))
        return f"{whole // 3600:02d}:{whole % 3600 // 60:02d}:{whole % 60:02d}:{frames:02d}"

    def refresh_properties():
        info = getattr(w, 'info', None)
        if info:
            name = Path(str(info.get('path', ''))).name or '—'
            w.prop_name.setText(name)
            w.prop_size.setText(f"{info.get('width', 0)} × {info.get('height', 0)}")
            fps = float(info.get('fps') or 30)
            w.prop_fps.setText(f"{fps:.2f} fps")
            total = int(info.get('frames') or round(float(info.get('duration') or 0) * fps))
            w.prop_time.setText(f"{total / max(1.0, fps):02.2f} s")
            codec = info.get('codec') or Path(str(info.get('path', ''))).suffix.lstrip('.').upper() or '—'
            w.prop_codec.setText(str(codec).upper())
            slider = getattr(w, 'slider', None)
            if slider is not None and total:
                w.prop_in.setText(property_timecode(slider.clip_in))
                w.prop_out.setText(property_timecode(slider.clip_out))
                trimmed = slider.clip_in + max(0, total - slider.clip_out)
                w.prop_trim.setText(f"{trimmed / max(1, total) * 100:.0f}%")
        else:
            for field in (w.prop_name, w.prop_size, w.prop_fps, w.prop_time, w.prop_codec,
                          w.prop_in, w.prop_out, w.prop_trim):
                field.setText('—')
            w.prop_trim.setText('—')
        people_list = getattr(w, 'people_list', None)
        w.prop_people.setText(str(people_list.count()) if people_list is not None else '0')

    w.refresh_properties = refresh_properties
    if getattr(w, 'slider', None) is not None:
        w.slider.clip_changed.connect(lambda *_: refresh_properties())
    people_list = getattr(w, 'people_list', None)
    if people_list is not None:
        people_list.itemChanged.connect(lambda *_: refresh_properties())
    refresh_properties()

    main.insertWidget(0, w.library)
    main.addWidget(sidebar)
    main.setSizes([330, 1120, 340])
    main.setStretchFactor(0, 0)
    main.setStretchFactor(1, 1)
    main.setStretchFactor(2, 0)
    root.addWidget(main, 1)
    root.addWidget(timeline_panel)
    timeline_panel.setMinimumHeight(ui_px(150))
    w.progress = QProgressBar()
    w.progress.setFixedHeight(6)
    w.progress.setValue(0)
    w.progress.setTextVisible(False)
    root.addWidget(w.progress)
    footer = QHBoxLayout()
    w.status = QLabel("就绪。打开视频或项目。")
    w.status.setObjectName("status")
    w.status.setMinimumWidth(0)
    w.status.setSizePolicy(QSizePolicy.Ignored, QSizePolicy.Preferred)
    footer.addWidget(w.status, 1)
    w.task_info=QLabel('')
    w.task_info.setObjectName('taskInfo')
    w.task_info.setToolTip(tooltip_text('Step left estimates time for the current step; Total left estimates the remaining queue. Estimates appear once enough timing data is available and may change.'))
    footer.addWidget(w.task_info)
    w.status_stats=QLabel('')
    w.status_stats.setObjectName('statusRight')
    footer.addWidget(w.status_stats)
    w.log = ConsoleLog()
    from .resource_safety import message
    w.log.append(message(w.resource_safety.isChecked()))
    w.log.setReadOnly(True)
    w.log.setUndoRedoEnabled(False)
    w.log.document().setMaximumBlockCount(500)
    w.log.setVisible(False)
    w.details = button("控制台", lambda: w.log.setVisible(not w.log.isVisible()), footer)
    w.details.setToolTip('Show or hide processing details and error messages.')
    root.addLayout(footer)
    root.addWidget(w.log)
    resize_appearance_controls(w)
    w.slider.contacts_changed.connect(lambda *_: w.refresh_history_buttons())
    w.refresh_history_buttons()

    def clock(seconds):
        try:
            seconds = max(0.0, float(seconds))
        except (TypeError, ValueError):
            return ''
        return f"{int(seconds)//60:02d}:{int(seconds)%60:02d}"

    def refresh_library():
        """Feed the left column from the live session instead of mock rows."""
        sources, exports, projects = [], [], []
        info = getattr(w, 'info', None) or {}
        path = getattr(w, 'video_path', None)
        if path:
            meta = ''
            if info:
                meta = f"{info.get('width', 0)}×{info.get('height', 0)} · {info.get('fps', 0):.2f} fps · {clock(info.get('duration', 0))}"
            sources.append((Path(path).name, meta, path))
        try:
            from .recent_projects import available_projects
            for folder in available_projects()[:8]:
                exports.append((folder.name, '项目 · 双击打开', folder / 'project.json'))
                projects.append((folder.name, str(folder), folder / 'project.json'))
        except (ImportError, OSError, ValueError):
            pass
        w.library.set_sources(sources)
        w.library.set_exports(exports)
        w.library.set_projects(projects)
        w.viewer_name.setText(Path(path).name if path else '未选择素材')

    w.refresh_library = refresh_library
    refresh_library()

    def refresh_chips():
        info = getattr(w, 'info', None) or {}
        bits = []
        if info:
            bits.append(f"{info.get('fps', 0):.0f} fps")
            bits.append(f"{w.slider.maximum() + 1:,} 帧")
        w.viewer_meta.setText('  ·  '.join(bits))
        w.viewer_meta.parentWidget().setVisible(bool(bits))
        stats = []
        if info:
            stats.append(f"{info.get('fps', 0):.0f} fps")
            stats.append(f"{w.slider.maximum() + 1:,} 帧")
        model = w.model_choice.currentText() if hasattr(w, 'model_choice') else ''
        if model:
            stats.append(model)
        w.status_stats.setText('  ·  '.join(stats))
        if hasattr(w, 'zoom_slider'):
            pct = w.slider.zoom_percent()
            if pct != w.zoom_slider.value():
                w.zoom_slider.blockSignals(True)
                w.zoom_slider.setValue(pct)
                w.zoom_slider.blockSignals(False)
            w.zoom_label.setText(f"{pct}%")
    w.refresh_chips = refresh_chips
    status_timer = QTimer(w)
    status_timer.setInterval(900)
    status_timer.timeout.connect(refresh_chips)
    status_timer.start()

    for label, mode, tip in (("仅 2D 画面", '2d', '只显示原始视频与 2D 跟踪叠加。'),
                             ("仅 3D 视口", '3d', '只显示重建出的 3D 运动视口。'),
                             ("双联", 'both', '画面与视口并排显示。')):
        action = w.layout_button.menu().addAction(label)
        action.setToolTip(tip)
        action.triggered.connect(lambda _checked=False, m=mode: w.set_view_layout(m))
    w.set_view_layout('2d')
    QShortcut(QKeySequence("Ctrl+K"), w, activated=w.show_command_palette)
    QShortcut(QKeySequence("F11"), w, activated=w.toggle_fullscreen)
    QShortcut(QKeySequence("Ctrl+Z"), w, activated=w.undo_contact_edit)
    QShortcut(QKeySequence("Ctrl+Shift+Z"), w, activated=w.redo_contact_edit)
    w.menuBar().setVisible(False)
    file_menu = w.menuBar().addMenu("文件")
    w.open_actions = [file_menu.addAction("Open Video...", w.choose_video), file_menu.addAction("Open Project...", w.choose_project)]
    w.link_action = file_menu.addAction('Import from Link...', w.import_from_link)
    w.link_action.setToolTip(tooltip_text('Paste a Bilibili, Douyin or YouTube video link and download it as a local clip before reconstructing.'))
    w.open_actions.append(w.link_action)
    w.recent_projects_menu = file_menu.addMenu("Open Recent Projects")
    w.open_actions.append(w.recent_projects_menu.menuAction())
    w.recent_projects_menu.setToolTipsVisible(True)

    def refresh_recent_projects():
        from .recent_projects import available_projects

        menu = w.recent_projects_menu
        menu.clear()
        rows = available_projects()
        if not rows:
            action = menu.addAction('No recent projects')
            action.setEnabled(False)
            return
        for path in rows:
            action = menu.addAction(path.name)
            action.setToolTip(str(path))
            action.triggered.connect(lambda _checked=False, p=path: w.open_project_file(str(p/'project.json')))
    w.recent_projects_menu.aboutToShow.connect(refresh_recent_projects)
    w.import_character_action=file_menu.addAction('Import Character...',w.choose_character)
    w.import_character_action.setToolTip('Import a Mixamo FBX, VRM or PMX humanoid. Right-click its People row to retarget a source person.')
    w.save_project_action = file_menu.addAction('Save Project As...', w.save_project_as)
    w.save_project_action.setShortcut('Ctrl+Shift+S')
    w.save_project_action.setToolTip(tooltip_text('Save a separate project folder with a new name and location, including its video, motion and settings. Continue working in the saved copy.'))
    file_menu.addSeparator()
    file_menu.addAction('Save Settings as Default', w.save_default_settings).setToolTip(tooltip_text('Start new videos and the next session with the current model options, motion correction, Track Face and Resource Mode. Trim, floor, people and opened projects are unchanged.'))
    file_menu.addAction('Reset Default Settings', w.reset_default_settings).setToolTip(tooltip_text('Start new videos and the next session with the built-in settings again. Current settings and projects are unchanged.'))
    file_menu.addSeparator()
    w.export_action = file_menu.addAction("Export...", w.save_fbx)
    w.export_action.setToolTip(tooltip_text('Export the displayed motion as FBX, BVH or a portable Blender project. Choose the current take or all takes of checked people when available. MAMMA also offers a whole-scene Blender bundle.'))
    w.export_preview_action = file_menu.addAction('Export Preview...', w.save_preview)
    w.export_preview_action.setToolTip(tooltip_text('Save the original input video beside the current 3D viewport as MP4 over the timeline trim. Keeps the current view, visible people/characters and viewport overlays. Includes source audio when available.'))
    w.export_preview_action.setEnabled(False)
    file_menu.addAction("Open Project Folder", w.open_folder)
    file_menu.addSeparator()
    file_menu.addAction("Settings...", lambda: show_appearance_settings(w))
    file_menu.addSeparator()
    file_menu.addAction("Exit", w.close)
    help_menu = w.menuBar().addMenu("帮助")
    w.check_system_action = help_menu.addAction("Check System", lambda: w.start_jobs([("diagnose", [])]))
    help_menu.addAction("Controls", lambda: QMessageBox.information(w, "Workspace Controls",
        "Space: Play / Pause\nLeft / Right: Step one frame\nShift + Left / Right: Step one second\nHome / End: First / last frame\n\nViewport: LMB orbit, MMB / RMB pan, wheel zoom\nGizmo: click an axis to align the view\nTimeline: drag video clip edges to trim\n[ / ]: set the start / inclusive end at the current frame\nAlt+[ / Alt+]: reset the start / end\nClick the frame ruler or drag the blue frame box to seek\nWheel to zoom; MMB to pan; Reset Trim restores the full clip\nClick ? in the timeline header for editing help.\nPlayback and reconstruction use the selected video clip range.\n\nThe mesh shows the selected motion result.\nFlowHMR and ExMR track fingers directly. GVHMR uses optional HandFlow for finger tracking.\nUse File > Export to choose FBX, BVH or a portable Blender project and save the displayed animation."))

    menu_help = {
        'Open Video...': 'Choose a video to create motion from.',
        'Open Project...': 'Open saved motion and settings without reconstructing the video.',
        'Open Project Folder': 'Open the current project folder in File Explorer.',
        'Settings...': 'Choose the app theme and UI scale.',
        'Exit': 'Close Twins.',
        'Check System': 'Check hardware and required software. Results appear in the Console.',
        'Controls': 'Show keyboard shortcuts and workspace controls.',
    }
    for menu in (file_menu, help_menu):
        menu.setToolTipsVisible(True)
        for action in menu.actions():
            if action.text() in menu_help:
                action.setToolTip(tooltip_text(menu_help[action.text()]))
