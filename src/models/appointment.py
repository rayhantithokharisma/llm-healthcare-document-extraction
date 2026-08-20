"""Appointment category models matching import-spec/appointment-categories.schema.json."""
from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, field_validator


class AppointmentCategory(BaseModel):
    """Represents an appointment category record adhering to appointment-categories.schema.json."""

    model_config = ConfigDict(
        extra="forbid",
        str_strip_whitespace=True,
        populate_by_name=True,
    )

    external_code: str = Field(
        ...,
        min_length=1,
        description="Short code of the category in the source system; unique within payload",
    )
    name: str = Field(..., min_length=1, description="Display name of the category")
    duration_minutes: int = Field(
        ...,
        ge=5,
        le=480,
        description="Default duration of the appointment in minutes (between 5 and 480)",
    )
    color: Optional[str] = Field(
        default=None,
        pattern=r"^#[0-9A-Fa-f]{6}$",
        description="Display color as a hex RGB value (#RRGGBB)",
    )
    online_bookable: bool = Field(
        ...,
        description="Whether this category can be booked online by patients",
    )
    note: Optional[str] = Field(default=None, description="Internal remarks or notes")

    @field_validator("name", "external_code", "note", mode="before")
    @classmethod
    def clean_strings(cls, v: Optional[str]) -> Optional[str]:
        if v is None:
            return None
        if isinstance(v, str):
            cleaned = v.strip()
            return cleaned if cleaned else None
        return str(v).strip()

    @field_validator("color", mode="before")
    @classmethod
    def clean_color(cls, v: Optional[str]) -> Optional[str]:
        if v is None or v == "":
            return None
        cleaned = str(v).strip()
        if not cleaned.startswith("#") and len(cleaned) == 6:
            cleaned = f"#{cleaned}"
        return cleaned.upper() if cleaned.startswith("#") else cleaned


class AppointmentCategoryPayload(BaseModel):
    """Payload schema matching appointment-categories.schema.json top-level object."""

    model_config = ConfigDict(extra="forbid")

    appointment_categories: list[AppointmentCategory] = Field(
        ...,
        min_length=1,
        description="List of valid appointment category records",
    )
