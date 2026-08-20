"""Bounded self-repair loop utilizing validator feedback and Instructor."""
from __future__ import annotations

import json
from typing import Any
from src.config import get_instructor_client
from src.agent.extractor import (
    PatientCandidate,
    AppointmentCategoryCandidate,
    get_patient_extraction_system_prompt,
    get_appointment_extraction_system_prompt,
)


def repair_patient_candidate(
    candidate: PatientCandidate,
    raw_row: dict[str, Any],
    validation_errors: list[str],
    attempt_num: int,
) -> PatientCandidate:
    """
    Attempt to self-repair a patient candidate using validator feedback.
    If the issue is fundamentally ambiguous or impossible to fix safely,
    the model will mark is_ambiguous = True with a descriptive reason.
    """
    client, model = get_instructor_client()
    base_system = get_patient_extraction_system_prompt()

    repair_system = f"""{base_system}

YOU ARE CURRENTLY IN SELF-REPAIR MODE (Attempt {attempt_num} of 3).
The previous extraction failed schema or business rule validation.
Carefully review the exact validator errors below and correct the fields.
If a field cannot be safely resolved without guessing (e.g., missing required data, invalid calendar date like 31.02.1955, or unknown practitioner), set `is_ambiguous = True` and explain why in `ambiguity_reason`.
"""

    user_prompt = f"""The following patient extraction failed validation:

RAW SOURCE ROW:
{json.dumps(raw_row, ensure_ascii=False, indent=2)}

CURRENT EXTRACTED CANDIDATE:
{candidate.model_dump_json(indent=2)}

VALIDATION / BUSINESS RULE ERRORS:
{json.dumps(validation_errors, ensure_ascii=False, indent=2)}

Please repair the candidate or confirm ambiguity.
"""

    resp = client.chat.completions.create(
        model=model,
        response_model=PatientCandidate,
        messages=[
            {"role": "system", "content": repair_system},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.0,
    )

    return resp


def repair_appointment_candidate(
    candidate: AppointmentCategoryCandidate,
    raw_row: dict[str, Any],
    validation_errors: list[str],
    attempt_num: int,
) -> AppointmentCategoryCandidate:
    """
    Attempt to self-repair an appointment category candidate using validator feedback.
    """
    client, model = get_instructor_client()
    base_system = get_appointment_extraction_system_prompt()

    repair_system = f"""{base_system}

YOU ARE CURRENTLY IN SELF-REPAIR MODE (Attempt {attempt_num} of 3).
The previous extraction failed schema or business rule validation.
Carefully review the exact validator errors below and correct the fields.
If a field cannot be safely resolved (e.g., duration is an ambiguous range '10-20 min' or name is missing), set `is_ambiguous = True` and explain why in `ambiguity_reason`.
"""

    user_prompt = f"""The following appointment category extraction failed validation:

RAW SOURCE ROW:
{json.dumps(raw_row, ensure_ascii=False, indent=2)}

CURRENT EXTRACTED CANDIDATE:
{candidate.model_dump_json(indent=2)}

VALIDATION / BUSINESS RULE ERRORS:
{json.dumps(validation_errors, ensure_ascii=False, indent=2)}

Please repair the candidate or confirm ambiguity.
"""

    resp = client.chat.completions.create(
        model=model,
        response_model=AppointmentCategoryCandidate,
        messages=[
            {"role": "system", "content": repair_system},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.0,
    )

    return resp
