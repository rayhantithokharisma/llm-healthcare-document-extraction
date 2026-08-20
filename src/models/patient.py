"""Patient schema models matching import-spec/patients.schema.json."""
from __future__ import annotations

import re
from typing import Optional, Literal
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator


class Patient(BaseModel):
    """Represents a single patient record adhering to patients.schema.json."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        populate_by_name=True,
    )

    first_name: str = Field(..., min_length=1, description="Patient's given name")
    last_name: str = Field(..., min_length=1, description="Patient's family name")
    email: str = Field(
        ...,
        description="Unique key of the patient; must be unique within a payload and valid email",
    )
    phone: Optional[str] = Field(
        default=None,
        min_length=3,
        description="International format with country prefix, e.g. +49 171 1234567",
    )
    gender: Literal["male", "female"] = Field(
        ...,
        description="Normalized gender ('male' or 'female')",
    )
    birthday: str = Field(
        ...,
        pattern=r"^\d{2}\.\d{2}\.\d{4}$",
        description="German date format DD.MM.YYYY; must be a real calendar date in the past",
    )
    country_code: str = Field(
        default="de",
        pattern=r"^[a-z]{2}$",
        description="Lowercase ISO 3166-1 alpha-2, e.g. 'de'",
    )
    company: Optional[str] = Field(default=None, min_length=1)
    address_1: str = Field(
        ...,
        min_length=1,
        description="Street name without house number",
    )
    address_2: str = Field(
        ...,
        min_length=1,
        description="House number",
    )
    city: str = Field(..., min_length=1)
    province: Optional[str] = Field(
        default=None,
        min_length=1,
        description="State / Bundesland",
    )
    postal_code: str = Field(..., min_length=3)
    insurance_number: Optional[str] = Field(default=None, min_length=1)
    insurance_company: Optional[str] = Field(
        default=None,
        min_length=1,
        description="Must exactly match a name from import-spec/insurance-providers.json",
    )
    insurance_valid_until: Optional[str] = Field(
        default=None,
        pattern=r"^\d{2}\.\d{2}\.\d{4}$",
        description="German date format DD.MM.YYYY",
    )
    main_physician: str = Field(
        ...,
        min_length=1,
        description="Must exactly match an entry from import-spec/practitioners.json",
    )

    @field_validator("email")
    @classmethod
    def validate_email_format(cls, v: str) -> str:
        v = v.strip()
        # RFC 5322 simplified email check matching standard JSON schema format: email
        if not re.match(r"^[^@\s]+@[^@\s]+\.[^@\s]+$", v):
            raise ValueError(f"Invalid email address format: '{v}'")
        return v

    @field_validator("country_code")
    @classmethod
    def normalize_country_code(cls, v: str) -> str:
        if not v:
            return "de"
        return v.strip().lower()

    @field_validator(
        "first_name",
        "last_name",
        "address_1",
        "address_2",
        "city",
        "postal_code",
        "main_physician",
        "phone",
        "company",
        "province",
        "insurance_number",
        "insurance_company",
        "insurance_valid_until",
        mode="before",
    )
    @classmethod
    def strip_and_clean_empty(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, str):
            cleaned = v.strip()
            return cleaned if cleaned else None
        return str(v).strip()


class PatientPayload(BaseModel):
    """Payload schema matching patients.schema.json top-level object."""

    model_config = ConfigDict(extra="forbid")

    patients: list[Patient] = Field(
        ...,
        min_length=1,
        description="List of valid patient records",
    )
