from __future__ import annotations

from datetime import datetime, timezone
from io import BytesIO
from pathlib import Path
from typing import Any
from uuid import uuid4

from PIL import Image

from .models import VisionError
from .paths import screenshots_dir
from .windows import resolve_window


def _mss():
    try:
        import mss
        return mss.mss()
    except ImportError as exc:
        raise VisionError("dependency_missing", "Install the screen-capture dependency mss.") from exc


def _image_from_monitor(monitor: dict[str, int]) -> Image.Image:
    with _mss() as source:
        shot = source.grab(monitor)
        return Image.frombytes("RGB", shot.size, shot.rgb)


def _save_image(image: Image.Image, prefix: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S_%fZ")
    path: Path = screenshots_dir() / f"{prefix}_{now}_{uuid4().hex[:8]}.png"
    image.save(path, format="PNG", optimize=True)
    return {"image_path": str(path), "mime_type": "image/png", "width": image.width, "height": image.height}


def capture_screen(monitor_index: int = 0) -> dict[str, Any]:
    with _mss() as source:
        monitors = source.monitors
        if monitor_index < 0 or monitor_index >= len(monitors):
            raise VisionError("invalid_monitor", "Monitor index must be 0 (all displays) or a listed display index.",
                              {"monitor_count": max(0, len(monitors) - 1)})
        monitor = monitors[monitor_index]
        shot = source.grab(monitor)
        image = Image.frombytes("RGB", shot.size, shot.rgb)
    result = _save_image(image, "screen")
    result.update({"monitor_index": monitor_index, "monitor_count": len(monitors) - 1})
    return result


def capture_window(hwnd: int | None = None, title: str | None = None) -> dict[str, Any]:
    info = resolve_window(hwnd=hwnd, title=title)
    if info["minimized"]:
        raise VisionError("window_minimized", "The requested window is minimized and cannot be captured reliably.",
                          {"hwnd": info["hwnd"], "title": info["title"]})
    rect = info.get("rect")
    if not rect:
        raise VisionError("window_rect_unavailable", "Windows did not provide the requested window bounds.")
    width = rect["right"] - rect["left"]
    height = rect["bottom"] - rect["top"]
    if width <= 0 or height <= 0:
        raise VisionError("empty_window", "The requested window has an empty capture region.")
    image = _image_from_monitor({"left": rect["left"], "top": rect["top"], "width": width, "height": height})
    result = _save_image(image, "window")
    result.update({"hwnd": info["hwnd"], "title": info["title"], "process_name": info["process_name"]})
    return result


def capture_frame() -> Image.Image:
    """Capture a virtual-desktop frame in memory for change detection; do not persist it."""
    with _mss() as source:
        shot = source.grab(source.monitors[0])
        return Image.frombytes("RGB", shot.size, shot.rgb)


def capture_window_frame(hwnd: int) -> Image.Image:
    """Capture one current window in memory for change detection; do not persist it."""
    info = resolve_window(hwnd=hwnd)
    if info["minimized"]:
        raise VisionError("window_minimized", "The observed window is minimized.")
    rect = info.get("rect")
    if not rect:
        raise VisionError("window_rect_unavailable", "Windows did not provide the observed window bounds.")
    width = rect["right"] - rect["left"]
    height = rect["bottom"] - rect["top"]
    if width <= 0 or height <= 0:
        raise VisionError("empty_window", "The observed window has an empty capture region.")
    return _image_from_monitor({"left": rect["left"], "top": rect["top"], "width": width, "height": height})


def save_event_frame(image: Image.Image) -> dict[str, Any]:
    return _save_image(image, "event")
