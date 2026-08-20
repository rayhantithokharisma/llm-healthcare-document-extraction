"""Unit tests for Pydantic models against schema constraints."""
import pytest
from pydantic import ValidationError
from src.models.patient import Patient, PatientPayload
from src.models.appointment import AppointmentCategory, AppointmentCategoryPayload


def test_patient_model_valid():
    p = Patient(
        first_name="Ursula",
        last_name="Müller",
        email="u.mueller@web.de",
        gender="female",
        birthday="12.03.1948",
        country_code="de",
        address_1="Höhenweg",
        address_2="12",
        city="Berlin",
        postal_code="10115",
        main_physician="Dr. med. Julia Hartmann",
    )
    assert p.first_name == "Ursula"
    assert p.country_code == "de"
    assert p.gender == "female"


def test_patient_model_missing_required():
    with pytest.raises(ValidationError):
        # Missing last_name and email
        Patient(
            first_name="Ursula",
            gender="female",
            birthday="12.03.1948",
            address_1="Höhenweg",
            address_2="12",
            city="Berlin",
            postal_code="10115",
            main_physician="Dr. med. Julia Hartmann",
        )


def test_appointment_model_valid():
    cat = AppointmentCategory(
        external_code="ES",
        name="Erstgespräch",
        duration_minutes=45,
        color="#4A90D9",
        online_bookable=True,
    )
    assert cat.external_code == "ES"
    assert cat.duration_minutes == 45
    assert cat.color == "#4A90D9"


def test_appointment_duration_limits():
    # Minimum 5, maximum 480
    with pytest.raises(ValidationError):
        AppointmentCategory(
            external_code="SHORT",
            name="Too Short",
            duration_minutes=2,
            online_bookable=False,
        )

    with pytest.raises(ValidationError):
        AppointmentCategory(
            external_code="LONG",
            name="Too Long",
            duration_minutes=600,
            online_bookable=False,
        )
