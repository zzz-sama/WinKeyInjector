"""Win32 API 封装（纯 ctypes，无第三方依赖）。"""
from __future__ import annotations

import ctypes
import os
import time
from ctypes import wintypes
from dataclasses import dataclass

from . import i18n

user32 = ctypes.WinDLL("user32", use_last_error=True)
kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
shell32 = ctypes.WinDLL("shell32", use_last_error=True)

# ---------------------------------------------------------------- 常量

WM_KEYDOWN = 0x0100
WM_KEYUP = 0x0101
WM_CHAR = 0x0102
WM_SYSKEYDOWN = 0x0104
WM_SYSKEYUP = 0x0105
WM_MOUSEMOVE = 0x0200
WM_LBUTTONDOWN = 0x0201
WM_LBUTTONUP = 0x0202
WM_LBUTTONDBLCLK = 0x0203
WM_RBUTTONDOWN = 0x0204
WM_RBUTTONUP = 0x0205
WM_RBUTTONDBLCLK = 0x0206
WM_MBUTTONDOWN = 0x0207
WM_MBUTTONUP = 0x0208
WM_MBUTTONDBLCLK = 0x0209

MK_LBUTTON = 0x0001
MK_RBUTTON = 0x0002
MK_MBUTTON = 0x0010

GWL_EXSTYLE = -20
WS_EX_TOOLWINDOW = 0x00000080
WS_EX_APPWINDOW = 0x00040000

GW_OWNER = 4
GW_CHILD = 5
GW_HWNDNEXT = 2
GA_ROOT = 2

SW_RESTORE = 9
SW_SHOW = 5
ASFW_ANY = -1

MOD_ALT = 0x0001
MOD_CONTROL = 0x0002
MOD_SHIFT = 0x0004
MOD_WIN = 0x0008

VK_SHIFT = 0x10
VK_CONTROL = 0x11
VK_MENU = 0x12
VK_LWIN = 0x5B
VK_RWIN = 0x5C

KEYEVENTF_EXTENDEDKEY = 0x0001
KEYEVENTF_KEYUP = 0x0002
KEYEVENTF_UNICODE = 0x0004
KEYEVENTF_SCANCODE = 0x0008

MOUSEEVENTF_LEFTDOWN = 0x0002
MOUSEEVENTF_LEFTUP = 0x0004
MOUSEEVENTF_RIGHTDOWN = 0x0008
MOUSEEVENTF_RIGHTUP = 0x0010
MOUSEEVENTF_MIDDLEDOWN = 0x0020
MOUSEEVENTF_MIDDLEUP = 0x0040

FLASHW_ALL = 0x00000003
FLASHW_TIMERNOFG = 0x0000000C

INPUT_MOUSE = 0
INPUT_KEYBOARD = 1

# ---------------------------------------------------------------- 结构体


class GUITHREADINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.DWORD),
        ("flags", wintypes.DWORD),
        ("hwndActive", wintypes.HWND),
        ("hwndFocus", wintypes.HWND),
        ("hwndCapture", wintypes.HWND),
        ("hwndMenuOwner", wintypes.HWND),
        ("hwndMoveSize", wintypes.HWND),
        ("hwndCaret", wintypes.HWND),
        ("rcCaret", wintypes.RECT),
    ]


class FLASHWINFO(ctypes.Structure):
    _fields_ = [
        ("cbSize", wintypes.UINT),
        ("hwnd", wintypes.HWND),
        ("dwFlags", wintypes.DWORD),
        ("uCount", wintypes.UINT),
        ("dwTimeout", wintypes.DWORD),
    ]


ULONG_PTR = ctypes.c_size_t


