# WinKeyInjector

A Windows global-hotkey tool that injects keys, key combos, text, and mouse clicks into minimized, tray-hidden, or background applications without stealing focus.

English | [简体中文](README.md)

## Features

- Global hotkeys registered with `RegisterHotKey`, usable while any app is focused.
- Background delivery via `PostMessage` by default; optional foreground `SendInput` fallback.
- Dynamic target matching by process name, window class, and title rule (contains / exact / regex), tolerant of title changes and app restarts.
- Supports windows hidden to the system tray, not just regular minimized windows.
- Flutter support: keyboard and mouse messages are posted to the `FLUTTERVIEW` child window, so Flutter apps respond even while minimized or hidden.
- Actions: single key, key combo, text string, and left/right/middle mouse click or double-click at client coordinates.
- No need to release the hotkey modifiers: the tool briefly injects key-up events for the hotkey chord before sending.
- Multiple profiles: each profile has its own target, send mode, and hotkey mappings; enable any number of them.
- Startup options: request administrator privileges automatically; start hidden in the tray; start with Windows.
- Start with Windows: adds or removes the current-user startup entry, which also appears in Windows startup apps (Task Manager → Startup).
- UI language: follows the Windows display language automatically (Chinese → Chinese, English → English, anything else → English). You can also choose a language manually in Startup settings; it applies after a restart.
- Tray-resident: closing the window only hides it and shows no notification. Runtime logs are written to `WinKeyInjector.log`.
- Single instance: launching a second copy only shows a notification instead of creating another instance, avoiding duplicate hotkey registration.

## Requirements

- Windows 10 / 11
- Python 3.10+ (developed with 3.14)
- [PySide6-Essentials](https://pypi.org/project/PySide6-Essentials/)

## Run

```powershell
python -m pip install -r requirements.txt
python main.py
```

You can also double-click `run.cmd`, which starts the app with `pythonw` (no console window).

## Build

```powershell
build.cmd
```

The output is `dist\WinKeyInjector.exe`, a single-file executable that does not require Python.

## Usage

1. Click **Capture window** or **Pick from list…** to bind the target. The list includes windows hidden in the tray.
2. Choose a title rule: when a process has multiple windows, use title "contains" to disambiguate; if the title changes, switch to a keyword or regex.
3. Click **Add…** to create a mapping: record the trigger hotkey, choose an action type, then record the target key / text / mouse coordinates.
4. Choose a send mode:
   - **Background PostMessage** (recommended): does not steal focus; for Flutter apps, messages are automatically posted to the `FLUTTERVIEW` child.
   - **Activate and SendInput** (fallback): briefly brings the target window to the foreground, sends real input, then restores the previous window.
5. The **Profiles** list on the left supports new / duplicate / rename / delete. Check a profile to enable it; hotkeys from all enabled profiles are registered together.
6. Closing the window hides it to the tray. The tray menu can pause all hotkeys or quit.

## UI language

- **Auto** (default) follows the Windows display language: Chinese systems show Chinese, English systems show English, and all other languages fall back to English.
- You can choose **简体中文** or **English** manually under **Startup → UI language**; the change applies after restarting the app.
- Switching languages only affects UI text; existing profile names and hotkey mappings are not changed.

## Compatibility notes

- UWP apps and some games may ignore background messages. Switch that mapping to **Activate and SendInput** if needed.
- WSA (Windows Subsystem for Android) apps require adb-based injection, which this tool does not cover.
- Flutter text input depends on the app's focused text field and IME; background text injection is not guaranteed. Keys and shortcuts work in the background.
- If the target app runs as administrator, this tool also needs administrator privileges. Enable the startup option to request elevation automatically.
- Mouse coordinates are captured while the target is visible and are relative to its client area; sending still works after the window is minimized.

## Configuration files

- `config.json`: stored next to the executable (project root when running from source). Contains profiles, mappings, and startup settings.
- `WinKeyInjector.log`: runtime log for diagnosing hotkey registration, window matching, and send results.

## Project layout

```
main.py                Entry point, startup options, auto-elevation
wki/
  winapi.py            Win32 API wrappers (windows, messages, hotkeys, SendInput)
  matcher.py           Target window resolution
  sender.py            PostMessage / SendInput engine
  hotkeys.py           Global hotkey registration and dispatch
  config.py            Multi-profile model, v1 migration, JSON persistence
  autostart.py         Startup entry registration and Windows startup apps sync
  single_instance.py   Single-instance check (notification on duplicate launch)
  i18n.py              Chinese/English UI strings, system language detection
  ui.py                PySide6 main window, mapping dialogs, tray
assets/WinKeyInjector.ico  App icon (exe, window, tray, shortcuts)
WinKeyInjector.spec    PyInstaller build spec
build.cmd              One-click build
run.cmd                Run from source
requirements.txt       Dependencies
```
