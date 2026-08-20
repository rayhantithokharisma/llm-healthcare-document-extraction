"""Test dedicated to triggering and verifying the bounded self-repair retry mechanism."""
from __future__ import annotations

from rich.console import Console
from src.agent.extractor import PatientCandidate, AppointmentCategoryCandidate
from src.pipeline import ImportPipeline
from src.agent.repair import repair_patient_candidate, repair_appointment_candidate


def test_patient_self_repair_retry_trigger():
    """
    Test that an intentionally malformed candidate (failing Pydantic regex and min_length)
    triggers the self-repair loop and successfully heals itself on the next attempt.
    """
    console = Console()
    pipeline = ImportPipeline(console=console)

    # Candidate with formatting errors:
    # 1. birthday in ISO format (fails regex ^\d{2}\.\d{2}\.\d{4}$)
    # 2. address_2 is empty string (fails min_length=1)
    # 3. insurance_valid_until in YYYY-MM-DD format (fails regex)
    malformed_candidate = PatientCandidate(
        row_index=1,
        first_name="Maximilian",
        last_name="Schulz",
        email="max.schulz@tech-berlin.de",
        gender="male",
        birthday="1987-11-20",  # INVALID for Pydantic (requires 20.11.1987)
        address_1="Friedrichstraße 104b",
        address_2="",  # INVALID for Pydantic (empty string violates min_length=1)
        city="Berlin",
        postal_code="10117",
        country_code="de",
        main_physician="Dr. med. Julia Hartmann",
        insurance_company="Techniker Krankenkasse",
        insurance_valid_until="2028-12-31",  # INVALID for Pydantic (requires 31.12.2028)
    )

    raw_dict = {
        "Name": "Maximilian Schulz",
        "Geb-Datum": "1987-11-20",
        "Adresse": "Friedrichstraße 104b",
        "Ort": "10117 Berlin",
        "eMail": "max.schulz@tech-berlin.de",
        "Arzt": "Dr. Hartmann",
        "Kasse": "TK",
        "Gültig": "2028-12-31",
    }

    print("\n--- Running _validate_and_repair_patient with malformed candidate ---")
    patient, review_item = pipeline._validate_and_repair_patient(
        candidate=malformed_candidate,
        raw_dict=raw_dict,
        row_line_no=1,
    )

    # Assert that self-repair healed the candidate
    assert patient is not None, f"Expected repaired patient, got review item: {review_item}"
    assert patient.birthday == "20.11.1987"
    assert patient.address_1 == "Friedrichstraße"
    assert patient.address_2 == "104b"
    assert patient.insurance_valid_until == "31.12.2028"
    assert review_item is None
    print("\n✓ Verification successful: Patient was self-repaired through LLM validator feedback!")


def test_appointment_self_repair_retry_trigger():
    """
    Test that a malformed appointment category (e.g. non-hex color) triggers self-repair.
    """
    console = Console()
    pipeline = ImportPipeline(console=console)

    malformed_candidate = AppointmentCategoryCandidate(
        row_index=1,
        external_code="KU",
        name="Kontrolluntersuchung",
        duration_minutes=30,
        color="grün",  # INVALID for Pydantic (requires #RRGGBB hex format)
        online_bookable=True,
    )

    raw_dict = {
        "Kürzel": "KU",
        "Bezeichnung": "Kontrolluntersuchung",
        "Dauer": "30",
        "Farbe": "grün",
        "Online": "ja",
    }

    print("\n--- Running _validate_and_repair_appointment with malformed candidate ---")
    category, review_item = pipeline._validate_and_repair_appointment(
        candidate=malformed_candidate,
        raw_dict=raw_dict,
        row_line_no=1,
    )

    assert category is not None, f"Expected repaired category, got review item: {review_item}"
    assert category.color.startswith("#")
    assert review_item is None
    print("\n✓ Verification successful: Appointment category color was repaired to Hex format!")


if __name__ == "__main__":
    test_patient_self_repair_retry_trigger()
    test_appointment_self_repair_retry_trigger()
