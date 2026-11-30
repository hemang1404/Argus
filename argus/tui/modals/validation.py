"""Shared input bounds and validation helpers for TUI modals."""

from __future__ import annotations

import math
import re
from typing import Optional

from argus.config import MAX_BUDGET_USD, MIN_BUDGET_USD

BUDGET_MIN_USD = MIN_BUDGET_USD
BUDGET_MAX_USD = MAX_BUDGET_USD
BUDGET_RANGE_TEXT = f"${BUDGET_MIN_USD:.2f} – ${BUDGET_MAX_USD:.2f}"


def validate_budget_ceiling(raw: str) -> tuple[Optional[float], Optional[str]]:
    """Parse and validate a user-entered USD budget ceiling.

    Accepts optional ``$`` and ``USD`` decorations and rejects non-finite or
    out-of-range values. Returns ``(amount, None)`` on success, or
    ``(None, error_message)`` on failure.
    """
    cleaned = re.sub(r"(?i)usd", "", raw.replace("$", "")).strip()
    try:
        value = float(cleaned)
    except ValueError:
        return None, "Invalid budget number format. Enter a numeric dollar amount."

    if not math.isfinite(value) or not (BUDGET_MIN_USD <= value <= BUDGET_MAX_USD):
        return None, f"Budget must be between ${BUDGET_MIN_USD:.2f} and ${BUDGET_MAX_USD:.2f} USD."

    return value, None
