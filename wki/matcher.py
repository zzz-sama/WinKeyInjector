"""目标窗口描述与解析：进程名 + 标题规则，每次触发时重新查找。"""
from __future__ import annotations

import re
from dataclasses import dataclass

from . import winapi

TITLE_MODES = [
    ("any", "不限制（只按进程名）"),
    ("contains", "标题包含"),
    ("exact", "标题精确"),
    ("regex", "标题正则"),
]

ACTION_TYPES = [
    ("key", "按键 / 组合键"),
    ("text", "文本字符串"),
    ("click", "鼠标点击"),
]

SEND_MODES = [
    ("global", "跟随全局设置"),
    ("post", "后台消息 PostMessage"),
    ("input", "激活并模拟 SendInput"),
]


@dataclass
class TargetSpec:
    process: str = ""
    class_name: str = ""
    title_mode: str = "any"
    title: str = ""

    def to_dict(self) -> dict:
        return {
            "process": self.process,
            "class_name": self.class_name,
            "title_mode": self.title_mode,
            "title": self.title,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "TargetSpec":
        data = data or {}
        mode = data.get("title_mode", "any")
        if mode not in {key for key, _ in TITLE_MODES}:
            mode = "any"
        return cls(
            process=str(data.get("process", "")),
            class_name=str(data.get("class_name", "")),
            title_mode=mode,
            title=str(data.get("title", "")),
        )

    def describe(self) -> str:
        parts = [f"进程={self.process or '(未设置)'}"]
        if self.class_name:
            parts.append(f"类名={self.class_name}")
        if self.title_mode != "any" and self.title:
            label = dict(TITLE_MODES).get(self.title_mode, self.title_mode)
            parts.append(f"{label}={self.title}")
        return " | ".join(parts)


def _process_matches(spec_name: str, process: str) -> bool:
    spec_name = spec_name.strip().lower()
    process = process.strip().lower()
    if not spec_name:
        return True
    if spec_name.endswith(".exe"):
        return spec_name == process
    return spec_name == process or f"{spec_name}.exe" == process


def _title_matches(spec: TargetSpec, title: str) -> bool:
    if spec.title_mode == "any" or not spec.title:
        return True
    if spec.title_mode == "exact":
        return title == spec.title
    if spec.title_mode == "regex":
        try:
            return re.search(spec.title, title, re.IGNORECASE) is not None
        except re.error:
            return spec.title.lower() in title.lower()
    return spec.title.lower() in title.lower()


def match_windows(spec: TargetSpec) -> list[winapi.WindowInfo]:
    has_title_rule = spec.title_mode != "any" and bool(spec.title)
    if not spec.process and not spec.class_name and not has_title_rule:
        return []
    result = []
    for window in winapi.enum_top_windows(include_hidden=True):
        if not _process_matches(spec.process, window.process):
            continue
        if spec.class_name and window.class_name != spec.class_name:
            continue
        if not _title_matches(spec, window.title):
            continue
        result.append(window)
    return result


def resolve_target(spec: TargetSpec) -> winapi.WindowInfo | None:
    windows = match_windows(spec)
    return windows[0] if windows else None
