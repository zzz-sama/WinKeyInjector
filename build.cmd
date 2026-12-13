@echo off
setlocal
cd /d "%~dp0"
python -m pip install -r requirements.txt pyinstaller
if errorlevel 1 goto :error
python -m PyInstaller --noconfirm --clean WinKeyInjector.spec
if errorlevel 1 goto :error
echo.
echo 构建完成：%~dp0dist\WinKeyInjector.exe
pause
exit /b 0

:error
echo.
echo 构建失败，请检查上方输出。
pause
exit /b 1
