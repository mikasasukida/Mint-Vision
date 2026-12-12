from __future__ import annotations

from typing import Any

from .models import VisionError
from .windows import list_windows, resolve_window

MAX_TEXT_CHARS = 20000


def _visible_text(control: Any, auto: Any, max_chars: int) -> tuple[str, bool]:
    """Read only visible text ranges from controls that expose UIA TextPattern."""
    try:
        pattern = control.GetPattern(auto.PatternId.TextPattern)
        if pattern is None:
            return "", False
        ranges = pattern.GetVisibleRanges()
    except Exception:
        return "", False

    parts: list[str] = []
    used = 0
    truncated = False
    for text_range in ranges:
        separator = "\n" if parts else ""
        remaining = max_chars - used - len(separator)
        if remaining <= 0:
            truncated = True
            break
        try:
            part = str(text_range.GetText(remaining + 1) or "")
        except Exception:
            continue
        if len(part) > remaining:
            part = part[:remaining]
            truncated = True
        if part:
            parts.append(part)
            used += len(separator) + len(part)
    return "\n".join(parts).strip(), truncated


def read_screen_text(hwnd: int | None = None, title: str | None = None,
                    max_depth: int = 8, max_items: int = 600) -> dict[str, Any]:
    """Read visible UIA text ranges and accessible control names/values; this is not OCR."""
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
    text_pattern_count = 0
    value_pattern_count = 0
    name_only_count = 0
    unreadable_control_count = 0
    unreadable_window_count = 0
    text_chars = 0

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

                # Do not query a password control or traverse its descendants.
                if is_password:
                    continue

                visible_text = ""
                name = str(getattr(control, "Name", "") or "").strip()
                separator_chars = 1 if items else 0
                remaining_chars = MAX_TEXT_CHARS - text_chars - separator_chars
                if remaining_chars <= 0:
                    truncated = True
                    break

                visible_text, text_was_truncated = _visible_text(control, auto, remaining_chars)
                truncated = truncated or text_was_truncated
                source = "uia_name"
                if visible_text:
                    text = visible_text
                    source = "uia_text_pattern"
                    text_pattern_count += 1
                else:
                    try:
                        pattern = control.GetValuePattern()
                        value = str(getattr(pattern, "Value", "") or "").strip()
                    except Exception:
                        value = ""
                    if value:
                        text = value
                        source = "uia_value_pattern"
                        value_pattern_count += 1
                    else:
                        text = name
                        if text:
                            name_only_count += 1

                remaining_chars = MAX_TEXT_CHARS - text_chars - separator_chars
                if len(text) > remaining_chars:
                    text = text[:remaining_chars]
                    truncated = True
                text_chars += separator_chars + len(text)

                if text:
                    entry: dict[str, Any] = {
                        "text": text,
                        "control_type": str(getattr(control, "ControlTypeName", "Unknown")),
                        "depth": depth,
                        "hwnd": window["hwnd"],
                        "source": source,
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

                if visible_text:
                    # The range covers this text container; descending would duplicate its text.
                    continue
                if depth < max_depth:
                    try:
                        children = control.GetChildren()
                        stack.extend((child, depth + 1) for child in reversed(children))
                    except Exception:
                        unreadable_control_count += 1
                else:
                    try:
                        if control.GetChildren():
                            truncated = True
                    except Exception:
                        unreadable_control_count += 1

            if truncated:
                break
        except Exception:
            # Keep results from other windows; a single inaccessible window is normal.
            unreadable_window_count += 1
            continue

    partial = bool(
        truncated
        or unreadable_control_count
        or unreadable_window_count
        or text_pattern_count == 0
        or value_pattern_count
        or name_only_count
    )
    return {
        "source": "windows_ui_automation",
        "is_ocr": False,
        "coverage": "best-effort visible UI Automation text ranges and accessible values/names; completeness is not guaranteed",
        "partial": partial,
        "truncated": truncated,
        "text_pattern_count": text_pattern_count,
        "value_pattern_count": value_pattern_count,
        "name_only_count": name_only_count,
        "unreadable_control_count": unreadable_control_count,
        "unreadable_window_count": unreadable_window_count,
        "items": items,
        "text": "\n".join(item["text"] for item in items),
        "window_count": len(targets),
    }
