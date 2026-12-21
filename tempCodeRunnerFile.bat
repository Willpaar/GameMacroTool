@echo off
setlocal
cd /d "%~dp0"

echo ============================================
echo  Building GameMacroTool.exe with PyInstaller
echo ============================================

python -m pip install --upgrade pip
python -m pip install -r requirements.txt pyinstaller

python -m PyInstaller --noconfirm --onefile --windowed ^
  --name "GameMacroTool" ^
  --specpath "build" ^
  --paths "src" ^
  --hidden-import=pynput.keyboard._win32 ^
  --hidden-import=pynput.mouse._win32 ^
  src\macro_gui.py

if exist "dist\GameMacroTool.exe" (
    copy /Y "dist\GameMacroTool.exe" "GameMacroTool.exe" >nul
    echo.
    echo [SUCCESS] Created GameMacroTool.exe in this folder!
    echo You can double-click GameMacroTool.exe anytime to launch the window.
) else (
    echo.
    echo [ERROR] Build failed. Check the messages above.
)

pause