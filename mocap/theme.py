"""Application appearance and installation-local preferences."""
import re

from PySide6.QtCore import QLocale
from PySide6.QtGui import QColor, QFont, QPalette, QFontDatabase
from PySide6.QtWidgets import (QApplication, QComboBox, QDialog, QDialogButtonBox,
    QFormLayout, QMessageBox, QVBoxLayout, QWidget)
from .paths import ROOT

STYLE_TEMPLATE = """
/* Twins theme sheet — @token@ replaced per palette */
QWidget { color:@text@; font-size:12px; }
QMainWindow,QDialog { background:@window@; }
QLabel#brand { font-size:14px; font-weight:700; color:@strong@; padding:0 8px; letter-spacing:0.4px; }
QLabel#muted { color:@muted@; }
QLabel#status { color:@status@; padding:3px 6px; }
QLabel#taskInfo { color:@info@; padding:3px 6px; }
QFrame#editor { background:@panel@; border:1px solid @line@; }
QWidget#editorHeader { background:@header@; border-bottom:1px solid @line@; }
QWidget#transportBar { background:@header@; border-top:1px solid @line@; }
QWidget#appHeader { background:@header@; border-bottom:1px solid @line@; }
QLabel#projectName { color:@status@; font-size:12px; font-family:"Microsoft YaHei","Segoe UI"; }
QPushButton#headerButton { background:transparent; border:0; padding:0; }
QPushButton#headerButton:hover { background:@control_hover@; }
QPushButton#headerButton:checked { background:@control@; }
QPushButton#headerButton:disabled { background:transparent; }
QDialog#commandPalette { background:@panel@; border:1px solid @border@; }
QLineEdit#paletteInput { background:@input@; border:0; border-bottom:1px solid @line@; padding:9px 12px; font-size:13px; }
QListWidget#paletteList { background:@panel@; border:0; padding:4px; outline:0; }
QListWidget#paletteList::item { padding:6px 10px; border-radius:@radius@px; }
QListWidget#paletteList::item:selected { background:@control@; color:@text@; }
QWidget#paletteRow { background:transparent; }
QLabel#paletteName { color:@text@; font-size:11px; }
QLabel#paletteKey { color:@status@; font-size:10px; font-family:"Cascadia Mono",Consolas,monospace; }
QFrame#hairline { background:@line@; border:0; }
/* Left library */
QFrame#library { background:@panel@; border:0; border-right:1px solid @line@; }
QWidget#libraryTabs { background:@panel@; border-bottom:1px solid @group_border@; }
QPushButton#libraryTab { background:transparent; border:0; border-bottom:2px solid transparent; padding:0 0 0 0; color:@muted@; font-size:12px; font-weight:590; min-height:34px; }
QPushButton#libraryTab:hover { color:@text@; }
QPushButton#libraryTab:checked { color:@text@; border-bottom:2px solid @accent@; }
QLineEdit#librarySearch, QLineEdit#libraryLink { background:@control@; border:0; border-radius:@radius@px; padding:0 8px; min-height:26px; color:@text@; font-size:11px; }
QLineEdit#librarySearch:focus, QLineEdit#libraryLink:focus { border:1px solid @accent@; }
QPushButton#libraryFetch { background:@control@; border:0; border-radius:@radius@px; min-height:28px; padding:0 12px; color:@text@; font-size:11px; font-weight:590; }
QPushButton#libraryFetch:hover { background:@control_hover@; }
QLabel#sectionTitle { color:@muted@; font-size:10px; font-weight:590; letter-spacing:0.4px; min-height:28px; padding:0 16px; }
QListWidget#libraryList { background:transparent; border:0; outline:0; padding:0 0 6px 0; }
QListWidget#libraryList::item { border:0; padding:0; margin:0; }
QListWidget#libraryList::item:selected, QListWidget#libraryList::item:hover { background:transparent; }
QWidget#libraryRow { background:transparent; }
QWidget#libraryRow[selected="true"] { background:@control@; border-left:2px solid @accent@; }
QWidget#sectionRow { background:transparent; }
QLabel#libraryName { color:@text@; font-size:11px; font-weight:510; }
QLabel#libraryMeta { color:@status@; font-size:10px; font-family:Consolas,"Cascadia Mono",monospace; }
QLabel#libraryEmpty { color:@disabled_text@; font-size:11px; padding:18px 20px; }
/* Inspector */
QFrame#inspector { background:@panel@; border:0; border-left:1px solid @line@; }
QWidget#inspectorTabs { background:@panel@; border-bottom:1px solid @group_border@; }
QPushButton#inspectorTab { background:transparent; border:0; border-bottom:2px solid transparent; border-radius:0; color:@muted@; font-size:11px; font-weight:510; padding:0; }
QPushButton#inspectorTab:hover { color:@text@; background:transparent; }
QPushButton#inspectorTab:checked { color:@text@; background:transparent; border-bottom:2px solid @accent@; }
QStackedWidget#inspectorStack { background:@panel@; }
QLabel#inspectorSection { color:@muted@; font-size:10px; font-weight:590; letter-spacing:0.4px; }
/* Viewer chrome */
QWidget#stageArea { background:@window@; }
QWidget#chipLayer { background:transparent; }
QWidget#viewerChip { background:rgba(20,20,22,0.78); border-radius:@radius@px; min-height:24px; max-height:24px; }
QLabel#viewerBadge { color:@muted@; font-size:10px; font-weight:590; letter-spacing:0.4px; padding-right:2px; }
QLabel#viewerName { color:@text@; font-size:10px; font-weight:510; letter-spacing:0.6px; }
QLabel#viewerMeta { color:@muted@; font-size:10px; font-family:Consolas,"Cascadia Mono",monospace; }
QWidget#viewerTop { background:@window@; border-bottom:1px solid @line@; }
QLabel#viewerMeta { color:@muted@; font-size:10px; font-family:Consolas,"Cascadia Mono",monospace; }
QLabel#statusRight { color:@status@; font-size:10px; font-family:Consolas,"Cascadia Mono",monospace; padding:3px 8px; }
QLabel#timecode { color:@strong@; font-family:Consolas,"Cascadia Mono",monospace; font-size:12px; padding:0 4px; }
QTabWidget#peopleTabs::pane { background:@panel@; border:0; }
QTabWidget#peopleTabs QTabBar::tab { background:transparent; border:0; border-bottom:2px solid transparent; padding:0 10px; min-height:26px; color:@muted@; }
QTabWidget#peopleTabs QTabBar::tab:!selected:hover { color:@text@; background:transparent; }
QTabWidget#peopleTabs QTabBar::tab:selected { background:transparent; border-bottom:2px solid @accent@; color:@text@; }
QTabBar#modelManagerTabs::tab { background:@header@; border:1px solid @line@; padding:5px 12px; color:@status@; }
QTabBar#modelManagerTabs::tab:!selected:hover { background:@control@; color:@text@; }
QTabBar#modelManagerTabs::tab:selected { background:@control_hover@; border-color:@line@; color:@text@; }
QGroupBox { border:0; margin-top:16px; padding:0; font-size:10px; font-weight:590; color:@muted@; letter-spacing:0.8px; }
QFrame#accGroup { background:transparent; border:0; }
QWidget#accHead { background:transparent; }
QLabel#accTitle { color:@muted@; font-size:10px; font-weight:590; letter-spacing:0.8px; }
QWidget#accBody { background:transparent; }
QLabel#fieldLabel { color:@muted@; font-size:11px; }
QGroupBox::title { subcontrol-origin:margin; left:0; padding:0 0 2px 0; color:@muted@; }
QPushButton { background:@control@; border:1px solid @border@; border-radius:@radius@px; padding:5px 10px; color:@text@; }
QPushButton:hover { background:@control_hover@; }
QPushButton:pressed { background:@control_pressed@; }
QPushButton:disabled { color:@disabled_text@; background:@disabled_bg@; border-color:@window@; }
QPushButton#primary { background:@control_hover@; border:0; color:@text@; font-weight:590; }
QPushButton#primary:hover { background:@hover_border@; }
QPushButton#primary:pressed { background:@control_pressed@; }
QPushButton#transport { background:transparent; border:0; border-radius:@radius@px; padding:0; }
QPushButton#transport:hover { background:@control_hover@; }
QPushButton#transport:checked { background:transparent; }
QPushButton#playButton { background:@accent@; border:0; border-radius:@radius@px; }
QPushButton#playButton:hover { background:@accent_hover@; }
QPushButton#playButton:pressed { background:@accent_border@; }
QLabel#frameTotal { color:@status@; font-size:10px; font-family:Consolas,"Cascadia Mono",monospace; }
QSpinBox#frameNumber { background:transparent; border:0; color:@strong@; font-family:Consolas,"Cascadia Mono",monospace; font-size:11px; padding:0 2px; selection-background-color:@accent@; }
QSpinBox#frameNumber:hover { background:@control_pressed@; border-radius:3px; }
QSpinBox#frameNumber:focus { background:@control@; border-radius:3px; }
QComboBox#speedSelect { background:transparent; border:0; color:@muted@; font-size:11px; padding:0 4px; }
QComboBox#speedSelect:hover { color:@text@; }
QComboBox#speedSelect::drop-down { border:0; width:0px; }
QComboBox,QAbstractSpinBox { background:@input@; border:1px solid @border@; border-radius:@radius@px; padding:3px 6px; min-height:20px; }
QComboBox:hover,QAbstractSpinBox:hover { border-color:@hover_border@; }
QComboBox::drop-down { border:0; width:18px; }
QComboBox QAbstractItemView { background:@panel@; border:1px solid @line@; selection-background-color:@accent@; selection-color:@accent_text@; }
QCheckBox { spacing:6px; min-height:26px; }
QCheckBox::indicator { width:14px; height:14px; border:1px solid @indicator_border@; border-radius:@check_radius@px; background:@input@; }
QCheckBox::indicator:hover { border-color:@accent_hover@; background:@control@; }
QCheckBox::indicator:checked { border-color:@accent_border@; background:@accent@; image:url("CHECK_ICON"); }
QCheckBox#switchCheck { min-height:28px; spacing:8px; }
QCheckBox#switchCheck::indicator { width:34px; height:18px; border:0; background:transparent; image:url("SWITCH_OFF"); }
QCheckBox#switchCheck::indicator:hover { image:url("SWITCH_OFF"); }
QCheckBox#switchCheck::indicator:checked { border:0; background:transparent; image:url("SWITCH_ON"); }
QLabel#settingHelp { color:@status@; font-size:10px; }
QLabel#modelHint { color:@muted@; font-size:11px; padding:2px 0 4px 0; }
QLabel#settingLabel { color:@text@; font-size:11px; }
QLabel#fieldValue { color:@text@; font-size:11px; font-family:Consolas,"Cascadia Mono",monospace; }
QWidget#settingRow { background:transparent; }
QCheckBox::indicator:disabled { border-color:@hover_border@; background:@disabled_bg@; }
QListWidget#peopleList::item,QListWidget#streamPeopleList::item { min-height:24px; }
QListWidget#peopleList::indicator,QListWidget#streamPeopleList::indicator { width:16px; height:16px; border:1px solid @indicator_border@; border-radius:@check_radius@px; background:@input@; }
QListWidget#peopleList::indicator:hover,QListWidget#streamPeopleList::indicator:hover { border-color:@accent_hover@; background:@control@; }
QListWidget#peopleList::indicator:checked,QListWidget#streamPeopleList::indicator:checked { border-color:@accent_border@; background:@accent@; image:url("CHECK_ICON"); }
QListWidget#peopleList::indicator:disabled,QListWidget#streamPeopleList::indicator:disabled { border-color:@hover_border@; background:@disabled_bg@; }
QProgressBar { background:@progress_bg@; border:0; height:3px; border-radius:1px; }
QProgressBar::chunk { background:@accent@; border-radius:1px; }
QTextEdit,QTableWidget { background:@input@; border:1px solid @line@; selection-background-color:@accent@; selection-color:@accent_text@; }
QTextEdit { font-family:Consolas; font-size:11px; }
QHeaderView::section { background:@header@; border:0; padding:6px; color:@group_title@; }
QMenuBar { background:@window@; border-bottom:1px solid @line@; }
QMenuBar::item { padding:4px 10px; }
QMenuBar::item:selected,QMenu::item:selected { background:@accent@; color:@accent_text@; }
QMenu { background:@panel@; border:1px solid @line@; padding:4px; }
QMenu::item { padding:5px 22px; }
QSplitter::handle { background:@line@; }
QScrollArea { background:@panel@; border:0; }
QWidget#modelSidebar,QStackedWidget#modelPages,QWidget[motion_tool],
QWidget#modelSettingsViewport,QFrame#modelActions { background:@panel@; }
QFrame#modelActions { border-top:1px solid @line@; }
QWidget#modelSidebar QGroupBox { background:@panel@; }
QScrollBar:vertical { width:9px; background:@window@; }
QScrollBar::handle:vertical { background:@scroll@; border-radius:3px; min-height:25px; }
QScrollBar::handle:vertical:hover { background:@scroll_hover@; }
QScrollBar::add-line:vertical,QScrollBar::sub-line:vertical { height:0; }
QScrollBar:horizontal { height:9px; background:@window@; }
QScrollBar::handle:horizontal { background:@scroll@; border-radius:3px; min-width:25px; }
QScrollBar::handle:horizontal:hover { background:@scroll_hover@; }
QScrollBar::add-line:horizontal,QScrollBar::sub-line:horizontal { width:0; }
QToolTip { background:@tooltip_bg@; color:@tooltip_text@; border:1px solid @tooltip_border@; padding:5px; }
"""

