"""配置模型与 JSON 读写（支持多配置 / 启动设置 / 旧版迁移）。"""
from __future__ import annotations

import json
import os
import sys
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from . import i18n, winapi
from .matcher import ACTION_TYPES, SEND_MODES, TITLE_MODES, TargetSpec

APP_NAME = "WinKeyInjector"
CONFIG_FILENAME = "config.json"

_VALID_ACTION_TYPES = {key for key, _ in ACTION_TYPES}
_VALID_SEND_MODES = {key for key, _ in SEND_MODES}
_VALID_TITLE_MODES = {key for key, _ in TITLE_MODES}
_MOUSE_BUTTONS = {"left", "right", "middle"}


@dataclass
class Mapping:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = ""
    enabled: bool = True
    hotkey_mods: int = 0
    hotkey_vk: int = 0
    action_type: str = "key"
    key_mods: int = 0
    key_vk: int = 0
    text: str = ""
    mouse_button: str = "left"
    mouse_double: bool = False
    mouse_x: int = 0
    mouse_y: int = 0
    send_override: str = "global"

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "enabled": self.enabled,
            "hotkey_mods": self.hotkey_mods,
            "hotkey_vk": self.hotkey_vk,
            "action_type": self.action_type,
            "key_mods": self.key_mods,
            "key_vk": self.key_vk,
            "text": self.text,
            "mouse_button": self.mouse_button,
            "mouse_double": self.mouse_double,
            "mouse_x": self.mouse_x,
            "mouse_y": self.mouse_y,
            "send_override": self.send_override,
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Mapping":
        action_type = str(data.get("action_type", "key"))
        if action_type not in _VALID_ACTION_TYPES:
            action_type = "key"
        send_override = str(data.get("send_override", "global"))
        if send_override not in _VALID_SEND_MODES:
            send_override = "global"
        mouse_button = str(data.get("mouse_button", "left"))
        if mouse_button not in _MOUSE_BUTTONS:
            mouse_button = "left"
        return cls(
            id=str(data.get("id") or uuid.uuid4().hex[:8]),
            name=str(data.get("name", "")),
            enabled=bool(data.get("enabled", True)),
            hotkey_mods=int(data.get("hotkey_mods", 0)),
            hotkey_vk=int(data.get("hotkey_vk", 0)),
            action_type=action_type,
            key_mods=int(data.get("key_mods", 0)),
            key_vk=int(data.get("key_vk", 0)),
            text=str(data.get("text", "")),
            mouse_button=mouse_button,
            mouse_double=bool(data.get("mouse_double", False)),
            mouse_x=int(data.get("mouse_x", 0)),
            mouse_y=int(data.get("mouse_y", 0)),
            send_override=send_override,
        )

    def clone(self) -> "Mapping":
        data = self.to_dict()
        data["id"] = uuid.uuid4().hex[:8]
        return Mapping.from_dict(data)

    def hotkey_text(self) -> str:
        return winapi.format_hotkey(self.hotkey_mods, self.hotkey_vk) if self.hotkey_vk else ""

    def action_summary(self) -> str:
        if self.action_type == "key":
            combo = (
                winapi.format_hotkey(self.key_mods, self.key_vk)
                if self.key_vk
                else i18n.tr("not_set")
            )
            return i18n.tr("summary_key", combo=combo)
        if self.action_type == "text":
            preview = self.text.replace("\n", "\\n")
            if len(preview) > 24:
                preview = preview[:24] + "…"
            return i18n.tr("summary_text", preview=preview)
        button = i18n.tr(f"mouse_{self.mouse_button}")
        click = i18n.tr("click_double" if self.mouse_double else "click_single")
        return i18n.tr(
            "summary_mouse",
            button=button,
            click=click,
            x=self.mouse_x,
            y=self.mouse_y,
        )


@dataclass
class Profile:
    id: str = field(default_factory=lambda: uuid.uuid4().hex[:8])
    name: str = ""
    enabled: bool = True
    target: TargetSpec = field(default_factory=TargetSpec)
    send_mode: str = "post"
    mappings: list[Mapping] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "enabled": self.enabled,
            "target": self.target.to_dict(),
            "send_mode": self.send_mode,
            "mappings": [mapping.to_dict() for mapping in self.mappings],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "Profile":
        send_mode = str(data.get("send_mode", "post"))
        if send_mode not in ("post", "input"):
            send_mode = "post"
        mappings = []
        for item in data.get("mappings", []):
            if isinstance(item, dict):
                mappings.append(Mapping.from_dict(item))
        return cls(
            id=str(data.get("id") or uuid.uuid4().hex[:8]),
            name=str(data.get("name", "")),
            enabled=bool(data.get("enabled", True)),
            target=TargetSpec.from_dict(data.get("target")),
            send_mode=send_mode,
            mappings=mappings,
        )

    def clone(self) -> "Profile":
        return Profile(
            id=uuid.uuid4().hex[:8],
            name=f"{self.name}{i18n.tr('profile_copy_suffix')}",
            enabled=self.enabled,
            target=TargetSpec.from_dict(self.target.to_dict()),
            send_mode=self.send_mode,
            mappings=[mapping.clone() for mapping in self.mappings],
        )


