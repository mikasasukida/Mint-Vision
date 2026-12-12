from __future__ import annotations

from typing import Any

from .models import VisionError
from .windows import list_windows, resolve_window


def read_screen_text(hwnd: int | None = None, title: str | None = None,
                    max_depth: int = 8, max_items: int = 600) -> dict[str, Any]:
    """Read accessible UI Automation control names/values; this is not OCR."""
    try:
        import uiautomation as auto
    except ImportError as exc:
        raise VisionError("dependency_missing", "Install the Windows dependency uiautomation.") from exc

    if max_depth < 1 or max_depth > 30:
        raise VisionError("invalid_depth", "max_depth must be between 1 and 30.")
    if max_items < 1 or max_items > 5000:
        raise VisionError("invalid_item_limit", "max_items must be between 1 and 5000.")

    targets = [resolve_window(hwnd=hwnd, title=title)] if hwnd is not None or title else list_windows()
    items: list[dict[str, Any]] = []
    truncated = False

    for window in targets:
        try:
            root = auto.ControlFromHandle(window["hwnd"])
            stack: list[tuple[Any, int]] = [(root, 0)]
            visited = 0
            while stack:
                control, depth = stack.pop()
                visited += 1
                if visited > max_items or len(items) >= max_items:
                    truncated = True
                    break
                try:
                    is_password = bool(getattr(control, "IsPassword", False))
                except Exception:
                    is_password = False
                if not is_password:
                    name = str(getattr(control, "Name", "") or "").strip()
                    value = ""
                    try:
                        pattern = control.GetValuePattern()
                        value = str(getattr(pattern, "Value", "") or "").strip()
                    except Exception:
                        pass
                    text = value or name
                    if text:
                        entry: dict[str, Any] = {
                            "text": text,
                            "control_type": str(getattr(control, "ControlTypeName", "Unknown")),
                            "depth": depth,
                            "hwnd": window["hwnd"],
                            "source": "uia",
                        }
                        try:
                            bounds = control.BoundingRectangle
                            entry["bounds"] = {
                                "left": int(bounds.left), "top": int(bounds.top),
                                "right": int(bounds.right), "bottom": int(bounds.bottom),
                            }
                        except Exception:
                            pass
                        items.append(entry)
                if depth < max_depth:
                    try:
                        children = control.GetChildren()
                        stack.extend((child, depth + 1) for child in reversed(children))
                    except Exception:
                        pass
            if truncated:
                break
        except Exception:
            # Keep results from other windows; a single inaccessible window is normal.
            continue

    return {
        "source": "windows_ui_automation",
        "is_ocr": False,
        "partial": truncated or len(items) == 0,
        "items": items,
        "text": "\n".join(item["text"] for item in items),
        "window_count": len(targets),
    }
