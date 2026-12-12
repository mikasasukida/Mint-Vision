"""Dependency-free MCP stdio server for Mint Vision (Windows only)."""

from __future__ import annotations

import base64
import ctypes
from ctypes import wintypes
from datetime import datetime, timezone
import json
import os
from pathlib import Path
import struct
import subprocess
import sys
import time
import uuid
import zlib

from mint_vision_watch import ARM_SECONDS, FRAME_LIMIT, WATCH_SECONDS, WindowWatch


SERVER_NAME = "mint-vision-local"
SERVER_VERSION = "0.3.2"
PROTOCOL_VERSION = "2025-03-26"
MAX_SCREEN_DIMENSION = 4096
DEFAULT_SCREEN_DIMENSION = 1920
CHANGE_SAMPLE_WIDTH = 32
CHANGE_SAMPLE_HEIGHT = 18
_last_ping_code: str | None = None
_screen_baselines: dict[str, tuple[int, int, bytes]] = {}
_window_watch: WindowWatch | None = None


TOOLS = [
    {
        "name": "ping",
        "description": "Generate a fresh random verification code and log the invocation locally. Call once per test; never reuse a prior code.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    },
    {
        "name": "get_time",
        "description": "Return the current local Windows system time, including its UTC offset.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    },
    {
        "name": "get_active_window",
        "description": "Read the title and process name of the current foreground window and its bounds. Does not capture or store the screen.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    },
    {
        "name": "capture_screen",
        "description": "Capture one on-demand image of the virtual desktop, a selected monitor, or the foreground window. Call only when the user explicitly asks to inspect the screen. The image is not saved locally. Optional max_dimension limits the longest output edge (default 1920 pixels).",
        "inputSchema": {
            "type": "object",
            "properties": {
                "max_dimension": {
                    "type": "integer",
                    "minimum": 256,
                    "maximum": MAX_SCREEN_DIMENSION,
                    "default": DEFAULT_SCREEN_DIMENSION,
                    "description": "Longest output edge in pixels. Defaults to 1920 to limit image transfer size.",
                },
                "target": {
                    "type": "string",
                    "enum": ["virtual_desktop", "monitor", "active_window"],
                    "default": "virtual_desktop",
                    "description": "Capture the complete virtual desktop, one monitor, or the current foreground window.",
                },
                "monitor_index": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "One-based monitor index from list_monitors. Required when target is monitor.",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    },
    {
        "name": "list_monitors",
        "description": "List connected Windows display monitors with one-based indices, physical bounds, and primary-monitor status. Does not capture screen pixels.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": True,
            "openWorldHint": False,
        },
    },
    {
        "name": "check_screen_change",
        "description": "On explicit request, compare the current screen target with the previous call in this server process. Retains only a small in-memory pixel signature, never a screenshot or file.",
        "inputSchema": {
            "type": "object",
            "properties": {
                "target": {
                    "type": "string",
                    "enum": ["virtual_desktop", "monitor", "active_window"],
                    "default": "virtual_desktop",
                    "description": "Compare the virtual desktop, one selected monitor, or the current foreground window.",
                },
                "monitor_index": {
                    "type": "integer",
                    "minimum": 1,
                    "description": "One-based monitor index from list_monitors. Required when target is monitor.",
                },
                "threshold": {
                    "type": "number",
                    "minimum": 0,
                    "maximum": 1,
                    "default": 0.03,
                    "description": "Normalized mean sampled-pixel difference required to report a change. Range 0 to 1.",
                },
            },
            "additionalProperties": False,
        },
        "annotations": {
            "readOnlyHint": True,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    },
    {
        "name": "start_window_watch",
        "description": "Only after the user explicitly requests a short live visual observation in the current local Dot conversation, show a Windows consent and stop panel. The user must click Start and switch to Notepad. Observes only that window, for up to two changes or 75 seconds. If the voice interaction ends, stop the watcher.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "openWorldHint": False},
    },
    {
        "name": "next_window_change",
        "description": "In the same local Dot conversation that called start_window_watch, wait up to 15 seconds for the next changed Notepad screenshot. Returns at most one image and its change number. Read and describe each image to the user immediately in this conversation. Call again only while the user-approved observation is active. Stop on a terminal state or user request.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": True, "idempotentHint": False, "openWorldHint": False},
    },
    {
        "name": "stop_window_watch",
        "description": "Stop this task's live visual observation and discard any pending screenshots. The user can also click Stop or close the Windows control panel.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {"readOnlyHint": False, "destructiveHint": False, "idempotentHint": True, "openWorldHint": False},
    },
    {
        "name": "open_notepad",
        "description": "Launch Windows Notepad. Use only after the user explicitly asks to open Notepad.",
        "inputSchema": {"type": "object", "properties": {}, "additionalProperties": False},
        "annotations": {
            "readOnlyHint": False,
            "destructiveHint": False,
            "idempotentHint": False,
            "openWorldHint": False,
        },
    },
]


class MintVisionError(RuntimeError):
    pass


def _local_now() -> datetime:
    return datetime.now().astimezone()


def _log_path() -> Path:
    configured = os.environ.get("MINT_VISION_LOG_DIR")
    root = Path(configured) if configured else Path(__file__).resolve().parents[1] / "logs"
    return root / f"phase0-calls-{_local_now():%Y%m%d}.jsonl"


def _append_log(entry: dict) -> None:
    path = _log_path()
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8", newline="\n") as stream:
        stream.write(json.dumps(entry, ensure_ascii=False, separators=(",", ":")) + "\n")
        stream.flush()


def _text_result(text: str) -> dict:
    return {"content": [{"type": "text", "text": text}]}


def _tool_ping(_arguments: dict) -> tuple[dict, dict]:
    global _last_ping_code
    code = uuid.uuid4().hex[:12].upper()
    while code == _last_ping_code:
        code = uuid.uuid4().hex[:12].upper()
    _last_ping_code = code
    local_time = _local_now().isoformat(timespec="milliseconds")
    return _text_result(f"PING_OK code={code} local_time={local_time}"), {"ping_code": code}


def _tool_get_time(_arguments: dict) -> tuple[dict, dict]:
    now = _local_now()
    return _text_result(now.isoformat(timespec="milliseconds")), {}


def _get_process_name(hwnd: int) -> tuple[int | None, str | None]:
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
    user32.GetWindowThreadProcessId.argtypes = [wintypes.HWND, ctypes.POINTER(wintypes.DWORD)]
    user32.GetWindowThreadProcessId.restype = wintypes.DWORD
    kernel32.OpenProcess.argtypes = [wintypes.DWORD, wintypes.BOOL, wintypes.DWORD]
    kernel32.OpenProcess.restype = wintypes.HANDLE
    kernel32.CloseHandle.argtypes = [wintypes.HANDLE]
    kernel32.CloseHandle.restype = wintypes.BOOL
    pid_value = wintypes.DWORD(0)
    user32.GetWindowThreadProcessId(wintypes.HWND(hwnd), ctypes.byref(pid_value))
    pid = int(pid_value.value) if pid_value.value else None
    if not pid:
        return None, None

    PROCESS_QUERY_LIMITED_INFORMATION = 0x1000
    process = kernel32.OpenProcess(PROCESS_QUERY_LIMITED_INFORMATION, False, pid)
    if not process:
        return pid, None
    try:
        size = wintypes.DWORD(32768)
        buffer = ctypes.create_unicode_buffer(size.value)
        query = kernel32.QueryFullProcessImageNameW
        query.argtypes = [wintypes.HANDLE, wintypes.DWORD, wintypes.LPWSTR, ctypes.POINTER(wintypes.DWORD)]
        query.restype = wintypes.BOOL
        if not query(process, 0, buffer, ctypes.byref(size)):
            return pid, None
        return pid, Path(buffer.value).name
    finally:
        kernel32.CloseHandle(process)


def _tool_get_active_window(_arguments: dict) -> tuple[dict, dict]:
    if os.name != "nt":
        raise MintVisionError("get_active_window is available only on Windows.")
    user32 = ctypes.WinDLL("user32", use_last_error=True)
    user32.GetForegroundWindow.argtypes = []
    user32.GetForegroundWindow.restype = wintypes.HWND
    user32.GetWindowTextLengthW.argtypes = [wintypes.HWND]
    user32.GetWindowTextLengthW.restype = ctypes.c_int
    user32.GetWindowTextW.argtypes = [wintypes.HWND, wintypes.LPWSTR, ctypes.c_int]
    user32.GetWindowTextW.restype = ctypes.c_int
    class Rect(ctypes.Structure):
        _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG), ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

    user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(Rect)]
    user32.GetWindowRect.restype = wintypes.BOOL
    hwnd = user32.GetForegroundWindow()
    if not hwnd:
        raise MintVisionError("Windows did not return a foreground window.")

    length = user32.GetWindowTextLengthW(hwnd)
    title_buffer = ctypes.create_unicode_buffer(max(2, min(int(length) + 1, 32768)))
    user32.GetWindowTextW(hwnd, title_buffer, len(title_buffer))
    pid, process_name = _get_process_name(int(hwnd))
    rect = Rect()
    bounds = None
    if user32.GetWindowRect(hwnd, ctypes.byref(rect)):
        bounds = {"left": int(rect.left), "top": int(rect.top), "right": int(rect.right), "bottom": int(rect.bottom)}
    data = {
        "window_title": title_buffer.value.strip(),
        "process_name": process_name,
        "pid": pid,
        "bounds": bounds,
    }
    return _text_result(json.dumps(data, ensure_ascii=False)), {}


def _enumerate_monitors() -> list[dict]:
    if os.name != "nt":
        raise MintVisionError("Monitor enumeration is available only on Windows.")
    user32 = ctypes.WinDLL("user32", use_last_error=True)

    class Rect(ctypes.Structure):
        _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG), ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

    class MonitorInfoEx(ctypes.Structure):
        _fields_ = [
            ("cbSize", wintypes.DWORD),
            ("rcMonitor", Rect),
            ("rcWork", Rect),
            ("dwFlags", wintypes.DWORD),
            ("szDevice", wintypes.WCHAR * 32),
        ]

    monitor_rows: list[dict] = []
    callback_type = ctypes.WINFUNCTYPE(wintypes.BOOL, wintypes.HANDLE, wintypes.HDC, ctypes.POINTER(Rect), ctypes.c_ssize_t)

    def collect(monitor_handle: int, _dc: int, _rect: object, _data: int) -> bool:
        info = MonitorInfoEx()
        info.cbSize = ctypes.sizeof(MonitorInfoEx)
        get_info = user32.GetMonitorInfoW
        get_info.argtypes = [wintypes.HANDLE, ctypes.POINTER(MonitorInfoEx)]
        get_info.restype = wintypes.BOOL
        if not get_info(monitor_handle, ctypes.byref(info)):
            return True
        rect = info.rcMonitor
        monitor_rows.append({
            "device_name": info.szDevice,
            "left": int(rect.left),
            "top": int(rect.top),
            "right": int(rect.right),
            "bottom": int(rect.bottom),
            "primary": bool(info.dwFlags & 1),
        })
        return True

    callback = callback_type(collect)
    user32.EnumDisplayMonitors.argtypes = [wintypes.HDC, ctypes.POINTER(Rect), callback_type, ctypes.c_ssize_t]
    user32.EnumDisplayMonitors.restype = wintypes.BOOL
    if not user32.EnumDisplayMonitors(None, None, callback, 0):
        raise MintVisionError("Windows could not enumerate display monitors.")
    monitor_rows.sort(key=lambda item: (item["top"], item["left"], item["device_name"]))
    for index, monitor in enumerate(monitor_rows, start=1):
        monitor["index"] = index
        monitor["width"] = monitor["right"] - monitor["left"]
        monitor["height"] = monitor["bottom"] - monitor["top"]
    if not monitor_rows:
        raise MintVisionError("Windows did not report any display monitors.")
    return monitor_rows


def _tool_list_monitors(_arguments: dict) -> tuple[dict, dict]:
    monitors = _enumerate_monitors()
    return _text_result(json.dumps({"monitors": monitors}, ensure_ascii=False)), {"monitor_count": len(monitors)}


def _png_chunk(kind: bytes, payload: bytes) -> bytes:
    body = kind + payload
    return struct.pack(">I", len(payload)) + body + struct.pack(">I", zlib.crc32(body) & 0xFFFFFFFF)


def _bgra_to_png(bgra: bytes, width: int, height: int) -> bytes:
    row_bytes = width * 4
    raw = bytearray()
    view = memoryview(bgra)
    for y in range(height):
        row = view[y * row_bytes : (y + 1) * row_bytes]
        rgb = bytearray(width * 3)
        rgb[0::3] = row[2::4]
        rgb[1::3] = row[1::4]
        rgb[2::3] = row[0::4]
        raw.append(0)  # PNG filter: None
        raw.extend(rgb)

    header = struct.pack(">IIBBBBB", width, height, 8, 2, 0, 0, 0)
    return b"\x89PNG\r\n\x1a\n" + _png_chunk(b"IHDR", header) + _png_chunk(b"IDAT", zlib.compress(raw, 3)) + _png_chunk(b"IEND", b"")


def _enable_capture_dpi_awareness() -> None:
    try:
        dpi_user32 = ctypes.WinDLL("user32", use_last_error=True)
        set_dpi = dpi_user32.SetProcessDpiAwarenessContext
        set_dpi.argtypes = [wintypes.HANDLE]
        set_dpi.restype = wintypes.BOOL
        set_dpi(ctypes.c_void_p(-4))  # PER_MONITOR_AWARE_V2
    except (AttributeError, OSError):
        pass


def _resolve_capture_region(
    target: str, monitor_index: int | None, *, expected_window: int | None = None,
) -> tuple[int, int, int, int, str, str]:
    if os.name != "nt":
        raise MintVisionError("Screen capture is available only on Windows.")
    _enable_capture_dpi_awareness()

    if monitor_index is not None and target != "monitor":
        raise MintVisionError("monitor_index is valid only when target is monitor.")
    if target == "virtual_desktop":
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetSystemMetrics.argtypes = [ctypes.c_int]
        user32.GetSystemMetrics.restype = ctypes.c_int
        left = user32.GetSystemMetrics(76)  # SM_XVIRTUALSCREEN
        top = user32.GetSystemMetrics(77)  # SM_YVIRTUALSCREEN
        width = user32.GetSystemMetrics(78)  # SM_CXVIRTUALSCREEN
        height = user32.GetSystemMetrics(79)  # SM_CYVIRTUALSCREEN
        label = "virtual desktop"
        key = "virtual_desktop"
    elif target == "monitor":
        if isinstance(monitor_index, bool) or not isinstance(monitor_index, int):
            raise MintVisionError("monitor_index is required when target is monitor.")
        monitors = _enumerate_monitors()
        if not 1 <= monitor_index <= len(monitors):
            raise MintVisionError(f"monitor_index must be between 1 and {len(monitors)}.")
        selected = monitors[monitor_index - 1]
        left, top = selected["left"], selected["top"]
        width, height = selected["width"], selected["height"]
        label = f"monitor {monitor_index} ({selected['device_name']})"
        key = f"monitor:{selected['device_name']}"
    elif target == "active_window":
        user32 = ctypes.WinDLL("user32", use_last_error=True)
        user32.GetForegroundWindow.argtypes = []
        user32.GetForegroundWindow.restype = wintypes.HWND

        class Rect(ctypes.Structure):
            _fields_ = [("left", wintypes.LONG), ("top", wintypes.LONG), ("right", wintypes.LONG), ("bottom", wintypes.LONG)]

        user32.GetWindowRect.argtypes = [wintypes.HWND, ctypes.POINTER(Rect)]
        user32.GetWindowRect.restype = wintypes.BOOL
        user32.IsIconic.argtypes = [wintypes.HWND]
        user32.IsIconic.restype = wintypes.BOOL
        hwnd = user32.GetForegroundWindow()
        if not hwnd:
            raise MintVisionError("Windows did not return a foreground window.")
        if expected_window is not None and hwnd != expected_window:
            raise MintVisionError("The watched window is no longer in the foreground.")
        if user32.IsIconic(hwnd):
            raise MintVisionError("The foreground window is minimized and cannot be captured.")
        rect = Rect()
        if not user32.GetWindowRect(hwnd, ctypes.byref(rect)):
            raise MintVisionError("Windows could not read the foreground window bounds.")
        left, top = int(rect.left), int(rect.top)
        width, height = int(rect.right - rect.left), int(rect.bottom - rect.top)
        label = "foreground window"
        key = "active_window"
    else:
        raise MintVisionError("target must be virtual_desktop, monitor, or active_window.")

    if width <= 0 or height <= 0:
        raise MintVisionError("Windows returned invalid capture bounds.")
    if width * height > 100_000_000:
        raise MintVisionError("Capture bounds exceed the 100-megapixel safety limit.")
    return int(left), int(top), int(width), int(height), label, key


def _capture_bgra(max_dimension: int, left: int, top: int, source_width: int, source_height: int) -> tuple[bytes, int, int]:
    if os.name != "nt":
        raise MintVisionError("capture_screen is available only on Windows.")
    if source_width <= 0 or source_height <= 0:
        raise MintVisionError("Windows returned invalid capture dimensions.")

    user32 = ctypes.WinDLL("user32", use_last_error=True)
    gdi32 = ctypes.WinDLL("gdi32", use_last_error=True)
    user32.GetDC.argtypes = [wintypes.HWND]
    user32.GetDC.restype = wintypes.HANDLE
    user32.ReleaseDC.argtypes = [wintypes.HWND, wintypes.HANDLE]
    user32.ReleaseDC.restype = ctypes.c_int
    gdi32.CreateCompatibleDC.argtypes = [wintypes.HANDLE]
    gdi32.CreateCompatibleDC.restype = wintypes.HANDLE
    gdi32.CreateCompatibleBitmap.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_int]
    gdi32.CreateCompatibleBitmap.restype = wintypes.HANDLE
    gdi32.SelectObject.argtypes = [wintypes.HANDLE, wintypes.HANDLE]
    gdi32.SelectObject.restype = wintypes.HANDLE
    gdi32.StretchBlt.argtypes = [
        wintypes.HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int,
        wintypes.HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_int, ctypes.c_int, wintypes.DWORD,
    ]
    gdi32.StretchBlt.restype = wintypes.BOOL
    gdi32.SetStretchBltMode.argtypes = [wintypes.HANDLE, ctypes.c_int]
    gdi32.SetStretchBltMode.restype = ctypes.c_int
    gdi32.SetBrushOrgEx.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_int, ctypes.c_void_p]
    gdi32.SetBrushOrgEx.restype = wintypes.BOOL
    gdi32.DeleteObject.argtypes = [wintypes.HANDLE]
    gdi32.DeleteObject.restype = wintypes.BOOL
    gdi32.DeleteDC.argtypes = [wintypes.HANDLE]
    gdi32.DeleteDC.restype = wintypes.BOOL
    scale = min(1.0, max_dimension / max(source_width, source_height))
    width = max(1, round(source_width * scale))
    height = max(1, round(source_height * scale))
    screen_dc = user32.GetDC(None)
    if not screen_dc:
        raise MintVisionError("Could not acquire the Windows screen device context.")

    output_dc = gdi32.CreateCompatibleDC(screen_dc)
    output_bitmap = gdi32.CreateCompatibleBitmap(screen_dc, width, height)
    if not output_dc or not output_bitmap:
        if output_bitmap:
            gdi32.DeleteObject(output_bitmap)
        if output_dc:
            gdi32.DeleteDC(output_dc)
        user32.ReleaseDC(None, screen_dc)
        raise MintVisionError("Could not allocate the output screenshot bitmap.")
    output_old_bitmap = gdi32.SelectObject(output_dc, output_bitmap)
    try:
        SRCCOPY = 0x00CC0020
        CAPTUREBLT = 0x40000000
        HALFTONE = 4
        gdi32.SetStretchBltMode(output_dc, HALFTONE)
        gdi32.SetBrushOrgEx(output_dc, 0, 0, None)
        if not gdi32.StretchBlt(
            output_dc, 0, 0, width, height,
            screen_dc, left, top, source_width, source_height,
            SRCCOPY | CAPTUREBLT,
        ):
            raise MintVisionError("Windows could not copy and scale the screen capture.")
        gdi32.SelectObject(output_dc, output_old_bitmap)
        output_old_bitmap = None

        class BitmapInfoHeader(ctypes.Structure):
            _fields_ = [
                ("biSize", wintypes.DWORD),
                ("biWidth", wintypes.LONG),
                ("biHeight", wintypes.LONG),
                ("biPlanes", wintypes.WORD),
                ("biBitCount", wintypes.WORD),
                ("biCompression", wintypes.DWORD),
                ("biSizeImage", wintypes.DWORD),
                ("biXPelsPerMeter", wintypes.LONG),
                ("biYPelsPerMeter", wintypes.LONG),
                ("biClrUsed", wintypes.DWORD),
                ("biClrImportant", wintypes.DWORD),
            ]

        class BitmapInfo(ctypes.Structure):
            _fields_ = [("bmiHeader", BitmapInfoHeader), ("bmiColors", wintypes.DWORD * 3)]

        gdi32.GetDIBits.argtypes = [
            wintypes.HANDLE, wintypes.HANDLE, wintypes.UINT, wintypes.UINT,
            ctypes.c_void_p, ctypes.POINTER(BitmapInfo), wintypes.UINT,
        ]
        gdi32.GetDIBits.restype = ctypes.c_int

        info = BitmapInfo()
        info.bmiHeader.biSize = ctypes.sizeof(BitmapInfoHeader)
        info.bmiHeader.biWidth = width
        info.bmiHeader.biHeight = -height  # top-down rows
        info.bmiHeader.biPlanes = 1
        info.bmiHeader.biBitCount = 32
        info.bmiHeader.biCompression = 0  # BI_RGB
        buffer = ctypes.create_string_buffer(width * height * 4)
        lines = gdi32.GetDIBits(
            output_dc,
            output_bitmap,
            0,
            height,
            buffer,
            ctypes.byref(info),
            0,
        )
        if lines != height:
            raise MintVisionError("Windows returned an incomplete screenshot bitmap.")
        return buffer.raw, width, height
    finally:
        if output_old_bitmap:
            gdi32.SelectObject(output_dc, output_old_bitmap)
        gdi32.DeleteObject(output_bitmap)
        gdi32.DeleteDC(output_dc)
        user32.ReleaseDC(None, screen_dc)