# Accent literals used by custom-painted widgets follow the active palette.
ACCENT_ALIASES = {'#ff8a3d': 'accent', '#ffa263': 'accent_hover', '#e6742a': 'accent_border',
                  '#0a84ff': 'accent', '#3d9bff': 'accent_hover', '#0a6fd6': 'accent_border'}

PALETTES = {
    # Final Cut Pro / Houdini style dark workstation.
    'dark': {
        'is_light': False, 'radius': 4, 'check_radius': 3,
        'window': '#1a1a1c', 'panel': '#202022', 'header': '#1a1a1c',
        'control': '#262629', 'control_hover': '#2c2c30', 'control_pressed': '#222225',
        'disabled_bg': '#202022', 'border': '#2b2b2e', 'line': '#2b2b2e',
        'input': '#262629', 'hover_border': '#3a3a40',
        'accent': '#0a84ff', 'accent_hover': '#3d9bff', 'accent_border': '#0a6fd6',
        'accent_text': '#ffffff', 'text': '#f2f2f3', 'strong': '#f2f2f3',
        'muted': '#a6a6ab', 'status': '#737379', 'info': '#0a84ff',
        'group_border': '#242427', 'group_title': '#a6a6ab',
        'disabled_text': '#5c5c61', 'indicator_border': '#54545a',
        'progress_bg': '#141416', 'scroll': '#3a3a40', 'scroll_hover': '#4c4c52',
        'tooltip_bg': '#141416', 'tooltip_text': '#f2f2f3', 'tooltip_border': '#2b2b2e',
    },
    # DeepSeek style: airy light surfaces, blue accent, softer corners.
    'deepseek': {
        'is_light': True, 'radius': 6, 'check_radius': 3,
        'window': '#f4f5f7', 'panel': '#ffffff', 'header': '#fafbfc',
        'control': '#ffffff', 'control_hover': '#eef1f6', 'control_pressed': '#e3e8f0',
        'disabled_bg': '#f0f1f3', 'border': '#dfe3e8', 'line': '#e6e9ee',
        'input': '#ffffff', 'hover_border': '#4d6bfe',
        'accent': '#4d6bfe', 'accent_hover': '#6b85ff', 'accent_border': '#3f58d9',
        'accent_text': '#ffffff', 'text': '#1f2329', 'strong': '#0b0d12',
        'muted': '#8a9099', 'status': '#5b6470', 'info': '#4d6bfe',
        'group_border': '#e6e9ee', 'group_title': '#3c444d',
        'disabled_text': '#b0b6be', 'indicator_border': '#b0b6be',
        'progress_bg': '#e8ebf0', 'scroll': '#c9cfd6', 'scroll_hover': '#aeb6c0',
        'tooltip_bg': '#1f2329', 'tooltip_text': '#ffffff', 'tooltip_border': '#1f2329',
    },
    # MiniMax style: deep violet-black surfaces, violet accent, cyan info.
    'minimax': {
        'is_light': False, 'radius': 5, 'check_radius': 3,
        'window': '#14151a', 'panel': '#1b1c23', 'header': '#181920',
        'control': '#24262f', 'control_hover': '#2d303b', 'control_pressed': '#1f2129',
        'disabled_bg': '#1d1e25', 'border': '#0e0f13', 'line': '#0e0f13',
        'input': '#14151a', 'hover_border': '#4b4f5c',
        'accent': '#8b5cf6', 'accent_hover': '#a78bfa', 'accent_border': '#7c3aed',
        'accent_text': '#ffffff', 'text': '#e9e9f0', 'strong': '#ffffff',
        'muted': '#8b8fa3', 'status': '#a5a9bb', 'info': '#22d3ee',
        'group_border': '#2c2f3a', 'group_title': '#c9cce0',
        'disabled_text': '#666a7d', 'indicator_border': '#666a7d',
        'progress_bg': '#101116', 'scroll': '#3a3d4c', 'scroll_hover': '#4e5264',
        'tooltip_bg': '#0b0c10', 'tooltip_text': '#e9e9f0', 'tooltip_border': '#2c2f3a',
    },
    # Legacy light theme.
    'light': {
        'is_light': True, 'radius': 3, 'check_radius': 2,
        'window': '#f5f6f8', 'panel': '#f1f3f6', 'header': '#e9edf2',
        'control': '#e3e8ee', 'control_hover': '#d5e2ef', 'control_pressed': '#c3d4e5',
        'disabled_bg': '#edf0f3', 'border': '#c2cad3', 'line': '#bfc8d2',
        'input': '#ffffff', 'hover_border': '#627789',
        'accent': '#2866a3', 'accent_hover': '#3579b9', 'accent_border': '#205588',
        'accent_text': '#ffffff', 'text': '#222b35', 'strong': '#17202a',
        'muted': '#556271', 'status': '#43515e', 'info': '#245786',
        'group_border': '#d1d8e0', 'group_title': '#364452',
        'disabled_text': '#626e79', 'indicator_border': '#8595a5',
        'progress_bg': '#ffffff', 'scroll': '#c4d2e1', 'scroll_hover': '#afbcca',
        'tooltip_bg': '#24313d', 'tooltip_text': '#ffffff', 'tooltip_border': '#24313d',
    },
}


