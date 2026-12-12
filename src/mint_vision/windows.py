from __future__ import annotations

import os
from pathlib import Path
from typing import Any

from .models import VisionError


def _require_windows() -> None:
    if os.name != "nt":
        raise VisionError("windows_only", "Mint Vision window APIs are available only on Windows.")


def _win32() -> tuple[Any, Any, Any]:
    _require_windows()
    try:
        import win32api
        import win32gui
        import win32process
    except ImportError as exc:
        raise VisionError("dependency_missing", "Install the Windows dependency pywin32.") from exc
    try:
        import ctypes
        ctypes.windll.user32.SetProcessDPIAware()
    except Exception:
        pass
    return win32api, win32gui, win32process


def _process_path(pid: int) -> str | None:
    if not pid:
        return None
    try:
        import win32api
        import win32con
        import win32process
        handle = win32api.OpenProcess(win32con.PROCESS_QUERY_INFORMATION | win32con.PROCESS_VM_READ, False, pid)
        try:
            return win32process.GetModuleFileNameEx(handle, 0)
        finally:
            handle.Close()
    except Exception:
        return None


def window_info(hwnd: int) -> dict[str, Any]:
    _, win32gui, win32process = _win32()
    if not win32gui.IsWindow(hwnd):
        raise VisionError("window_not_found", "The supplied window handle is no longer valid.")
    title = win32gui.GetWindowText(hwnd)
    thread_id, pid = win32process.GetWindowThreadProcessId(hwnd)
    path = _process_path(pid)
    try:
        rect = win32gui.GetWindowRect(hwnd)
    except Exception:
        rect = None
    return {
        "hwnd": int(hwnd),
        "title": title,
        "process_id": int(pid),
        "process_name": Path(path).name if path else None,
        "process_path": path,
        "visible": bool(win32gui.IsWindowVisible(hwnd)),
        "minimized": bool(win32gui.IsIconic(hwnd)),
        "rect": {"left": rect[0], "top": rect[1], "right": rect[2], "bottom": rect[3]} if rect else None,
        "thread_id": int(thread_id),
    }


def get_active_window() -> dict[str, Any]:
    _, win32gui, _ = _win32()
    hwnd = int(win32gui.GetForegroundWindow())
    if not hwnd:
        raise VisionError("no_active_window", "Windows did not report an active window.")
    return window_info(hwnd)


def list_windows(include_hidden: bool = False) -> list[dict[str, Any]]:
    _, win32gui, _ = _win32()
    found: list[dict[str, Any]] = []

    def collect(hwnd: int, _context: Any) -> bool:
        try:
            visible = bool(win32gui.IsWindowVisible(hwnd))
            title = win32gui.GetWindowText(hwnd)
            if (include_hidden or visible) and (title.strip() or include_hidden):
                found.append(window_info(int(hwnd)))
        except Exception:
            pass
        return True

    win32gui.EnumWindows(collect, None)
    return found


def resolve_window(hwnd: int | None = None, title: str | None = None) -> dict[str, Any]:
    if hwnd is not None:
        return window_info(hwnd)
    if not title:
        return get_active_window()
    matches = [item for item in list_windows(include_hidden=False) if item["title"].casefold() == title.casefold()]
    if not matches:
        raise VisionError("window_not_found", "No visible window has the requested exact title.")
    if len(matches) > 1:
        raise VisionError("ambiguous_window", "More than one visible window has that exact title.",
                          {"matches": [{"hwnd": item["hwnd"], "title": item["title"]} for item in matches]})
    return matches[0]