def _tool_capture_screen(arguments: dict) -> tuple[dict, dict]:
    max_dimension = arguments.get("max_dimension", DEFAULT_SCREEN_DIMENSION)
    if isinstance(max_dimension, bool) or not isinstance(max_dimension, int):
        raise MintVisionError("max_dimension must be an integer.")
    if not 256 <= max_dimension <= MAX_SCREEN_DIMENSION:
        raise MintVisionError(f"max_dimension must be between 256 and {MAX_SCREEN_DIMENSION}.")
    target = arguments.get("target", "virtual_desktop")
    monitor_index = arguments.get("monitor_index")
    left, top, source_width, source_height, label, _key = _resolve_capture_region(target, monitor_index)
    bgra, width, height = _capture_bgra(max_dimension, left, top, source_width, source_height)
    png = _bgra_to_png(bgra, width, height)
    summary = (
        f"Captured {label}: {source_width}x{source_height} physical pixels, "
        f"returned {width}x{height} PNG. No image file was saved locally."
    )
    return {
        "content": [
            {"type": "text", "text": summary},
            _png_content(png),
        ]
    }, {"target": target, "monitor_index": monitor_index, "source_width": source_width, "source_height": source_height, "width": width, "height": height, "image_bytes": len(png)}


def _png_content(png: bytes) -> dict:
    return {"type": "image", "data": base64.b64encode(png).decode("ascii"), "mimeType": "image/png"}


