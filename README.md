# Python Game Macro Recorder & Player

A lightweight Windows macro recorder and playback utility using `pynput` and `tkinter` to capture and replay keyboard inputs and mouse coordinates `(x, y)`, clicks, and scroll events.

## Files Included

* `build_exe.bat` — Double-click on Windows to automatically install dependencies and package `GameMacroTool.exe`.
* `macro_gui.py` — Graphical desktop interface (`tkinter`) with customizable hotkeys, recording duration timer, loop count/delay, playback speed multiplier, mouse-movement filtering, and capture toggles.
* `macro_cli.py` — Minimal command-line version (`F7` start recording, `F8` stop recording, `F9` play macro, `Esc` abort playback).
* `requirements.txt` — Python dependencies (`pynput>=1.8.2`, `pyinstaller>=6.0.0`).

## Building `GameMacroTool.exe` (One-Click)

1. Extract this ZIP folder.
2. Double-click **`build_exe.bat`**.
3. Once finished, **`GameMacroTool.exe`** appears right inside the extracted folder. Double-click it to open the macro window without needing a terminal.

*(Note: `macro_gui.py` automatically saves `macro.json` and `macro_settings.json` in the same folder as `GameMacroTool.exe`.)*
