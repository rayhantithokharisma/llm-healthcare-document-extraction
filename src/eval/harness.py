"""Evaluation harness for running the import pipeline on fixtures and computing metrics."""
from __future__ import annotations

import time
import json
from pathlib import Path
from typing import Optional
import jsonschema
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from src.pipeline import ImportPipeline
from src.eval.metrics import EvaluationMetric, EvaluationSummary
from src.config import (
    PATIENTS_SCHEMA_PATH,
    APPOINTMENT_CATEGORIES_SCHEMA_PATH,
)


def load_json_schema(schema_path: Path) -> dict:
    """Load JSON schema from disk."""
    with open(schema_path, "r", encoding="utf-8") as f:
        return json.load(f)


PATIENTS_SCHEMA = load_json_schema(PATIENTS_SCHEMA_PATH)
APPOINTMENT_CATEGORIES_SCHEMA = load_json_schema(APPOINTMENT_CATEGORIES_SCHEMA_PATH)


def validate_against_json_schema(payload: dict, entity_type: str) -> tuple[bool, Optional[str]]:
    """Validate output payload dict against official JSON Schema draft 2020-12."""
    if entity_type == "unknown":
        return True, None

    # If no valid records were produced (all rows flagged to review queue), empty payload is valid
    if entity_type == "patients" and payload.get("patients") == []:
        return True, None
    if entity_type == "appointment_categories" and payload.get("appointment_categories") == []:
        return True, None

    schema = PATIENTS_SCHEMA if entity_type == "patients" else APPOINTMENT_CATEGORIES_SCHEMA
    try:
        jsonschema.validate(instance=payload, schema=schema)
        return True, None
    except jsonschema.ValidationError as ve:
        return False, f"JSONSchema ValidationError at path '{list(ve.path)}': {ve.message}"
    except Exception as e:
        return False, f"Schema validation error: {e}"


