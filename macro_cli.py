import json
import time
from pynput import keyboard, mouse

MACRO_FILE = "macro.json"


class MacroTool:
    def __init__(self):
        self.events = []
        self.recording = False
        self.playing = False
        self.start_time = 0.0
        self.kb_controller = keyboard.Controller()
        self.mouse_controller = mouse.Controller()
        self.kb_listener = None
        self.mouse_listener = None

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
        self.start_time = time.perf_counter()
        self.recording = True
        print("[REC] Recording started... Press F8 to stop.")

    def stop_recording(self):
        if not self.recording:
            return
        self.recording = False
        with open(MACRO_FILE, "w", encoding="utf-8") as f:
            json.dump(self.events, f, indent=2)
        print(f"[REC] Stopped. Saved {len(self.events)} events to {MACRO_FILE}.")

    def play_macro(self, loop_count=1):
        if self.recording or self.playing:
            return
        try:
            with open(MACRO_FILE, "r", encoding="utf-8") as f:
                saved_events = json.load(f)
        except FileNotFoundError:
            print(f"[ERR] No macro file found at {MACRO_FILE}. Record one first with F7.")
            return

        if not saved_events:
            print("[WARN] Macro file is empty.")
            return

        self.playing = True
        print(f"[PLAY] Playing {len(saved_events)} events (loop={loop_count}). Press Esc to abort.")

        try:
            for iteration in range(loop_count):
                if not self.playing:
                    break
                last_t = 0.0
                for ev in saved_events:
                    if not self.playing:
                        break
                    delay = max(0.0, ev["t"] - last_t)
                    time.sleep(delay)
                    last_t = ev["t"]
                    self._dispatch_event(ev)
                if loop_count > 1 and self.playing:
                    print(f"[PLAY] Completed loop {iteration + 1}/{loop_count}")
        finally:
            self.playing = False
            print("[PLAY] Playback finished.")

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

    def on_key_press(self, key):
        if key == keyboard.Key.f7:
            self.start_recording()
            return
        if key == keyboard.Key.f8:
            self.stop_recording()
            return
        if key == keyboard.Key.f9:
            self.play_macro(loop_count=1)
            return
        if key == keyboard.Key.esc and self.playing:
            self.playing = False
            return

        if self.recording:
            self.events.append({
                "t": self._elapsed(),
                "type": "key_down",
                "key": self._serialize_key(key),
            })

    def on_key_release(self, key):
        if self.recording and key not in (keyboard.Key.f7, keyboard.Key.f8, keyboard.Key.f9):
            self.events.append({
                "t": self._elapsed(),
                "type": "key_up",
                "key": self._serialize_key(key),
            })

    def on_move(self, x, y):
        if self.recording:
            self.events.append({
                "t": self._elapsed(),
                "type": "mouse_move",
                "x": x,
                "y": y,
            })

    def on_click(self, x, y, button, pressed):
        if self.recording:
            self.events.append({
                "t": self._elapsed(),
                "type": "mouse_click",
                "x": x,
                "y": y,
                "button": button.name,
                "pressed": pressed,
            })

    def on_scroll(self, x, y, dx, dy):
        if self.recording:
            self.events.append({
                "t": self._elapsed(),
                "type": "mouse_scroll",
                "x": x,
                "y": y,
                "dx": dx,
                "dy": dy,
            })

    def run(self):
        print("Controls: [F7] Start Rec | [F8] Stop Rec | [F9] Play Macro | [Esc] Stop Playback")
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
        try:
            self.kb_listener.join()
        except KeyboardInterrupt:
            pass
        finally:
            self.stop_recording()
            self.mouse_listener.stop()
            self.kb_listener.stop()


if __name__ == "__main__":
    MacroTool().run()
