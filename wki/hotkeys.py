"""全局热键：RegisterHotKey + Qt 原生事件过滤器。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

from PySide6.QtCore import QAbstractNativeEventFilter, QObject, Signal
from PySide6.QtWidgets import QApplication

from . import i18n, winapi

WM_HOTKEY = 0x0312
MOD_NOREPEAT = 0x4000

_HOTKEY_ID_BASE = 0xB000


class _HotkeyFilter(QAbstractNativeEventFilter):
    def __init__(self, manager: "HotkeyManager"):
        super().__init__()
        self._manager = manager

    def nativeEventFilter(self, eventType, message):
        try:
            name = eventType if isinstance(eventType, str) else bytes(eventType).decode("ascii", "ignore")
            if "windows_generic_MSG" in name:
                msg = wintypes.MSG.from_address(int(message))
                if msg.message == WM_HOTKEY:
                    self._manager._dispatch(int(msg.wParam), int(msg.time))
                    return True
        except Exception:
            pass
        return False


class HotkeyManager(QObject):
    triggered = Signal(str)  # 映射 id

    def __init__(self, hwnd_provider, parent=None):
        super().__init__(parent)
        self._hwnd_provider = hwnd_provider
        self._registered: dict[int, str] = {}
        self._hwnd = 0
        self._last_seen: tuple[int, int] = (0, 0)
        self._filter = _HotkeyFilter(self)
        app = QApplication.instance()
        if app is not None:
            app.installNativeEventFilter(self._filter)

    def _current_hwnd(self) -> int:
        try:
            return int(self._hwnd_provider() or 0)
        except Exception:
            return 0

    def apply(self, entries: list[tuple[str, int, int]]) -> list[tuple[str, str]]:
        """注册 [(映射id, 修饰键, 虚拟键)]，返回 [(映射id, 失败原因)]。"""
        self.clear()
        hwnd = self._current_hwnd()
        self._hwnd = hwnd
        handle = wintypes.HWND(hwnd) if hwnd else None
        errors: list[tuple[str, str]] = []
        seen: set[tuple[int, int]] = set()
        for index, (mapping_id, mods, vk) in enumerate(entries):
            if not vk:
                continue
            combo = (mods, vk)
            if combo in seen:
                errors.append((mapping_id, i18n.tr("hotkey_duplicate")))
                continue
            seen.add(combo)
            hotkey_id = _HOTKEY_ID_BASE + index
            ok = winapi.user32.RegisterHotKey(handle, hotkey_id, mods | MOD_NOREPEAT, vk)
            if ok:
                self._registered[hotkey_id] = mapping_id
            else:
                code = ctypes.get_last_error()
                hint = (
                    i18n.tr("hotkey_in_use")
                    if code == 1409
                    else i18n.tr("hotkey_error_code", code=code)
                )
                errors.append(
                    (mapping_id, i18n.tr("hotkey_register_failed_reason", hint=hint))
                )
        return errors

    def clear(self) -> None:
        hwnd = self._hwnd or self._current_hwnd()
        handle = wintypes.HWND(hwnd) if hwnd else None
        for hotkey_id in list(self._registered):
            winapi.user32.UnregisterHotKey(handle, hotkey_id)
        self._registered.clear()

    def _dispatch(self, hotkey_id: int, msg_time: int) -> None:
        # Qt 可能把同一条 WM_HOTKEY 交给原生过滤器两次，按 (id, time) 去重
        signature = (hotkey_id, msg_time)
        if signature == self._last_seen:
            return
        self._last_seen = signature
        mapping_id = self._registered.get(hotkey_id)
        if mapping_id:
            self.triggered.emit(mapping_id)