def palette_for(theme):
    return PALETTES.get(theme, PALETTES[DEFAULT_THEME])


def style_for(theme):
    sheet = STYLE_TEMPLATE
    for key, value in palette_for(theme).items():
        sheet = sheet.replace(f'@{key}@', str(value))
    return sheet



# Keep the workspace geometry shared across themes.
LIGHT_COLORS = {
    '#1c1d1f': '#f5f6f8', '#212326': '#eceff2', '#26282b': '#f1f3f6',
    '#2e3033': '#e3e8ee', '#383b3f': '#d5e2ef', '#222325': '#c3d4e5',
    '#242527': '#edf0f3', '#17181a': '#c2cad3', '#141516': '#bfc8d2',
    '#1e1f21': '#ffffff', '#4a4d52': '#627789', '#ff8a3d': '#d96a1f',
    '#ffa263': '#e8854a', '#e6742a': '#b85417', '#eceef0': '#222b35',
    '#f4f6f7': '#17202a', '#8b929a': '#556271', '#a8aeb5': '#43515e',
    '#7fb8ff': '#245786', '#333539': '#d1d8e0', '#c8cdd3': '#364452',
    '#6b7178': '#626e79', '#191a1c': '#ffffff', '#45484d': '#c4d2e1',
    '#5a5e64': '#afbcca', '#101112': '#24313d',
    '#d5d5d5': '#222b35', '#252525': '#f5f6f8', '#ededed': '#17202a',
    '#a0a0a0': '#556271', '#b8b8b8': '#43515e', '#b9d9ff': '#245786',
    '#303030': '#f1f3f6', '#191919': '#c2cad3', '#292929': '#e9edf2',
    '#454545': '#e3e8ee', '#477bb7': '#2866a3', '#37689d': '#205588',
    '#202020': '#d1d8e0', '#c5c5c5': '#364452', '#242424': '#ffffff',
    '#555555': '#c4d2e1', '#333333': '#e5ebf2', '#747474': '#626e79',
    '#353535': '#edf0f3', '#548dce': '#3579b9', '#737373': '#627789',
    '#949494': '#8595a5', '#d8e9ff': '#47729b', '#404c59': '#e0ebf7',
    '#c7ddf6': '#174674', '#666666': '#a9b2bc', '#658fbd': '#397eb9',
    '#181818': '#c0c9d3', '#222222': '#ebeff3', '#171717': '#bfc8d2',
    '#eeeeee': '#24313d', '#8ed2ff': '#125594', '#ffb45c': '#8a4809',
    '#f2b899': '#8c351c', '#303f50': '#dce9f7',
    '#999999': '#52616e', '#b3b3b3': '#42505c', '#aaaaaa': '#475663',
    '#b1b9c1': '#314c64', '#aebeb4': '#345846', '#a6bed5': '#426e96',
    '#74a6e0': '#2866a3', '#777777': '#5b6874', '#d9e8fa': '#284e74',
    '#383838': '#e6eaf0', '#515151': '#afbcca', '#bebebe': '#495768',
    '#bcbcbc': '#465565', '#afbdd2': '#445b72', '#dddddd': '#354a5f',
    '#dedede': '#24384c', '#a8a8a8': '#4c5b6a', '#e0b06c': '#824508',
    '#ffcc82': '#864404', '#e8c38d': '#895018',
}
DEFAULT_THEME = 'dark'
DEFAULT_SCALE = 100
UI_SCALES = (75, 90, 100, 110, 125, 150, 175, 200)
THEMES = (('Final Cut Dark', 'dark'), ('DeepSeek', 'deepseek'),
          ('MiniMax', 'minimax'), ('Light', 'light'))