class MOUSEINPUT(ctypes.Structure):
    _fields_ = [
        ("dx", wintypes.LONG),
        ("dy", wintypes.LONG),
        ("mouseData", wintypes.DWORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class KEYBDINPUT(ctypes.Structure):
    _fields_ = [
        ("wVk", wintypes.WORD),
        ("wScan", wintypes.WORD),
        ("dwFlags", wintypes.DWORD),
        ("time", wintypes.DWORD),
        ("dwExtraInfo", ULONG_PTR),
    ]


class HARDWAREINPUT(ctypes.Structure):
    _fields_ = [
        ("uMsg", wintypes.DWORD),
        ("wParamL", wintypes.WORD),
        ("wParamH", wintypes.WORD),
    ]


class _INPUTUNION(ctypes.Union):
    _fields_ = [("mi", MOUSEINPUT), ("ki", KEYBDINPUT), ("hi", HARDWAREINPUT)]


class INPUT(ctypes.Structure):
    _anonymous_ = ("u",)
    _fields_ = [("type", wintypes.DWORD), ("u", _INPUTUNION)]


# ---------------------------------------------------------------- 函数签名

WNDENUMPROC = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HWND, wintypes.LPARAM)

user32.EnumWindows.argtypes = [WNDENUMPROC, wintypes.LPARAM]
user32.EnumWindows.restype = wintypes.BOOL
user32.IsWindow.argtypes = [wintypes.HWND]
user32.IsWindow.restype = wintypes.BOOL
user32.IsWindowVisible.argtypes = [wintypes.HWND]
user32.IsWindowVisible.restype = wintypes.BOOL
user32.IsIconic.argtypes = [wintypes.HWND]
user32.IsIconic.restype = wintypes.BOOL
user32.IsChild.argtypes = [wintypes.HWND, wintypes.HWND]
user32.IsChild.restype = wintypes.BOOL
user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
user32.GetWindowTextLengthW.restype = ctypes.c_int
user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetWindowTextW.restype = ctypes.c_int
user32.GetClassNameW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
user32.GetClassNameW.restype = ctypes.c_int
user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
user32.GetWindowThreadProcessId.restype = wintypes.DWORD
user32.GetWindow.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetWindow.restype = wintypes.HWND
user32.GetParent.argtypes = [wintypes.HWND]
user32.GetParent.restype = wintypes.HWND
user32.IsWindowEnabled.argtypes = [wintypes.HWND]
user32.IsWindowEnabled.restype = wintypes.BOOL
user32.MapWindowPoints.argtypes = [
    wintypes.HWND,
    wintypes.HWND,
    ctypes.POINTER(wintypes.POINT),
    wintypes.UINT,
]
user32.MapWindowPoints.restype = ctypes.c_int
user32.GetAncestor.argtypes = [wintypes.HWND, wintypes.UINT]
user32.GetAncestor.restype = wintypes.HWND
if hasattr(user32, "GetWindowLongPtrW"):
    user32.GetWindowLongPtrW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongPtrW.restype = ctypes.c_ssize_t
    _get_window_long = user32.GetWindowLongPtrW
else:
    user32.GetWindowLongW.argtypes = [wintypes.HWND, ctypes.c_int]
    user32.GetWindowLongW.restype = ctypes.c_long
    _get_window_long = user32.GetWindowLongW
user32.PostMessageW.argtypes = [wintypes.HWND, wintypes.UINT, wintypes.WPARAM, wintypes.LPARAM]
user32.PostMessageW.restype = wintypes.BOOL
user32.MapVirtualKeyW.argtypes = [wintypes.UINT, wintypes.UINT]
user32.MapVirtualKeyW.restype = wintypes.UINT
user32.GetGUIThreadInfo.argtypes = [wintypes.DWORD, ctypes.POINTER(GUITHREADINFO)]
user32.GetGUIThreadInfo.restype = wintypes.BOOL
user32.ScreenToClient.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.ScreenToClient.restype = wintypes.BOOL
user32.ClientToScreen.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.POINT)]
user32.ClientToScreen.restype = wintypes.BOOL
user32.WindowFromPoint.argtypes = [wintypes.POINT]
user32.WindowFromPoint.restype = wintypes.HWND
user32.GetCursorPos.argtypes = [ctypes.POINTER(wintypes.POINT)]
user32.GetCursorPos.restype = wintypes.BOOL
user32.GetAsyncKeyState.argtypes = [ctypes.c_int]
user32.GetAsyncKeyState.restype = ctypes.c_short
user32.SetCursorPos.argtypes = [ctypes.c_int, ctypes.c_int]
user32.SetCursorPos.restype = wintypes.BOOL
user32.GetClientRect.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.RECT)]
user32.GetClientRect.restype = wintypes.BOOL
user32.ShowWindow.argtypes = [wintypes.HWND, ctypes.c_int]
user32.ShowWindow.restype = wintypes.BOOL
user32.SetForegroundWindow.argtypes = [wintypes.HWND]
user32.SetForegroundWindow.restype = wintypes.BOOL
user32.BringWindowToTop.argtypes = [wintypes.HWND]
user32.BringWindowToTop.restype = wintypes.BOOL
user32.GetForegroundWindow.restype = wintypes.HWND
user32.AllowSetForegroundWindow.argtypes = [wintypes.DWORD]
user32.AllowSetForegroundWindow.restype = wintypes.BOOL
user32.AttachThreadInput.argtypes = [wintypes.DWORD, wintypes.DWORD, wintypes.BOOL]
user32.AttachThreadInput.restype = wintypes.BOOL
user32.RegisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int, wintypes.UINT, wintypes.UINT]
user32.RegisterHotKey.restype = wintypes.BOOL
user32.UnregisterHotKey.argtypes = [wintypes.HWND, ctypes.c_int]
user32.UnregisterHotKey.restype = wintypes.BOOL
user32.SendInput.argtypes = [wintypes.UINT, ctypes.POINTER(INPUT), ctypes.c_int]
user32.SendInput.restype = wintypes.UINT
user32.FlashWindowEx.argtypes = [ctypes.POINTER(FLASHWINFO)]
user32.FlashWindowEx.restype = wintypes.BOOL

