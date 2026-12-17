"""动作发送引擎：优先后台消息，必要时激活窗口用 SendInput 模拟。"""
from __future__ import annotations

import ctypes
import time
from typing import Callable

from . import i18n, winapi
from .config import AppConfig, Mapping, Profile
from .matcher import resolve_target

_MOUSE_POST = {
    "left": (winapi.WM_LBUTTONDOWN, winapi.WM_LBUTTONUP, winapi.WM_LBUTTONDBLCLK, winapi.MK_LBUTTON),
    "right": (winapi.WM_RBUTTONDOWN, winapi.WM_RBUTTONUP, winapi.WM_RBUTTONDBLCLK, winapi.MK_RBUTTON),
    "middle": (winapi.WM_MBUTTONDOWN, winapi.WM_MBUTTONUP, winapi.WM_MBUTTONDBLCLK, winapi.MK_MBUTTON),
}

_MOUSE_INPUT = {
    "left": (winapi.MOUSEEVENTF_LEFTDOWN, winapi.MOUSEEVENTF_LEFTUP),
    "right": (winapi.MOUSEEVENTF_RIGHTDOWN, winapi.MOUSEEVENTF_RIGHTUP),
    "middle": (winapi.MOUSEEVENTF_MIDDLEDOWN, winapi.MOUSEEVENTF_MIDDLEUP),
}


