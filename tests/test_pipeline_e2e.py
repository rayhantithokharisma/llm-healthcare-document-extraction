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

def test_retry_patients_csv(pipeline: ImportPipeline):
    """
    Test Case: Patient data with unnormalized timestamps (ISO 8601, US dates), compound addresses,
    and unnormalized insurance expiration dates that exercise formatting normalization and self-repair.
    Expected:
    - Detected entity: 'patients'
    - Total rows: 3
    - Valid records: 3
    - Review records: 0
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "retry_patient_data.csv"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "patients"
    assert audit.total_input_rows == 3
    assert audit.valid_records_count == 3
    assert audit.review_queue_count == 0
    assert audit.error_count == 0
    assert audit.is_accounted_for is True

    # Validate JSON Schema
    is_valid, err = validate_against_json_schema(payload, "patients")
    assert is_valid is True, f"JSON Schema validation failed: {err}"

    # Verify field normalizations
    patients = payload["patients"]
    max_p = next(p for p in patients if p["last_name"] == "Schulz")
    assert max_p["birthday"] == "20.11.1987"
    assert max_p["address_1"] == "Friedrichstraße"
    assert max_p["address_2"] == "104b"
    assert max_p["insurance_company"] == "Techniker Krankenkasse"
    assert max_p["insurance_valid_until"] == "31.12.2028"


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


def test_messy_practice_excel(pipeline: ImportPipeline):
    """
    Test Case: Messy Practice Excel workbook with multi-row metadata banner, footer noise, and compound columns.
    Expected:
    - Detected entity: 'patients'
    - Total rows: 4
    - Valid records: 3 (Lukas Schmidt, Julia Fischer, Helena Weber)
    - Review records: 1 (Max Mustermann -> missing email)
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "messy_patients.xlsx"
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

    # Verify compound split: 'Fischer, Julia' -> first_name='Julia', last_name='Fischer'
    julia = next(p for p in payload["patients"] if p["last_name"] == "Fischer")
    assert julia["first_name"] == "Julia"
    assert julia["address_1"] == "Hauptstr."
    assert julia["address_2"] == "15a"
    assert julia["city"] == "Köln"
    assert julia["postal_code"] == "50667"


def test_incomplete_insurance_data_csv(pipeline: ImportPipeline):
    """
    Test Case: Incomplete patient export missing essential fields (gender, birthday, address, doctor).
    Expected:
    - Detected entity: 'patients'
    - Total rows: 3
    - Valid records: 0
    - Review records: 3 (all flagged for MISSING_REQUIRED_FIELDS)
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "insurance_data.csv"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "patients"
    assert audit.total_input_rows == 3
    assert audit.valid_records_count == 0
    assert audit.review_queue_count == 3
    assert audit.error_count == 0
    assert audit.is_accounted_for is True
    assert all(item.category == "MISSING_REQUIRED_FIELDS" for item in audit.review_items)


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

def test_sparse_appointments_csv(pipeline: ImportPipeline):
    """
    Test Case: Sparse appointments export with half the columns missing (only Code, Name, Duration).
    Expected:
    - Detected entity: 'appointment_categories'
    - Total rows: 4
    - Valid records: 2 (BE, KONT)
    - Review records: 2 (missing name on OP_KL, missing duration on UNKLAR)
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "sparse_appointments.csv"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "appointment_categories"
    assert audit.total_input_rows == 4
    assert audit.valid_records_count == 2
    assert audit.review_queue_count == 2
    assert audit.error_count == 0
    assert audit.is_accounted_for is True

    # Validate schema
    is_valid, err = validate_against_json_schema(payload, "appointment_categories")
    assert is_valid is True, f"JSON Schema validation failed: {err}"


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


def test_duplicate_codes_appointments_excel(pipeline: ImportPipeline):
    """
    Test Case: External code collision edge cases (duplicate codes, case variations, whitespace duplicates).
    Expected:
    - Detected entity: 'appointment_categories'
    - Total rows: 5
    - Valid records: 3 (CHECKUP, IMP, SONO)
    - Review records: 2 (duplicate 'checkup', duplicate 'IMP')
    - 100% row accounting, 0 hard errors
    """
    test_file = CUSTOM_DIR / "duplicate_codes_appointments.xlsx"
    payload, audit = pipeline.process_file(test_file)

    assert audit.detected_entity == "appointment_categories"
    assert audit.total_input_rows == 5
    assert audit.valid_records_count == 3
    assert audit.review_queue_count == 2
    assert audit.error_count == 0
    assert audit.is_accounted_for is True
    assert all(item.category == "DUPLICATE_KEY" for item in audit.review_items)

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
