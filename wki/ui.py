"""主界面、映射编辑对话框、窗口选择器与托盘。"""
from __future__ import annotations

import sys
import time
from pathlib import Path

from PySide6.QtCore import QEvent, Qt, QTimer
from PySide6.QtGui import QColor, QFont, QIcon, QPainter, QPixmap
from PySide6.QtWidgets import (
    QAbstractItemView,
    QApplication,
    QCheckBox,
    QComboBox,
    QDialog,
    QDialogButtonBox,
    QFormLayout,
    QGridLayout,
    QGroupBox,
    QHBoxLayout,
    QHeaderView,
    QInputDialog,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMainWindow,
    QMenu,
    QMessageBox,
    QPlainTextEdit,
    QPushButton,
    QRadioButton,
    QSpinBox,
    QSplitter,
    QStackedWidget,
    QSystemTrayIcon,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from . import autostart, i18n, winapi
from .config import AppConfig, Mapping, Profile, save_config
from .hotkeys import HotkeyManager
from .matcher import ACTION_TYPES, SEND_MODES, TITLE_MODES, TargetSpec, resolve_target
from .sender import Sender


def resource_path(*parts: str) -> Path:
    base = Path(getattr(sys, "_MEIPASS", Path(__file__).resolve().parent.parent))
    return base.joinpath(*parts)


def make_icon() -> QIcon:
    icon_path = resource_path("assets", "WinKeyInjector.ico")
    if icon_path.exists():
        return QIcon(str(icon_path))
    pixmap = QPixmap(64, 64)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)
    painter.setPen(Qt.NoPen)
    painter.setBrush(QColor("#2563eb"))
    painter.drawRoundedRect(4, 4, 56, 56, 14, 14)
    painter.setPen(QColor("#ffffff"))
    painter.setFont(QFont("Segoe UI", 30, QFont.Bold))
    painter.drawText(pixmap.rect(), Qt.AlignCenter, "K")
    painter.end()
    return QIcon(pixmap)


def localize_dialog_buttons(buttons: QDialogButtonBox) -> None:
    ok_button = buttons.button(QDialogButtonBox.Ok)
    cancel_button = buttons.button(QDialogButtonBox.Cancel)
    if ok_button is not None:
        ok_button.setText(i18n.tr("ok"))
    if cancel_button is not None:
        cancel_button.setText(i18n.tr("cancel"))


def start_countdown(owner: QWidget, label: QLabel, seconds: int, prefix: str, callback) -> None:
    timer = getattr(owner, "_cd_timer", None)
    if timer is not None and timer.isActive():
        return
    state = {"left": seconds}
    label.setText(prefix.format(seconds=state["left"]))
    timer = QTimer(owner)
    timer.setInterval(1000)

    def tick() -> None:
        state["left"] -= 1
        if state["left"] <= 0:
            timer.stop()
            timer.deleteLater()
            owner._cd_timer = None
            label.setText("")
            callback()
        else:
            label.setText(prefix.format(seconds=state["left"]))

    timer.timeout.connect(tick)
    owner._cd_timer = timer
    timer.start()


class HotkeyEdit(QLineEdit):
    """捕获按键/组合键的只读输入框。"""

    def __init__(self, placeholder: str = "", parent=None):
        super().__init__(parent)
        self.setReadOnly(True)
        self.setPlaceholderText(placeholder or i18n.tr("hotkey_placeholder"))
        self.mods = 0
        self.vk = 0

    def set_key(self, mods: int, vk: int) -> None:
        self.mods = int(mods)
        self.vk = int(vk)
        self.setText(winapi.format_hotkey(self.mods, self.vk) if self.vk else "")

    def keyPressEvent(self, event) -> None:
        key = event.key()
        if key in (Qt.Key_Backspace, Qt.Key_Delete):
            self.set_key(0, 0)
            return
        if key in (Qt.Key_Control, Qt.Key_Shift, Qt.Key_Alt, Qt.Key_Meta):
            mods = event.modifiers()
            parts = []
            if mods & Qt.ControlModifier:
                parts.append("Ctrl")
            if mods & Qt.AltModifier:
                parts.append("Alt")
            if mods & Qt.ShiftModifier:
                parts.append("Shift")
            if mods & Qt.MetaModifier:
                parts.append("Win")
            self.setText("+".join(parts) + "+…")
            return
        vk = int(event.nativeVirtualKey() or 0)
        if vk <= 0:
            return
        mods = 0
        modifiers = event.modifiers()
        if modifiers & Qt.ControlModifier:
            mods |= winapi.MOD_CONTROL
        if modifiers & Qt.AltModifier:
            mods |= winapi.MOD_ALT
        if modifiers & Qt.ShiftModifier:
            mods |= winapi.MOD_SHIFT
        if modifiers & Qt.MetaModifier:
            mods |= winapi.MOD_WIN
        self.set_key(mods, vk)

    def event(self, event) -> bool:
        if event.type() == QEvent.KeyPress and event.key() in (Qt.Key_Tab, Qt.Key_Backtab):
            self.keyPressEvent(event)
            return True
        return super().event(event)


