# Python Game Macro Recorder & Player

A lightweight Windows macro recorder and auto-clicker utility using `pynput` and `tkinter` to capture and replay keyboard inputs and mouse coordinates `(x, y)`, clicks, and scroll events, with a dedicated Auto Clicker tab, named saved recordings, and a one-click `.exe` build script.

## Project Structure

* `src/macro_gui.py` — Tabbed `tkinter` desktop interface with **Macro Recorder** and **Auto Clicker** tabs, custom hotkeys, recording duration limits, loop count/delay, playback speed multiplier, mouse-movement filtering, capture toggles, **Save Settings**, **Save Recording** popup dialog, and a saved recordings dropdown (including `"new recording"`).
* `src/macro_logic.py` — Core `MacroTool` engine handling keyboard/mouse capture, timestamped event serialization, playback looping/speed, and file loading/saving.
* `src/auto_clicker.py` — Standalone `AutoClicker` worker class supporting toggle hotkey, left/right/middle click, interval (`ms`), click count (`0` = infinite), and cursor-following or fixed `(X, Y)` coordinates.
* `saved_macros/` — Folder storing named `<name>.json` recordings alongside the cached `macro.json` (cleared on startup) and `macro_settings.json`.
* `build_exe.bat` — Double-click on Windows to install dependencies and package `GameMacroTool.exe` via PyInstaller.
* `requirements.txt` — Python dependencies (`pynput>=1.8.2`, `pyinstaller>=6.0.0`).

## Running from Source

1. Install dependencies:
   ```bash
   pip install -r requirements.txt