@dataclass
class Settings:
    auto_elevate: bool = False
    start_hidden: bool = False
    language: str = "auto"

    def to_dict(self) -> dict:
        return {
            "auto_elevate": self.auto_elevate,
            "start_hidden": self.start_hidden,
            "language": self.language,
        }

    @classmethod
    def from_dict(cls, data: dict | None) -> "Settings":
        data = data or {}
        language = str(data.get("language", "auto"))
        if language not in ("auto", "zh", "en"):
            language = "auto"
        return cls(
            auto_elevate=bool(data.get("auto_elevate", False)),
            start_hidden=bool(data.get("start_hidden", False)),
            language=language,
        )


@dataclass
class AppConfig:
    settings: Settings = field(default_factory=Settings)
    key_hold_ms: int = 40
    interval_ms: int = 15
    profiles: list[Profile] = field(default_factory=list)

    def to_dict(self) -> dict:
        return {
            "version": 2,
            "settings": self.settings.to_dict(),
            "key_hold_ms": self.key_hold_ms,
            "interval_ms": self.interval_ms,
            "profiles": [profile.to_dict() for profile in self.profiles],
        }

    @classmethod
    def from_dict(cls, data: dict) -> "AppConfig":
        key_hold_ms = max(1, int(data.get("key_hold_ms", 40)))
        interval_ms = max(0, int(data.get("interval_ms", 15)))
        settings = Settings.from_dict(data.get("settings"))
        i18n.set_language(i18n.resolve_language(settings.language))

        raw_profiles = data.get("profiles")
        if isinstance(raw_profiles, list):
            profiles = [Profile.from_dict(item) for item in raw_profiles if isinstance(item, dict)]
        else:
            # 旧版单目标配置迁移为一个默认配置
            send_mode = str(data.get("send_mode", "post"))
            if send_mode not in ("post", "input"):
                send_mode = "post"
            mappings = [
                Mapping.from_dict(item)
                for item in data.get("mappings", [])
                if isinstance(item, dict)
            ]
            target = TargetSpec.from_dict(data.get("target"))
            profiles = [
                Profile(
                    name=i18n.tr("default_profile_name"),
                    enabled=True,
                    target=target,
                    send_mode=send_mode,
                    mappings=mappings,
                )
            ]

        if not profiles:
            profiles = [Profile(name=i18n.tr("default_profile_name"))]

        seen_profile_ids: set[str] = set()
        seen_mapping_ids: set[str] = set()
        for index, profile in enumerate(profiles):
            while profile.id in seen_profile_ids:
                profile.id = uuid.uuid4().hex[:8]
            seen_profile_ids.add(profile.id)
            if not profile.name.strip():
                profile.name = i18n.tr("profile_name_pattern", index=index + 1)
            for mapping in profile.mappings:
                while mapping.id in seen_mapping_ids:
                    mapping.id = uuid.uuid4().hex[:8]
                seen_mapping_ids.add(mapping.id)

        return cls(
            settings=settings,
            key_hold_ms=key_hold_ms,
            interval_ms=interval_ms,
            profiles=profiles,
        )


def default_config() -> AppConfig:
    i18n.set_language(i18n.resolve_language("auto"))
    return AppConfig(profiles=[Profile(name=i18n.tr("default_profile_name"))])


def app_dir() -> Path:
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parent.parent


def config_path() -> Path:
    return app_dir() / CONFIG_FILENAME


def load_config(path: Path | None = None) -> tuple[AppConfig, str]:
    """返回 (配置, 提示信息)。配置损坏时备份原文件并返回默认配置。"""
    path = path or config_path()
    if not path.exists():
        config = default_config()
        return config, i18n.tr("config_missing", path=path)
    try:
        data = json.loads(path.read_text(encoding="utf-8-sig"))
        if not isinstance(data, dict):
            raise ValueError("config root is not an object")
        config = AppConfig.from_dict(data)
        if "profiles" not in data:
            return config, i18n.tr("config_migrated", path=path)
        return config, i18n.tr("config_loaded", path=path)
    except Exception as exc:
        backup = path.with_suffix(".json.broken")
        try:
            os.replace(path, backup)
        except OSError:
            backup = path
        config = default_config()
        return config, i18n.tr("config_broken", error=exc, backup=backup)


def save_config(config: AppConfig, path: Path | None = None) -> None:
    path = path or config_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".json.tmp")
    tmp.write_text(
        json.dumps(config.to_dict(), ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    os.replace(tmp, path)
