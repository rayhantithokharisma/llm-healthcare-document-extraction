"""Structured data extraction agent using Instructor and OpenRouter."""
from __future__ import annotations

import json
from typing import Any, Optional
from pydantic import BaseModel, Field
from src.config import get_instructor_client
from src.rules.practitioners import get_canonical_practitioners
from src.rules.insurance import get_canonical_insurance_providers


class PatientCandidate(BaseModel):
    """Intermediate extracted candidate for a patient record."""

    row_index: int = Field(..., description="Original 1-based line or row index in source file")
    first_name: Optional[str] = Field(default=None, description="Given name")
    last_name: Optional[str] = Field(default=None, description="Family/surname")
    email: Optional[str] = Field(default=None, description="Email address")
    phone: Optional[str] = Field(
        default=None,
        description="International phone format with country code, e.g. +49 171 1234567",
    )
    gender: Optional[str] = Field(
        default=None,
        description="Normalized gender: 'male' or 'female'. If 'Divers' or unknown, leave None and flag is_ambiguous",
    )
    birthday: Optional[str] = Field(
        default=None,
        description="German date format DD.MM.YYYY (e.g. 12.03.1948 or 05.04.1983)",
    )
    country_code: str = Field(default="de", description="Lowercase ISO-2 code, defaults to 'de'")
    company: Optional[str] = None
    address_1: Optional[str] = Field(
        default=None, description="Street name without house number"
    )
    address_2: Optional[str] = Field(default=None, description="House number, e.g. '12' or '3a'")
    city: Optional[str] = None
    province: Optional[str] = None
    postal_code: Optional[str] = None
    insurance_number: Optional[str] = None
    insurance_company: Optional[str] = Field(
        default=None,
        description="Exact match from canonical insurance providers list or None if private/self-pay",
    )
    insurance_valid_until: Optional[str] = Field(default=None, description="DD.MM.YYYY format")
    main_physician: Optional[str] = Field(
        default=None,
        description="Exact match from canonical practitioners list. If unknown (e.g. 'Dr. Meier'), leave None and flag is_ambiguous",
    )
    is_ambiguous: bool = Field(
        default=False,
        description="True ONLY if row contains genuinely ambiguous data, missing required fields, or unknown doctor/gender",
    )
    ambiguity_reason: Optional[str] = Field(
        default=None, description="Explanation of why this row is ambiguous or cannot be safely mapped"
    )
    is_multi_person: bool = Field(
        default=False,
        description="True if row describes more than one person (e.g. 'Eheleute Schmidt')",
    )


class AppointmentCategoryCandidate(BaseModel):
    """Intermediate extracted candidate for an appointment category record."""

    row_index: int = Field(..., description="Original 1-based line or row index in source file")
    external_code: Optional[str] = Field(
        default=None, description="Unique short code, e.g. 'ES', 'KU', 'IMPF'"
    )
    name: Optional[str] = Field(default=None, description="Display name of category")
    duration_minutes: Optional[int] = Field(
        default=None,
        description="Integer duration in minutes (5 to 480). If duration is an ambiguous range (e.g. '10-20 min'), leave None and flag is_ambiguous",
    )
    color: Optional[str] = Field(
        default=None,
        description="Hex RGB color format #RRGGBB (e.g. '#4A90D9', '#008000', '#FFFF00', '#FF0000', '#0000FF')",
    )
    online_bookable: Optional[bool] = Field(
        default=False, description="Whether category is online bookable"
    )
    note: Optional[str] = Field(default=None, description="Internal remarks or notes")
    is_ambiguous: bool = Field(
        default=False,
        description="True if row contains ambiguous data (e.g. duration range) or missing name",
    )
    ambiguity_reason: Optional[str] = Field(
        default=None, description="Explanation of ambiguity"
    )