def load_appearance():
    from .resource_safety import path, read_settings

    try:
        settings = read_settings(path())
    except (OSError, ValueError):
        return DEFAULT_THEME, DEFAULT_SCALE
    theme = settings.get('ui_theme')
    scale = settings.get('ui_scale')
    return (
        theme if theme in PALETTES else DEFAULT_THEME,
        scale if type(scale) is int and scale in UI_SCALES else DEFAULT_SCALE,
    )


def current_appearance():
    app = QApplication.instance()
    if app is None:
        return DEFAULT_THEME, DEFAULT_SCALE
    return app.property('uiTheme') or DEFAULT_THEME, app.property('uiScale') or DEFAULT_SCALE


def ui_px(pixels):
    return round(pixels * current_appearance()[1] / 100)


def is_light_theme():
    return bool(palette_for(current_appearance()[0])['is_light'])


def theme_color(color, light=None):
    theme = current_appearance()[0]
    alias = ACCENT_ALIASES.get(color.lower())
    if alias:
        return palette_for(theme)[alias]
    if palette_for(theme)['is_light']:
        return light or LIGHT_COLORS.get(color.lower(), color)
    return color


def themed_colors(text):
    if not is_light_theme():
        return text
    return re.sub(r'#[0-9a-fA-F]{6}\b', lambda match: LIGHT_COLORS.get(match[0].lower(), match[0]), text)


