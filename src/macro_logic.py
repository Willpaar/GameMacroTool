import json
import threading
import time
from pynput import keyboard, mouse


class MacroTool:
    """Core macro recording, persistence, and playback engine."""

    def __init__(
        self,
        macro_file: str = "macro.json",
        kb_controller: keyboard.Controller | None = None,
        mouse_controller: mouse.Controller | None = None,
        on_status=None,
        on_state_change=None,
        on_recording_saved=None,
    ):
        self.macro_file = macro_file
        self.kb_controller = kb_controller or keyboard.Controller()
        self.mouse_controller = mouse_controller or mouse.Controller()
        self.on_status = on_status
        self.on_state_change = on_state_change
        self.on_recording_saved = on_recording_saved

        self.events = []
        self.has_recorded_in_session = False
        self.recording = False
        self.playing = False
        self.stop_requested = False

        self.start_time = 0.0
        self.last_move_time = 0.0
        self.last_recorded_pos = None
        self._duration_timer = None
        self._play_thread = None

    def _emit_status(self, text: str):
        if callable(self.on_status):
            self.on_status(text)

    def _emit_state_change(self):
        if callable(self.on_state_change):
            self.on_state_change()

    def _elapsed(self) -> float:
        return round(time.perf_counter() - self.start_time, 6)

    @staticmethod
    def serialize_key(key):
<<<<<<< HEAD
        char = getattr(key, "char", None)
        if char is not None:
            return {"kind": "char", "value": char}

        vk = getattr(key, "vk", None)
        name = getattr(key, "name", None)
        if name and hasattr(keyboard.Key, name):
            return {"kind": "special", "value": name, "vk": vk}
        if vk is not None:
            return {"kind": "vk", "value": vk, "name": name}
        return {"kind": "special", "value": str(key), "vk": vk}

    @staticmethod
    def deserialize_key(data):
        if not isinstance(data, dict):
            return None
        kind = data.get("kind")
        value = data.get("value")

        if kind == "char" and value is not None:
            return value
        if kind == "special" and isinstance(value, str):
            special = getattr(keyboard.Key, value, None)
            if special is not None:
                return special
            if data.get("vk") is not None:
                return keyboard.KeyCode.from_vk(int(data["vk"]))
            return None
        if kind == "vk" and value is not None:
            return keyboard.KeyCode.from_vk(int(value))
        return None
=======
        try:
            return {"kind": "char", "value": key.char}
        except AttributeError:
            return {"kind": "special", "value": key.name}

    @staticmethod
    def deserialize_key(data):
        if data["kind"] == "char":
            return data["value"]
        return getattr(keyboard.Key, data["value"])
>>>>>>> 95e9e8f26f9e202b478e1dbdbab8e9ec1172ff5c

    def load_events_from_file(self, filepath: str | None = None, mark_session_recorded: bool = False):
        target = filepath or self.macro_file
        with open(target, "r", encoding="utf-8") as f:
            data = json.load(f)
        if not isinstance(data, list):
            raise ValueError("Macro file must contain a JSON list of events.")
        self.events = data
        self.has_recorded_in_session = bool(mark_session_recorded and len(data) > 0)
        self._emit_state_change()
        return self.events

    def save_events_to_file(self, filepath: str | None = None, events_data: list | None = None):
        target = filepath or self.macro_file
        payload = self.events if events_data is None else events_data
        with open(target, "w", encoding="utf-8") as f:
            json.dump(payload, f, indent=2)
        if callable(self.on_recording_saved):
            self.on_recording_saved(target, len(payload))

    def start_recording(
        self,
        max_duration_sec: float = 0.0,
        stop_hotkey_label: str = "F8",
        is_blocked: bool = False,
    ):
        if self.recording or self.playing or is_blocked:
            return
        self.events = []
        self.has_recorded_in_session = False
        self.last_move_time = 0.0
        self.last_recorded_pos = None
        self.start_time = time.perf_counter()
        self.recording = True
        self._emit_state_change()
        self._emit_status(f"Recording... (Stop: {stop_hotkey_label.upper()})")

        if max_duration_sec and max_duration_sec > 0:
            self._duration_timer = threading.Timer(max_duration_sec, self.stop_recording)
            self._duration_timer.daemon = True
            self._duration_timer.start()

    def stop_recording(self):
        if self._duration_timer:
            self._duration_timer.cancel()
            self._duration_timer = None
        if not self.recording:
            return
        self.recording = False
        self.has_recorded_in_session = len(self.events) > 0
        self.save_events_to_file(self.macro_file, self.events)
        self._emit_state_change()
        self._emit_status(f"Recorded {len(self.events)} events (ready to play or save)")

    def start_playback(
        self,
        loop_count: int = 1,
        speed_multiplier: float = 1.0,
        loop_delay_sec: float = 0.5,
        abort_hotkey_label: str = "ESC",
        is_blocked: bool = False,
    ):
        if self.recording or self.playing or is_blocked or not self.events:
            return
        snapshot = list(self.events)
        self.playing = True
        self.stop_requested = False
        self._emit_state_change()

        self._play_thread = threading.Thread(
            target=self._playback_loop,
            args=(snapshot, loop_count, speed_multiplier, loop_delay_sec, abort_hotkey_label),
            daemon=True,
        )
        self._play_thread.start()

    def stop_playback(self):
        if self.playing:
            self.stop_requested = True

    def _sleep_interruptible(self, seconds: float):
        deadline = time.perf_counter() + max(0.0, seconds)
        while not self.stop_requested and time.perf_counter() < deadline:
            remaining = deadline - time.perf_counter()
            time.sleep(min(0.01, remaining))

    def _playback_loop(
        self,
        saved_events: list,
        loop_count: int,
        speed_multiplier: float,
        loop_delay_sec: float,
        abort_hotkey_label: str,
    ):
        loops = max(0, int(loop_count))
        speed = max(0.01, float(speed_multiplier))
        loop_delay = max(0.0, float(loop_delay_sec))
        infinite = loops == 0
        iteration = 0
