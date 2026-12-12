from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

from .paths import logs_dir


def log_command(command: str, request_id: str, success: bool, duration_ms: float,
                error_code: str | None = None) -> None:
    """Record metadata only. Never log image data, UI text, or window titles."""
    item: dict[str, Any] = {
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "command": command,
        "request_id": request_id,
        "success": success,
        "duration_ms": round(duration_ms, 2),
    }
    if error_code:
        item["error_code"] = error_code
    path: Path = logs_dir() / "mint-vision.jsonl"
    with path.open("a", encoding="utf-8") as stream:
        stream.write(json.dumps(item, ensure_ascii=False) + "\n")