kernel32.GetCurrentThreadId.restype = wintypes.DWORD
kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
kernel32.OpenProcess.restype = wintypes.HANDLE
kernel32.QueryFullProcessImageNameW.argtypes = [
    wintypes.HANDLE,
    wintypes.DWORD,
    wintypes.LPWSTR,
    ctypes.POINTER(wintypes.DWORD),
]
kernel32.QueryFullProcessImageNameW.restype = wintypes.BOOL
kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
kernel32.CloseHandle.restype = wintypes.BOOL

shell32.IsUserAnAdmin.restype = wintypes.BOOL
shell32.ShellExecuteW.argtypes = [
    wintypes.HWND,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    wintypes.LPCWSTR,
    ctypes.c_int,
]
shell32.ShellExecuteW.restype = wintypes.HINSTANCE


# ---------------------------------------------------------------- 基础查询


def get_window_title(hwnd: int) -> str:
    length = user32.GetWindowTextLengthW(hwnd)
    buf = ctypes.create_unicode_buffer(length + 1)
    user32.GetWindowTextW(hwnd, buf, length + 1)
    return buf.value


def get_class_name(hwnd: int) -> str:
    buf = ctypes.create_unicode_buffer(256)
    user32.GetClassNameW(hwnd, buf, 256)
    return buf.value


def get_window_pid(hwnd: int) -> int:
    pid = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(hwnd, ctypes.byref(pid))
    return int(pid.value)


_process_cache: dict[int, str] = {}


def get_process_name(pid: int) -> str:
    if pid in _process_cache:
        return _process_cache[pid]
    name = ""
    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    handle = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if handle:
        try:
            buf = ctypes.create_unicode_buffer(1024)
            size = wintypes.DWORD(len(buf))
            if kernel32.QueryFullProcessImageNameW(handle, 0, buf, ctypes.byref(size)):
                name = os.path.basename(buf.value)
        finally:
            kernel32.CloseHandle(handle)
    _process_cache[pid] = name
    return name


def get_window_ex_style(hwnd: int) -> int:
    return int(_get_window_long(hwnd, GWL_EXSTYLE)) & 0xFFFFFFFF


@dataclass
class WindowInfo:
    hwnd: int
    title: str
    class_name: str
    pid: int

    @property
    def process(self) -> str:
        return get_process_name(self.pid)

    @property
    def is_minimized(self) -> bool:
        return bool(user32.IsIconic(self.hwnd))

    @property
    def is_visible(self) -> bool:
        return bool(user32.IsWindowVisible(self.hwnd))

    def describe(self) -> str:
        if not self.is_visible:
            state = i18n.tr("hidden")
        elif self.is_minimized:
            state = i18n.tr("minimized")
        else:
            state = i18n.tr("visible")
        return f"{self.process} | {self.title or i18n.tr('untitled')} | {self.class_name} | {state}"


