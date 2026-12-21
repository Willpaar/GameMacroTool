import json
import os
import re
import sys
import tkinter as tk
from tkinter import messagebox, ttk
from pynput import keyboard, mouse

from src.auto_clicker import AutoClicker
from src.macro_logic import MacroTool


def get_app_dir() -> str:
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    # Go up one level from src/ to the main project root folder
    return os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


APP_DIR = get_app_dir()
SAVED_MACROS_DIR = os.path.join(APP_DIR, "saved_macros")
MACRO_FILE = os.path.join(SAVED_MACROS_DIR, "macro.json")
SETTINGS_FILE = os.path.join(SAVED_MACROS_DIR, "macro_settings.json")
NEW_RECORDING_OPTION = "new recording"

DEFAULT_SETTINGS = {
    "record_hotkey": "f7",
    "stop_hotkey": "f8",
    "play_hotkey": "f9",
    "abort_hotkey": "esc",
    "max_duration_sec": 0.0,
    "loop_count": 1,
    "loop_delay_sec": 0.5,
    "speed_multiplier": 1.0,
    "min_move_px": 4,
    "min_move_interval_ms": 15,
    "record_mouse_moves": True,
    "record_clicks": True,
    "record_scroll": True,
    "record_keys": True,
    # Auto Clicker settings
    "autoclick_hotkey": "f6",
    "autoclick_button": "left",
    "autoclick_interval_ms": 100.0,
    "autoclick_count": 0,
    "autoclick_follow_cursor": True,
    "autoclick_fixed_x": 0,
    "autoclick_fixed_y": 0,
}


def parse_hotkey(name: str):
    cleaned = name.strip().lower()
    if not cleaned:
        raise ValueError("Hotkey cannot be empty.")
    if len(cleaned) == 1:
        return cleaned
    if hasattr(keyboard.Key, cleaned):
        return getattr(keyboard.Key, cleaned)
    raise ValueError(
        f"Unsupported key name: '{name}' (try f6-f12, esc, space, shift, ctrl, alt, or a single letter)."
    )


def sanitize_filename(name: str) -> str:
    return re.sub(r'[\\/:*?"<>|]+', "_", name.strip())


class SaveRecordingDialog(tk.Toplevel):
    def __init__(self, parent: tk.Tk, event_count: int):
        super().__init__(parent)
        self.title("Save Recording")
        self.geometry("340x155")
        self.resizable(False, False)
        self.transient(parent)
        self.grab_set()
        self.result_name = None

        frame = ttk.Frame(self, padding=14)
        frame.pack(fill="both", expand=True)

        ttk.Label(frame, text=f"Save recording ({event_count} events):").pack(anchor="w")
        self.name_var = tk.StringVar()
        entry = ttk.Entry(frame, textvariable=self.name_var, width=36)
        entry.pack(fill="x", pady=(6, 12))
        entry.focus_set()

        btns = ttk.Frame(frame)
        btns.pack(anchor="e")

        ttk.Button(btns, text="Cancel", command=self.cancel).pack(side="right", padx=(6, 0))
        ttk.Button(btns, text="Save", command=self.confirm).pack(side="right")

        self.bind("<Return>", lambda _e: self.confirm())
        self.bind("<Escape>", lambda _e: self.cancel())

    def confirm(self):
        raw = self.name_var.get().strip()
        if not raw:
            messagebox.showwarning("Missing Name", "Please enter a name for this recording.", parent=self)
            return
        if raw.lower() == NEW_RECORDING_OPTION:
            messagebox.showwarning(
                "Reserved Name",
                f"'{NEW_RECORDING_OPTION}' is reserved. Choose another name.",
                parent=self,
            )
            return
        safe = sanitize_filename(raw)
        if not safe:
            messagebox.showwarning("Invalid Name", "Please enter valid filename characters.", parent=self)
            return
        self.result_name = safe
        self.destroy()

    def cancel(self):
        self.result_name = None
        self.destroy()


class MacroGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Game Macro & Auto Clicker")
        self.root.geometry("510x610")
        self.root.resizable(False, False)

        os.makedirs(SAVED_MACROS_DIR, exist_ok=True)
        self.settings = self._load_settings()

        kb_controller = keyboard.Controller()
        mouse_controller = mouse.Controller()

        self.macro_tool = MacroTool(
            macro_file=MACRO_FILE,
            kb_controller=kb_controller,
            mouse_controller=mouse_controller,
            on_status=self.set_status,
            on_state_change=self.schedule_ui_sync,
        )
        self.auto_clicker = AutoClicker(
            mouse_controller=mouse_controller,
            on_status=self.set_status,
            on_state_change=self.schedule_ui_sync,
        )

        self._clear_cached_macro_on_open()
        self._build_ui()
        self._load_values_into_ui()
        self._refresh_saved_recordings_dropdown(select_value=NEW_RECORDING_OPTION)
        self._load_initial_working_macro()
        self._update_button_states()

        self.mouse_listener = mouse.Listener(
            on_move=self.on_move,
            on_click=self.on_click,
            on_scroll=self.on_scroll,
        )
        self.kb_listener = keyboard.Listener(
            on_press=self.on_key_press,
            on_release=self.on_key_release,
        )
        self.mouse_listener.start()
        self.kb_listener.start()

        self.root.protocol("WM_DELETE_WINDOW", self.on_close)

    def _clear_cached_macro_on_open(self):
        try:
            with open(MACRO_FILE, "w", encoding="utf-8") as f:
                json.dump([], f, indent=2)
        except OSError:
            pass

    def _load_settings(self):
        data = DEFAULT_SETTINGS.copy()
        try:
            with open(SETTINGS_FILE, "r", encoding="utf-8") as f:
                loaded = json.load(f)
                if isinstance(loaded, dict):
                    data.update(loaded)
        except FileNotFoundError:
            pass
        return data

    def _save_settings_to_disk(self):
        with open(SETTINGS_FILE, "w", encoding="utf-8") as f:
            json.dump(self.settings, f, indent=2)

    def _list_saved_recordings(self):
        if not os.path.isdir(SAVED_MACROS_DIR):
            return []
        ignored = {"macro.json", "macro_settings.json"}
        return [
            os.path.splitext(fn)[0]
            for fn in sorted(os.listdir(SAVED_MACROS_DIR), key=str.lower)
            if fn.lower().endswith(".json")
            and fn.lower() not in ignored
            and os.path.isfile(os.path.join(SAVED_MACROS_DIR, fn))
        ]

    def _saved_recording_path(self, name: str) -> str:
        return os.path.join(SAVED_MACROS_DIR, f"{name}.json")

    def _refresh_saved_recordings_dropdown(self, select_value: str | None = None):
        options = [NEW_RECORDING_OPTION] + self._list_saved_recordings()
        self.recording_combo["values"] = options
        if select_value and select_value in options:
            self.selected_recording_var.set(select_value)
        elif self.selected_recording_var.get() not in options:
            self.selected_recording_var.set(NEW_RECORDING_OPTION)

    def _load_initial_working_macro(self):
        self.macro_tool.events = []
        self.macro_tool.has_recorded_in_session = False
        self._refresh_event_count_label()

    def _build_ui(self):
        pad = {"padx": 10, "pady": 5}

        status_frame = ttk.LabelFrame(self.root, text="Status", padding=8)
        status_frame.pack(fill="x", **pad)

        self.status_var = tk.StringVar(value="Idle")
        self.count_var = tk.StringVar(value="Events: 0")
        ttk.Label(status_frame, textvariable=self.status_var, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(status_frame, textvariable=self.count_var).pack(anchor="w")

        self.notebook = ttk.Notebook(self.root)
        self.notebook.pack(fill="both", expand=True, padx=10, pady=(0, 8))

        self.macro_tab = ttk.Frame(self.notebook, padding=6)
        self.clicker_tab = ttk.Frame(self.notebook, padding=6)

        self.notebook.add(self.macro_tab, text="Macro Recorder")
        self.notebook.add(self.clicker_tab, text="Auto Clicker")

        self._build_macro_tab()
        self._build_clicker_tab()

    def _build_macro_tab(self):
        pad = {"padx": 4, "pady": 4}
        self.entries = {}
        self.checks = {}

        rec_source_frame = ttk.LabelFrame(self.macro_tab, text="Recording Source", padding=8)
        rec_source_frame.pack(fill="x", **pad)
        rec_source_frame.columnconfigure(1, weight=1)

        ttk.Label(rec_source_frame, text="Select recording:").grid(row=0, column=0, sticky="w", padx=(0, 8))
        self.selected_recording_var = tk.StringVar(value=NEW_RECORDING_OPTION)
        self.recording_combo = ttk.Combobox(
            rec_source_frame,
            textvariable=self.selected_recording_var,
            values=[NEW_RECORDING_OPTION],
            state="readonly",
            width=20,
        )
        self.recording_combo.grid(row=0, column=1, sticky="ew", padx=(0, 8))
        self.recording_combo.bind("<<ComboboxSelected>>", self.on_recording_selected)

        self.save_rec_btn = ttk.Button(
            rec_source_frame,
            text="Save Recording",
            command=self.open_save_recording_popup,
        )
        self.save_rec_btn.grid(row=0, column=2, sticky="e")

        keys_frame = ttk.LabelFrame(self.macro_tab, text="Keybinds (e.g. f7, f8, f9, esc)", padding=8)
        keys_frame.pack(fill="x", **pad)

        key_fields = [
            ("record_hotkey", "Start recording:", 0, 0),
            ("stop_hotkey", "Stop recording:", 0, 2),
            ("play_hotkey", "Play macro:", 1, 0),
            ("abort_hotkey", "Stop playback:", 1, 2),
        ]
        for key, label, r, c in key_fields:
            ttk.Label(keys_frame, text=label).grid(row=r, column=c, sticky="w", padx=(0, 4), pady=2)
            ent = ttk.Entry(keys_frame, width=10)
            ent.grid(row=r, column=c + 1, sticky="w", padx=(0, 12), pady=2)
            self.entries[key] = ent

        timing_frame = ttk.LabelFrame(self.macro_tab, text="Duration & Playback Settings", padding=8)
        timing_frame.pack(fill="x", **pad)

        num_fields = [
            ("max_duration_sec", "Record duration (sec, 0=unlimited):", 0, 0),
            ("loop_count", "Loop count (0=infinite):", 0, 2),
            ("speed_multiplier", "Playback speed (1.0=1x):", 1, 0),
            ("loop_delay_sec", "Loop pause (sec):", 1, 2),
            ("min_move_px", "Min mouse move (px):", 2, 0),
            ("min_move_interval_ms", "Move sample interval (ms):", 2, 2),
        ]
        for key, label, r, c in num_fields:
            ttk.Label(timing_frame, text=label).grid(row=r, column=c, sticky="w", padx=(0, 4), pady=2)
            ent = ttk.Entry(timing_frame, width=8)
            ent.grid(row=r, column=c + 1, sticky="w", padx=(0, 10), pady=2)
            self.entries[key] = ent

        filter_frame = ttk.LabelFrame(self.macro_tab, text="Capture Filters", padding=8)
        filter_frame.pack(fill="x", **pad)

        check_items = [
            ("record_keys", "Keyboard keys", 0, 0),
            ("record_clicks", "Mouse clicks", 0, 1),
            ("record_scroll", "Mouse wheel", 1, 0),
            ("record_mouse_moves", "Mouse movement", 1, 1),
        ]
        for key, text, r, c in check_items:
            var = tk.BooleanVar()
            cb = ttk.Checkbutton(filter_frame, text=text, variable=var)
            cb.grid(row=r, column=c, sticky="w", padx=(0, 24), pady=2)
            self.checks[key] = var

        btn_frame = ttk.Frame(self.macro_tab, padding=(0, 8, 0, 0))
        btn_frame.pack(fill="x", **pad)

        self.save_settings_btn = ttk.Button(btn_frame, text="Save Settings", command=self.save_settings)
        self.save_settings_btn.pack(side="left", padx=(0, 6))

        self.record_btn = ttk.Button(btn_frame, text="Record", command=self.trigger_record)
        self.record_btn.pack(side="left", padx=(0, 6))

        self.stop_rec_btn = ttk.Button(btn_frame, text="Stop Rec", command=self.macro_tool.stop_recording)
        self.stop_rec_btn.pack(side="left", padx=(0, 6))

        self.play_btn = ttk.Button(btn_frame, text="Play", command=self.trigger_play)
        self.play_btn.pack(side="left", padx=(0, 6))

        self.stop_play_btn = ttk.Button(btn_frame, text="Stop Play", command=self.macro_tool.stop_playback)
        self.stop_play_btn.pack(side="left")

    def _build_clicker_tab(self):
        pad = {"padx": 4, "pady": 5}

        cfg_frame = ttk.LabelFrame(self.clicker_tab, text="Auto Clicker Settings", padding=10)
        cfg_frame.pack(fill="x", **pad)

        ttk.Label(cfg_frame, text="Toggle hotkey:").grid(row=0, column=0, sticky="w", padx=(0, 6), pady=4)
        self.entries["autoclick_hotkey"] = ttk.Entry(cfg_frame, width=10)
        self.entries["autoclick_hotkey"].grid(row=0, column=1, sticky="w", pady=4)

        ttk.Label(cfg_frame, text="Mouse button:").grid(row=1, column=0, sticky="w", padx=(0, 6), pady=4)
        self.click_button_var = tk.StringVar(value="left")
        btn_combo = ttk.Combobox(
            cfg_frame,
            textvariable=self.click_button_var,
            values=("left", "right", "middle"),
            state="readonly",
            width=9,
        )
        btn_combo.grid(row=1, column=1, sticky="w", pady=4)

        ttk.Label(cfg_frame, text="Interval (ms):").grid(row=2, column=0, sticky="w", padx=(0, 6), pady=4)
        self.entries["autoclick_interval_ms"] = ttk.Entry(cfg_frame, width=10)
        self.entries["autoclick_interval_ms"].grid(row=2, column=1, sticky="w", pady=4)

        ttk.Label(cfg_frame, text="Click count (0=infinite):").grid(row=3, column=0, sticky="w", padx=(0, 6), pady=4)
        self.entries["autoclick_count"] = ttk.Entry(cfg_frame, width=10)
        self.entries["autoclick_count"].grid(row=3, column=1, sticky="w", pady=4)

        pos_frame = ttk.LabelFrame(self.clicker_tab, text="Target Position", padding=10)
        pos_frame.pack(fill="x", **pad)

        self.checks["autoclick_follow_cursor"] = tk.BooleanVar()
        ttk.Checkbutton(
            pos_frame,
            text="Click at current cursor position",
            variable=self.checks["autoclick_follow_cursor"],
        ).grid(row=0, column=0, columnspan=4, sticky="w", pady=(0, 6))

        ttk.Label(pos_frame, text="Fixed X:").grid(row=1, column=0, sticky="w", padx=(0, 4), pady=2)
        self.entries["autoclick_fixed_x"] = ttk.Entry(pos_frame, width=8)
        self.entries["autoclick_fixed_x"].grid(row=1, column=1, sticky="w", padx=(0, 14), pady=2)

        ttk.Label(pos_frame, text="Fixed Y:").grid(row=1, column=2, sticky="w", padx=(0, 4), pady=2)
        self.entries["autoclick_fixed_y"] = ttk.Entry(pos_frame, width=8)
        self.entries["autoclick_fixed_y"].grid(row=1, column=3, sticky="w", pady=2)

        click_btn_frame = ttk.Frame(self.clicker_tab, padding=(0, 8, 0, 0))
        click_btn_frame.pack(fill="x", **pad)

        self.click_save_btn = ttk.Button(click_btn_frame, text="Save Settings", command=self.save_settings)
        self.click_save_btn.pack(side="left", padx=(0, 6))

        self.start_click_btn = ttk.Button(click_btn_frame, text="Start Clicking", command=self.trigger_start_clicker)
        self.start_click_btn.pack(side="left", padx=(0, 6))

        self.stop_click_btn = ttk.Button(click_btn_frame, text="Stop Clicking", command=self.auto_clicker.stop)
        self.stop_click_btn.pack(side="left")

    def _load_values_into_ui(self):
        for k, ent in self.entries.items():
            ent.delete(0, tk.END)
            ent.insert(0, str(self.settings[k]))
        for k, var in self.checks.items():
            var.set(bool(self.settings[k]))
        self.click_button_var.set(str(self.settings.get("autoclick_button", "left")))

    def _refresh_event_count_label(self):
        choice = self.selected_recording_var.get()
        src_label = "new recording (unsaved)" if choice == NEW_RECORDING_OPTION else f"{choice}.json"
        self.count_var.set(f"Events ({src_label}): {len(self.macro_tool.events)}")

    def _update_button_states(self):
        busy = self.macro_tool.recording or self.macro_tool.playing or self.auto_clicker.clicking
        has_events = len(self.macro_tool.events) > 0
        can_save_rec = (
            self.macro_tool.has_recorded_in_session
            and has_events
            and not self.macro_tool.recording
            and not self.macro_tool.playing
        )

        self.record_btn.config(state="disabled" if busy else "normal")
        self.stop_rec_btn.config(state="normal" if self.macro_tool.recording else "disabled")
        self.play_btn.config(state="normal" if (has_events and not busy) else "disabled")
        self.stop_play_btn.config(state="normal" if self.macro_tool.playing else "disabled")
        self.save_rec_btn.config(state="normal" if can_save_rec else "disabled")

        self.save_settings_btn.config(state="disabled" if busy else "normal")
        self.click_save_btn.config(state="disabled" if busy else "normal")
        self.recording_combo.config(state="disabled" if busy else "readonly")

        self.start_click_btn.config(state="disabled" if busy else "normal")
        self.stop_click_btn.config(state="normal" if self.auto_clicker.clicking else "disabled")

    def schedule_ui_sync(self):
        self.root.after(0, self._refresh_event_count_label)
        self.root.after(0, self._update_button_states)

    def set_status(self, text: str):
        self.root.after(0, lambda: self.status_var.set(text))

    def on_recording_selected(self, _event=None):
        if self.macro_tool.recording or self.macro_tool.playing or self.auto_clicker.clicking:
            return
        choice = self.selected_recording_var.get()
        if choice == NEW_RECORDING_OPTION:
            self.macro_tool.events = []
            self.macro_tool.has_recorded_in_session = False
            self._refresh_event_count_label()
            self._update_button_states()
            self.status_var.set("Mode: new recording")
            return

        try:
            self.macro_tool.load_events_from_file(self._saved_recording_path(choice), mark_session_recorded=False)
            self._refresh_event_count_label()
            self._update_button_states()
            self.status_var.set(f"Loaded '{choice}'")
        except Exception as exc:
            messagebox.showerror("Load Error", f"Could not load '{choice}': {exc}")

    def open_save_recording_popup(self):
        if not (self.macro_tool.has_recorded_in_session and len(self.macro_tool.events) > 0):
            return
        dialog = SaveRecordingDialog(self.root, len(self.macro_tool.events))
        self.root.wait_window(dialog)
        if not dialog.result_name:
            return

        os.makedirs(SAVED_MACROS_DIR, exist_ok=True)
        out_path = self._saved_recording_path(dialog.result_name)
        self.macro_tool.save_events_to_file(out_path, self.macro_tool.events)
        self._refresh_saved_recordings_dropdown(select_value=dialog.result_name)
        self._refresh_event_count_label()
        self._update_button_states()
        self.status_var.set(f"Saved recording '{dialog.result_name}'")

    def save_settings(self):
        try:
            rec_hk = self.entries["record_hotkey"].get().strip().lower()
            stop_hk = self.entries["stop_hotkey"].get().strip().lower()
            play_hk = self.entries["play_hotkey"].get().strip().lower()
            abort_hk = self.entries["abort_hotkey"].get().strip().lower()
            click_hk = self.entries["autoclick_hotkey"].get().strip().lower()

            for hk in (rec_hk, stop_hk, play_hk, abort_hk, click_hk):
                parse_hotkey(hk)

            max_dur = float(self.entries["max_duration_sec"].get())
            loops = int(self.entries["loop_count"].get())
            speed = float(self.entries["speed_multiplier"].get())
            loop_delay = float(self.entries["loop_delay_sec"].get())
            min_px = float(self.entries["min_move_px"].get())
            min_ms = float(self.entries["min_move_interval_ms"].get())

            click_interval_ms = float(self.entries["autoclick_interval_ms"].get())
            click_count = int(self.entries["autoclick_count"].get())
            fixed_x = int(self.entries["autoclick_fixed_x"].get())
            fixed_y = int(self.entries["autoclick_fixed_y"].get())
            click_btn = self.click_button_var.get().strip().lower()

            if max_dur < 0 or loops < 0 or speed <= 0 or loop_delay < 0 or min_px < 0 or min_ms < 0:
                raise ValueError("Macro durations, loop counts, and thresholds must be non-negative (speed > 0).")
            if click_interval_ms <= 0 or click_count < 0:
                raise ValueError("Auto clicker interval must be > 0 ms and click count must be >= 0.")
            if click_btn not in ("left", "right", "middle"):
                raise ValueError("Auto clicker button must be left, right, or middle.")

            self.settings.update({
                "record_hotkey": rec_hk,
                "stop_hotkey": stop_hk,
                "play_hotkey": play_hk,
                "abort_hotkey": abort_hk,
                "max_duration_sec": max_dur,
                "loop_count": loops,
                "speed_multiplier": speed,
                "loop_delay_sec": loop_delay,
                "min_move_px": min_px,
                "min_move_interval_ms": min_ms,
                "record_keys": self.checks["record_keys"].get(),
                "record_clicks": self.checks["record_clicks"].get(),
                "record_scroll": self.checks["record_scroll"].get(),
                "record_mouse_moves": self.checks["record_mouse_moves"].get(),
                "autoclick_hotkey": click_hk,
                "autoclick_button": click_btn,
                "autoclick_interval_ms": click_interval_ms,
                "autoclick_count": click_count,
                "autoclick_follow_cursor": self.checks["autoclick_follow_cursor"].get(),
                "autoclick_fixed_x": fixed_x,
                "autoclick_fixed_y": fixed_y,
            })
            self._save_settings_to_disk()
            self.status_var.set("Settings saved")
        except Exception as exc:
            messagebox.showerror("Invalid Settings", str(exc))

    def trigger_record(self):
        self.macro_tool.start_recording(
            max_duration_sec=self.settings["max_duration_sec"],
            stop_hotkey_label=self.settings["stop_hotkey"],
            is_blocked=self.auto_clicker.clicking,
        )

    def trigger_play(self):
        self.macro_tool.start_playback(
            loop_count=self.settings["loop_count"],
            speed_multiplier=self.settings["speed_multiplier"],
            loop_delay_sec=self.settings["loop_delay_sec"],
            abort_hotkey_label=self.settings["abort_hotkey"],
            is_blocked=self.auto_clicker.clicking,
        )

    def trigger_start_clicker(self):
        if self.macro_tool.recording or self.macro_tool.playing:
            return
        self.auto_clicker.start(
            button_name=self.settings["autoclick_button"],
            interval_ms=self.settings["autoclick_interval_ms"],
            click_count=self.settings["autoclick_count"],
            follow_cursor=self.settings["autoclick_follow_cursor"],
            fixed_x=self.settings["autoclick_fixed_x"],
            fixed_y=self.settings["autoclick_fixed_y"],
            hotkey_label=self.settings["autoclick_hotkey"],
        )

    def trigger_toggle_clicker(self):
        if not self.auto_clicker.clicking and (self.macro_tool.recording or self.macro_tool.playing):
            return
        self.auto_clicker.toggle(
            button_name=self.settings["autoclick_button"],
            interval_ms=self.settings["autoclick_interval_ms"],
            click_count=self.settings["autoclick_count"],
            follow_cursor=self.settings["autoclick_follow_cursor"],
            fixed_x=self.settings["autoclick_fixed_x"],
            fixed_y=self.settings["autoclick_fixed_y"],
            hotkey_label=self.settings["autoclick_hotkey"],
        )

    def _matches_hotkey(self, key, setting_key: str) -> bool:
        try:
            target = parse_hotkey(self.settings[setting_key])
        except ValueError:
            return False
        if isinstance(target, str):
            return getattr(key, "char", None) and key.char.lower() == target
        return key == target

    def on_key_press(self, key):
        if self._matches_hotkey(key, "autoclick_hotkey"):
            self.trigger_toggle_clicker()
            return
        if self._matches_hotkey(key, "record_hotkey"):
            self.trigger_record()
            return
        if self._matches_hotkey(key, "stop_hotkey"):
            self.macro_tool.stop_recording()
            return
        if self._matches_hotkey(key, "play_hotkey"):
            self.trigger_play()
            return
        if self._matches_hotkey(key, "abort_hotkey") and self.macro_tool.playing:
            self.macro_tool.stop_playback()
            return

        self.macro_tool.record_key_press(key, record_keys=self.settings["record_keys"])

    def on_key_release(self, key):
        if any(
            self._matches_hotkey(key, hk)
            for hk in ("record_hotkey", "stop_hotkey", "play_hotkey", "abort_hotkey", "autoclick_hotkey")
        ):
            return
        self.macro_tool.record_key_release(key, record_keys=self.settings["record_keys"])

    def on_move(self, x, y):
        self.macro_tool.record_mouse_move(
            x,
            y,
            record_mouse_moves=self.settings["record_mouse_moves"],
            min_move_px=self.settings["min_move_px"],
            min_move_interval_ms=self.settings["min_move_interval_ms"],
        )

    def on_click(self, x, y, button, pressed):
        self.macro_tool.record_mouse_click(x, y, button, pressed, record_clicks=self.settings["record_clicks"])

    def on_scroll(self, x, y, dx, dy):
        self.macro_tool.record_mouse_scroll(x, y, dx, dy, record_scroll=self.settings["record_scroll"])

    def on_close(self):
        self.macro_tool.stop_playback()
        self.auto_clicker.stop()
        self.macro_tool.stop_recording()
        self.mouse_listener.stop()
        self.kb_listener.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    MacroGUI(root)
    root.mainloop()