class WindowPickerDialog(QDialog):
    """列出所有顶层窗口，便于选择最小化中的目标。"""

    def __init__(self, parent=None):
        super().__init__(parent)
        self.setWindowTitle(i18n.tr("window_picker_title"))
        self.resize(860, 480)
        self.chosen: winapi.WindowInfo | None = None

        layout = QVBoxLayout(self)
        top = QHBoxLayout()
        self.ed_filter = QLineEdit()
        self.ed_filter.setPlaceholderText(i18n.tr("picker_filter_placeholder"))
        btn_refresh = QPushButton(i18n.tr("refresh"))
        top.addWidget(self.ed_filter)
        top.addWidget(btn_refresh)
        layout.addLayout(top)

        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            [
                i18n.tr("picker_process"),
                i18n.tr("picker_title"),
                i18n.tr("picker_class"),
                i18n.tr("picker_state"),
            ]
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.Stretch)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.ResizeToContents)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        layout.addWidget(self.table)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        localize_dialog_buttons(buttons)
        layout.addWidget(buttons)

        self.ed_filter.textChanged.connect(self._apply_filter)
        btn_refresh.clicked.connect(self._reload)
        buttons.accepted.connect(self._accept)
        buttons.rejected.connect(self.reject)
        self.table.itemDoubleClicked.connect(lambda _item: self._accept())
        self._reload()

    def _reload(self) -> None:
        windows = winapi.enum_top_windows(include_hidden=True)
        windows.sort(key=lambda w: (w.process.lower(), w.title.lower()))
        self.table.setRowCount(0)
        for window in windows:
            row = self.table.rowCount()
            self.table.insertRow(row)
            values = [
                window.process or i18n.tr("unknown_process"),
                window.title or i18n.tr("untitled"),
                window.class_name,
                i18n.tr(
                    "hidden"
                    if not window.is_visible
                    else ("minimized" if window.is_minimized else "visible")
                ),
            ]
            for column, text in enumerate(values):
                item = QTableWidgetItem(text)
                if column == 0:
                    item.setData(Qt.UserRole, window)
                self.table.setItem(row, column, item)
        self._apply_filter(self.ed_filter.text())

    def _apply_filter(self, text: str) -> None:
        keyword = text.strip().lower()
        for row in range(self.table.rowCount()):
            item = self.table.item(row, 0)
            window: winapi.WindowInfo = item.data(Qt.UserRole) if item else None
            haystack = ""
            if window:
                haystack = f"{window.process} {window.title} {window.class_name}".lower()
            self.table.setRowHidden(row, bool(keyword) and keyword not in haystack)

    def _accept(self) -> None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(self, i18n.tr("notice"), i18n.tr("picker_choose_hint"))
            return
        item = self.table.item(row, 0)
        if item is not None:
            self.chosen = item.data(Qt.UserRole)
        self.accept()


class MappingDialog(QDialog):
    def __init__(self, mapping: Mapping | None, target: TargetSpec, parent=None):
        super().__init__(parent)
        self._mapping = mapping or Mapping()
        self._target = target
        self._cd_timer = None
        self.setWindowTitle(
            i18n.tr("edit_mapping_title" if mapping else "add_mapping_title")
        )
        self.resize(560, 460)

        layout = QVBoxLayout(self)
        form = QFormLayout()

        self.ed_name = QLineEdit(self._mapping.name)
        self.ed_name.setPlaceholderText(i18n.tr("name_placeholder"))
        self.hotkey_edit = HotkeyEdit()
        self.hotkey_edit.set_key(self._mapping.hotkey_mods, self._mapping.hotkey_vk)

        self.cb_action = QComboBox()
        for key, label_key in ACTION_TYPES:
            self.cb_action.addItem(i18n.tr(label_key), key)

        self.cb_send = QComboBox()
        for key, label_key in SEND_MODES:
            self.cb_send.addItem(i18n.tr(label_key), key)

        form.addRow(i18n.tr("name_label"), self.ed_name)
        form.addRow(i18n.tr("trigger_hotkey_label"), self.hotkey_edit)
        form.addRow(i18n.tr("action_type_label"), self.cb_action)
        form.addRow(i18n.tr("send_mode_label"), self.cb_send)
        layout.addLayout(form)

        self.stack = QStackedWidget()
        layout.addWidget(self.stack)

        # 按键页
        key_page = QWidget()
        key_form = QFormLayout(key_page)
        self.key_edit = HotkeyEdit(i18n.tr("key_placeholder"))
        self.key_edit.set_key(self._mapping.key_mods, self._mapping.key_vk)
        key_form.addRow(i18n.tr("key_action_label"), self.key_edit)
        key_form.addRow(QLabel(i18n.tr("key_action_hint")))
        self.stack.addWidget(key_page)

        # 文本页
        text_page = QWidget()
        text_layout = QVBoxLayout(text_page)
        self.text_edit = QPlainTextEdit()
        self.text_edit.setPlainText(self._mapping.text)
        self.text_edit.setPlaceholderText(i18n.tr("text_action_placeholder"))
        text_layout.addWidget(self.text_edit)
        self.stack.addWidget(text_page)

        # 鼠标页
        click_page = QWidget()
        click_grid = QGridLayout(click_page)
        self.cb_mouse = QComboBox()
        self.cb_mouse.addItem(i18n.tr("mouse_left"), "left")
        self.cb_mouse.addItem(i18n.tr("mouse_right"), "right")
        self.cb_mouse.addItem(i18n.tr("mouse_middle"), "middle")
        self.chk_double = QCheckBox(i18n.tr("double_click_label"))
        self.spin_x = QSpinBox()
        self.spin_y = QSpinBox()
        for spin in (self.spin_x, self.spin_y):
            spin.setRange(0, 100000)
        self.spin_x.setValue(self._mapping.mouse_x)
        self.spin_y.setValue(self._mapping.mouse_y)
        self.btn_capture_point = QPushButton(i18n.tr("capture_point_button"))
        self.lbl_cd = QLabel("")
        click_grid.addWidget(QLabel(i18n.tr("mouse_button_label")), 0, 0)
        click_grid.addWidget(self.cb_mouse, 0, 1)
        click_grid.addWidget(self.chk_double, 0, 2)
        click_grid.addWidget(QLabel(i18n.tr("client_x")), 1, 0)
        click_grid.addWidget(self.spin_x, 1, 1)
        click_grid.addWidget(QLabel(i18n.tr("client_y")), 1, 2)
        click_grid.addWidget(self.spin_y, 1, 3)
        click_grid.addWidget(self.btn_capture_point, 2, 0, 1, 2)
        click_grid.addWidget(self.lbl_cd, 2, 2, 1, 2)
        click_grid.addWidget(QLabel(i18n.tr("click_hint")), 3, 0, 1, 4)
        click_grid.setRowStretch(4, 1)
        self.stack.addWidget(click_page)

        buttons = QDialogButtonBox(QDialogButtonBox.Ok | QDialogButtonBox.Cancel)
        localize_dialog_buttons(buttons)
        layout.addWidget(buttons)

        self.cb_action.currentIndexChanged.connect(self.stack.setCurrentIndex)
        self.btn_capture_point.clicked.connect(self._capture_point)
        buttons.accepted.connect(self._on_accept)
        buttons.rejected.connect(self.reject)

        self._load_values()

    def _load_values(self) -> None:
        self.cb_action.setCurrentIndex(max(0, self.cb_action.findData(self._mapping.action_type)))
        self.cb_send.setCurrentIndex(max(0, self.cb_send.findData(self._mapping.send_override)))
        self.cb_mouse.setCurrentIndex(max(0, self.cb_mouse.findData(self._mapping.mouse_button)))
        self.chk_double.setChecked(self._mapping.mouse_double)
        self.stack.setCurrentIndex(self.cb_action.currentIndex())

    def _capture_point(self) -> None:
        window = resolve_target(self._target)
        if window is None:
            QMessageBox.warning(
                self,
                i18n.tr("mapping_target_missing_title"),
                i18n.tr("mapping_target_missing_message"),
            )
            return
        if not window.is_visible or window.is_minimized:
            QMessageBox.warning(
                self,
                i18n.tr("hidden_window_title"),
                i18n.tr("hidden_window_message"),
            )
            return
        start_countdown(self, self.lbl_cd, 3, i18n.tr("countdown_point"), self._finish_capture)

    def _finish_capture(self) -> None:
        window = resolve_target(self._target)
        if window is None:
            QMessageBox.warning(
                self,
                i18n.tr("mapping_target_missing_title"),
                i18n.tr("mapping_window_missing_message"),
            )
            return
        screen_x, screen_y = winapi.cursor_pos()
        client_x, client_y = winapi.screen_to_client(window.hwnd, screen_x, screen_y)
        left, top, right, bottom = winapi.client_rect(window.hwnd)
        if not (left <= client_x < right and top <= client_y < bottom):
            QMessageBox.warning(
                self,
                i18n.tr("coords_out_of_range_title"),
                i18n.tr(
                    "coords_out_of_range_message",
                    x=client_x,
                    y=client_y,
                ),
            )
            return
        self.spin_x.setValue(client_x)
        self.spin_y.setValue(client_y)

    def _on_accept(self) -> None:
        if not self.hotkey_edit.vk:
            QMessageBox.warning(
                self,
                i18n.tr("missing_hotkey_title"),
                i18n.tr("missing_hotkey_message"),
            )
            return
        action_type = self.cb_action.currentData()
        if action_type == "key" and not self.key_edit.vk:
            QMessageBox.warning(
                self,
                i18n.tr("missing_key_title"),
                i18n.tr("missing_key_message"),
            )
            return
        if action_type == "text" and not self.text_edit.toPlainText():
            QMessageBox.warning(
                self,
                i18n.tr("missing_text_title"),
                i18n.tr("missing_text_message"),
            )
            return
        self.accept()

    def result_mapping(self) -> Mapping:
        mapping = Mapping(
            id=self._mapping.id,
            enabled=self._mapping.enabled,
            name=self.ed_name.text().strip(),
            hotkey_mods=self.hotkey_edit.mods,
            hotkey_vk=self.hotkey_edit.vk,
            action_type=self.cb_action.currentData(),
            key_mods=self.key_edit.mods,
            key_vk=self.key_edit.vk,
            text=self.text_edit.toPlainText(),
            mouse_button=self.cb_mouse.currentData(),
            mouse_double=self.chk_double.isChecked(),
            mouse_x=self.spin_x.value(),
            mouse_y=self.spin_y.value(),
            send_override=self.cb_send.currentData(),
        )
        if not mapping.name:
            mapping.name = mapping.action_summary()
        return mapping


