"""Short, visible, opt-in observation of one foreground Notepad window."""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass
from threading import Condition, Thread
import time


ARM_SECONDS = 5
WATCH_SECONDS = 75
CONSENT_SECONDS = 30
SAMPLE_MS = 500
FRAME_LIMIT = 2
FRAME_TTL_SECONDS = 20


@dataclass(frozen=True)
class WatchFrame:
    number: int
    png: bytes
    width: int
    height: int


def changed(previous: bytes, current: bytes) -> bool:
    # Ignore tiny changes such as the blinking caret. Samples are the blue
    # channel of an image reduced to a longest edge of 640 pixels.
    if len(previous) != len(current):
        return True
    different_pixels = 0
    for before, after in zip(previous, current):
        if abs(before - after) >= 32:
            different_pixels += 1
            if different_pixels >= 24:
                return True
    return False


class WindowWatch:
    def __init__(
        self,
        select_window: Callable[[], int | None],
        sample_window: Callable[[int], bytes],
        capture_window: Callable[[int], tuple[bytes, int, int]],
    ) -> None:
        self._select_window = select_window
        self._sample_window = sample_window
        self._capture_window = capture_window
        self._condition = Condition()
        self._state = "awaiting_consent"
        self._pending: list[WatchFrame] = []
        self._thread = Thread(target=self._show_controls, daemon=True, name="mint-vision-watch")

    def start(self) -> None:
        self._thread.start()

    def running(self) -> bool:
        return self._thread.is_alive()

    def stop(self) -> None:
        with self._condition:
            self._pending.clear()
            self._state = "stopped"
            self._condition.notify_all()

    def next_frame(self, timeout: float) -> tuple[str, WatchFrame | None]:
        with self._condition:
            self._condition.wait_for(
                lambda: self._pending or self._state not in {"awaiting_consent", "arming", "watching"},
                timeout=timeout,
            )
            frame = self._pending.pop(0) if self._pending else None
            return self._state, frame

    def _set_state(self, state: str) -> None:
        with self._condition:
            if self._state != "stopped":
                self._state = state
            if state not in {"arming", "watching", "complete"}:
                self._pending.clear()
            self._condition.notify_all()

    def _drop_frame(self, number: int) -> None:
        with self._condition:
            self._pending = [frame for frame in self._pending if frame.number != number]

    def _show_controls(self) -> None:
        try:
            import tkinter as tk

            root = tk.Tk()
        except Exception:
            self._set_state("controls_unavailable")
            return

        hwnd = None
        baseline = None
        changed_at = None
        produced = 0
        deadline = time.monotonic() + CONSENT_SECONDS

        def finish(state: str) -> None:
            self._set_state(state)
            root.destroy()

        def stop() -> None:
            self.stop()
            root.destroy()

        def close_after_delivery() -> None:
            with self._condition:
                waiting = self._state == "complete" and bool(self._pending)
            if waiting:
                root.after(SAMPLE_MS, close_after_delivery)
            else:
                root.destroy()

        def tick() -> None:
            nonlocal hwnd, baseline, changed_at, produced, deadline
            now = time.monotonic()
            if self._state == "stopped":
                root.destroy()
                return
            if self._state == "awaiting_consent" and now >= deadline:
                finish("consent_expired")
                return
            if self._state == "arming" and now >= deadline:
                try:
                    hwnd = self._select_window()
                except Exception:
                    finish("window_unavailable")
                    return
                if hwnd is None:
                    finish("notepad_not_in_foreground")
                    return
                self._set_state("watching")
                deadline = now + WATCH_SECONDS
                status.config(text="Watching Notepad. Ends after two changes or 75 seconds.")
                # Let the panel repaint before taking the baseline. Its status
                # stays static while sampling, even if it overlaps Notepad.
                root.after(SAMPLE_MS, tick)
                return
            if self._state == "watching":
                if now >= deadline:
                    finish("expired")
                    return
                try:
                    sample = self._sample_window(hwnd)
                    if baseline is None:
                        baseline = sample
                    elif not changed(baseline, sample):
                        changed_at = None
                    elif changed_at is None:
                        changed_at = now
                    elif now - changed_at >= 0.5:
                        png, width, height = self._capture_window(hwnd)
                        with self._condition:
                            if self._state == "watching":
                                produced += 1
                                self._pending.append(WatchFrame(produced, png, width, height))
                                self._condition.notify_all()
                        root.after(FRAME_TTL_SECONDS * 1000, self._drop_frame, produced)
                        baseline = sample
                        changed_at = None
                        if produced >= FRAME_LIMIT:
                            self._set_state("complete")
                            status.config(text="Complete. The last screenshot expires in 20 seconds.")
                            root.after(SAMPLE_MS, close_after_delivery)
                            return
                except Exception:
                    finish("window_unavailable")
                    return
            root.after(SAMPLE_MS, tick)

        def arm() -> None:
            nonlocal deadline
            self._set_state("arming")
            deadline = time.monotonic() + ARM_SECONDS
            start_button.config(state="disabled")
            status.config(text=f"Switch to the test Notepad window within {ARM_SECONDS} seconds.")

        try:
            root.title("Mint Vision | Screen observation")
            root.attributes("-topmost", True)
            root.geometry(f"430x112+{max(0, root.winfo_screenwidth() - 455)}+32")
            root.resizable(False, False)
            root.protocol("WM_DELETE_WINDOW", stop)
            status = tk.Label(root, text="Ready. Start to watch one Notepad window for two changes.", wraplength=410, pady=12)
            status.pack()
            start_button = tk.Button(root, text="Start watching", command=arm)
            start_button.pack(side="left", expand=True)
            tk.Button(root, text="Stop", command=stop).pack(side="left", expand=True)
            root.after(SAMPLE_MS, tick)
            root.mainloop()
        except Exception:
            self._set_state("controls_unavailable")
            try:
                root.destroy()
            except tk.TclError:
                pass
        finally:
            # The repeating callback references itself. Release its Tk objects
            # on this thread, where their interpreter was created.
            tick = None
            close_after_delivery = None
            with self._condition:
                if self._state in {"awaiting_consent", "arming", "watching"}:
                    self._state = "closed"
                self._pending.clear()
                self._condition.notify_all()
