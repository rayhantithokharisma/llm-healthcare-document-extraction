"""Metrics models and computation for the evaluation harness."""
from __future__ import annotations

from typing import Optional
from pydantic import BaseModel, Field


class EvaluationMetric(BaseModel):
    """Evaluation result for a single processed test file."""

    file_name: str
    entity_type: str
    total_rows: int
    valid_rows: int
    review_rows: int
    error_rows: int
    is_accounted_for: bool
    schema_validity_passed: bool
    schema_error_message: Optional[str] = None
    unmapped_columns_count: int
    duration_seconds: float


class EvaluationSummary(BaseModel):
    """Aggregate evaluation summary across all test files."""

    total_files: int
    total_rows_processed: int
    total_valid_payload_records: int
    total_review_records: int
    total_error_records: int
    overall_accounting_rate_percent: float = Field(
        ...,
        description="Percentage of files where 100% row accounting held true",
    )
    schema_conformance_rate_percent: float = Field(
        ...,
        description="Percentage of generated payloads passing strict JSON Schema validation",
    )
    average_processing_time_seconds: float
    file_metrics: list[EvaluationMetric]
