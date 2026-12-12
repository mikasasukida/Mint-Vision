from __future__ import annotations

from typing import Any

from .models import VisionError


def execute_action(action: dict[str, Any] | None) -> None:
    """Actions stay with Dot's native computer controls in this release."""
    raise VisionError(
        "native_action_required",
        "This runtime does not perform computer actions. Use Dot's native local computer controls and verify the result.",
        {"received_action_type": action.get("type") if isinstance(action, dict) else None},
    )


def get_action_result(action_id: str | None) -> None:
    raise VisionError(
        "native_action_required",
        "No Mint Vision action job exists. Actions are performed and tracked by Dot's native local controls.",
        {"action_id": action_id},
    )
