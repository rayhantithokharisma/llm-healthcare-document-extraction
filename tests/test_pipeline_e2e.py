"""End-to-end integration tests for ClinicOS Import Pipeline across fixtures and custom test cases."""
from __future__ import annotations

from pathlib import Path
import pytest
from src.pipeline import ImportPipeline
from src.eval.harness import validate_against_json_schema

FIXTURES_DIR = Path("assignment-brief/fixtures").resolve()
CUSTOM_DIR = Path("tests/custom_fixtures").resolve()
OUTPUT_DIR = Path("outputs/tests").resolve()


@pytest.fixture(scope="module")
def pipeline() -> ImportPipeline:
    """Initialize an import pipeline instance writing to outputs/tests."""
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    return ImportPipeline(output_dir=OUTPUT_DIR)


# ==============================================================================
# PATIENT DATA TESTS
# ==============================================================================

def test_perfect_patients_insurance_cases_csv(pipeline: ImportPipeline):
    """
    Test Case: Clean patient export exercising insurance resolution end-to-end:
    an exact canonical name, a common abbreviation ('Barmer GEK' -> 'BARMER'), an
    explicit private/self-pay status, and two entirely fictional insurance names
    that exist nowhere in insurance-providers.json.
    Expected:
    - Detected entity: 'patients'
    - Total rows: 5
    - Valid records: 5 (all of them — insurance_company is optional)
    - Review records: 0 (an unresolvable insurance name is dropped, never reviewed)
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "perfect_patients_insurance_cases.csv"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "patients"
    assert audit.total_input_rows == 5
    assert audit.valid_records_count == 5
    assert audit.review_queue_count == 0
    assert audit.error_count == 0
    assert audit.is_accounted_for is True

    # Validate schema
    is_valid, err = validate_against_json_schema(payload, "patients")
    assert is_valid is True, f"JSON Schema validation failed: {err}"

    # Verify insurance resolution
    patients = payload["patients"]
    max_p = next(p for p in patients if p["last_name"] == "Mustermann")
    assert max_p["insurance_company"] == "Techniker Krankenkasse"

    erika = next(p for p in patients if p["last_name"] == "Musterfrau")
    assert erika["insurance_company"] == "BARMER"  # 'Barmer GEK' -> 'BARMER'

    johannes = next(p for p in patients if p["last_name"] == "Weber")
    assert johannes.get("insurance_company") is None  # 'Privat (Selbstzahler)' -> dropped, not ambiguous

    clara = next(p for p in patients if p["last_name"] == "Schumann")
    assert clara.get("insurance_company") is None  # 'BKK Fantasy Health AG' -> not canonical, dropped

    lukas = next(p for p in patients if p["last_name"] == "Bauer")
    assert lukas.get("insurance_company") is None  # 'Nordlicht Ersatzkasse e.V.' -> not canonical, dropped


def test_multilingual_patients_csv(pipeline: ImportPipeline):
    """
    Test Case: Multilingual English EHR export with international headers & doctor aliases.
    Expected:
    - Detected entity: 'patients'
    - Total rows: 4
    - Valid records: 3 (Oliver Taylor, Sophie Dubois, Liam Schmidt)
    - Review records: 1 (Emma Watson -> unknown doctor 'Dr. Watson')
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "multilingual_patients.csv"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "patients"
    assert audit.total_input_rows == 4
    assert audit.valid_records_count == 3
    assert audit.review_queue_count == 1
    assert audit.error_count == 0
    assert audit.is_accounted_for is True

    # Validate schema
    is_valid, err = validate_against_json_schema(payload, "patients")
    assert is_valid is True, f"JSON Schema validation failed: {err}"

    # Verify field transformations
    patients = payload["patients"]
    physicians = [p["main_physician"] for p in patients]
    assert "Dr. med. Julia Hartmann" in physicians
    assert "Prof. Dr. med. Sabine Wolf" in physicians
    assert "Dr. med. Thomas Berger" in physicians

    # Verify review queue reason
    assert len(audit.review_items) == 1
    assert audit.review_items[0].category == "UNKNOWN_PRACTITIONER"


def test_official_patientenstamm_fixture(pipeline: ImportPipeline):
    """
    Test Case: Official fixture beispiel_patientenstamm.csv.
    Expected:
    - Detected entity: 'patients'
    - Total active rows: 11
    - Valid records: >= 5
    - 100% row accounting, 0 hard errors
    """
    test_file = FIXTURES_DIR / "beispiel_patientenstamm.csv"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "patients"
    assert audit.total_input_rows == 11
    assert audit.valid_records_count >= 5
    assert audit.valid_records_count + audit.review_queue_count == 11
    assert audit.error_count == 0
    assert audit.is_accounted_for is True

    # Validate schema
    is_valid, err = validate_against_json_schema(payload, "patients")
    assert is_valid is True, f"JSON Schema validation failed: {err}"


