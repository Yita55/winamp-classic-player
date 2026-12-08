@echo off
chcp 65001 >nul
cd /d "%~dp0"
echo 正在使用 PyInstaller 打包 Winamp Classic 桌面版單檔 EXE...
python -m pip show pyinstaller >nul 2>&1
if errorlevel 1 (
    echo 尚未安裝 pyinstaller，正在安裝...
    python -m pip install pyinstaller
)
pyinstaller --noconfirm --onefile --windowed --name "WinampClassic" winamp_player.py
if errorlevel 1 (
    echo 打包失敗，請查看上方錯誤訊息。
    pause
    exit /b 1
)
echo.
echo 打包完成！執行檔位於：dist\WinampClassic.exe
pause
