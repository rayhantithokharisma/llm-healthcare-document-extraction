"""Practitioner whitelist verification and reference loading."""
from __future__ import annotations

import json
from typing import Optional
from src.config import PRACTITIONERS_PATH


def load_practitioners_data() -> list[str]:
    """Load canonical practitioners list from reference JSON."""
    if not PRACTITIONERS_PATH.exists():
        # Fallback to default list if file path issue
        return [
            "Dr. med. Julia Hartmann",
            "Dr. med. Thomas Berger",
            "Prof. Dr. med. Sabine Wolf",
            "Miriam Fuchs",
        ]
    with open(PRACTITIONERS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("practitioners", [])


_CANONICAL_PRACTITIONERS = load_practitioners_data()


def get_canonical_practitioners() -> list[str]:
    """Return list of valid canonical practitioners."""
    return list(_CANONICAL_PRACTITIONERS)


def is_valid_practitioner(name: str | None) -> bool:
    """Check if the name exactly matches a canonical practitioner."""
    if not name:
        return False
    return name.strip() in _CANONICAL_PRACTITIONERS


def match_practitioner(candidate: str | None) -> Optional[str]:
    """Return the exact match if candidate is already canonical."""
    if not candidate:
        return None
    cleaned = candidate.strip()
    if cleaned in _CANONICAL_PRACTITIONERS:
        return cleaned
    return None
