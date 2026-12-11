import json
import os
import sys
import threading
import time
import tkinter as tk
from tkinter import messagebox, ttk
from pynput import keyboard, mouse


def get_app_dir() -> str:
    """Save macro.json and macro_settings.json beside the .exe or .py script."""
    if getattr(sys, "frozen", False):
        return os.path.dirname(sys.executable)
    return os.path.dirname(os.path.abspath(__file__))


APP_DIR = get_app_dir()
MACRO_FILE = os.path.join(APP_DIR, "macro.json")
SETTINGS_FILE = os.path.join(APP_DIR, "macro_settings.json")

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


class MacroGUI:
    def __init__(self, root: tk.Tk):
        self.root = root
        self.root.title("Game Macro Recorder & Player")
        self.root.geometry("470x540")
        self.root.resizable(False, False)

        self.settings = self._load_settings()
        self.events = []
        self.recording = False
        self.playing = False
        self.stop_requested = False

        self.start_time = 0.0
        self.last_move_time = 0.0
        self.last_recorded_pos = None
        self.duration_timer = None
        self.worker_thread = None

        self.kb_controller = keyboard.Controller()
        self.mouse_controller = mouse.Controller()

        self._build_ui()
        self._load_values_into_ui()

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

    def _build_ui(self):
        pad = {"padx": 10, "pady": 5}

        status_frame = ttk.LabelFrame(self.root, text="Status", padding=8)
        status_frame.pack(fill="x", **pad)

        self.status_var = tk.StringVar(value="Idle")
        self.count_var = tk.StringVar(value="Saved events: 0")
        ttk.Label(status_frame, textvariable=self.status_var, font=("Segoe UI", 10, "bold")).pack(anchor="w")
        ttk.Label(status_frame, textvariable=self.count_var).pack(anchor="w")

        keys_frame = ttk.LabelFrame(self.root, text="Keybinds (e.g. f7, f8, f9, esc)", padding=8)
        keys_frame.pack(fill="x", **pad)

        self.entries = {}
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

        timing_frame = ttk.LabelFrame(self.root, text="Duration & Playback Settings", padding=8)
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

        filter_frame = ttk.LabelFrame(self.root, text="Capture Filters", padding=8)
        filter_frame.pack(fill="x", **pad)

        self.checks = {}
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

        btn_frame = ttk.Frame(self.root, padding=8)
        btn_frame.pack(fill="x", **pad)

        ttk.Button(btn_frame, text="Apply Settings", command=self.apply_settings).pack(side="left", padx=(0, 6))
        ttk.Button(btn_frame, text="Record", command=self.start_recording).pack(side="left", padx=(0, 6))
        ttk.Button(btn_frame, text="Stop Rec", command=self.stop_recording).pack(side="left", padx=(0, 6))
        ttk.Button(btn_frame, text="Play", command=self.start_playback).pack(side="left", padx=(0, 6))
        ttk.Button(btn_frame, text="Stop Play", command=self.request_stop_playback).pack(side="left")

    def _load_values_into_ui(self):
        for k, ent in self.entries.items():
            ent.delete(0, tk.END)
            ent.insert(0, str(self.settings[k]))
        for k, var in self.checks.items():
            var.set(bool(self.settings[k]))
        self._refresh_saved_count()

    def _refresh_saved_count(self):
        try:
            with open(MACRO_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            self.count_var.set(f"Saved events in macro.json: {len(data)}")
        except Exception:
            self.count_var.set("Saved events in macro.json: 0")

    def apply_settings(self):
        try:
            rec_hk = self.entries["record_hotkey"].get().strip().lower()
            stop_hk = self.entries["stop_hotkey"].get().strip().lower()
            play_hk = self.entries["play_hotkey"].get().strip().lower()
            abort_hk = self.entries["abort_hotkey"].get().strip().lower()

            for hk in (rec_hk, stop_hk, play_hk, abort_hk):
                parse_hotkey(hk)

            max_dur = float(self.entries["max_duration_sec"].get())
            loops = int(self.entries["loop_count"].get())
            speed = float(self.entries["speed_multiplier"].get())
            loop_delay = float(self.entries["loop_delay_sec"].get())
            min_px = float(self.entries["min_move_px"].get())
            min_ms = float(self.entries["min_move_interval_ms"].get())

            if max_dur < 0 or loops < 0 or speed <= 0 or loop_delay < 0 or min_px < 0 or min_ms < 0:
                raise ValueError("Durations, loop counts, and thresholds must be non-negative (speed must be > 0).")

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
            })
            self._save_settings_to_disk()
            self.status_var.set("Settings saved")
        except Exception as exc:
            messagebox.showerror("Invalid Settings", str(exc))

    def _set_status(self, text: str):
        self.root.after(0, lambda: self.status_var.set(text))

    def _elapsed(self):
        return round(time.perf_counter() - self.start_time, 6)

    def _serialize_key(self, key):
        try:
            return {"kind": "char", "value": key.char}
        except AttributeError:
            return {"kind": "special", "value": key.name}

    def _deserialize_key(self, data):
        if data["kind"] == "char":
            return data["value"]
        return getattr(keyboard.Key, data["value"])

    def start_recording(self):
        if self.recording or self.playing:
            return
        self.events = []
        self.last_move_time = 0.0
        self.last_recorded_pos = None
        self.start_time = time.perf_counter()
        self.recording = True
        self._set_status(f"Recording... (Stop: {self.settings['stop_hotkey'].upper()})")

        max_dur = self.settings["max_duration_sec"]
        if max_dur > 0:
            self.duration_timer = threading.Timer(max_dur, self.stop_recording)
            self.duration_timer.daemon = True
            self.duration_timer.start()

    def stop_recording(self):
        if self.duration_timer:
            self.duration_timer.cancel()
            self.duration_timer = None
        if not self.recording:
            return
        self.recording = False
        with open(MACRO_FILE, "w", encoding="utf-8") as f:
            json.dump(self.events, f, indent=2)
        self.root.after(0, self._refresh_saved_count)
        self._set_status(f"Saved {len(self.events)} events")

    def start_playback(self):
        if self.recording or self.playing:
            return
        try:
            with open(MACRO_FILE, "r", encoding="utf-8") as f:
                saved_events = json.load(f)
        except FileNotFoundError:
            messagebox.showwarning("Missing Macro", "No saved macro found yet. Record one first!")
            return

        if not saved_events:
            messagebox.showwarning("Empty Macro", "The saved macro has no events.")
            return

        self.playing = True
        self.stop_requested = False
        self.worker_thread = threading.Thread(target=self._playback_loop, args=(saved_events,), daemon=True)
        self.worker_thread.start()

    def request_stop_playback(self):
        if self.playing:
            self.stop_requested = True

    def _sleep_interruptible(self, seconds: float):
        deadline = time.perf_counter() + max(0.0, seconds)
        while not self.stop_requested and time.perf_counter() < deadline:
            remaining = deadline - time.perf_counter()
            time.sleep(min(0.01, remaining))

    def _playback_loop(self, saved_events):
        loops = self.settings["loop_count"]
        speed = self.settings["speed_multiplier"]
        loop_delay = self.settings["loop_delay_sec"]
        infinite = loops == 0
        iteration = 0

        try:
            while not self.stop_requested and (infinite or iteration < loops):
                iteration += 1
                label = f"Playing loop {iteration}" if infinite else f"Playing loop {iteration}/{loops}"
                self._set_status(f"{label} (Abort: {self.settings['abort_hotkey'].upper()})")

                last_t = 0.0
                for ev in saved_events:
                    if self.stop_requested:
                        break
                    raw_delay = max(0.0, ev["t"] - last_t)
                    self._sleep_interruptible(raw_delay / speed)
                    last_t = ev["t"]
                    if self.stop_requested:
                        break
                    self._dispatch_event(ev)

                if not self.stop_requested and (infinite or iteration < loops) and loop_delay > 0:
                    self._sleep_interruptible(loop_delay)
        finally:
            self.playing = False
            self.stop_requested = False
            self._set_status("Idle")

    def _dispatch_event(self, ev):
        etype = ev["type"]
        if etype == "key_down":
            self.kb_controller.press(self._deserialize_key(ev["key"]))
        elif etype == "key_up":
            self.kb_controller.release(self._deserialize_key(ev["key"]))
        elif etype == "mouse_move":
            self.mouse_controller.position = (ev["x"], ev["y"])
        elif etype == "mouse_click":
            btn = getattr(mouse.Button, ev["button"])
            self.mouse_controller.position = (ev["x"], ev["y"])
            if ev["pressed"]:
                self.mouse_controller.press(btn)
            else:
                self.mouse_controller.release(btn)
        elif etype == "mouse_scroll":
            self.mouse_controller.position = (ev["x"], ev["y"])
            self.mouse_controller.scroll(ev["dx"], ev["dy"])

    def _matches_hotkey(self, key, setting_key: str) -> bool:
        try:
            target = parse_hotkey(self.settings[setting_key])
        except ValueError:
            return False
        if isinstance(target, str):
            return getattr(key, "char", None) and key.char.lower() == target
        return key == target

    def on_key_press(self, key):
        if self._matches_hotkey(key, "record_hotkey"):
            self.start_recording()
            return
        if self._matches_hotkey(key, "stop_hotkey"):
            self.stop_recording()
            return
        if self._matches_hotkey(key, "play_hotkey"):
            self.start_playback()
            return
        if self._matches_hotkey(key, "abort_hotkey") and self.playing:
            self.request_stop_playback()
            return

        if self.recording and self.settings["record_keys"]:
            self.events.append({
                "t": self._elapsed(),
                "type": "key_down",
                "key": self._serialize_key(key),
            })

    def on_key_release(self, key):
        if not self.recording or not self.settings["record_keys"]:
            return
        if any(self._matches_hotkey(key, hk) for hk in ("record_hotkey", "stop_hotkey", "play_hotkey", "abort_hotkey")):
            return
        self.events.append({
            "t": self._elapsed(),
            "type": "key_up",
            "key": self._serialize_key(key),
        })

    def on_move(self, x, y):
        if not self.recording or not self.settings["record_mouse_moves"]:
            return
        now = time.perf_counter()
        min_interval = self.settings["min_move_interval_ms"] / 1000.0
        if (now - self.last_move_time) < min_interval:
            return
        if self.last_recorded_pos is not None:
            dx = x - self.last_recorded_pos[0]
            dy = y - self.last_recorded_pos[1]
            dist = (dx * dx + dy * dy) ** 0.5
            if dist < self.settings["min_move_px"]:
                return
        self.last_move_time = now
        self.last_recorded_pos = (x, y)
        self.events.append({
            "t": self._elapsed(),
            "type": "mouse_move",
            "x": x,
            "y": y,
        })

    def on_click(self, x, y, button, pressed):
        if self.recording and self.settings["record_clicks"]:
            self.events.append({
                "t": self._elapsed(),
                "type": "mouse_click",
                "x": x,
                "y": y,
                "button": button.name,
                "pressed": pressed,
            })

    def on_scroll(self, x, y, dx, dy):
        if self.recording and self.settings["record_scroll"]:
            self.events.append({
                "t": self._elapsed(),
                "type": "mouse_scroll",
                "x": x,
                "y": y,
                "dx": dx,
                "dy": dy,
            })

    def on_close(self):
        self.stop_requested = True
        self.stop_recording()
        self.mouse_listener.stop()
        self.kb_listener.stop()
        self.root.destroy()


if __name__ == "__main__":
    root = tk.Tk()
    MacroGUI(root)
    root.mainloop()