def _foreground_handle() -> int | None:
    get_foreground = ctypes.WinDLL("user32", use_last_error=True).GetForegroundWindow
    get_foreground.argtypes = []
    get_foreground.restype = wintypes.HWND
    return get_foreground()


def _select_notepad() -> int | None:
    hwnd = _foreground_handle()
    if hwnd:
        _pid, process = _get_process_name(hwnd)
        if process and process.casefold() == "notepad.exe":
            return hwnd
    return None


def _read_watched_pixels(hwnd: int, max_dimension: int) -> tuple[bytes, int, int]:
    left, top, width, height, _label, _key = _resolve_capture_region(
        "active_window", None, expected_window=hwnd,
    )
    pixels = _capture_bgra(max_dimension, left, top, width, height)
    if _foreground_handle() != hwnd:
        raise MintVisionError("The watched window lost focus during capture.")
    return pixels


def _sample_watched_window(hwnd: int) -> bytes:
    bgra, _width, _height = _read_watched_pixels(hwnd, 640)
    return bgra[0::4]


def _capture_watched_window(hwnd: int) -> tuple[bytes, int, int]:
    bgra, width, height = _read_watched_pixels(hwnd, DEFAULT_SCREEN_DIMENSION)
    return _bgra_to_png(bgra, width, height), width, height


