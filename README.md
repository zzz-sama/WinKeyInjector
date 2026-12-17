# WinKeyInjector

Windows 全局热键工具：向最小化、托盘隐藏或后台运行的应用注入按键、组合键、文本和鼠标点击，不会抢占焦点。

[English](README.en.md) | 简体中文

## 功能

- 全局热键：`RegisterHotKey` 注册，任意应用前台时都能触发。
- 后台发送：默认使用 `PostMessage`，不激活目标窗口；必要时可切换为 `SendInput` 前台模拟。
- 动态目标匹配：按进程名 + 窗口类名 + 标题规则（包含 / 精确 / 正则）解析窗口，能适应标题变化和程序重启。
- 托盘隐藏窗口：支持已经隐藏到系统托盘的应用，而不只是普通最小化。
- Flutter 适配：自动把键盘和鼠标消息投递给 `FLUTTERVIEW` 子窗口，Flutter 应用最小化或隐藏到托盘时也能后台响应。
- 动作类型：单键、组合键、文本字符串、鼠标左/右/中键单击/双击（客户区坐标）。
- 按住热键也可发送：触发时临时补发热键 chord 的 key-up，Ctrl/Shift 不松也能立即发送。
- 多配置：每个配置独立的窗口目标、发送方式和热键映射，可勾选启用多个配置。
- 启动设置：自动申请管理员权限、启动时隐藏到托盘、开机自动启动。
- 开机自启动：勾选后写入当前用户启动项，加入 Windows「启动应用」面板（任务管理器「启动」中也能看到）；取消勾选即退出启动面板，开机不再启动。
- 界面语言：自动跟随 Windows 显示语言（中文系统显示中文，英文系统显示英文，其他语言回退英文），也可以在启动设置里手动指定，重启后生效。
- 托盘常驻：关闭窗口只缩到托盘，不弹通知；运行日志写入 `WinKeyInjector.log`。
- 单实例运行：重复启动时不会再开第二个实例，只弹出提示，避免热键重复注册。

## 环境要求

- Windows 10 / 11
- Python 3.10+（开发环境为 3.14）
- [PySide6-Essentials](https://pypi.org/project/PySide6-Essentials/)

## 运行

```powershell
python -m pip install -r requirements.txt
python main.py
```

也可以双击 `run.cmd`（使用 `pythonw` 无控制台启动）。

## 打包

```powershell
build.cmd
```

输出位于 `dist\WinKeyInjector.exe`，单文件、无需 Python 环境。

## 使用

1. 点击「捕获窗口」或「从列表选择…」绑定目标窗口；列表包含已隐藏到托盘的窗口。
2. 选择匹配规则：进程有多个窗口时按标题「包含」区分；标题会变化时改用关键字或正则。
3. 点击「添加…」创建映射：录制触发热键，选择动作类型并录制目标按键 / 文本 / 鼠标坐标。
4. 选择发送方式：
   - **后台消息 PostMessage**：推荐，不抢焦点；Flutter 应用会自动投递给 `FLUTTERVIEW` 子窗口。
   - **激活窗口后 SendInput**：兼容回退，会短暂把目标窗口切到前台再切回。
5. 左侧「配置」列表可新建 / 复制 / 重命名 / 删除配置，勾选即启用；启用的配置会同时注册热键。
6. 关闭窗口只缩到托盘；托盘菜单可暂停全部热键或退出。

## 界面语言

- 默认「自动」：跟随 Windows 显示语言。中文系统显示中文，英文系统显示英文，其他语言一律显示英文。
- 可以在左侧「启动设置 → 界面语言」手动选择「简体中文」或「English」，保存后重启程序生效。
- 切换语言只影响界面文字，不会修改已有的配置名称和热键映射。

## 兼容性说明

- UWP 应用和部分游戏可能忽略后台消息，可把该映射的发送方式改为「激活并模拟 SendInput」。
- WSA（Windows Subsystem for Android）应用需要 adb 注入，本工具不覆盖。
- Flutter 的文本输入依赖应用内输入焦点和 IME，后台文本注入不保证生效；按键和快捷键可以后台工作。
- 目标程序以管理员身份运行时，本工具也需要管理员权限；可在「启动设置」里勾选自动申请管理员权限。
- 捕获鼠标坐标时目标窗口需要处于可见状态；坐标以客户区为准，最小化后发送仍然有效。

## 配置文件

- `config.json`：与 exe 同目录（源码运行时在项目根目录），保存配置、映射和启动设置。
- `WinKeyInjector.log`：运行日志，排查热键注册、窗口匹配和发送结果时使用。

## 项目结构

```
main.py                入口，启动设置与自动提权
wki/
  winapi.py            Win32 API 封装（窗口、消息、热键、SendInput）
  matcher.py           目标窗口解析
  sender.py            后台消息 / 前台模拟发送引擎
  hotkeys.py           全局热键注册与分发
  config.py            多配置模型、旧版迁移、JSON 读写
  autostart.py         开机启动项注册、Windows 启动面板同步
  single_instance.py   单实例检测（重复启动弹窗提示）
  i18n.py              中英文界面文案、系统语言检测
  ui.py                PySide6 主界面、映射编辑、托盘
assets/WinKeyInjector.ico  应用图标（exe、窗口、托盘与快捷方式）
WinKeyInjector.spec    PyInstaller 打包配置
build.cmd              一键打包
run.cmd                源码启动
requirements.txt       依赖
```
