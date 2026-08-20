"""Cross-row uniqueness tracking for patient email and appointment category external_code."""
from __future__ import annotations

from typing import Optional


class PayloadUniquenessTracker:
    """Tracks unique identifiers across rows in a single file payload."""

    def __init__(self) -> None:
        self.seen_emails: set[str] = set()
        self.seen_external_codes: set[str] = set()

    def check_and_record_email(self, email: str | None) -> tuple[bool, Optional[str]]:
        """
        Check if email is unique within the payload.
        Returns (is_unique, collision_reason).
        """
        if not email:
            return False, "Missing required email address"

        normalized = email.strip().lower()
        if normalized in self.seen_emails:
            return False, f"Duplicate email address '{email}' already exists in this payload (Rule 2 violation)"

        self.seen_emails.add(normalized)
        return True, None

    def check_and_record_external_code(self, external_code: str | None) -> tuple[bool, Optional[str]]:
        """
        Check if external_code is unique within the payload.
        Returns (is_unique, collision_reason).
        """
        if not external_code:
            return False, "Missing required external_code"

        normalized = external_code.strip().upper()
        if normalized in self.seen_external_codes:
            return (
                False,
                f"Duplicate external_code '{external_code}' already exists in this payload (Rule 5 violation)",
            )

        self.seen_external_codes.add(normalized)
        return True, None

    def reset(self) -> None:
        """Reset seen sets for a new file processing run."""
        self.seen_emails.clear()
        self.seen_external_codes.clear()