def _tool_start_window_watch(_arguments: dict) -> tuple[dict, dict]:
    global _window_watch
    if _window_watch is not None and _window_watch.running():
        raise MintVisionError("An observation is already open. Finish it or call stop_window_watch first.")
    _enable_capture_dpi_awareness()
    _window_watch = WindowWatch(_select_notepad, _sample_watched_window, _capture_watched_window)
    _window_watch.start()
    return _text_result(
        f"The Mint Vision observation panel is opening. Ask the user to click Start watching and switch to "
        f"a test Notepad window within {ARM_SECONDS} seconds. Observation ends on focus loss, Stop, "
        f"{FRAME_LIMIT} changes, or {WATCH_SECONDS} seconds."
    ), {"watch_state": "awaiting_consent"}


def _tool_next_window_change(_arguments: dict) -> tuple[dict, dict]:
    if _window_watch is None:
        return _text_result("No observation in this tool session."), {"watch_state": "idle"}
    state, frame = _window_watch.next_frame(15)
    metadata = {"watch_state": state}
    result = _text_result(f"Observation state: {state}.")
    if frame is not None:
        result["content"][0]["text"] += f" Notepad change {frame.number} of {FRAME_LIMIT}."
        result["content"].append(_png_content(frame.png))
        metadata.update(change_number=frame.number, width=frame.width, height=frame.height, image_bytes=len(frame.png))
    return result, metadata