# ==============================================================================
# APPOINTMENT CATEGORIES TESTS
# ==============================================================================

def test_multilingual_appointments_excel(pipeline: ImportPipeline):
    """
    Test Case: Multilingual appointment categories (English & French headers/color names/durations).
    Expected:
    - Detected entity: 'appointment_categories'
    - Total rows: 5
    - Valid records: 4 (INIT_ENG, CTRL_FR, SURG_INT, TEL_ENG)
    - Review records: 1 (AMBIG_DUR -> 'TBD / variable')
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "multilingual_appointments.xlsx"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "appointment_categories"
    assert audit.total_input_rows == 5
    assert audit.valid_records_count == 4
    assert audit.review_queue_count == 1
    assert audit.error_count == 0
    assert audit.is_accounted_for is True

    # Validate schema
    is_valid, err = validate_against_json_schema(payload, "appointment_categories")
    assert is_valid is True, f"JSON Schema validation failed: {err}"

    # Verify color & duration conversions
    categories = payload["appointment_categories"]
    init_cat = next(c for c in categories if c["external_code"] == "INIT_ENG")
    assert init_cat["duration_minutes"] == 45
    assert init_cat["color"] == "#000080"  # Navy Blue -> #000080
    assert init_cat["online_bookable"] is True

    ctrl_cat = next(c for c in categories if c["external_code"] == "CTRL_FR")
    assert ctrl_cat["duration_minutes"] == 20
    assert ctrl_cat["color"] == "#FF0000"  # Rouge -> #FF0000

    surg_cat = next(c for c in categories if c["external_code"] == "SURG_INT")
    assert surg_cat["duration_minutes"] == 75  # 1h 15m -> 75


def test_edgecase_durations_appointments_csv(pipeline: ImportPipeline):
    """
    Test Case: Complex duration formats, range strings, and schema boundary violations (min 5, max 480).
    Expected:
    - Detected entity: 'appointment_categories'
    - Total rows: 5
    - Valid records: 2 (DUR_STD: 150min, DUR_HALF_H: 90min)
    - Review records: 3 (range '10-20 min', <5min '2 min', >480min '9 Stunden')
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "edgecase_durations_appointments.csv"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "appointment_categories"
    assert audit.total_input_rows == 5
    assert audit.valid_records_count == 2
    assert audit.review_queue_count == 3
    assert audit.error_count == 0
    assert audit.is_accounted_for is True

    # Validate schema
    is_valid, err = validate_against_json_schema(payload, "appointment_categories")
    assert is_valid is True, f"JSON Schema validation failed: {err}"


def test_official_terminarten_fixture(pipeline: ImportPipeline):
    """
    Test Case: Official fixture beispiel_terminarten.xlsx.
    Expected:
    - Detected entity: 'appointment_categories'
    - Total active rows: 8
    - Valid records: 5
    - Review records: 3 (duration range '10-20 min', duplicate code 'ES', missing name)
    - 100% row accounting, 0 hard errors
    """
    test_file = FIXTURES_DIR / "beispiel_terminarten.xlsx"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "appointment_categories"
    assert audit.total_input_rows == 8
    assert audit.valid_records_count == 5
    assert audit.review_queue_count == 3
    assert audit.error_count == 0
    assert audit.is_accounted_for is True

    # Validate schema
    is_valid, err = validate_against_json_schema(payload, "appointment_categories")
    assert is_valid is True, f"JSON Schema validation failed: {err}"


# ==============================================================================
# UNKNOWN SCHEMA TESTS
# ==============================================================================

def test_unknown_medical_inventory_excel(pipeline: ImportPipeline):
    """
    Test Case: Unsupported/Unknown entity schema (Medical Supply Inventory).
    Expected:
    - Detected entity: 'unknown'
    - Total rows: 4
    - Valid records: 0
    - Review records: 4 (all flagged as UNSUPPORTED_ENTITY_SCHEMA)
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "medical_inventory.xlsx"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "unknown"
    assert audit.total_input_rows == 4
    assert audit.valid_records_count == 0
    assert audit.review_queue_count == 4
    assert audit.error_count == 0
    assert audit.is_accounted_for is True
    assert all(item.category == "UNSUPPORTED_ENTITY_SCHEMA" for item in audit.review_items)
