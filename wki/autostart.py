"""开机自启动：写入当前用户 Run 项，并同步 Windows「启动应用」面板。"""
from __future__ import annotations

import sys
import winreg
from pathlib import Path

APP_NAME = "WinKeyInjector"
RUN_KEY = r"Software\Microsoft\Windows\CurrentVersion\Run"
APPROVED_KEY = r"Software\Microsoft\Windows\CurrentVersion\Explorer\StartupApproved\Run"


def command() -> str:
    """返回开机启动时执行的命令行。"""
    if getattr(sys, "frozen", False):
        return f'"{Path(sys.executable).resolve()}"'
    pythonw = Path(sys.executable).with_name("pythonw.exe")
    launcher = pythonw if pythonw.exists() else Path(sys.executable)
    script = Path(__file__).resolve().parent.parent / "main.py"
    return f'"{launcher}" "{script}"'


def _query(value_name: str, key_path: str):
    try:
        with winreg.OpenKey(winreg.HKEY_CURRENT_USER, key_path) as key:
            return winreg.QueryValueEx(key, value_name)[0]
    except OSError:
        return None


def _delete(value_name: str, key_path: str) -> None:
    try:
        with winreg.OpenKey(
            winreg.HKEY_CURRENT_USER, key_path, 0, winreg.KEY_SET_VALUE
        ) as key:
            winreg.DeleteValue(key, value_name)
    except OSError:
        pass


def is_registered() -> bool:
    return _query(APP_NAME, RUN_KEY) is not None


def is_enabled() -> bool:
    """已登记且没有在 Windows 启动面板里被禁用。"""
    if not is_registered():
        return False
    approved = _query(APP_NAME, APPROVED_KEY)
    if isinstance(approved, bytes) and approved and approved[0] & 0x01:
        return False
    return True


def enable() -> None:
    with winreg.CreateKeyEx(
        winreg.HKEY_CURRENT_USER, RUN_KEY, 0, winreg.KEY_SET_VALUE
    ) as key:
        winreg.SetValueEx(key, APP_NAME, 0, winreg.REG_SZ, command())
    # 清掉启动面板里可能残留的「已禁用」状态，确保重新登记后能自启动
    _delete(APP_NAME, APPROVED_KEY)


def disable() -> None:
    _delete(APP_NAME, RUN_KEY)
    _delete(APP_NAME, APPROVED_KEY)
