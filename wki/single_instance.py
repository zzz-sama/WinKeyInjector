"""单实例检测：避免同时运行多个 WinKeyInjector。"""
from __future__ import annotations

import ctypes
from ctypes import wintypes

ERROR_ACCESS_DENIED = 5
ERROR_ALREADY_EXISTS = 183
MUTEX_NAME = "Local\\WinKeyInjector.SingleInstance"

_handle: int | None = None


class _SecurityAttributes(ctypes.Structure):
    _fields_ = [
        ("nLength", wintypes.DWORD),
        ("lpSecurityDescriptor", wintypes.LPVOID),
        ("bInheritHandle", wintypes.BOOL),
    ]


def _security_attributes():
    """构造允许所有用户访问的安全属性，避免管理员/普通权限实例互相看不到。"""
    advapi32 = ctypes.WinDLL("advapi32", use_last_error=True)
    advapi32.InitializeSecurityDescriptor.argtypes = (wintypes.LPVOID, wintypes.DWORD)
    advapi32.InitializeSecurityDescriptor.restype = wintypes.BOOL
    advapi32.SetSecurityDescriptorDacl.argtypes = (
        wintypes.LPVOID,
        wintypes.BOOL,
        wintypes.LPVOID,
        wintypes.BOOL,
    )
    advapi32.SetSecurityDescriptorDacl.restype = wintypes.BOOL

    descriptor = ctypes.create_string_buffer(64)
    if not advapi32.InitializeSecurityDescriptor(descriptor, 1):
        return None, None
    # NULL DACL：同一会话内不同权限级别的实例也能检测到彼此
    if not advapi32.SetSecurityDescriptorDacl(descriptor, True, None, False):
        return None, None

    attributes = _SecurityAttributes()
    attributes.nLength = ctypes.sizeof(_SecurityAttributes)
    attributes.lpSecurityDescriptor = ctypes.cast(descriptor, wintypes.LPVOID)
    attributes.bInheritHandle = False
    return attributes, descriptor


def acquire() -> bool:
    """尝试成为唯一实例；已有实例时返回 False。"""
    global _handle
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    kernel32.CreateMutexW.argtypes = (wintypes.LPVOID, wintypes.BOOL, wintypes.LPCWSTR)
    kernel32.CreateMutexW.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
    kernel32.CloseHandle.restype = wintypes.BOOL

    attributes, descriptor = _security_attributes()
    pointer = ctypes.cast(ctypes.byref(attributes), wintypes.LPVOID) if attributes else None
    ctypes.set_last_error(0)
    handle = kernel32.CreateMutexW(pointer, False, MUTEX_NAME)
    # descriptor 需要在本调用期间保持存活
    _ = descriptor
    if not handle:
        # 无法访问已存在的互斥体时，也视为已有实例
        return ctypes.get_last_error() != ERROR_ACCESS_DENIED
    if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
        kernel32.CloseHandle(handle)
        return False
    _handle = handle
    return True


def release() -> None:
    """释放互斥体，供自动提权重启前使用。"""
    global _handle
    if _handle:
        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        kernel32.CloseHandle.argtypes = (wintypes.HANDLE,)
        kernel32.CloseHandle.restype = wintypes.BOOL
        kernel32.CloseHandle(_handle)
        _handle = None
