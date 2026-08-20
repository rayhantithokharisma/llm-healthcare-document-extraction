"""Insurance providers whitelist verification and reference loading."""
from __future__ import annotations

import json
from typing import Optional
from src.config import INSURANCE_PROVIDERS_PATH


def load_insurance_providers_data() -> list[str]:
    """Load canonical insurance providers list from reference JSON."""
    if not INSURANCE_PROVIDERS_PATH.exists():
        return [
            "AOK Baden-Württemberg",
            "AOK Bayern",
            "AOK Hessen",
            "AOK Nordost",
            "AOK PLUS",
            "Allianz Private Krankenversicherung",
            "BARMER",
            "DAK-Gesundheit",
            "Debeka Krankenversicherung",
            "DKV Deutsche Krankenversicherung",
            "HEK - Hanseatische Krankenkasse",
            "hkk Krankenkasse",
            "IKK classic",
            "KKH Kaufmännische Krankenkasse",
            "Techniker Krankenkasse",
        ]
    with open(INSURANCE_PROVIDERS_PATH, "r", encoding="utf-8") as f:
        data = json.load(f)
    return data.get("insurance_providers", [])


_CANONICAL_INSURANCE_PROVIDERS = load_insurance_providers_data()


def get_canonical_insurance_providers() -> list[str]:
    """Return list of valid canonical insurance providers."""
    return list(_CANONICAL_INSURANCE_PROVIDERS)


def is_valid_insurance_provider(name: str | None) -> bool:
    """Check if the name exactly matches a canonical insurance provider."""
    if not name:
        return False
    return name.strip() in _CANONICAL_INSURANCE_PROVIDERS


def match_insurance_provider(candidate: str | None) -> Optional[str]:
    """Return the exact match if candidate is already canonical."""
    if not candidate:
        return None
    cleaned = candidate.strip()
    if cleaned in _CANONICAL_INSURANCE_PROVIDERS:
        return cleaned
    return None