_SKIP_CLASSES = {"Progman", "WorkerW", "Shell_TrayWnd", "Windows.UI.Core.CoreWindow", "GDI+ Hook Window Class", "MSCTFIME UI", "IME"}


def enum_top_windows(include_hidden: bool = False) -> list[WindowInfo]:
    """枚举近似 Alt+Tab 列表的顶层窗口；include_hidden=True 时包含托盘隐藏窗口。"""
    result: list[WindowInfo] = []

    @WNDENUMPROC
    def _callback(hwnd, _lparam):
        try:
            if not include_hidden and not user32.IsWindowVisible(hwnd):
                return True
            ex = get_window_ex_style(hwnd)
            if ex & WS_EX_TOOLWINDOW:
                return True
            if user32.GetWindow(hwnd, GW_OWNER) and not (ex & WS_EX_APPWINDOW):
                return True
            cls = get_class_name(hwnd)
            if cls in _SKIP_CLASSES or cls.startswith("MediaPlayer SMTC window"):
                return True
            result.append(WindowInfo(int(hwnd), get_window_title(hwnd), cls, get_window_pid(hwnd)))
        except Exception:
            pass
        return True

    user32.EnumWindows(_callback, 0)
    return result


def root_window(hwnd: int) -> int:
    root = user32.GetAncestor(hwnd, GA_ROOT)
    return int(root) if root else hwnd


def window_from_point(x: int, y: int) -> int:
    hwnd = user32.WindowFromPoint(wintypes.POINT(int(x), int(y)))
    return int(hwnd) if hwnd else 0