def _tool_stop_window_watch(_arguments: dict) -> tuple[dict, dict]:
    if _window_watch is not None:
        _window_watch.stop()
    return _text_result("Observation stopped. Pending screenshots cleared."), {"watch_state": "stopped"}


def _sample_screen(bgra: bytes, width: int, height: int) -> bytes:
    row_bytes = width * 4
    sample = bytearray(CHANGE_SAMPLE_WIDTH * CHANGE_SAMPLE_HEIGHT * 3)
    offset = 0
    view = memoryview(bgra)
    for y_index in range(CHANGE_SAMPLE_HEIGHT):
        y = min(height - 1, int((y_index + 0.5) * height / CHANGE_SAMPLE_HEIGHT))
        for x_index in range(CHANGE_SAMPLE_WIDTH):
            x = min(width - 1, int((x_index + 0.5) * width / CHANGE_SAMPLE_WIDTH))
            pixel = y * row_bytes + x * 4
            sample[offset] = view[pixel + 2]
            sample[offset + 1] = view[pixel + 1]
            sample[offset + 2] = view[pixel]
            offset += 3
    return bytes(sample)


def _tool_check_screen_change(arguments: dict) -> tuple[dict, dict]:
    target = arguments.get("target", "virtual_desktop")
    monitor_index = arguments.get("monitor_index")
    threshold = arguments.get("threshold", 0.03)
    if isinstance(threshold, bool) or not isinstance(threshold, (int, float)) or not 0 <= threshold <= 1:
        raise MintVisionError("threshold must be a number between 0 and 1.")
    left, top, source_width, source_height, label, key = _resolve_capture_region(target, monitor_index)
    bgra, width, height = _capture_bgra(512, left, top, source_width, source_height)
    signature = _sample_screen(bgra, width, height)
    previous = _screen_baselines.get(key)
    _screen_baselines[key] = (width, height, signature)
    if previous is None:
        changed = None
        difference = None
        message = f"Baseline established for {label}; no earlier sample exists in this server process, so change status is unknown."
    else:
        old_width, old_height, old_signature = previous
        if old_width != width or old_height != height or len(old_signature) != len(signature):
            difference = 1.0
        else:
            difference = sum(abs(a - b) for a, b in zip(old_signature, signature)) / (len(signature) * 255)
        changed = difference > 0 and difference >= float(threshold)
        message = f"{label}: changed={str(changed).lower()}, sampled_difference={difference:.4f}, threshold={float(threshold):.4f}."
    payload = {"target": target, "changed": changed, "sampled_difference": difference, "threshold": float(threshold), "baseline_established": True}
    return _text_result(json.dumps(payload, ensure_ascii=False) + "\n" + message), {
        "target": target,
        "monitor_index": monitor_index,
        "changed": changed,
        "sampled_difference": difference,
        "sample_width": CHANGE_SAMPLE_WIDTH,
        "sample_height": CHANGE_SAMPLE_HEIGHT,
    }