def get_patient_extraction_system_prompt() -> str:
    """Build dynamic system prompt with exact canonical lists."""
    practitioners = get_canonical_practitioners()
    insurers = get_canonical_insurance_providers()

    return f"""You are a senior data migration engineer at ClinicOS.
Your task is to parse raw legacy spreadsheet rows into structured PatientCandidate records.

CANONICAL PRACTITIONERS (main_physician must EXACTLY match one of these when identified):
{json.dumps(practitioners, ensure_ascii=False, indent=2)}
IMPORTANT PRACTITIONER RULES:
- If any cell in the row contains 'Hartmann' or 'Dr. Hartmann', map `main_physician = 'Dr. med. Julia Hartmann'`.
- If any cell in the row contains 'Berger' or 'Dr. Berger' or 'Dr. med. T. Berger', map `main_physician = 'Dr. med. Thomas Berger'`.
- If any cell in the row contains 'Wolf' or 'Prof. Wolf', map `main_physician = 'Prof. Dr. med. Sabine Wolf'`.
- If any cell in the row contains 'Fuchs', map `main_physician = 'Miriam Fuchs'`.
- If the row names an unknown physician like 'Dr. Meier' or 'Dr. Watson' or '?' or no physician can be found in any cell, set `main_physician = None`, `is_ambiguous = True`, and `ambiguity_reason = "Practitioner not in canonical practice master list"`.
- When a canonical practitioner is found (e.g. 'Dr. med. Julia Hartmann'), DO NOT set `is_ambiguous = True` for practitioner reasons! Set `is_ambiguous = False`.

CANONICAL INSURANCE PROVIDERS (insurance_company must EXACTLY match one of these if public insurance):
{json.dumps(insurers, ensure_ascii=False, indent=2)}
- Resolve common abbreviations: 'TK' -> 'Techniker Krankenkasse', 'Barmer GEK' -> 'BARMER', 'DAK' -> 'DAK-Gesundheit'.
- Private / Self-Pay Insurance: If status is 'privat', 'selbstzahler', 'privat (Beihilfe)', or empty, set `insurance_company = None`. Private patients DO NOT require an insurance company (the field is optional in the schema). This is completely VALID and NOT ambiguous (do NOT set is_ambiguous for private patients!).

CRITICAL TRANSFORMATION RULES:
1. `row_index`: You MUST preserve the exact integer `row_index` passed in each item.
2. Names: If first and last name are combined in one column (e.g. 'Schmidt, Anna' or 'Lukas Schmidt'), split into `last_name` and `first_name`.
3. Street & House Number: Split 'Strasse' (e.g. 'Höhenweg 12' -> address_1: "Höhenweg", address_2: "12"; 'Bahnhofstr. 3a' -> address_1: "Bahnhofstr.", address_2: "3a").
4. City & Postal Code: If postal code contains city (e.g. '80331 München'), split into postal_code: "80331", city: "München".
5. Birthday: Format as 'DD.MM.YYYY' (e.g. '5.4.83' -> '05.04.1983', '1995-11-23' -> '23.11.1995', '03/07/1962' -> '07.03.1962' or '03.07.1962'). If date is invalid calendar date (e.g. '31.02.1955'), preserve as '31.02.1955' and set `is_ambiguous = True` with reason.
6. Gender: Normalize 'Herr'/'m'/'männlich'/'Male' -> 'male', 'Frau'/'Fr.'/'w'/'weiblich'/'Female' -> 'female'. If 'Divers' or unresolvable, set `is_ambiguous = True` with reason.
7. Multi-person records: If row describes multiple people (e.g. 'Eheleute Schmidt' or 'Becker'), set `is_multi_person = True`, `is_ambiguous = True`.
8. Phone: Format with '+49' prefix if German local format (e.g. '030/44 55 667' -> '+49 30 4455667', '0177 5554433' -> '+49 177 5554433', '0211 445566' -> '+49 211 445566').
9. Missing Required Fields: If required fields (first_name, last_name, email, birthday, etc.) are absent or corrupted (e.g. email 'keine'), leave None.
10. Email Extraction & Column Misalignment: Look for valid email addresses across ALL cells (e.g., if 'Telefon 2' contains 'hj.schaefer@gmx.de', extract 'hj.schaefer@gmx.de' as `email`). If a doctor name like 'Hartmann' is located in 'Kasse/Privat' or 'Behandler', extract `main_physician = 'Dr. med. Julia Hartmann'`.
11. Ambiguity: Set `is_ambiguous = False` if all required fields are present and valid. Only set `is_ambiguous = True` if there is genuinely unresolvable data.
"""


