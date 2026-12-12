from __future__ import annotations

import json
import math
import os
import re
import subprocess
import sys
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from uuid import uuid4

from PIL import Image, ImageChops

from .capture import capture_frame, capture_window_frame, save_event_frame
from .models import VisionError
from .paths import app_root, events_dir
from .windows import resolve_window

_WATCH_ID = re.compile(r"^[0-9a-f]{32}$")


def _watch_dir(watch_id: str) -> Path:
    if not _WATCH_ID.fullmatch(watch_id or ""):
        raise VisionError("invalid_watch_id", "watch_id must be the ID returned by start_window_watch.")
    return events_dir() / watch_id


def _write_json(path: Path, value: dict[str, Any]) -> None:
    temp = path.with_suffix(path.suffix + ".tmp")
    temp.write_text(json.dumps(value, ensure_ascii=False), encoding="utf-8")
    temp.replace(path)


def _utc_timestamp() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z")


def _timed_capture(capture: Any) -> tuple[Image.Image, dict[str, Any]]:
    started_at = _utc_timestamp()
    started = time.perf_counter()
    image = capture()
    finished_at = _utc_timestamp()
    return image, {
        "capture_started_at": started_at,
        "captured_at": finished_at,
        "capture_duration_ms": round((time.perf_counter() - started) * 1000, 2),
        "_capture_started_perf": started,
    }


def start_window_watch(interval: float = 0.5, threshold: float = 0.05,
                       debounce_ms: int = 500, hwnd: int | None = None,
                       title: str | None = None, screen: bool = False,
                       mode: str = "change", duration_seconds: float | None = None) -> dict[str, Any]:
    if mode not in {"change", "interval"}:
        raise VisionError("invalid_watch_mode", "mode must be 'change' or 'interval'.")
    if not math.isfinite(interval) or interval < 0.1 or interval > 60:
        raise VisionError("invalid_interval", "interval must be between 0.1 and 60 seconds.")
    if not math.isfinite(threshold) or threshold <= 0 or threshold >= 1:
        raise VisionError("invalid_threshold", "threshold must be greater than 0 and less than 1.")
    if debounce_ms < 0 or debounce_ms > 60000:
        raise VisionError("invalid_debounce", "debounce_ms must be between 0 and 60000.")
    if screen and (hwnd is not None or title):
        raise VisionError("ambiguous_scope", "Use either --screen or a window handle/title, not both.")
    if mode == "interval":
        if screen:
            raise VisionError("window_required", "Interval mode only captures one selected window; do not pass --screen.")
        if hwnd is None and not title:
            raise VisionError("window_required", "Pass --hwnd or --title for interval mode.")
        if interval < 1:
            raise VisionError("invalid_interval", "Interval mode requires an interval of at least 1 second.")
        if (duration_seconds is None or not math.isfinite(duration_seconds)
                or duration_seconds < 1 or duration_seconds > 300):
            raise VisionError("invalid_duration", "Interval mode requires --duration-seconds between 1 and 300.")
    elif duration_seconds is not None:
        raise VisionError("invalid_duration", "--duration-seconds is only used with --mode interval.")

    target = None if screen else resolve_window(hwnd=hwnd, title=title)

    watch_id = uuid4().hex
    folder = _watch_dir(watch_id)
    folder.mkdir(parents=True, exist_ok=False)
    (folder / "events.jsonl").touch()
    _write_json(folder / "cursor.json", {"offset": 0})
    _write_json(folder / "status.json", {
        "watch_id": watch_id,
        "state": "starting",
        "created_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z"),
        "interval": interval,
        "mode": mode,
        "duration_seconds": duration_seconds,
        "expected_frames": math.ceil(duration_seconds / interval) if mode == "interval" else None,
        "threshold": threshold if mode == "change" else None,
        "debounce_ms": debounce_ms if mode == "change" else 0,
        "frames_emitted": 0,
        "scope": "screen" if screen else "window",
        "target_hwnd": target["hwnd"] if target else None,
        "window_title": target["title"] if target else None,
        "process_name": target["process_name"] if target else None,
    })

    worker_log = (folder / "worker.log").open("ab")
    flags = 0
    if os.name == "nt":
        flags = getattr(subprocess, "DETACHED_PROCESS", 0x00000008) | \
                getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0x00000200) | \
                getattr(subprocess, "CREATE_NO_WINDOW", 0x08000000)
    try:
        process = subprocess.Popen(
            [sys.executable, "-m", "mint_vision.cli", "watch-worker", "--watch_id", watch_id,
             "--interval", str(interval), "--threshold", str(threshold), "--debounce_ms", str(debounce_ms),
             "--mode", mode,
             *( ["--duration-seconds", str(duration_seconds)] if duration_seconds is not None else [] )],
            cwd=str(app_root()), stdin=subprocess.DEVNULL, stdout=worker_log, stderr=worker_log,
            close_fds=True, creationflags=flags,
        )
    except Exception:
        (folder / "state").touch()
        raise
    finally:
        worker_log.close()

    status = {
        "watch_id": watch_id,
        "state": "running",
        "pid": int(process.pid),
        "interval": interval,
        "mode": mode,
        "duration_seconds": duration_seconds,
        "expected_frames": math.ceil(duration_seconds / interval) if mode == "interval" else None,
        "threshold": threshold if mode == "change" else None,
        "debounce_ms": debounce_ms if mode == "change" else 0,
        "scope": "screen" if screen else "window",
        "target_hwnd": target["hwnd"] if target else None,
        "window_title": target["title"] if target else None,
        "process_name": target["process_name"] if target else None,
        "window": {"hwnd": target["hwnd"], "title": target["title"],
                   "process_name": target["process_name"]} if target else None,
        "queue_path": str(folder / "events.jsonl"),
    }
    # The detached worker may already have emitted a frame or even completed.
    # Merge launch metadata without overwriting its newer state or frame count.
    try:
        persisted = json.loads((folder / "status.json").read_text(encoding="utf-8"))
    except Exception:
        persisted = {}
    dynamic_keys = {"state", "pid", "frames_emitted", "stopped_at", "error_code"}
    for key, value in status.items():
        if key not in dynamic_keys:
            persisted[key] = value
    if persisted.get("state") == "starting":
        persisted["state"] = "running"
    persisted.setdefault("state", "running")
    persisted.setdefault("pid", int(process.pid))
    persisted.setdefault("frames_emitted", 0)
    _write_json(folder / "status.json", persisted)
    status.update({key: persisted[key] for key in ("state", "frames_emitted")})
    return status