def scaled_style(style):
    scale = current_appearance()[1]
    if scale != DEFAULT_SCALE:
        style = re.sub(r'([1-9]\d*)px\b', lambda match: f'{max(1, round(int(match[1]) * scale / 100))}px', style)
    # One extra pixel on every text size: the design's 10/11/12px scale reads
    # too small on a 1080p desktop; control geometry stays as specified.
    return re.sub(r'font-size:(\d+)px', lambda match: f'font-size:{int(match[1]) + 1}px', style)


def appearance_style(style):
    return scaled_style(themed_colors(style))


def set_appearance_style(widget, style):
    widget.setProperty('baseAppearanceStyle', style)
    widget.setStyleSheet(appearance_style(style))


class AppearanceDialog(QDialog):
    def __init__(self, parent):
        super().__init__(parent)
        self.setWindowTitle('Settings')
        self.theme = QComboBox()
        for label, value in THEMES:
            self.theme.addItem(label, value)
        self.scale = QComboBox()
        for value in UI_SCALES:
            self.scale.addItem(f'{value}%', value)
        self.scale.setToolTip('Scales text, buttons and panels relative to the display scale.')

        form = QFormLayout()
        form.addRow('Theme', self.theme)
        form.addRow('UI Scale', self.scale)
        layout = QVBoxLayout(self)
        layout.addLayout(form)
        buttons = QDialogButtonBox(QDialogButtonBox.StandardButton.Ok | QDialogButtonBox.StandardButton.Cancel)
        self.default_button = buttons.addButton('Default', QDialogButtonBox.ButtonRole.ResetRole)
        self.default_button.clicked.connect(lambda: self.set_choices(DEFAULT_THEME, DEFAULT_SCALE))
        buttons.accepted.connect(self.accept)
        buttons.rejected.connect(self.reject)
        layout.addWidget(buttons)

        self.set_choices(*load_appearance())

    def set_choices(self, theme, scale):
        self.theme.setCurrentIndex(self.theme.findData(theme))
        self.scale.setCurrentIndex(self.scale.findData(scale))

    def accept(self):
        from .resource_safety import update

        values = (self.theme.currentData(), self.scale.currentData())
        if values != load_appearance():
            try:
                update({'ui_theme': values[0], 'ui_scale': values[1]})
            except (OSError, ValueError) as error:
                QMessageBox.warning(self, 'Settings', f'Could not save settings.\n{error}')
                return
        super().accept()