def cursor_pos() -> tuple[int, int]:
    pt = wintypes.POINT()
    user32.GetCursorPos(ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def client_to_screen(hwnd: int, x: int, y: int) -> tuple[int, int]:
    pt = wintypes.POINT(int(x), int(y))
    user32.ClientToScreen(hwnd, ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def screen_to_client(hwnd: int, x: int, y: int) -> tuple[int, int]:
    pt = wintypes.POINT(int(x), int(y))
    user32.ScreenToClient(hwnd, ctypes.byref(pt))
    return int(pt.x), int(pt.y)


def client_rect(hwnd: int) -> tuple[int, int, int, int]:
    rc = wintypes.RECT()
    user32.GetClientRect(hwnd, ctypes.byref(rc))
    return int(rc.left), int(rc.top), int(rc.right), int(rc.bottom)


def is_iconic(hwnd: int) -> bool:
    return bool(user32.IsIconic(hwnd))


def is_window_visible(hwnd: int) -> bool:
    return bool(user32.IsWindowVisible(hwnd))


def direct_children(hwnd: int) -> list[int]:
    children = []
    child = user32.GetWindow(hwnd, GW_CHILD)
    while child:
        children.append(int(child))
        child = user32.GetWindow(child, GW_HWNDNEXT)
    return children


def map_point(from_hwnd: int, to_hwnd: int, x: int, y: int) -> tuple[int, int]:
    pt = wintypes.POINT(int(x), int(y))
    user32.MapWindowPoints(from_hwnd, to_hwnd, ctypes.byref(pt), 1)
    return int(pt.x), int(pt.y)


def find_deepest_child(hwnd: int, x: int, y: int) -> tuple[int, int, int]:
    """在客户区坐标 (x, y) 处找到最深层的子窗口，并换算成该子窗口的客户区坐标。

    用子窗口自身的客户区矩形做命中测试，最小化时父窗口客户区会变成 0x0，
    但子窗口矩形仍然有效（MapWindowPoints 也依旧可用）。
    """
    current = hwnd
    cx, cy = int(x), int(y)
    for _ in range(16):
        hit = 0
        hit_point: tuple[int, int] | None = None
        for child in direct_children(current):
            if not user32.IsWindowVisible(child) or not user32.IsWindowEnabled(child):
                continue
            left, top, right, bottom = client_rect(child)
            width, height = right - left, bottom - top
            if width <= 0 or height <= 0:
                continue
            offset_x, offset_y = map_point(child, current, 0, 0)
            if offset_x <= cx < offset_x + width and offset_y <= cy < offset_y + height:
                hit = child
                hit_point = (cx - offset_x, cy - offset_y)
                break
        if not hit or hit_point is None:
            break
        current = hit
        cx, cy = hit_point
    return current, cx, cy


_TEXT_CLASS_MARKERS = (
    "richedit",
    "edit",
    "scintilla",
    "renderwidget",
    "webview2",
    "internet explorer_server",
    "mozilla",
    "corewindow",
    "sunawtcanvas",
    "tkchild",
)


def _is_text_input_class(class_name: str) -> bool:
    lowered = class_name.lower()
    return any(marker in lowered for marker in _TEXT_CLASS_MARKERS)


def guess_input_child(hwnd: int) -> int | None:
    """最小化时线程没有焦点窗口，按控件类名猜一个最可能接收键盘输入的子窗口。"""
    best = None
    best_area = -1

    def walk(parent: int, depth: int) -> None:
        nonlocal best, best_area
        if depth > 5:
            return
        for child in direct_children(parent):
            if not user32.IsWindowVisible(child) or not user32.IsWindowEnabled(child):
                continue
            if _is_text_input_class(get_class_name(child)):
                left, top, right, bottom = client_rect(child)
                area = max(0, right - left) * max(0, bottom - top)
                if area > best_area:
                    best = child
                    best_area = area
            walk(child, depth + 1)

    walk(hwnd, 0)
    return best


def flutter_view_child(hwnd: int) -> int:
    """Flutter 引擎的键盘处理在 FLUTTERVIEW 子窗口上，顶层窗口不处理后台按键。"""
    for child in direct_children(hwnd):
        if get_class_name(child) == "FLUTTERVIEW":
            return child
    return 0


def input_target(hwnd: int) -> int:
    """键盘/文本消息的接收窗口：Flutter 优先投递给 FLUTTERVIEW 子窗口。"""
    view = flutter_view_child(hwnd)
    if view:
        return view
    focus = focus_window(hwnd)
    if focus != hwnd:
        return focus
    guessed = guess_input_child(hwnd)
    return guessed or hwnd


def focus_window(hwnd: int) -> int:
    """目标线程当前拥有键盘焦点的子窗口；没有则退回顶层窗口。"""
    tid = user32.GetWindowThreadProcessId(hwnd, None)
    if tid:
        info = GUITHREADINFO()
        info.cbSize = ctypes.sizeof(GUITHREADINFO)
        if user32.GetGUIThreadInfo(tid, ctypes.byref(info)) and info.hwndFocus:
            focus = int(info.hwndFocus)
            if focus == hwnd or user32.IsChild(hwnd, focus):
                return focus
    return hwnd


# ---------------------------------------------------------------- 按键消息参数

VK_NAMES = {
    0x08: "Backspace",
    0x09: "Tab",
    0x0D: "Enter",
    0x13: "Pause",
    0x14: "CapsLock",
    0x1B: "Esc",
    0x20: "Space",
    0x21: "PgUp",
    0x22: "PgDn",
    0x23: "End",
    0x24: "Home",
    0x25: "Left",
    0x26: "Up",
    0x27: "Right",
    0x28: "Down",
    0x2C: "PrtSc",
    0x2D: "Insert",
    0x2E: "Delete",
    0x5B: "Win",
    0x5C: "RWin",
    0x5D: "Menu",
    0x60: "Num0",
    0x61: "Num1",
    0x62: "Num2",
    0x63: "Num3",
    0x64: "Num4",
    0x65: "Num5",
    0x66: "Num6",
    0x67: "Num7",
    0x68: "Num8",
    0x69: "Num9",
    0x6A: "Num*",
    0x6B: "Num+",
    0x6C: "Num,",
    0x6D: "Num-",
    0x6E: "Num.",
    0x6F: "Num/",
    0x90: "NumLock",
    0x91: "ScrollLock",
    0xBA: ";",
    0xBB: "=",
    0xBC: ",",
    0xBD: "-",
    0xBE: ".",
    0xBF: "/",
    0xC0: "`",
    0xDB: "[",
    0xDC: "\\",
    0xDD: "]",
    0xDE: "'",
}

_EXTENDED_VKS = {
    0x21,
    0x22,
    0x23,
    0x24,
    0x25,
    0x26,
    0x27,
    0x28,
    0x2C,
    0x2D,
    0x2E,
    0x5B,
    0x5C,
    0x5D,
    0x6F,
    0x90,
    0xA3,
    0xA5,
}


def vk_name(vk: int) -> str:
    if 0x30 <= vk <= 0x39:
        return chr(vk)
    if 0x41 <= vk <= 0x5A:
        return chr(vk)
    if 0x70 <= vk <= 0x87:
        return f"F{vk - 0x6F}"
    return VK_NAMES.get(vk, f"VK_{vk:02X}")


def is_extended_vk(vk: int) -> bool:
    return vk in _EXTENDED_VKS


def format_hotkey(mods: int, vk: int) -> str:
    parts = []
    if mods & MOD_CONTROL:
        parts.append("Ctrl")
    if mods & MOD_ALT:
        parts.append("Alt")
    if mods & MOD_SHIFT:
        parts.append("Shift")
    if mods & MOD_WIN:
        parts.append("Win")
    parts.append(vk_name(vk) if vk else "…")
    return "+".join(parts)


def modifier_vks(mods: int) -> list[int]:
    result = []
    if mods & MOD_CONTROL:
        result.append(VK_CONTROL)
    if mods & MOD_SHIFT:
        result.append(VK_SHIFT)
    if mods & MOD_ALT:
        result.append(VK_MENU)
    if mods & MOD_WIN:
        result.append(VK_LWIN)
    return result


def make_key_lparam(vk: int, up: bool = False, extended: bool = False) -> int:
    scan = user32.MapVirtualKeyW(vk, 0) & 0xFF
    lparam = 1 | (scan << 16)
    if extended:
        lparam |= 1 << 24
    if up:
        lparam |= (1 << 30) | (1 << 31)
    return lparam


def make_mouse_lparam(x: int, y: int) -> int:
    return ((int(y) & 0xFFFF) << 16) | (int(x) & 0xFFFF)


# ---------------------------------------------------------------- 发送 / 前台


def post_message(hwnd: int, msg: int, wparam: int, lparam: int) -> bool:
    return bool(user32.PostMessageW(hwnd, msg, wparam, lparam))


def send_key_input(vk: int, up: bool, extended: bool) -> None:
    flags = 0
    if extended:
        flags |= KEYEVENTF_EXTENDEDKEY
    if up:
        flags |= KEYEVENTF_KEYUP
    scan = user32.MapVirtualKeyW(vk, 0) & 0xFF
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.ki = KEYBDINPUT(vk, scan, flags, 0, 0)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def send_unicode_input(unit: int, up: bool) -> None:
    flags = KEYEVENTF_UNICODE
    if up:
        flags |= KEYEVENTF_KEYUP
    inp = INPUT()
    inp.type = INPUT_KEYBOARD
    inp.ki = KEYBDINPUT(0, unit, flags, 0, 0)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def send_mouse_input(flags: int) -> None:
    inp = INPUT()
    inp.type = INPUT_MOUSE
    inp.mi = MOUSEINPUT(0, 0, 0, flags, 0, 0)
    user32.SendInput(1, ctypes.byref(inp), ctypes.sizeof(INPUT))


def _wait_foreground(hwnd: int, timeout: float) -> bool:
    deadline = time.time() + timeout
    while time.time() < deadline:
        if int(user32.GetForegroundWindow() or 0) == hwnd:
            return True
        time.sleep(0.02)
    return int(user32.GetForegroundWindow() or 0) == hwnd


def release_hotkey_chord(hotkey_vk: int) -> bool:
    """向系统补发热键的 key-up，让目标忽略用户仍按住的修饰键。

    只作用于键盘状态，不改变按键的物理状态；用户之后自然松手不会产生副作用。
    """
    vks = []
    if hotkey_vk and (user32.GetAsyncKeyState(hotkey_vk) & 0x8000):
        vks.append(hotkey_vk)
    for vk in (VK_CONTROL, VK_SHIFT, VK_MENU, VK_LWIN, VK_RWIN):
        if user32.GetAsyncKeyState(vk) & 0x8000:
            vks.append(vk)
    for vk in vks:
        send_key_input(vk, True, is_extended_vk(vk))
    if vks:
        time.sleep(0.02)
    return bool(vks)


def _wait_target_focus(hwnd: int, timeout: float) -> bool:
    """等待目标线程真正拿到键盘焦点（Flutter 从托盘恢复后需要再等一会儿）。"""
    tid = user32.GetWindowThreadProcessId(hwnd, None)
    if not tid:
        return False
    deadline = time.time() + timeout
    while time.time() < deadline:
        info = GUITHREADINFO()
        info.cbSize = ctypes.sizeof(GUITHREADINFO)
        if user32.GetGUIThreadInfo(tid, ctypes.byref(info)) and info.hwndFocus:
            focus = int(info.hwndFocus)
            if focus == hwnd or user32.IsChild(hwnd, focus):
                return True
        time.sleep(0.03)
    return False


def _attach_set_foreground(hwnd: int) -> None:
    fg = user32.GetForegroundWindow()
    fg_tid = user32.GetWindowThreadProcessId(fg, None) if fg else 0
    cur_tid = kernel32.GetCurrentThreadId()
    attached = bool(fg_tid and fg_tid != cur_tid)
    if attached:
        user32.AttachThreadInput(cur_tid, fg_tid, True)
    user32.BringWindowToTop(hwnd)
    user32.SetForegroundWindow(hwnd)
    if attached:
        user32.AttachThreadInput(cur_tid, fg_tid, False)


def ensure_foreground(hwnd: int, timeout: float = 1.2) -> bool:
    """还原并激活目标窗口，等待焦点真正切换完成后再返回。"""
    if user32.IsIconic(hwnd):
        user32.ShowWindow(hwnd, SW_RESTORE)
    else:
        user32.ShowWindow(hwnd, SW_SHOW)
    user32.AllowSetForegroundWindow(ASFW_ANY)
    user32.SetForegroundWindow(hwnd)
    if _wait_foreground(hwnd, 0.35):
        _wait_target_focus(hwnd, 0.8)
        time.sleep(0.18)
        return True
    _attach_set_foreground(hwnd)
    if _wait_foreground(hwnd, timeout):
        _wait_target_focus(hwnd, 0.8)
        time.sleep(0.18)
        return True
    return False


def restore_foreground(hwnd: int) -> bool:
    """把前台切回指定窗口，失败时用 AttachThreadInput 再试一次。"""
    if not hwnd or not user32.IsWindow(hwnd):
        return False
    if int(user32.GetForegroundWindow() or 0) == hwnd:
        return True
    user32.AllowSetForegroundWindow(ASFW_ANY)
    user32.SetForegroundWindow(hwnd)
    if _wait_foreground(hwnd, 0.2):
        return True
    _attach_set_foreground(hwnd)
    return _wait_foreground(hwnd, 0.5)


def restore_window_state(hwnd: int, was_visible: bool, was_minimized: bool) -> None:
    """发送完成后把目标窗口恢复成原来的隐藏 / 最小化状态。"""
    if was_minimized:
        user32.ShowWindow(hwnd, 6)  # SW_MINIMIZE
    elif not was_visible:
        user32.ShowWindow(hwnd, 0)  # SW_HIDE


def flash_window(hwnd: int) -> None:
    info = FLASHWINFO()
    info.cbSize = ctypes.sizeof(FLASHWINFO)
    info.hwnd = hwnd
    info.dwFlags = FLASHW_ALL | FLASHW_TIMERNOFG
    info.uCount = 3
    info.dwTimeout = 0
    user32.FlashWindowEx(ctypes.byref(info))


def is_admin() -> bool:
    try:
        return bool(shell32.IsUserAnAdmin())
    except Exception:
        return False


def shell_execute_runas(path: str, params: str) -> bool:
    result = shell32.ShellExecuteW(None, "runas", path, params, None, 1)
    return int(result or 0) > 32