class Sender:
    def __init__(self, get_config: Callable[[], AppConfig], log: Callable[[str], None]):
        self._get_config = get_config
        self._log = log

    def run(self, profile: Profile, mapping: Mapping) -> bool:
        cfg = self._get_config()
        winapi.release_hotkey_chord(mapping.hotkey_vk)
        window = resolve_target(profile.target)
        if not window:
            self._log(
                i18n.tr(
                    "log_target_not_found",
                    profile=profile.name,
                    target=profile.target.describe(),
                )
            )
            return False
        mode = profile.send_mode if mapping.send_override == "global" else mapping.send_override
        if (
            mode == "input"
            and mapping.action_type == "key"
            and mapping.key_vk == mapping.hotkey_vk
            and mapping.key_mods == mapping.hotkey_mods
        ):
            self._log(i18n.tr("log_same_key_skipped"))
            return False
        try:
            if mode == "input":
                self._send_input(window, mapping, cfg)
            else:
                self._send_post(window, mapping, cfg)
        except Exception as exc:  # 输入类操作失败不应中断程序
            self._log(
                i18n.tr(
                    "log_send_failed",
                    profile=profile.name,
                    mapping=mapping.name or mapping.action_summary(),
                    error=exc,
                )
            )
            return False
        label = mapping.name or mapping.action_summary()
        way = i18n.tr("way_input" if mode == "input" else "way_post")
        self._log(
            i18n.tr(
                "log_sent",
                way=way,
                profile=profile.name,
                mapping=label,
                process=window.process,
                title=window.title or i18n.tr("untitled"),
            )
        )
        return True

    # -------------------------------------------------------- 后台消息

    def _send_post(self, window: winapi.WindowInfo, mapping: Mapping, cfg: AppConfig) -> None:
        if mapping.action_type == "key":
            self._post_key(window.hwnd, mapping.key_mods, mapping.key_vk, cfg)
        elif mapping.action_type == "text":
            self._post_text(window.hwnd, mapping.text, cfg)
        else:
            self._post_click(window.hwnd, mapping, cfg)

    def _post(self, hwnd: int, msg: int, wparam: int, lparam: int) -> None:
        if not winapi.post_message(hwnd, msg, wparam, lparam):
            self._log(
                i18n.tr(
                    "log_post_failed",
                    msg=msg,
                    hwnd=hwnd,
                    error=ctypes.get_last_error(),
                )
            )

    def _sleep(self, seconds: float) -> None:
        if seconds > 0:
            time.sleep(seconds)

    def _post_key(self, hwnd: int, mods: int, vk: int, cfg: AppConfig) -> None:
        if not vk:
            raise ValueError(i18n.tr("error_no_key"))
        target = winapi.input_target(hwnd)
        alt = bool(mods & winapi.MOD_ALT)
        mod_vks = winapi.modifier_vks(mods)
        interval = cfg.interval_ms / 1000
        for mod_vk in mod_vks:
            msg = winapi.WM_SYSKEYDOWN if mod_vk == winapi.VK_MENU else winapi.WM_KEYDOWN
            self._post(target, msg, mod_vk, winapi.make_key_lparam(mod_vk))
            self._sleep(interval)
        extended = winapi.is_extended_vk(vk)
        down_msg = winapi.WM_SYSKEYDOWN if alt else winapi.WM_KEYDOWN
        up_msg = winapi.WM_SYSKEYUP if alt else winapi.WM_KEYUP
        self._post(target, down_msg, vk, winapi.make_key_lparam(vk, False, extended))
        self._sleep(cfg.key_hold_ms / 1000)
        self._post(target, up_msg, vk, winapi.make_key_lparam(vk, True, extended))
        for mod_vk in reversed(mod_vks):
            self._sleep(interval)
            msg = winapi.WM_SYSKEYUP if mod_vk == winapi.VK_MENU else winapi.WM_KEYUP
            self._post(target, msg, mod_vk, winapi.make_key_lparam(mod_vk, True))

    def _post_text(self, hwnd: int, text: str, cfg: AppConfig) -> None:
        if not text:
            raise ValueError(i18n.tr("error_empty_text"))
        target = winapi.input_target(hwnd)
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        for ch in text:
            if ch == "\n":
                self._post(target, winapi.WM_CHAR, 13, 1)
                self._sleep(cfg.interval_ms / 1000)
                continue
            if ch == "\t":
                self._post(target, winapi.WM_CHAR, 9, 1)
                self._sleep(cfg.interval_ms / 1000)
                continue
            data = ch.encode("utf-16-le")
            for index in range(0, len(data), 2):
                unit = int.from_bytes(data[index : index + 2], "little")
                self._post(target, winapi.WM_CHAR, unit, 1)
                self._sleep(cfg.interval_ms / 1000)

    def _post_click(self, hwnd: int, mapping: Mapping, cfg: AppConfig) -> None:
        x, y = mapping.mouse_x, mapping.mouse_y
        # 最小化或隐藏时客户区尺寸不可靠，直接使用捕获时的原始坐标
        if winapi.is_window_visible(hwnd) and not winapi.is_iconic(hwnd):
            left, top, right, bottom = winapi.client_rect(hwnd)
            if right > left and bottom > top:
                x = min(max(x, left), right - 1)
                y = min(max(y, top), bottom - 1)
        view = winapi.flutter_view_child(hwnd)
        if view:
            # 隐藏到托盘时 FLUTTERVIEW 本身也不可见，但鼠标事件仍由它处理
            target = view
            cx, cy = winapi.map_point(hwnd, view, x, y)
        else:
            target, cx, cy = winapi.find_deepest_child(hwnd, x, y)
        lparam = winapi.make_mouse_lparam(cx, cy)
        down, up, dbl, flag = _MOUSE_POST.get(mapping.mouse_button, _MOUSE_POST["left"])
        interval = max(cfg.interval_ms / 1000, 0.01)
        self._post(target, winapi.WM_MOUSEMOVE, 0, lparam)
        self._sleep(interval)
        self._post(target, down, flag, lparam)
        self._sleep(interval)
        self._post(target, up, 0, lparam)
        if mapping.mouse_double:
            self._sleep(interval)
            self._post(target, dbl, flag, lparam)
            self._sleep(interval)
            self._post(target, up, 0, lparam)

    # -------------------------------------------------------- 前台模拟

    def _send_input(self, window: winapi.WindowInfo, mapping: Mapping, cfg: AppConfig) -> None:
        previous = int(winapi.user32.GetForegroundWindow() or 0)
        was_visible = window.is_visible
        was_minimized = window.is_minimized
        if not winapi.ensure_foreground(window.hwnd):
            self._log(i18n.tr("log_bring_foreground_failed"))
        try:
            if mapping.action_type == "key":
                self._input_key(mapping, cfg)
            elif mapping.action_type == "text":
                self._input_text(mapping.text, cfg)
            else:
                self._input_click(window.hwnd, mapping, cfg)
            self._sleep(0.2)
        finally:
            restored = True
            if previous and previous != window.hwnd:
                restored = winapi.restore_foreground(previous)
                if not restored:
                    self._log(i18n.tr("log_restore_failed"))
            if restored:
                winapi.restore_window_state(window.hwnd, was_visible, was_minimized)

    def _input_key(self, mapping: Mapping, cfg: AppConfig) -> None:
        if not mapping.key_vk:
            raise ValueError(i18n.tr("error_no_key"))
        mod_vks = winapi.modifier_vks(mapping.key_mods)
        interval = cfg.interval_ms / 1000
        for mod_vk in mod_vks:
            winapi.send_key_input(mod_vk, False, False)
            self._sleep(interval)
        extended = winapi.is_extended_vk(mapping.key_vk)
        winapi.send_key_input(mapping.key_vk, False, extended)
        self._sleep(cfg.key_hold_ms / 1000)
        winapi.send_key_input(mapping.key_vk, True, extended)
        for mod_vk in reversed(mod_vks):
            self._sleep(interval)
            winapi.send_key_input(mod_vk, True, False)

    def _input_text(self, text: str, cfg: AppConfig) -> None:
        if not text:
            raise ValueError(i18n.tr("error_empty_text"))
        text = text.replace("\r\n", "\n").replace("\r", "\n")
        for ch in text:
            if ch == "\n":
                winapi.send_key_input(0x0D, False, False)
                self._sleep(cfg.key_hold_ms / 1000)
                winapi.send_key_input(0x0D, True, False)
                continue
            data = ch.encode("utf-16-le")
            for index in range(0, len(data), 2):
                unit = int.from_bytes(data[index : index + 2], "little")
                winapi.send_unicode_input(unit, False)
                winapi.send_unicode_input(unit, True)
            self._sleep(max(cfg.interval_ms / 1000, 0.005))

    def _input_click(self, hwnd: int, mapping: Mapping, cfg: AppConfig) -> None:
        screen_x, screen_y = winapi.client_to_screen(hwnd, mapping.mouse_x, mapping.mouse_y)
        winapi.user32.SetCursorPos(int(screen_x), int(screen_y))
        self._sleep(0.02)
        down_flag, up_flag = _MOUSE_INPUT.get(mapping.mouse_button, _MOUSE_INPUT["left"])
        clicks = 2 if mapping.mouse_double else 1
        for _ in range(clicks):
            winapi.send_mouse_input(down_flag)
            self._sleep(0.01)
            winapi.send_mouse_input(up_flag)
            if clicks == 2:
                self._sleep(0.05)