def configure_application(app, theme=DEFAULT_THEME, scale=DEFAULT_SCALE):
    QLocale.setDefault(QLocale(QLocale.English, QLocale.UnitedStates))
    app.setStyle("Fusion")
    # Bundled OFL font also works in the offscreen renderer without system fonts.
    font_id = QFontDatabase.addApplicationFont(str(ROOT / "assets/fonts/NotoSansKR.ttf"))
    bundled = QFontDatabase.applicationFontFamilies(font_id) if font_id >= 0 else []
    # 简体中文字形必须自带：系统雅黑在部分渲染环境下对简化字覆盖不全，
    # 会把 选/开/择 之类常用字退化成方块。
    cjk_families = []
    for name in ("YaHei.ttc", "NotoSansSC-Regular.otf"):
        path = ROOT / "assets/fonts" / name
        if path.exists():
            cjk_id = QFontDatabase.addApplicationFont(str(path))
            if cjk_id >= 0:
                cjk_families.extend(QFontDatabase.applicationFontFamilies(cjk_id))
    # FCP-style modern humanist sans: Segoe UI on Windows, bundled CJK next,
    # NotoSansKR last as the fallback for machines without any CJK font.
    families = ["Segoe UI"] + list(dict.fromkeys(cjk_families))
    families += ["Microsoft YaHei UI", "Microsoft YaHei", "微软雅黑"]
    if bundled:
        families.append(bundled[0])
    if bundled:
        families.append(bundled[0])
    font = QFont("Segoe UI", 9)
    font.setFamilies(families)
    app.setFont(font)
    apply_appearance(app, theme, scale)


