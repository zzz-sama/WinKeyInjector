import sys
from pathlib import Path

from PySide6.QtCore import QLibraryInfo, QTranslator
from PySide6.QtWidgets import QApplication, QSystemTrayIcon

from wki import i18n, winapi
from wki.config import config_path, load_config
from wki.ui import MainWindow


def _elevation_params(force_show: bool) -> tuple[str, str]:
    if getattr(sys, "frozen", False):
        params = ""
    else:
        params = f'"{Path(sys.argv[0]).resolve()}"'
    if force_show:
        params = f"{params} --show".strip()
    return sys.executable, params


def main() -> None:
    i18n.set_language(i18n.resolve_language("auto"))
    if sys.platform != "win32":
        raise SystemExit(i18n.tr("windows_only"))

    config, message = load_config()
    force_show = "--show" in sys.argv

    if config.settings.auto_elevate and not winapi.is_admin():
        executable, params = _elevation_params(force_show)
        if winapi.shell_execute_runas(executable, params):
            return
        message += i18n.tr("elevation_cancelled")

    app = QApplication(sys.argv)
    app.setApplicationName("WinKeyInjector")
    app.setOrganizationName("WinKeyInjector")
    app.setQuitOnLastWindowClosed(False)

    if i18n.current_language() == "zh":
        translator = QTranslator(app)
        if translator.load(
            "qtbase_zh_CN",
            QLibraryInfo.path(QLibraryInfo.TranslationsPath),
        ):
            app.installTranslator(translator)

    window = MainWindow(config, config_path(), message)
    start_hidden = (
        config.settings.start_hidden
        and not force_show
        and QSystemTrayIcon.isSystemTrayAvailable()
    )
    if not start_hidden:
        window.show()
    sys.exit(app.exec())


if __name__ == "__main__":
    main()