def _process_alive(pid: int) -> bool:
    try:
        os.kill(pid, 0)
        return True
    except PermissionError:
        return True
    except OSError:
        return False


def watch_status(watch_id: str) -> dict[str, Any]:
    folder = _watch_dir(watch_id)
    path = folder / "status.json"
    if not path.exists():
        raise VisionError("watch_not_found", "No watcher exists for this ID.")
    status = json.loads(path.read_text(encoding="utf-8"))
    pid = status.get("pid")
    if status.get("state") in {"starting", "running", "stopping"} and pid:
        status["process_alive"] = _process_alive(int(pid))
    return status


def stop_window_watch(watch_id: str) -> dict[str, Any]:
    folder = _watch_dir(watch_id)
    status = watch_status(watch_id)
    if status.get("state") in {"completed", "stopped", "error"}:
        return {"watch_id": watch_id, "state": status["state"], "pid": status.get("pid")}
    (folder / "stop").write_text("stop\n", encoding="ascii")
    status["state"] = "stopping"
    _write_json(folder / "status.json", status)
    return {"watch_id": watch_id, "state": "stop_requested", "pid": status.get("pid")}


def _next_event(folder: Path) -> dict[str, Any] | None:
    event_file = folder / "events.jsonl"
    cursor_file = folder / "cursor.json"
    try:
        cursor = json.loads(cursor_file.read_text(encoding="utf-8"))
        offset = max(0, int(cursor.get("offset", 0)))
    except Exception:
        offset = 0
    if not event_file.exists():
        return None
    with event_file.open("rb") as stream:
        stream.seek(offset)
        line = stream.readline()
        if not line:
            return None
        next_offset = stream.tell()
    _write_json(cursor_file, {"offset": next_offset})
    return json.loads(line.decode("utf-8"))


def next_window_change(watch_id: str, timeout_seconds: float = 0) -> dict[str, Any] | None:
    if timeout_seconds < 0 or timeout_seconds > 600:
        raise VisionError("invalid_timeout", "timeout_seconds must be between 0 and 600.")
    folder = _watch_dir(watch_id)
    deadline = time.monotonic() + timeout_seconds
    while True:
        event = _next_event(folder)
        if event is not None:
            dequeued_at = _utc_timestamp()
            event["dequeued_at"] = dequeued_at
            try:
                queued_at = datetime.fromisoformat(event["queued_at"].replace("Z", "+00:00"))
                dequeued = datetime.fromisoformat(dequeued_at.replace("Z", "+00:00"))
                event["queue_delay_ms"] = round((dequeued - queued_at).total_seconds() * 1000, 2)
            except (KeyError, TypeError, ValueError):
                event["queue_delay_ms"] = None
            return event
        status = watch_status(watch_id)
        if time.monotonic() >= deadline:
            return None
        if status.get("state") in {"completed", "stopped", "error"}:
            return None
        time.sleep(min(0.2, max(0.01, deadline - time.monotonic())))


def _changed_fraction(before: Image.Image, after: Image.Image) -> float:
    sample_size = (320, 180)
    left = before.convert("RGB").resize(sample_size)
    right = after.convert("RGB").resize(sample_size)
    gray = ImageChops.difference(left, right).convert("L")
    histogram = gray.histogram()
    changed = sum(histogram[25:])
    return changed / float(sample_size[0] * sample_size[1])