def apply_appearance(app, theme, scale):
    app.setProperty('uiTheme', theme)
    app.setProperty('uiScale', scale)
    font = app.font()
    font.setPointSizeF(10 * scale / 100)
    app.setFont(font)
    colors = palette_for(theme)
    palette = app.style().standardPalette()
    for role, color in ((QPalette.Window, colors['window']), (QPalette.WindowText, colors['text']),
                        (QPalette.Base, colors['input']), (QPalette.AlternateBase, colors['header']),
                        (QPalette.Text, colors['text']), (QPalette.Button, colors['control']),
                        (QPalette.ButtonText, colors['text']), (QPalette.Highlight, colors['accent']),
                        (QPalette.HighlightedText, colors['accent_text'])):
        palette.setColor(role, QColor(color))
    if colors['is_light']:
        palette.setColor(QPalette.Link, QColor(colors['info']))
    app.setPalette(palette)
    style = scaled_style(style_for(theme))
    style = style.replace('CHECK_ICON', (ROOT/'assets/icons/check.svg').as_posix())
    style = style.replace('SWITCH_OFF', (ROOT/'assets/icons/switch-off.svg').as_posix())
    style = style.replace('SWITCH_ON', (ROOT/'assets/icons/switch-on.svg').as_posix())
    app.setStyleSheet(style)
    for widget in app.allWidgets():
        style = widget.property('baseAppearanceStyle')
        if style:
            widget.setStyleSheet(appearance_style(style))
        QWidget.update(widget)