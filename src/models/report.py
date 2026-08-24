"""Reporting, analysis, and intermediate extraction models."""
from __future__ import annotations

from typing import Any, Literal, Optional
from pydantic import BaseModel, ConfigDict, Field


class ReviewItem(BaseModel):
    """Represents a row flagged for human review or containing unresolvable errors."""

    model_config = ConfigDict(extra="ignore")

    row_index: int = Field(..., description="Source row index / line number in input file")
    raw_data: dict[str, Any] = Field(..., description="Original unparsed data from the source row")
    category: str = Field(
        ...,
        description="Category of issue (e.g., 'INVALID_CALENDAR_DATE', 'UNKNOWN_PRACTITIONER', 'DUPLICATE_KEY', 'AMBIGUOUS_VALUE')",
    )
    reason: str = Field(..., description="Detailed, human-readable reason why this row requires review")
    attempted_repairs: list[str] = Field(
        default_factory=list,
        description="Log of any repair attempts made by the agent",
    )


class RowStatusEntry(BaseModel):
    """Per-row ledger entry: every input row ends up VALID or REVIEW, with a reason."""

    model_config = ConfigDict(extra="ignore")

    row_index: int = Field(..., description="Source row index / line number in input file")
    status: Literal["VALID", "REVIEW"] = Field(..., description="Final disposition of this row")
    category: str = Field(..., description="'VALID' or the review category (e.g. 'UNKNOWN_PRACTITIONER')")
    reason: str = Field(default="", description="Human-readable reason; empty for VALID rows")


class FileAnalysis(BaseModel):
    """Result of file-level inspection and structural analysis by the LLM."""

    model_config = ConfigDict(extra="ignore")

    entity_type: Literal["patients", "appointment_categories", "unknown"] = Field(
        ...,
        description="Classified entity target schema",
    )
    header_row_index: int = Field(
        default=0,
        ge=0,
        description="Zero-based index of the actual table column header row",
    )
    data_start_row_index: int = Field(
        default=1,
        ge=1,
        description="Zero-based index where data rows start",
    )
    footer_rows_to_exclude: int = Field(
        default=0,
        ge=0,
        description="Number of trailing summary/metadata rows at bottom of sheet to ignore",
    )
    detected_column_names: list[str] = Field(
        default_factory=list,
        description="List of detected source column names",
    )
    column_mapping: dict[str, str] = Field(
        default_factory=dict,
        description="Mapping from source column name to target schema field name (or 'UNMAPPED')",
    )
    unmapped_columns: list[str] = Field(
        default_factory=list,
        description="Source columns that do not map to any target schema field (e.g. remarks, internal IDs)",
    )
    split_instructions: dict[str, list[str]] = Field(
        default_factory=dict,
        description="Columns that must be split into multiple schema fields (e.g. {'Strasse': ['address_1', 'address_2']})",
    )
    reasoning: str = Field(
        default="",
        description="LLM explanation for classification and layout decisions",
    )


class AuditReport(BaseModel):
    """Complete summary audit report for a processed input file."""

    model_config = ConfigDict(extra="ignore")

    file_name: str = Field(..., description="Name of the input file")
    detected_entity: str = Field(..., description="Target schema entity type")
    total_input_rows: int = Field(..., ge=0, description="Total data rows detected in input file")
    valid_records_count: int = Field(..., ge=0, description="Count of successfully converted valid records")
    review_queue_count: int = Field(..., ge=0, description="Count of records routed to review queue")
    error_count: int = Field(..., ge=0, description="Count of records with hard errors")
    unmapped_columns: list[str] = Field(
        default_factory=list,
        description="Source columns with no target field (Rule 8)",
    )
    is_accounted_for: bool = Field(
        ...,
        description="True if total_input_rows == valid_records_count + review_queue_count + error_count",
    )
    review_items: list[ReviewItem] = Field(
        default_factory=list,
        description="Itemized list of records flagged for review or with errors",
    )
    row_status: list[RowStatusEntry] = Field(
        default_factory=list,
        description="Full per-row ledger (VALID + REVIEW) backing the row-status CSV export",
    )

    def print_summary(self) -> str:
        """Format a human-readable summary text for terminal or reports."""
        lines = [
            f"=== Audit Report for {self.file_name} ===",
            f"Entity Target:       {self.detected_entity}",
            f"Total Data Rows:     {self.total_input_rows}",
            f"Valid Payload Rows:  {self.valid_records_count}",
            f"Review Queue Rows:   {self.review_queue_count}",
            f"Hard Error Rows:     {self.error_count}",
            f"100% Accounting:     {'PASSED' if self.is_accounted_for else 'FAILED'}",
            f"Unmapped Columns:    {', '.join(self.unmapped_columns) if self.unmapped_columns else 'None'}",
        ]
        if self.review_items:
            lines.append("\n--- Flagged Records ---")
            for item in self.review_items:
                lines.append(f"• Row #{item.row_index} [{item.category}]: {item.reason}")
        return "\n".join(lines)