<<<<<<< HEAD
        error_msg = None
=======
>>>>>>> 95e9e8f26f9e202b478e1dbdbab8e9ec1172ff5c

        try:
            while not self.stop_requested and (infinite or iteration < loops):
                iteration += 1
                label = f"Playing loop {iteration}" if infinite else f"Playing loop {iteration}/{loops}"
                self._emit_status(f"{label} (Abort: {abort_hotkey_label.upper()})")

                last_t = 0.0
<<<<<<< HEAD
                for idx, ev in enumerate(saved_events):
=======
                for ev in saved_events:
>>>>>>> 95e9e8f26f9e202b478e1dbdbab8e9ec1172ff5c
                    if self.stop_requested:
                        break
                    raw_delay = max(0.0, ev["t"] - last_t)
                    self._sleep_interruptible(raw_delay / speed)
                    last_t = ev["t"]
                    if self.stop_requested:
                        break
<<<<<<< HEAD
                    try:
                        self.dispatch_event(ev)
                    except Exception as exc:
                        # Skip bad/unsupported key events instead of killing playback,
                        # or record the last error if it's a hard failure.
                        error_msg = f"Skipped event #{idx} ({ev.get('type')}): {exc}"

                if not self.stop_requested and (infinite or iteration < loops) and loop_delay > 0:
                    self._sleep_interruptible(loop_delay)
        except Exception as exc:
            error_msg = f"Playback stopped: {exc}"
        finally:
            self.playing = False
            self.stop_requested = False
            self._emit_status(error_msg or "Idle")
=======
                    self.dispatch_event(ev)

                if not self.stop_requested and (infinite or iteration < loops) and loop_delay > 0:
                    self._sleep_interruptible(loop_delay)
        finally:
            self.playing = False
            self.stop_requested = False
            self._emit_status("Idle")
>>>>>>> 95e9e8f26f9e202b478e1dbdbab8e9ec1172ff5c
            self._emit_state_change()

    def dispatch_event(self, ev: dict):
        etype = ev["type"]
        if etype == "key_down":
<<<<<<< HEAD
            key = self.deserialize_key(ev.get("key"))
            if key is not None:
                self.kb_controller.press(key)
        elif etype == "key_up":
            key = self.deserialize_key(ev.get("key"))
            if key is not None:
                self.kb_controller.release(key)
=======
            self.kb_controller.press(self.deserialize_key(ev["key"]))
        elif etype == "key_up":
            self.kb_controller.release(self.deserialize_key(ev["key"]))
>>>>>>> 95e9e8f26f9e202b478e1dbdbab8e9ec1172ff5c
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

    # --- Recording event handlers ---
    def record_key_press(self, key, record_keys: bool = True):
        if self.recording and record_keys:
            self.events.append({
                "t": self._elapsed(),
                "type": "key_down",
                "key": self.serialize_key(key),
            })

    def record_key_release(self, key, record_keys: bool = True):
        if self.recording and record_keys:
            self.events.append({
                "t": self._elapsed(),
                "type": "key_up",
                "key": self.serialize_key(key),
            })

    def record_mouse_move(
        self,
        x,
        y,
        record_mouse_moves: bool = True,
        min_move_px: float = 4.0,
        min_move_interval_ms: float = 15.0,
    ):
        if not self.recording or not record_mouse_moves:
            return
        now = time.perf_counter()
        if (now - self.last_move_time) < (float(min_move_interval_ms) / 1000.0):
            return
        if self.last_recorded_pos is not None:
            dx = x - self.last_recorded_pos[0]
            dy = y - self.last_recorded_pos[1]
            if (dx * dx + dy * dy) ** 0.5 < float(min_move_px):
                return
        self.last_move_time = now
        self.last_recorded_pos = (x, y)
        self.events.append({
            "t": self._elapsed(),
            "type": "mouse_move",
            "x": x,
            "y": y,
        })

    def record_mouse_click(self, x, y, button, pressed, record_clicks: bool = True):
        if self.recording and record_clicks:
            self.events.append({
                "t": self._elapsed(),
                "type": "mouse_click",
                "x": x,
                "y": y,
                "button": button.name,
                "pressed": pressed,
            })

    def record_mouse_scroll(self, x, y, dx, dy, record_scroll: bool = True):
        if self.recording and record_scroll:
            self.events.append({
                "t": self._elapsed(),
                "type": "mouse_scroll",
                "x": x,
                "y": y,
                "dx": dx,
                "dy": dy,
            })