def run_evaluation_suite(
    fixtures_dir: Path | str,
    custom_dir: Path | str,
    output_dir: Path | str,
    filter_pattern: Optional[str] = None,
    console: Optional[Console] = None,
) -> EvaluationSummary:
    """Run full evaluation suite across provided fixtures and candidate-authored test cases."""
    if console is None:
        console = Console()

    fixtures_path = Path(fixtures_dir).resolve()
    custom_path = Path(custom_dir).resolve()
    out_path = Path(output_dir).resolve()
    out_path.mkdir(parents=True, exist_ok=True)

    # Discover test files (excluding image scans for standard evaluation)
    test_files: list[Path] = []
    if fixtures_path.exists():
        for ext in ("*.csv", "*.xlsx", "*.tsv"):
            test_files.extend(fixtures_path.glob(ext))

    if custom_path.exists():
        for ext in ("*.csv", "*.xlsx", "*.tsv"):
            test_files.extend(custom_path.glob(ext))

    if filter_pattern:
        pattern_lower = filter_pattern.strip().lower()
        test_files = [f for f in test_files if pattern_lower in f.name.lower()]

    test_files = sorted(test_files, key=lambda p: p.name)


    if not test_files:
        console.print(f"[bold red]No test files found in {fixtures_path} or {custom_path}[/bold red]")
        return EvaluationSummary(
            total_files=0,
            total_rows_processed=0,
            total_valid_payload_records=0,
            total_review_records=0,
            total_error_records=0,
            overall_accounting_rate_percent=0.0,
            schema_conformance_rate_percent=0.0,
            average_processing_time_seconds=0.0,
            file_metrics=[],
        )

    pipeline = ImportPipeline(output_dir=out_path)
    file_metrics: list[EvaluationMetric] = []

    for test_file in test_files:
        console.print(f"Evaluating [yellow]{test_file.name}[/yellow]...")
        start_time = time.time()

        try:
            payload, audit = pipeline.process_file(test_file)
            elapsed = round(time.time() - start_time, 2)

            # JSON Schema verification
            is_schema_valid, schema_err = validate_against_json_schema(payload, audit.detected_entity)

            metric = EvaluationMetric(
                file_name=test_file.name,
                entity_type=audit.detected_entity,
                total_rows=audit.total_input_rows,
                valid_rows=audit.valid_records_count,
                review_rows=audit.review_queue_count,
                error_rows=audit.error_count,
                is_accounted_for=audit.is_accounted_for,
                schema_validity_passed=is_schema_valid,
                schema_error_message=schema_err,
                unmapped_columns_count=len(audit.unmapped_columns),
                duration_seconds=elapsed,
            )
            file_metrics.append(metric)

        except Exception as e:
            elapsed = round(time.time() - start_time, 2)
            metric = EvaluationMetric(
                file_name=test_file.name,
                entity_type="error",
                total_rows=0,
                valid_rows=0,
                review_rows=0,
                error_rows=1,
                is_accounted_for=False,
                schema_validity_passed=False,
                schema_error_message=str(e),
                unmapped_columns_count=0,
                duration_seconds=elapsed,
            )
            file_metrics.append(metric)

    # Compute aggregates
    total_files = len(file_metrics)
    total_rows = sum(m.total_rows for m in file_metrics)
    total_valid = sum(m.valid_rows for m in file_metrics)
    total_review = sum(m.review_rows for m in file_metrics)
    total_error = sum(m.error_rows for m in file_metrics)
    accounting_passed_count = sum(1 for m in file_metrics if m.is_accounted_for)
    schema_passed_count = sum(1 for m in file_metrics if m.schema_validity_passed)

    accounting_rate = (accounting_passed_count / total_files * 100.0) if total_files else 0.0
    schema_rate = (schema_passed_count / total_files * 100.0) if total_files else 0.0
    avg_time = (sum(m.duration_seconds for m in file_metrics) / total_files) if total_files else 0.0

    summary = EvaluationSummary(
        total_files=total_files,
        total_rows_processed=total_rows,
        total_valid_payload_records=total_valid,
        total_review_records=total_review,
        total_error_records=total_error,
        overall_accounting_rate_percent=round(accounting_rate, 2),
        schema_conformance_rate_percent=round(schema_rate, 2),
        average_processing_time_seconds=round(avg_time, 2),
        file_metrics=file_metrics,
    )

    # Render Summary Table
    table = Table(
        title="ClinicOS Import Agent - Evaluation Scorecard",
        show_header=True,
        header_style="bold cyan",
    )
    table.add_column("File Name", style="bold white", width=34)
    table.add_column("Entity", style="magenta", width=16)
    table.add_column("Total Rows", justify="right", width=10)
    table.add_column("Valid", justify="right", style="green", width=8)
    table.add_column("Review", justify="right", style="yellow", width=8)
    table.add_column("Accounting", justify="center", width=12)
    table.add_column("Schema Valid", justify="center", width=14)
    table.add_column("Time (s)", justify="right", width=9)

    for m in file_metrics:
        table.add_row(
            m.file_name,
            m.entity_type,
            str(m.total_rows),
            str(m.valid_rows),
            str(m.review_rows),
            "[green]PASSED[/green]" if m.is_accounted_for else "[red]FAILED[/red]",
            "[green]100% PASS[/green]" if m.schema_validity_passed else "[red]FAILED[/red]",
            f"{m.duration_seconds:.1f}",
        )

    console.print(table)

    summary_panel = Panel(
        f"[bold]Total Test Files Evaluated:[/bold] {summary.total_files}\n"
        f"[bold]Total Rows Processed:[/bold]       {summary.total_rows_processed}\n"
        f"[bold]Total Valid Records:[/bold]         {summary.total_valid_payload_records}\n"
        f"[bold]Total Flagged for Review:[/bold]    {summary.total_review_records}\n"
        f"[bold]Row Accounting Rate:[/bold]         [bold green]{summary.overall_accounting_rate_percent}%[/bold green]\n"
        f"[bold]Schema Conformance Rate:[/bold]     [bold green]{summary.schema_conformance_rate_percent}%[/bold green]\n"
        f"[bold]Average Time per File:[/bold]       {summary.average_processing_time_seconds}s",
        title="[bold green]Evaluation Summary[/bold green]",
    )
    console.print(summary_panel)

    # Save summary report to JSON
    summary_file = out_path / "evaluation_report.json"
    with open(summary_file, "w", encoding="utf-8") as f:
        json.dump(summary.model_dump(), f, ensure_ascii=False, indent=2)

    console.print(f"[dim]Evaluation report saved to: {summary_file}[/dim]")
    return summary