def run_watch_worker(watch_id: str, interval: float, threshold: float, debounce_ms: int,
                     mode: str = "change", duration_seconds: float | None = None) -> None:
    folder = _watch_dir(watch_id)
    status_path = folder / "status.json"
    status: dict[str, Any] = {}
    try:
        status = json.loads(status_path.read_text(encoding="utf-8"))
        status.update({"state": "running", "pid": os.getpid()})
        _write_json(status_path, status)
        window_hwnd = status.get("target_hwnd")
        take_frame = capture_frame if status.get("scope") == "screen" else lambda: capture_window_frame(int(window_hwnd))
        started = time.monotonic()
        previous, previous_capture = _timed_capture(take_frame)
        emitted_frames = 0

        def emit_frame(image: Image.Image, changed_fraction: float | None,
                       capture_meta: dict[str, Any]) -> None:
            nonlocal emitted_frames
            save_started = time.perf_counter()
            image_meta = save_event_frame(image)
            image_saved_at = _utc_timestamp()
            image_save_duration_ms = round((time.perf_counter() - save_started) * 1000, 2)
            queued_at = _utc_timestamp()
            emitted_frames += 1
            event = {
                "event_id": uuid4().hex,
                "watch_id": watch_id,
                "timestamp": queued_at,
                "queued_at": queued_at,
                "capture_started_at": capture_meta["capture_started_at"],
                "captured_at": capture_meta["captured_at"],
                "capture_duration_ms": capture_meta["capture_duration_ms"],
                "capture_to_queue_ms": round((time.perf_counter() - capture_meta["_capture_started_perf"]) * 1000, 2),
                "image_saved_at": image_saved_at,
                "image_save_duration_ms": image_save_duration_ms,
                "mode": mode,
                "frame_index": emitted_frames,
                "changed_fraction": round(changed_fraction, 4) if changed_fraction is not None else None,
                **image_meta,
            }
            queue_write_started = time.perf_counter()
            with (folder / "events.jsonl").open("a", encoding="utf-8") as stream:
                stream.write(json.dumps(event, ensure_ascii=False) + "\n")
            queue_write_duration_ms = round((time.perf_counter() - queue_write_started) * 1000, 2)
            current_status = json.loads(status_path.read_text(encoding="utf-8"))
            current_status["frames_emitted"] = emitted_frames
            current_status["last_queue_write_ms"] = queue_write_duration_ms
            _write_json(status_path, current_status)

        if mode == "interval":
            # Emit the first selected-window frame immediately, then at fixed intervals.
            emit_frame(previous, None, previous_capture)
            next_capture = started + interval
            while not (folder / "stop").exists():
                now = time.monotonic()
                if duration_seconds is not None and now - started >= duration_seconds:
                    break
                if now < next_capture:
                    time.sleep(min(0.2, next_capture - now))
                    continue
                current, current_capture = _timed_capture(take_frame)
                emit_frame(current, None, current_capture)
                previous = current
                next_capture += interval
                if next_capture <= time.monotonic():
                    next_capture = time.monotonic() + interval

            status = json.loads(status_path.read_text(encoding="utf-8"))
            state = "stopped" if (folder / "stop").exists() else "completed"
            status.update({"state": state, "frames_emitted": emitted_frames,
                           "stopped_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")})
            _write_json(status_path, status)
            return

        pending_image: Image.Image | None = None
        pending_ratio = 0.0
        pending_capture: dict[str, Any] | None = None
        pending_since = 0.0
        last_emit = 0.0
        debounce_seconds = debounce_ms / 1000.0

        while not (folder / "stop").exists():
            cycle_started = time.monotonic()
            current, current_capture = _timed_capture(take_frame)
            ratio = _changed_fraction(previous, current)
            now = time.monotonic()
            if ratio >= threshold:
                pending_image = current.copy()
                pending_ratio = ratio
                pending_capture = current_capture
                if not pending_since:
                    pending_since = now
            elif pending_image is not None:
                # Keep the last frame from the transition window for the emitted snapshot.
                pending_image = current.copy()
                pending_capture = current_capture

            if (pending_image is not None and pending_capture is not None
                    and now - pending_since >= debounce_seconds and now - last_emit >= debounce_seconds):
                emit_frame(pending_image, pending_ratio, pending_capture)
                pending_image = None
                pending_ratio = 0.0
                pending_capture = None
                pending_since = 0.0
                last_emit = now

            previous = current
            remaining = interval - (time.monotonic() - cycle_started)
            if remaining > 0:
                time.sleep(remaining)

        status = json.loads(status_path.read_text(encoding="utf-8"))
        status.update({"state": "stopped", "stopped_at": datetime.now(timezone.utc).isoformat().replace("+00:00", "Z")})
        _write_json(status_path, status)
    except Exception as exc:
        try:
            status = json.loads(status_path.read_text(encoding="utf-8"))
        except Exception:
            status = {"watch_id": watch_id}
        status.update({"state": "error", "error_code": type(exc).__name__})
        _write_json(status_path, status)
