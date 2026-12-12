from __future__ import annotations

import argparse
import importlib.util
import json
import os
import sys
import time
from pathlib import Path
from typing import Any

from . import __version__
from . import actions, capture, ocr, watcher, windows
from .logger import log_command
from .models import VisionError, envelope
from .paths import events_dir, runtime_root


def _hwnd(value: str | None) -> int | None:
    if value is None:
        return None
    try:
        return int(value, 0)
    except ValueError as exc:
        raise argparse.ArgumentTypeError("HWND must be an integer, optionally written as 0x... .") from exc


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="mint-vision", description="Local Windows screen observation helper")
    parser.add_argument("command", choices=[
        "ping", "status", "get_active_window", "list_windows", "capture_screen",
        "capture_window", "read_screen_text", "start_window_watch", "next_window_change",
        "watch_status", "stop_window_watch", "execute_action", "get_action_result", "watch-worker",
    ])
    parser.add_argument("--include-hidden", action="store_true")
    parser.add_argument("--monitor", type=int, default=0)
    parser.add_argument("--hwnd", type=_hwnd)
    parser.add_argument("--title")
    parser.add_argument("--max-depth", type=int, default=8)
    parser.add_argument("--max-items", type=int, default=600)
    parser.add_argument("--interval", type=float, default=0.5)
    parser.add_argument("--threshold", type=float, default=0.05)
    parser.add_argument("--debounce-ms", type=int, default=500)
    parser.add_argument("--mode", choices=("change", "interval"), default="change",
                        help="change emits after a visual threshold; interval emits every fixed interval")
    parser.add_argument("--duration-seconds", type=float,
                        help="required for interval mode (1–300 seconds)")
    parser.add_argument("--screen", action="store_true", help="Watch the virtual desktop instead of one window")
    parser.add_argument("--watch_id")
    parser.add_argument("--timeout_seconds", type=float, default=0)
    parser.add_argument("--action")
    parser.add_argument("--action_id")
    return parser


def _status() -> dict[str, Any]:
    def available(module: str) -> bool:
        try:
            return importlib.util.find_spec(module) is not None
        except (ImportError, ValueError):
            return False

    active: list[dict[str, Any]] = []
    root = events_dir()
    for status_path in root.glob("*/status.json"):
        try:
            status = json.loads(status_path.read_text(encoding="utf-8"))
            if status.get("state") in {"starting", "running", "stopping"}:
                pid = status.get("pid")
                if pid:
                    status["process_alive"] = _pid_alive(int(pid))
                active.append({k: status.get(k) for k in (
                    "watch_id", "state", "pid", "process_alive", "mode", "interval",
                    "duration_seconds", "expected_frames", "frames_emitted"
                )})
        except Exception:
            continue
    return {
        "version": __version__,
        "platform": sys.platform,
        "python": sys.version.split()[0],
        "windows_apis_available": os.name == "nt",
        "dependencies": {
            "mss": available("mss"),
            "Pillow": available("PIL"),
            "pywin32": available("win32gui"),
            "uiautomation": available("uiautomation"),
        },
        "runtime_path": str(runtime_root()),
        "active_watchers": active,
        "dot_connection_detected": False,
        "dot_connection_note": "The helper cannot inspect Dot's local-computer connection state.",
    }


def _pid_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def _dispatch(args: argparse.Namespace) -> dict[str, Any]:
    command = args.command
    if command == "ping":
        return {"message": "Mint Vision local runtime is available.", "version": __version__,
                "runtime_path": str(runtime_root())}
    if command == "status":
        return _status()
    if command == "get_active_window":
        return windows.get_active_window()
    if command == "list_windows":
        return {"windows": windows.list_windows(include_hidden=args.include_hidden)}
    if command == "capture_screen":
        return capture.capture_screen(monitor_index=args.monitor)
    if command == "capture_window":
        return capture.capture_window(hwnd=args.hwnd, title=args.title)
    if command == "read_screen_text":
        return ocr.read_screen_text(hwnd=args.hwnd, title=args.title,
                                    max_depth=args.max_depth, max_items=args.max_items)
    if command == "start_window_watch":
        return watcher.start_window_watch(interval=args.interval, threshold=args.threshold,
                                          debounce_ms=args.debounce_ms, hwnd=args.hwnd,
                                          title=args.title, screen=args.screen, mode=args.mode,
                                          duration_seconds=args.duration_seconds)
    if command == "next_window_change":
        if not args.watch_id:
            raise VisionError("missing_watch_id", "Pass the watch_id returned by start_window_watch.")
        event = watcher.next_window_change(args.watch_id, timeout_seconds=args.timeout_seconds)
        return {"watch_id": args.watch_id, "event": event, "timed_out": event is None}
    if command == "watch_status":
        if not args.watch_id:
            raise VisionError("missing_watch_id", "Pass the watch_id returned by start_window_watch.")
        return watcher.watch_status(args.watch_id)
    if command == "stop_window_watch":
        if not args.watch_id:
            raise VisionError("missing_watch_id", "Pass the watch_id returned by start_window_watch.")
        return watcher.stop_window_watch(args.watch_id)
    if command == "execute_action":
        action = json.loads(args.action) if args.action else None
        actions.execute_action(action)
    if command == "get_action_result":
        actions.get_action_result(args.action_id)
    raise VisionError("unknown_command", f"Unsupported command: {command}")


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    if args.command == "watch-worker":
        if not args.watch_id:
            return 2
        try:
            watcher.run_watch_worker(args.watch_id, args.interval, args.threshold, args.debounce_ms,
                                     mode=args.mode, duration_seconds=args.duration_seconds)
            return 0
        except Exception:
            return 1

    started = time.perf_counter()
    error_code: str | None = None
    try:
        result = envelope(args.command, data=_dispatch(args))
    except VisionError as exc:
        error_code = exc.code
        result = envelope(args.command, error={"code": exc.code, "message": exc.message, "details": exc.details})
    except json.JSONDecodeError as exc:
        error_code = "invalid_json"
        result = envelope(args.command, error={"code": error_code, "message": "--action must contain valid JSON.",
                                              "details": {"position": exc.pos}})
    except Exception as exc:
        error_code = "internal_error"
        result = envelope(args.command, error={"code": error_code, "message": str(exc),
                                              "details": {"type": type(exc).__name__}})

    duration_ms = (time.perf_counter() - started) * 1000
    try:
        log_command(args.command, result["request_id"], result["success"], duration_ms, error_code)
    except Exception:
        pass
    print(json.dumps(result, ensure_ascii=False, separators=(",", ":")))
    return 0 if result["success"] else 2


if __name__ == "__main__":
    raise SystemExit(main())
