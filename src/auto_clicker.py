import threading
import time
from pynput import mouse


class AutoClicker:
    """Standalone auto-clicker worker using pynput."""

    def __init__(self, mouse_controller: mouse.Controller | None = None, on_status=None, on_state_change=None):
        self.mouse_controller = mouse_controller or mouse.Controller()
        self.on_status = on_status
        self.on_state_change = on_state_change

        self.clicking = False
        self.stop_requested = False
        self._thread = None

    def _emit_status(self, text: str):
        if callable(self.on_status):
            self.on_status(text)

    def _emit_state_change(self):
        if callable(self.on_state_change):
            self.on_state_change()

    @staticmethod
    def resolve_button(button_name: str) -> mouse.Button:
        cleaned = (button_name or "left").strip().lower()
        return getattr(mouse.Button, cleaned, mouse.Button.left)

    def toggle(
        self,
        button_name: str = "left",
        interval_ms: float = 100.0,
        click_count: int = 0,
        follow_cursor: bool = True,
        fixed_x: int = 0,
        fixed_y: int = 0,
        hotkey_label: str = "F6",
    ):
        if self.clicking:
            self.stop()
        else:
            self.start(
                button_name=button_name,
                interval_ms=interval_ms,
                click_count=click_count,
                follow_cursor=follow_cursor,
                fixed_x=fixed_x,
                fixed_y=fixed_y,
                hotkey_label=hotkey_label,
            )

    def start(
        self,
        button_name: str = "left",
        interval_ms: float = 100.0,
        click_count: int = 0,
        follow_cursor: bool = True,
        fixed_x: int = 0,
        fixed_y: int = 0,
        hotkey_label: str = "F6",
    ):
        if self.clicking:
            return
        self.clicking = True
        self.stop_requested = False
        self._emit_state_change()

        self._thread = threading.Thread(
            target=self._run_loop,
            kwargs={
                "button_name": button_name,
                "interval_ms": interval_ms,
                "click_count": click_count,
                "follow_cursor": follow_cursor,
                "fixed_x": fixed_x,
                "fixed_y": fixed_y,
                "hotkey_label": hotkey_label,
            },
            daemon=True,
        )
        self._thread.start()

    def stop(self):
        if self.clicking:
            self.stop_requested = True

    def _sleep_interruptible(self, seconds: float):
        deadline = time.perf_counter() + max(0.0, seconds)
        while not self.stop_requested and time.perf_counter() < deadline:
            remaining = deadline - time.perf_counter()
            time.sleep(min(0.005, remaining))

    def _run_loop(
        self,
        button_name: str,
        interval_ms: float,
        click_count: int,
        follow_cursor: bool,
        fixed_x: int,
        fixed_y: int,
        hotkey_label: str,
    ):
        btn = self.resolve_button(button_name)
        interval_sec = max(0.001, float(interval_ms) / 1000.0)
        target_count = max(0, int(click_count))
        done = 0

        try:
            while not self.stop_requested and (target_count == 0 or done < target_count):
                if not follow_cursor:
                    self.mouse_controller.position = (int(fixed_x), int(fixed_y))
                self.mouse_controller.click(btn, 1)
                done += 1
                count_str = f"{done}" if target_count == 0 else f"{done}/{target_count}"
                self._emit_status(f"Auto-clicking ({count_str})... Toggle: {hotkey_label.upper()}")
                if target_count > 0 and done >= target_count:
                    break
                self._sleep_interruptible(interval_sec)
        finally:
            self.clicking = False
            self.stop_requested = False
            self._emit_status("Idle")
            self._emit_state_change()