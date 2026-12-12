from __future__ import annotations

from datetime import datetime, timezone
from typing import Any
from uuid import uuid4


class VisionError(Exception):
    def __init__(self, code: str, message: str, details: dict[str, Any] | None = None):
        super().__init__(message)
        self.code = code
        self.message = message
        self.details = details or {}


def envelope(command: str, data: dict[str, Any] | None = None,
             error: dict[str, Any] | None = None) -> dict[str, Any]:
    return {
        "success": error is None,
        "request_id": str(uuid4()),
        "timestamp": datetime.now(timezone.utc).isoformat(timespec="milliseconds").replace("+00:00", "Z"),
        "command": command,
        "data": data or {},
        "error": error,
    }
