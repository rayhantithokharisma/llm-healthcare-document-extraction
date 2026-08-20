"""Calendar and date validation rules."""
from __future__ import annotations

import re
from datetime import datetime, date
from typing import Optional


def validate_german_date(date_str: str | None) -> tuple[bool, Optional[str]]:
    """
    Validate that date_str is a real calendar date in DD.MM.YYYY format.
    Returns (is_valid, error_reason).
    """
    if not date_str or not isinstance(date_str, str):
        return False, "Missing or non-string date value"

    date_str = date_str.strip()
    if not re.match(r"^\d{2}\.\d{2}\.\d{4}$", date_str):
        return False, f"Date '{date_str}' does not match required format DD.MM.YYYY"

    day_str, month_str, year_str = date_str.split(".")
    try:
        parsed = datetime.strptime(date_str, "%d.%m.%Y").date()
    except ValueError as e:
        return False, f"Invalid calendar date '{date_str}' (e.g. non-existent day/month): {e}"

    return True, None


def validate_birthday(date_str: str | None) -> tuple[bool, Optional[str]]:
    """
    Validate birthday according to Rule 1:
    - Must be valid DD.MM.YYYY
    - Must be a real calendar date
    - Must be strictly in the past (before today)
    """
    is_valid, reason = validate_german_date(date_str)
    if not is_valid:
        return False, reason

    assert date_str is not None
    parsed = datetime.strptime(date_str.strip(), "%d.%m.%Y").date()
    today = date.today()

    if parsed >= today:
        return False, f"Birthday '{date_str}' is not in the past (must be strictly before today {today.strftime('%d.%m.%Y')})"

    return True, None