def get_appointment_extraction_system_prompt() -> str:
    """Build dynamic system prompt for appointment categories."""
    return """You are a senior data migration engineer at ClinicOS.
Your task is to parse raw legacy spreadsheet rows into structured AppointmentCategoryCandidate records.

CRITICAL TRANSFORMATION RULES:
1. `row_index`: You MUST preserve the exact integer `row_index` passed in each item.
2. `external_code`: Short code of the category (e.g. 'BE', 'KONT', 'ES', 'KU', 'IMPF', 'VU'). If missing, leave None.
3. `name`: Display name. If name is empty or missing, leave None and set `is_ambiguous = True`, `ambiguity_reason = "Missing required category name"`.
4. `duration_minutes`: Parse duration into integer minutes (5 to 480):
   - '45 min' -> 45
   - '20' -> 20
   - '15 min' -> 15
   - '0:10' -> 10 (HH:MM format)
   - '1:00' -> 60
   - '1h' -> 60
   - '1h 15m' -> 75
   - If duration is empty or missing, leave `duration_minutes = None`.
   - If duration is a range (e.g. '10-20 min', 'TBD / variable'), DO NOT GUESS. Set `duration_minutes = None`, `is_ambiguous = True`, and `ambiguity_reason = "Duration is given as a range ('10-20 min') and cannot be mapped to a single integer without ambiguity"`.
5. `color`: Normalize named German/English/French colors or hex codes into standard 6-digit hex (#RRGGBB):
   - '#4A90D9' -> '#4A90D9'
   - 'Navy Blue' -> '#000080'
   - 'Rouge' / 'rot' / 'red' -> '#FF0000'
   - 'grün' / 'green' -> '#008000' (or '#7ED321')
   - 'gelb' / 'yellow' -> '#FFFF00'
   - 'blau' / 'blue' -> '#0000FF'
   - 'grau' / 'grey' / 'gray' -> '#808080'
   - If column is missing or empty, leave None.
6. `online_bookable`: 'ja', 'x', 'yes', 'oui', 'true', '1' -> True; 'nein', 'no', 'false', '0', '' -> False. If column is missing, default to False.
7. `note`: Any internal remarks or notes. If column is missing or empty, leave None.
"""


def extract_patient_batch(
    headers: list[str],
    rows: list[tuple[int, list[str]]],
) -> list[PatientCandidate]:
    """
    Extract a batch of patient rows using Instructor.
    rows is a list of (row_index, row_values).
    """
    if not rows:
        return []

    client, model = get_instructor_client()
    system_prompt = get_patient_extraction_system_prompt()

    batch_payload = []
    for row_idx, cells in rows:
        row_dict = {
            headers[i] if i < len(headers) else f"col_{i}": cells[i] if i < len(cells) else ""
            for i in range(max(len(headers), len(cells)))
        }
        batch_payload.append({"row_index": row_idx, "data": row_dict})

    user_prompt = f"""Extract structured patient candidates from the following source rows:
{json.dumps(batch_payload, ensure_ascii=False, indent=2)}
"""

    resp: list[PatientCandidate] = client.chat.completions.create(
        model=model,
        response_model=list[PatientCandidate],
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.0,
    )

    # Ensure row_index alignment if model indexed relative to batch
    if len(resp) == len(rows):
        for i, (orig_row_idx, _) in enumerate(rows):
            resp[i].row_index = orig_row_idx

    return resp


def extract_patient_row(
    headers: list[str],
    row_idx: int,
    cells: list[str],
) -> PatientCandidate:
    """Extract a single patient row using Instructor."""
    candidates = extract_patient_batch(headers, [(row_idx, cells)])
    if candidates:
        return candidates[0]
    return PatientCandidate(
        row_index=row_idx,
        is_ambiguous=True,
        ambiguity_reason="Failed to extract candidate from row",
    )


def extract_appointment_batch(
    headers: list[str],
    rows: list[tuple[int, list[str]]],
) -> list[AppointmentCategoryCandidate]:
    """
    Extract a batch of appointment category rows using Instructor.
    rows is a list of (row_index, row_values).
    """
    if not rows:
        return []

    client, model = get_instructor_client()
    system_prompt = get_appointment_extraction_system_prompt()

    batch_payload = []
    for row_idx, cells in rows:
        row_dict = {
            headers[i] if i < len(headers) else f"col_{i}": cells[i] if i < len(cells) else ""
            for i in range(max(len(headers), len(cells)))
        }
        batch_payload.append({"row_index": row_idx, "data": row_dict})

    user_prompt = f"""Extract structured appointment category candidates from the following source rows:
{json.dumps(batch_payload, ensure_ascii=False, indent=2)}
"""

    resp: list[AppointmentCategoryCandidate] = client.chat.completions.create(
        model=model,
        response_model=list[AppointmentCategoryCandidate],
        messages=[
            {"role": "system", "content": system_prompt},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.0,
    )

    # Ensure row_index alignment if model indexed relative to batch
    if len(resp) == len(rows):
        for i, (orig_row_idx, _) in enumerate(rows):
            resp[i].row_index = orig_row_idx

    return resp


def extract_appointment_row(
    headers: list[str],
    row_idx: int,
    cells: list[str],
) -> AppointmentCategoryCandidate:
    """Extract a single appointment category row using Instructor."""
    candidates = extract_appointment_batch(headers, [(row_idx, cells)])
    if candidates:
        return candidates[0]
    return AppointmentCategoryCandidate(
        row_index=row_idx,
        is_ambiguous=True,
        ambiguity_reason="Failed to extract candidate from row",
    )
