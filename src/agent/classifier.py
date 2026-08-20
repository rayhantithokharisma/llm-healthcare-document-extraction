"""File inspection, table layout detection, and entity classification agent."""
from __future__ import annotations

import json
from src.config import get_instructor_client
from src.ingest.loader import RawFileData
from src.models.report import FileAnalysis


CLASSIFIER_SYSTEM_PROMPT = """You are an expert medical data integration engineer for ClinicOS.
Your job is to inspect the raw structure of an imported spreadsheet (CSV or Excel) and determine:
1. Which entity type it contains:
   - "patients": Contains patient records (names, birthdays, addresses, insurance, doctors, etc.)
   - "appointment_categories": Contains appointment/visit types (codes, names, durations, colors, bookability, notes)
   - "unknown": Neither of the above
2. Header row location:
   - Some files have metadata/title banners in the first 1-2 rows (e.g. "PraxData Praxissoftware 7.2 Export...").
   - Determine the exact zero-based index of the real column headers (`header_row_index`).
   - Determine the zero-based index where actual data rows start (`data_start_row_index`).
3. Footer noise detection:
   - Some files have trailing summary rows (e.g. "Gesamt: 8 Terminarten").
   - Count how many trailing rows at the end of the sheet are metadata/summary footers (`footer_rows_to_exclude`).
4. Column mapping and unmapped columns:
   - Map each source column to the target schema field.
   - For any column that has no corresponding field in the target schema (such as internal patient numbers 'PatNr', free-text notes 'Bemerkung', or flags), mark them in `unmapped_columns`.
   - Identify compound columns that need splitting (e.g., 'Strasse' -> ['address_1', 'address_2'], 'Name' -> ['last_name', 'first_name'], 'PLZ' -> ['postal_code', 'city']).
"""


def analyze_and_classify_file(file_data: RawFileData) -> FileAnalysis:
    """
    Analyze raw file rows using Instructor to determine entity type, header location,
    and column mapping.
    """
    # Sample up to first 12 rows
    sample_rows = file_data.raw_rows[:12]
    # Sample last 3 rows for footer detection
    footer_sample = file_data.raw_rows[-3:] if len(file_data.raw_rows) > 12 else []

    prompt_data = {
        "file_name": file_data.file_path.name,
        "file_type": file_data.file_type,
        "total_raw_rows": len(file_data.raw_rows),
        "first_rows_sample": [
            {"row_index_0based": idx, "cells": row} for idx, row in enumerate(sample_rows)
        ],
        "last_rows_sample": [
            {"row_index_0based": len(file_data.raw_rows) - len(footer_sample) + idx, "cells": row}
            for idx, row in enumerate(footer_sample)
        ]
        if footer_sample
        else [],
    }

    user_prompt = f"""Please analyze this imported file sample:
{json.dumps(prompt_data, ensure_ascii=False, indent=2)}

Provide the structured FileAnalysis containing the classified entity, exact header row index, data start row index, footer rows to exclude, column mappings, unmapped columns list, and compound column split instructions.
"""

    client, model = get_instructor_client()

    analysis = client.chat.completions.create(
        model=model,
        response_model=FileAnalysis,
        messages=[
            {"role": "system", "content": CLASSIFIER_SYSTEM_PROMPT},
            {"role": "user", "content": user_prompt},
        ],
        temperature=0.0,
    )

    return analysis
