"""Unit tests for deterministic validation rules."""
from src.rules.practitioners import (
    get_canonical_practitioners,
    is_valid_practitioner,
)
from src.rules.insurance import (
    get_canonical_insurance_providers,
    is_valid_insurance_provider,
)
from src.rules.calendar import validate_german_date, validate_birthday
from src.rules.uniqueness import PayloadUniquenessTracker


def test_practitioner_rules():
    practitioners = get_canonical_practitioners()
    assert len(practitioners) >= 4
    assert is_valid_practitioner("Dr. med. Julia Hartmann") is True
    assert is_valid_practitioner("Dr. med. Thomas Berger") is True
    assert is_valid_practitioner("Prof. Dr. med. Sabine Wolf") is True
    assert is_valid_practitioner("Miriam Fuchs") is True
    # Unknown doctors must fail
    assert is_valid_practitioner("Dr. Meier") is False
    assert is_valid_practitioner("Dr. Hartmann") is False  # Must be full canonical format


def test_insurance_rules():
    insurers = get_canonical_insurance_providers()
    assert len(insurers) >= 15
    assert is_valid_insurance_provider("Techniker Krankenkasse") is True
    assert is_valid_insurance_provider("BARMER") is True
    assert is_valid_insurance_provider("DAK-Gesundheit") is True
    # Raw abbreviations must fail exact validation
    assert is_valid_insurance_provider("TK") is False
    assert is_valid_insurance_provider("Barmer GEK") is False


def test_calendar_rules():
    # Valid date
    valid, err = validate_german_date("12.03.1948")
    assert valid is True
    assert err is None

    # Invalid leap day
    valid, err = validate_german_date("29.02.1900")
    assert valid is False

    # Invalid day (Feb 31)
    valid, err = validate_german_date("31.02.1955")
    assert valid is False
    assert "Invalid calendar date" in (err or "")

    # Birthday in past
    valid, err = validate_birthday("15.01.1990")
    assert valid is True

    # Birthday in future
    valid, err = validate_birthday("01.01.2099")
    assert valid is False
    assert "not in the past" in (err or "")


def test_uniqueness_tracker():
    tracker = PayloadUniquenessTracker()

    # Emails
    u1, _ = tracker.check_and_record_email("user@example.com")
    assert u1 is True
    u2, err = tracker.check_and_record_email("user@example.com")
    assert u2 is False
    assert "Duplicate email" in (err or "")

    # Case insensitivity
    u3, _ = tracker.check_and_record_email("USER@EXAMPLE.COM")
    assert u3 is False

    # External codes
    c1, _ = tracker.check_and_record_external_code("ES")
    assert c1 is True
    c2, err = tracker.check_and_record_external_code("es")
    assert c2 is False
    assert "Duplicate external_code" in (err or "")