def _tool_open_notepad(_arguments: dict) -> tuple[dict, dict]:
    if os.name != "nt":
        raise MintVisionError("open_notepad is available only on Windows.")
    try:
        process = subprocess.Popen(["notepad.exe"], close_fds=True)
    except OSError as exc:
        raise MintVisionError(f"Windows could not launch Notepad ({exc.__class__.__name__}).") from None
    return _text_result(json.dumps({"launched": True, "pid": process.pid}, ensure_ascii=False)), {"pid": process.pid}


TOOL_HANDLERS = {
    "ping": _tool_ping,
    "get_time": _tool_get_time,
    "get_active_window": _tool_get_active_window,
    "capture_screen": _tool_capture_screen,
    "list_monitors": _tool_list_monitors,
    "check_screen_change": _tool_check_screen_change,
    "start_window_watch": _tool_start_window_watch,
    "next_window_change": _tool_next_window_change,
    "stop_window_watch": _tool_stop_window_watch,
    "open_notepad": _tool_open_notepad,
}


def _call_tool(name: str, arguments: dict, request_id: object) -> dict:
    handler = TOOL_HANDLERS.get(name)
    if handler is None:
        return {"content": [{"type": "text", "text": f"Unknown Mint Vision tool: {name}"}], "isError": True}
    if not isinstance(arguments, dict):
        return {"content": [{"type": "text", "text": "Tool arguments must be a JSON object."}], "isError": True}

    started_at = _local_now()
    started_clock = time.perf_counter()
    log_details: dict = {}
    try:
        result, log_details = handler(arguments)
        outcome = "ok"
        error_type = None
    except Exception as exc:
        result = _text_result(str(exc) if isinstance(exc, MintVisionError) else f"Local tool failed ({exc.__class__.__name__}).")
        outcome = "error"
        error_type = exc.__class__.__name__

    log_entry = {
        "timestamp_local": started_at.isoformat(timespec="milliseconds"),
        "timestamp_utc": started_at.astimezone(timezone.utc).isoformat(timespec="milliseconds"),
        "tool": name,
        "request_id": request_id,
        "duration_ms": round((time.perf_counter() - started_clock) * 1000, 2),
        "outcome": outcome,
    }
    if error_type:
        log_entry["error_type"] = error_type
    log_entry.update(log_details)
    try:
        _append_log(log_entry)
    except Exception as exc:
        return _text_result(f"Local audit log could not be written ({exc.__class__.__name__}); the tool result was withheld.") | {"isError": True}
    if outcome == "error":
        result["isError"] = True
    return result


