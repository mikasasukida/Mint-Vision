from __future__ import annotations

import os
from pathlib import Path


def app_root() -> Path:
    configured = os.environ.get("MINT_VISION_HOME")
    if configured:
        return Path(configured).expanduser().resolve()
    # In the editable/local installation, src/mint_vision is two levels below the root.
    return Path(__file__).resolve().parents[2]


def runtime_root() -> Path:
    configured = os.environ.get("MINT_VISION_RUNTIME")
    if configured:
        root = Path(configured).expanduser()
    else:
        base = os.environ.get("LOCALAPPDATA") or str(Path.home() / ".local" / "share")
        root = Path(base) / "MintVision" / "runtime"
    root.mkdir(parents=True, exist_ok=True)
    return root.resolve()


def screenshots_dir() -> Path:
    path = runtime_root() / "screenshots"
    path.mkdir(parents=True, exist_ok=True)
    return path


def events_dir() -> Path:
    path = runtime_root() / "events"
    path.mkdir(parents=True, exist_ok=True)
    return path


def logs_dir() -> Path:
    path = runtime_root() / "logs"
    path.mkdir(parents=True, exist_ok=True)
    return path