class MainWindow(QMainWindow):
    def __init__(self, config: AppConfig, config_file: Path, load_message: str = ""):
        super().__init__()
        self.cfg = config
        self.config_file = config_file
        self.log_file = config_file.with_name("WinKeyInjector.log")
        self._updating_table = False
        self._updating_profiles = False
        self._paused = False
        self._quitting = False
        self._sending = False
        self._cd_timer = None
        self._hotkey_lookup: dict[str, tuple[Profile, Mapping]] = {}

        if not self.cfg.profiles:
            self.cfg.profiles.append(Profile(name=i18n.tr("default_profile_name")))
        self.current_profile_id = self.cfg.profiles[0].id

        self.setWindowTitle(i18n.tr("app_title"))
        self.resize(1120, 760)

        self.sender = Sender(lambda: self.cfg, self.log)
        self.hotkeys = HotkeyManager(lambda: int(self.winId()), self)
        self.hotkeys.triggered.connect(self._on_hotkey)

        self._build_ui()
        self._init_tray()
        self._refresh_profile_list()
        self._load_current_profile()
        self._apply_settings_ui()

        if load_message:
            self.log(load_message)
        self.log(i18n.tr("log_config_file", path=self.config_file))
        if not winapi.is_admin():
            self.log(i18n.tr("log_non_admin"))

        QTimer.singleShot(0, self.reload_hotkeys)

    def _profile_by_id(self, profile_id: str) -> Profile | None:
        for profile in self.cfg.profiles:
            if profile.id == profile_id:
                return profile
        return None

    def _profile(self) -> Profile:
        return self._profile_by_id(self.current_profile_id) or self.cfg.profiles[0]

    # -------------------------------------------------------- 界面搭建

    def _build_ui(self) -> None:
        central = QWidget()
        root = QHBoxLayout(central)
        root.setContentsMargins(0, 0, 0, 0)

        splitter = QSplitter(Qt.Horizontal)

        left = QWidget()
        left_layout = QVBoxLayout(left)
        left_layout.setContentsMargins(0, 0, 0, 0)

        profile_group = QGroupBox(i18n.tr("profiles_group"))
        profile_layout = QVBoxLayout(profile_group)
        self.profile_list = QListWidget()
        self.profile_list.setSelectionMode(QAbstractItemView.SingleSelection)
        self.profile_list.setAlternatingRowColors(True)
        profile_layout.addWidget(self.profile_list)

        profile_buttons = QGridLayout()
        self.btn_profile_new = QPushButton(i18n.tr("profile_new"))
        self.btn_profile_copy = QPushButton(i18n.tr("profile_copy"))
        self.btn_profile_rename = QPushButton(i18n.tr("profile_rename"))
        self.btn_profile_delete = QPushButton(i18n.tr("profile_delete"))
        profile_buttons.addWidget(self.btn_profile_new, 0, 0)
        profile_buttons.addWidget(self.btn_profile_copy, 0, 1)
        profile_buttons.addWidget(self.btn_profile_rename, 1, 0)
        profile_buttons.addWidget(self.btn_profile_delete, 1, 1)
        profile_layout.addLayout(profile_buttons)
        left_layout.addWidget(profile_group, 1)

        settings_group = QGroupBox(i18n.tr("settings_group"))
        settings_layout = QVBoxLayout(settings_group)
        self.chk_auto_elevate = QCheckBox(i18n.tr("auto_elevate"))
        self.chk_start_hidden = QCheckBox(i18n.tr("start_hidden"))
        self.chk_auto_start = QCheckBox(i18n.tr("auto_start"))
        settings_layout.addWidget(self.chk_auto_elevate)
        settings_layout.addWidget(self.chk_start_hidden)
        settings_layout.addWidget(self.chk_auto_start)

        auto_start_hint = QLabel(i18n.tr("auto_start_hint"))
        auto_start_hint.setWordWrap(True)
        auto_start_hint.setStyleSheet("color: #666;")
        settings_layout.addWidget(auto_start_hint)

        settings_layout.addWidget(QLabel(i18n.tr("language_label")))
        self.cb_language = QComboBox()
        for key, label in i18n.LANGUAGE_OPTIONS:
            self.cb_language.addItem(label, key)
        settings_layout.addWidget(self.cb_language)

        language_hint = QLabel(i18n.tr("language_hint"))
        language_hint.setWordWrap(True)
        language_hint.setStyleSheet("color: #666;")
        settings_layout.addWidget(language_hint)

        settings_hint = QLabel(i18n.tr("close_hint"))
        settings_hint.setWordWrap(True)
        settings_hint.setStyleSheet("color: #666;")
        settings_layout.addWidget(settings_hint)
        left_layout.addWidget(settings_group)

        right = QWidget()
        layout = QVBoxLayout(right)
        layout.setContentsMargins(0, 0, 0, 0)

        target_group = QGroupBox(i18n.tr("target_group"))
        grid = QGridLayout(target_group)
        self.ed_process = QLineEdit()
        self.ed_process.setPlaceholderText(i18n.tr("process_placeholder"))
        self.ed_class = QLineEdit()
        self.ed_class.setPlaceholderText(i18n.tr("class_placeholder"))
        self.cb_title_mode = QComboBox()
        for key, label_key in TITLE_MODES:
            self.cb_title_mode.addItem(i18n.tr(label_key), key)
        self.ed_title = QLineEdit()
        self.ed_title.setPlaceholderText(i18n.tr("title_placeholder"))
        self.btn_capture = QPushButton(i18n.tr("capture_window"))
        self.btn_pick = QPushButton(i18n.tr("pick_window"))
        self.btn_locate = QPushButton(i18n.tr("locate_target"))
        self.lbl_countdown = QLabel("")
        self.lbl_target = QLabel(i18n.tr("target_unbound"))
        self.lbl_target.setWordWrap(True)

        grid.addWidget(QLabel(i18n.tr("process_label")), 0, 0)
        grid.addWidget(self.ed_process, 0, 1)
        grid.addWidget(QLabel(i18n.tr("class_label")), 0, 2)
        grid.addWidget(self.ed_class, 0, 3)
        grid.addWidget(QLabel(i18n.tr("title_mode_label")), 1, 0)
        grid.addWidget(self.cb_title_mode, 1, 1)
        grid.addWidget(QLabel(i18n.tr("title_label")), 1, 2)
        grid.addWidget(self.ed_title, 1, 3)
        grid.addWidget(self.btn_capture, 2, 0)
        grid.addWidget(self.btn_pick, 2, 1)
        grid.addWidget(self.btn_locate, 2, 2)
        grid.addWidget(self.lbl_countdown, 2, 3)
        grid.addWidget(self.lbl_target, 3, 0, 1, 4)
        layout.addWidget(target_group)

        send_group = QGroupBox(i18n.tr("send_group"))
        send_layout = QVBoxLayout(send_group)
        self.rb_post = QRadioButton(i18n.tr("send_post"))
        self.rb_input = QRadioButton(i18n.tr("send_input"))
        row = QHBoxLayout()
        self.btn_admin = QPushButton(i18n.tr("restart_admin"))
        row.addWidget(self.btn_admin)
        row.addStretch(1)
        send_layout.addWidget(self.rb_post)
        send_layout.addWidget(self.rb_input)
        send_layout.addLayout(row)
        hint = QLabel(i18n.tr("send_hint"))
        hint.setWordWrap(True)
        hint.setStyleSheet("color: #666;")
        send_layout.addWidget(hint)
        layout.addWidget(send_group)

        mapping_group = QGroupBox(i18n.tr("mappings_group"))
        mapping_layout = QHBoxLayout(mapping_group)
        self.table = QTableWidget(0, 4)
        self.table.setHorizontalHeaderLabels(
            [
                i18n.tr("col_enabled"),
                i18n.tr("col_name"),
                i18n.tr("col_hotkey"),
                i18n.tr("col_action"),
            ]
        )
        header = self.table.horizontalHeader()
        header.setSectionResizeMode(0, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(2, QHeaderView.ResizeToContents)
        header.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.setSelectionBehavior(QAbstractItemView.SelectRows)
        self.table.setSelectionMode(QAbstractItemView.SingleSelection)
        self.table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        self.table.setAlternatingRowColors(True)
        mapping_layout.addWidget(self.table, 1)

        side = QVBoxLayout()
        self.btn_add = QPushButton(i18n.tr("add_mapping"))
        self.btn_edit = QPushButton(i18n.tr("edit_mapping"))
        self.btn_delete = QPushButton(i18n.tr("delete_mapping"))
        self.lbl_hotkeys = QLabel(i18n.tr("hotkeys_none"))
        self.lbl_hotkeys.setWordWrap(True)
        side.addWidget(self.btn_add)
        side.addWidget(self.btn_edit)
        side.addWidget(self.btn_delete)
        side.addSpacing(8)
        side.addWidget(self.lbl_hotkeys)
        side.addStretch(1)
        mapping_layout.addLayout(side)
        layout.addWidget(mapping_group, 1)

        log_group = QGroupBox(i18n.tr("log_group"))
        log_layout = QVBoxLayout(log_group)
        self.log_view = QPlainTextEdit()
        self.log_view.setReadOnly(True)
        self.log_view.setMaximumBlockCount(1000)
        self.log_view.setMinimumHeight(90)
        self.log_view.setMaximumHeight(150)
        self.btn_clear_log = QPushButton(i18n.tr("clear_log"))
        log_buttons = QHBoxLayout()
        log_buttons.addStretch(1)
        log_buttons.addWidget(self.btn_clear_log)
        log_layout.addWidget(self.log_view)
        log_layout.addLayout(log_buttons)
        layout.addWidget(log_group)

        splitter.addWidget(left)
        splitter.addWidget(right)
        splitter.setStretchFactor(0, 0)
        splitter.setStretchFactor(1, 1)
        splitter.setSizes([250, 870])
        root.addWidget(splitter)
        self.setCentralWidget(central)

        self.profile_list.itemChanged.connect(self._on_profile_item_changed)
        self.profile_list.currentItemChanged.connect(self._on_profile_selected)
        self.btn_profile_new.clicked.connect(self._new_profile)
        self.btn_profile_copy.clicked.connect(self._duplicate_profile)
        self.btn_profile_rename.clicked.connect(self._rename_profile)
        self.btn_profile_delete.clicked.connect(self._delete_profile)
        self.chk_auto_elevate.toggled.connect(self._settings_changed)
        self.chk_start_hidden.toggled.connect(self._settings_changed)
        self.chk_auto_start.toggled.connect(self._auto_start_changed)
        self.cb_language.currentIndexChanged.connect(self._language_changed)

        self.ed_process.editingFinished.connect(self._target_changed)
        self.ed_class.editingFinished.connect(self._target_changed)
        self.ed_title.editingFinished.connect(self._target_changed)
        self.cb_title_mode.currentIndexChanged.connect(self._target_changed)
        self.rb_post.toggled.connect(self._send_mode_changed)
        self.btn_capture.clicked.connect(self._capture_window)
        self.btn_pick.clicked.connect(self._pick_window)
        self.btn_locate.clicked.connect(self._locate_target)
        self.btn_admin.clicked.connect(self._restart_as_admin)
        self.btn_add.clicked.connect(self._add_mapping)
        self.btn_edit.clicked.connect(self._edit_mapping)
        self.btn_delete.clicked.connect(self._delete_mapping)
        self.btn_clear_log.clicked.connect(self.log_view.clear)
        self.table.itemChanged.connect(self._on_table_item_changed)
        self.table.itemDoubleClicked.connect(lambda _item: self._edit_mapping())

    def _init_tray(self) -> None:
        icon = make_icon()
        self.setWindowIcon(icon)
        self.tray = QSystemTrayIcon(icon, self)
        self.tray.setToolTip("WinKeyInjector")
        self._tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        if not self._tray_available:
            self.tray.hide()
            return

        menu = QMenu(self)
        action_show = menu.addAction(i18n.tr("tray_show"))
        action_pause = menu.addAction(i18n.tr("tray_pause"))
        action_pause.setCheckable(True)
        menu.addSeparator()
        action_quit = menu.addAction(i18n.tr("tray_quit"))
        self.act_pause = action_pause

        action_show.triggered.connect(self._show_from_tray)
        action_pause.toggled.connect(self._toggle_pause)
        action_quit.triggered.connect(self._quit)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._on_tray_activated)
        self.tray.show()

    # -------------------------------------------------------- 配置 / 界面状态

    def _save_config(self) -> None:
        try:
            save_config(self.cfg, self.config_file)
        except OSError as exc:
            self.log(i18n.tr("log_save_failed", error=exc))

    def _refresh_profile_list(self) -> None:
        self._updating_profiles = True
        self.profile_list.clear()
        for profile in self.cfg.profiles:
            item = QListWidgetItem(profile.name)
            item.setFlags(item.flags() | Qt.ItemIsUserCheckable)
            item.setCheckState(Qt.Checked if profile.enabled else Qt.Unchecked)
            item.setData(Qt.UserRole, profile.id)
            self.profile_list.addItem(item)
        for row in range(self.profile_list.count()):
            item = self.profile_list.item(row)
            if item.data(Qt.UserRole) == self.current_profile_id:
                self.profile_list.setCurrentItem(item)
                break
        self._updating_profiles = False

    def _on_profile_item_changed(self, item: QListWidgetItem) -> None:
        if self._updating_profiles:
            return
        profile = self._profile_by_id(item.data(Qt.UserRole))
        if profile is None:
            return
        profile.enabled = item.checkState() == Qt.Checked
        self._save_config()
        self.reload_hotkeys()
        key = "profile_enabled_status" if profile.enabled else "profile_disabled_status"
        self.statusBar().showMessage(i18n.tr(key, name=profile.name), 3000)

    def _on_profile_selected(self, current: QListWidgetItem, _previous) -> None:
        if self._updating_profiles or current is None:
            return
        new_id = current.data(Qt.UserRole)
        if new_id == self.current_profile_id:
            return
        old = self._profile_by_id(self.current_profile_id)
        if old is not None:
            self._commit_target_fields(old)
        self.current_profile_id = new_id
        self._load_current_profile()

    def _commit_target_fields(self, profile: Profile) -> None:
        profile.target.process = self.ed_process.text().strip()
        profile.target.class_name = self.ed_class.text().strip()
        profile.target.title_mode = self.cb_title_mode.currentData()
        profile.target.title = self.ed_title.text().strip()

    def _load_current_profile(self) -> None:
        self._refresh_target_fields()
        self._apply_send_mode_ui()
        self._refresh_table()
        self._update_target_status()
        self.statusBar().showMessage(
            i18n.tr("current_profile_status", name=self._profile().name), 3000
        )

    def _new_profile(self) -> None:
        profile = self._profile_by_id(self.current_profile_id)
        if profile is not None:
            self._commit_target_fields(profile)
        names = {item.name for item in self.cfg.profiles}
        index = 1
        while i18n.tr("profile_name_pattern", index=index) in names:
            index += 1
        new_profile = Profile(name=i18n.tr("profile_name_pattern", index=index))
        self.cfg.profiles.append(new_profile)
        self.current_profile_id = new_profile.id
        self._save_config()
        self._refresh_profile_list()
        self._load_current_profile()
        self.reload_hotkeys()

    def _duplicate_profile(self) -> None:
        profile = self._profile_by_id(self.current_profile_id)
        if profile is None:
            return
        self._commit_target_fields(profile)
        duplicate = profile.clone()
        duplicate.enabled = False
        self.cfg.profiles.append(duplicate)
        self.current_profile_id = duplicate.id
        self._save_config()
        self._refresh_profile_list()
        self._load_current_profile()
        self.reload_hotkeys()
        self.log(i18n.tr("log_copied_profile"))

    def _rename_profile(self) -> None:
        profile = self._profile_by_id(self.current_profile_id)
        if profile is None:
            return
        name, ok = QInputDialog.getText(
            self,
            i18n.tr("rename_profile_title"),
            i18n.tr("rename_profile_label"),
            text=profile.name,
        )
        if not ok:
            return
        name = name.strip()
        if not name:
            return
        profile.name = name
        self._save_config()
        self._refresh_profile_list()
        self._load_current_profile()

    def _delete_profile(self) -> None:
        if len(self.cfg.profiles) <= 1:
            QMessageBox.information(
                self, i18n.tr("notice"), i18n.tr("keep_one_profile")
            )
            return
        profile = self._profile_by_id(self.current_profile_id)
        if profile is None:
            return
        answer = QMessageBox.question(
            self,
            i18n.tr("delete_profile_title"),
            i18n.tr("delete_profile_message", name=profile.name),
        )
        if answer != QMessageBox.Yes:
            return
        self.cfg.profiles.remove(profile)
        self.current_profile_id = self.cfg.profiles[0].id
        self._save_config()
        self._refresh_profile_list()
        self._load_current_profile()
        self.reload_hotkeys()

    def _apply_settings_ui(self) -> None:
        self.chk_auto_elevate.blockSignals(True)
        self.chk_start_hidden.blockSignals(True)
        self.chk_auto_start.blockSignals(True)
        self.cb_language.blockSignals(True)
        self.chk_auto_elevate.setChecked(self.cfg.settings.auto_elevate)
        self.chk_start_hidden.setChecked(self.cfg.settings.start_hidden)
        self.chk_auto_start.setChecked(autostart.is_enabled())
        index = self.cb_language.findData(self.cfg.settings.language)
        self.cb_language.setCurrentIndex(max(0, index))
        self.chk_auto_elevate.blockSignals(False)
        self.chk_start_hidden.blockSignals(False)
        self.chk_auto_start.blockSignals(False)
        self.cb_language.blockSignals(False)

    def _settings_changed(self) -> None:
        self.cfg.settings.auto_elevate = self.chk_auto_elevate.isChecked()
        self.cfg.settings.start_hidden = self.chk_start_hidden.isChecked()
        self._save_config()

    def _auto_start_changed(self, checked: bool) -> None:
        try:
            if checked:
                autostart.enable()
                self.log(i18n.tr("log_autostart_enabled"))
            else:
                autostart.disable()
                self.log(i18n.tr("log_autostart_disabled"))
        except OSError as exc:
            self.chk_auto_start.blockSignals(True)
            self.chk_auto_start.setChecked(not checked)
            self.chk_auto_start.blockSignals(False)
            QMessageBox.warning(
                self,
                i18n.tr("autostart_failed_title"),
                i18n.tr("autostart_failed_message", error=exc),
            )

    def _language_changed(self) -> None:
        language = self.cb_language.currentData()
        if language not in ("auto", "zh", "en"):
            language = "auto"
        self.cfg.settings.language = language
        self._save_config()
        QMessageBox.information(
            self,
            i18n.tr("language_changed_title"),
            i18n.tr("language_changed_message"),
        )

    def _refresh_target_fields(self) -> None:
        widgets = (self.ed_process, self.ed_class, self.ed_title, self.cb_title_mode)
        for widget in widgets:
            widget.blockSignals(True)
        target = self._profile().target
        self.ed_process.setText(target.process)
        self.ed_class.setText(target.class_name)
        self.ed_title.setText(target.title)
        index = self.cb_title_mode.findData(target.title_mode)
        self.cb_title_mode.setCurrentIndex(max(0, index))
        for widget in widgets:
            widget.blockSignals(False)

    def _apply_send_mode_ui(self) -> None:
        self.rb_post.blockSignals(True)
        self.rb_input.blockSignals(True)
        self.rb_post.setChecked(self._profile().send_mode != "input")
        self.rb_input.setChecked(self._profile().send_mode == "input")
        self.rb_post.blockSignals(False)
        self.rb_input.blockSignals(False)

    def _refresh_table(self) -> None:
        self._updating_table = True
        self.table.setRowCount(0)
        for mapping in self._profile().mappings:
            row = self.table.rowCount()
            self.table.insertRow(row)
            check = QTableWidgetItem()
            check.setFlags(Qt.ItemIsUserCheckable | Qt.ItemIsEnabled | Qt.ItemIsSelectable)
            check.setCheckState(Qt.Checked if mapping.enabled else Qt.Unchecked)
            check.setData(Qt.UserRole, mapping.id)
            self.table.setItem(row, 0, check)
            self.table.setItem(row, 1, QTableWidgetItem(mapping.name or mapping.action_summary()))
            self.table.setItem(
                row, 2, QTableWidgetItem(mapping.hotkey_text() or i18n.tr("not_set"))
            )
            self.table.setItem(row, 3, QTableWidgetItem(mapping.action_summary()))
        self._updating_table = False

    def _update_target_status(self) -> None:
        target = self._profile().target
        if not target.process and not target.class_name and (target.title_mode == "any" or not target.title):
            self.lbl_target.setText(i18n.tr("target_unbound"))
            self.lbl_target.setStyleSheet("color: #b45309;")
            return
        window = resolve_target(target)
        if window:
            self.lbl_target.setText(i18n.tr("target_found", desc=window.describe()))
            self.lbl_target.setStyleSheet("color: #15803d;")
        else:
            self.lbl_target.setText(i18n.tr("target_missing"))
            self.lbl_target.setStyleSheet("color: #b91c1c;")

    def _target_changed(self) -> None:
        profile = self._profile()
        self._commit_target_fields(profile)
        self._save_config()
        self._update_target_status()

    def _send_mode_changed(self) -> None:
        self._profile().send_mode = "post" if self.rb_post.isChecked() else "input"
        self._save_config()

    def _apply_window_info(self, window: winapi.WindowInfo) -> None:
        if window.hwnd == int(self.winId()):
            QMessageBox.warning(
                self,
                i18n.tr("invalid_target_title"),
                i18n.tr("invalid_target_message"),
            )
            return
        same_process = [
            candidate
            for candidate in winapi.enum_top_windows(include_hidden=True)
            if candidate.process.lower() == window.process.lower()
        ]
        # 同一进程只有一个窗口时不必限制标题，避免标题变化导致匹配失败
        title_mode = "contains" if len(same_process) > 1 else "any"
        widgets = (self.ed_process, self.ed_class, self.ed_title, self.cb_title_mode)
        for widget in widgets:
            widget.blockSignals(True)
        self.ed_process.setText(window.process)
        self.ed_class.setText(window.class_name)
        self.ed_title.setText(window.title)
        index = self.cb_title_mode.findData(title_mode)
        self.cb_title_mode.setCurrentIndex(max(0, index))
        for widget in widgets:
            widget.blockSignals(False)
        self._target_changed()
        self.log(i18n.tr("bound_window_log", desc=window.describe()))
        if title_mode == "any":
            self.log(i18n.tr("single_window_rule_log"))
        else:
            self.log(i18n.tr("multi_window_rule_log", count=len(same_process)))
        if window.is_minimized:
            self.log(i18n.tr("minimized_hint_log"))

    # -------------------------------------------------------- 目标窗口操作

    def _capture_window(self) -> None:
        start_countdown(
            self,
            self.lbl_countdown,
            3,
            i18n.tr("countdown_capture"),
            self._finish_capture_window,
        )

    def _finish_capture_window(self) -> None:
        screen_x, screen_y = winapi.cursor_pos()
        hwnd = winapi.window_from_point(screen_x, screen_y)
        if not hwnd:
            QMessageBox.warning(
                self,
                i18n.tr("capture_failed_title"),
                i18n.tr("capture_no_window"),
            )
            return
        hwnd = winapi.root_window(hwnd)
        if hwnd == int(self.winId()):
            QMessageBox.warning(
                self,
                i18n.tr("capture_failed_title"),
                i18n.tr("capture_self"),
            )
            return
        window = winapi.WindowInfo(
            hwnd,
            winapi.get_window_title(hwnd),
            winapi.get_class_name(hwnd),
            winapi.get_window_pid(hwnd),
        )
        if window.class_name == "Shell_TrayWnd":
            QMessageBox.warning(
                self,
                i18n.tr("capture_failed_title"),
                i18n.tr("capture_tray"),
            )
            return
        self._apply_window_info(window)

    def _pick_window(self) -> None:
        dialog = WindowPickerDialog(self)
        if dialog.exec() == QDialog.Accepted and dialog.chosen:
            self._apply_window_info(dialog.chosen)

    def _locate_target(self) -> None:
        target = self._profile().target
        if (
            not target.process
            and not target.class_name
            and (target.title_mode == "any" or not target.title)
        ):
            QMessageBox.information(
                self,
                i18n.tr("no_target_title"),
                i18n.tr("no_target_message"),
            )
            return
        window = resolve_target(target)
        if window is None:
            self.log(i18n.tr("locate_failed_log", desc=target.describe()))
            QMessageBox.warning(
                self,
                i18n.tr("locate_failed_title"),
                i18n.tr("locate_failed_message"),
            )
            self._update_target_status()
            return
        winapi.flash_window(window.hwnd)
        self.log(i18n.tr("locate_ok_log", desc=window.describe()))
        self._update_target_status()

    def _restart_as_admin(self) -> None:
        if winapi.is_admin():
            QMessageBox.information(
                self,
                i18n.tr("already_admin_title"),
                i18n.tr("already_admin_message"),
            )
            return
        if not getattr(sys, "frozen", False):
            target = str(Path(sys.argv[0]).resolve())
            params = f'"{target}"'
            executable = sys.executable
        else:
            params = ""
            executable = sys.executable
        if winapi.shell_execute_runas(executable, params):
            self._quit()
        else:
            QMessageBox.warning(
                self,
                i18n.tr("restart_failed_title"),
                i18n.tr("restart_failed_message"),
            )

    # -------------------------------------------------------- 映射管理 / 热键

    def _find_mapping(self, mapping_id: str) -> Mapping | None:
        for mapping in self._profile().mappings:
            if mapping.id == mapping_id:
                return mapping
        return None

    def _selected_mapping(self) -> Mapping | None:
        row = self.table.currentRow()
        if row < 0:
            QMessageBox.information(
                self, i18n.tr("notice"), i18n.tr("select_mapping_hint")
            )
            return None
        item = self.table.item(row, 0)
        if item is None:
            return None
        return self._find_mapping(item.data(Qt.UserRole))

    def _add_mapping(self) -> None:
        profile = self._profile()
        dialog = MappingDialog(None, TargetSpec.from_dict(profile.target.to_dict()), self)
        if dialog.exec() != QDialog.Accepted:
            return
        profile.mappings.append(dialog.result_mapping())
        self._save_config()
        self._refresh_table()
        self.reload_hotkeys()

    def _edit_mapping(self) -> None:
        mapping = self._selected_mapping()
        if mapping is None:
            return
        profile = self._profile()
        dialog = MappingDialog(mapping, TargetSpec.from_dict(profile.target.to_dict()), self)
        if dialog.exec() != QDialog.Accepted:
            return
        updated = dialog.result_mapping()
        index = profile.mappings.index(mapping)
        profile.mappings[index] = updated
        self._save_config()
        self._refresh_table()
        self.reload_hotkeys()

    def _delete_mapping(self) -> None:
        mapping = self._selected_mapping()
        if mapping is None:
            return
        answer = QMessageBox.question(
            self,
            i18n.tr("delete_mapping_title"),
            i18n.tr(
                "delete_mapping_message",
                name=mapping.name or mapping.action_summary(),
            ),
        )
        if answer != QMessageBox.Yes:
            return
        self._profile().mappings.remove(mapping)
        self._save_config()
        self._refresh_table()
        self.reload_hotkeys()

    def _on_table_item_changed(self, item: QTableWidgetItem) -> None:
        if self._updating_table or item.column() != 0:
            return
        mapping = self._find_mapping(item.data(Qt.UserRole))
        if mapping is None:
            return
        mapping.enabled = item.checkState() == Qt.Checked
        self._save_config()
        self.reload_hotkeys()

    def reload_hotkeys(self) -> None:
        self._hotkey_lookup = {}
        if self._paused:
            self.hotkeys.apply([])
            self.lbl_hotkeys.setText(i18n.tr("hotkeys_paused"))
            return
        entries = []
        for profile in self.cfg.profiles:
            if not profile.enabled:
                continue
            for mapping in profile.mappings:
                if mapping.enabled and mapping.hotkey_vk:
                    entries.append((mapping.id, mapping.hotkey_mods, mapping.hotkey_vk))
                    self._hotkey_lookup[mapping.id] = (profile, mapping)
        errors = self.hotkeys.apply(entries)
        if errors:
            names = {
                mapping_id: f"{profile.name} / {mapping.name or mapping.action_summary()}"
                for mapping_id, (profile, mapping) in self._hotkey_lookup.items()
            }
            separator = i18n.tr("detail_separator")
            colon = i18n.tr("detail_colon")
            details = separator.join(
                f"{names.get(mid, mid)}{colon}{reason}" for mid, reason in errors
            )
            self.lbl_hotkeys.setText(
                i18n.tr(
                    "hotkeys_partial",
                    ok=len(entries) - len(errors),
                    total=len(entries),
                )
            )
            self.log(i18n.tr("hotkey_register_failed", details=details))
        else:
            enabled_profiles = sum(1 for profile in self.cfg.profiles if profile.enabled)
            self.lbl_hotkeys.setText(
                i18n.tr(
                    "hotkeys_registered",
                    count=len(entries),
                    profiles=enabled_profiles,
                )
            )

    def _on_hotkey(self, mapping_id: str) -> None:
        QTimer.singleShot(0, lambda: self._run_mapping(mapping_id))

    def _run_mapping(self, mapping_id: str) -> None:
        found = self._hotkey_lookup.get(mapping_id)
        if found is None or self._sending:
            return
        profile, mapping = found
        if not profile.enabled or not mapping.enabled:
            return
        self._sending = True
        try:
            self.sender.run(profile, mapping)
        finally:
            self._sending = False

    # -------------------------------------------------------- 托盘 / 日志

    def _show_from_tray(self) -> None:
        self.showNormal()
        self.raise_()
        self.activateWindow()

    def _on_tray_activated(self, reason) -> None:
        if reason in (QSystemTrayIcon.Trigger, QSystemTrayIcon.DoubleClick):
            self._show_from_tray()

    def _toggle_pause(self, paused: bool) -> None:
        self._paused = paused
        if hasattr(self, "act_pause") and self.act_pause.isChecked() != paused:
            self.act_pause.blockSignals(True)
            self.act_pause.setChecked(paused)
            self.act_pause.blockSignals(False)
        self.reload_hotkeys()
        self.log(i18n.tr("log_paused" if paused else "log_resumed"))

    def _quit(self) -> None:
        self._quitting = True
        self._save_config()
        self.hotkeys.clear()
        self.tray.hide()
        QApplication.quit()

    def closeEvent(self, event) -> None:
        if self._quitting:
            event.accept()
            return
        if self._tray_available:
            event.ignore()
            self.hide()
        else:
            self._save_config()
            self.hotkeys.clear()
            event.accept()
            QApplication.quit()

    def log(self, message: str) -> None:
        stamp = time.strftime("%H:%M:%S")
        self.log_view.appendPlainText(f"[{stamp}] {message}")
        try:
            with self.log_file.open("a", encoding="utf-8") as handle:
                handle.write(f"[{time.strftime('%Y-%m-%d %H:%M:%S')}] {message}\n")
        except OSError:
            pass
        scrollbar = self.log_view.verticalScrollBar()
        scrollbar.setValue(scrollbar.maximum())
        self.statusBar().showMessage(message, 5000)