def _dispatch(message: dict) -> dict | None:
    if not isinstance(message, dict) or message.get("jsonrpc") != "2.0":
        return {"jsonrpc": "2.0", "id": None, "error": {"code": -32600, "message": "Invalid JSON-RPC request"}}
    method = message.get("method")
    request_id = message.get("id")
    params = message.get("params") or {}

    if not isinstance(method, str):
        return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32600, "message": "Missing method"}}
    if request_id is None and method.startswith("notifications/"):
        return None
    if method == "initialize":
        response = {
            "protocolVersion": PROTOCOL_VERSION,
            "capabilities": {"tools": {"listChanged": False}},
            "serverInfo": {"name": SERVER_NAME, "version": SERVER_VERSION},
            "instructions": (
                "Use screen-reading tools only for explicit user requests. capture_screen returns one on-demand image; "
                "check_screen_change compares a manually requested sample and must never be polled. It retains only a "
                "small in-memory pixel signature, not a screenshot. Do not call open_notepad without an explicit request. "
                "Only start_window_watch after an explicit live observation request. Its separate local control panel "
                "requires user consent before sampling. Run next_window_change in the same local conversation and stop when asked, "
                "when the call ends, or on any terminal observation state. "
                "The local log records tool metadata but excludes screen contents, window titles, monitor labels, and OCR text."
            ),
        }
        # Current desktop hosts accept older stable MCP protocol revisions.
        return {"jsonrpc": "2.0", "id": request_id, "result": response}
    if method == "ping":
        return {"jsonrpc": "2.0", "id": request_id, "result": {}}
    if method == "tools/list":
        return {"jsonrpc": "2.0", "id": request_id, "result": {"tools": TOOLS}}
    if method == "tools/call":
        name = params.get("name") if isinstance(params, dict) else None
        arguments = params.get("arguments", {}) if isinstance(params, dict) else {}
        return {"jsonrpc": "2.0", "id": request_id, "result": _call_tool(str(name), arguments, request_id)}
    if method in {"resources/list", "prompts/list"}:
        key = "resources" if method == "resources/list" else "prompts"
        return {"jsonrpc": "2.0", "id": request_id, "result": {key: []}}
    return {"jsonrpc": "2.0", "id": request_id, "error": {"code": -32601, "message": f"Method not found: {method}"}}


def main() -> int:
    if os.name != "nt":
        sys.stderr.write("Mint Vision MCP server requires Windows.\n")
        return 2
    for line in sys.stdin.buffer:
        try:
            message = json.loads(line.decode("utf-8"))
            response = _dispatch(message)
            if response is not None:
                sys.stdout.write(json.dumps(response, ensure_ascii=False, separators=(",", ":")) + "\n")
                sys.stdout.flush()
        except json.JSONDecodeError:
            response = {"jsonrpc": "2.0", "id": None, "error": {"code": -32700, "message": "Parse error"}}
            sys.stdout.write(json.dumps(response, separators=(",", ":")) + "\n")
            sys.stdout.flush()
        except Exception as exc:
            sys.stderr.write(f"Mint Vision MCP server internal error: {exc.__class__.__name__}\n")
            sys.stderr.flush()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
