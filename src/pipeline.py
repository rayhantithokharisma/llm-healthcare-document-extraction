"""End-to-end import pipeline orchestrator with domain-grounded validation and smart routing."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import Any, Optional
from pydantic import ValidationError
from rich.console import Console

from src.config import MAX_SELF_REPAIR_RETRIES
from src.ingest.loader import RawFileData, load_raw_file
from src.models.patient import Patient, PatientPayload
from src.models.appointment import AppointmentCategory, AppointmentCategoryPayload
from src.models.report import ReviewItem, AuditReport, FileAnalysis, RowStatusEntry
from src.agent.classifier import analyze_and_classify_file
from src.agent.extractor import (
    PatientCandidate,
    AppointmentCategoryCandidate,
    extract_patient_batch,
    extract_appointment_batch,
)
from src.agent.repair import repair_patient_candidate, repair_appointment_candidate
from src.rules.practitioners import is_valid_practitioner
from src.rules.insurance import is_valid_insurance_provider
from src.rules.calendar import validate_birthday, validate_german_date
from src.rules.uniqueness import PayloadUniquenessTracker


class ImportPipeline:
    """Orchestrates ingestion, classification, extraction, validation, repair, and reporting."""

    def __init__(self, output_dir: Optional[Path | str] = None, console: Optional[Console] = None) -> None:
        self.output_dir = Path(output_dir).resolve() if output_dir else Path("outputs").resolve()
        self.output_dir.mkdir(parents=True, exist_ok=True)
        self.uniqueness_tracker = PayloadUniquenessTracker()
        self.console = console or Console()

    def process_file(self, file_path: Path | str) -> tuple[dict[str, Any], AuditReport]:
        """Process a single CSV or Excel file end-to-end with clear step-by-step progress."""
        path = Path(file_path).resolve()
        self.console.print(f"\n[bold blue]=== ClinicOS Data Import: {path.name} ===[/bold blue]")

        # 1. Ingestion and file loading
        self.console.print(f"[bold cyan][1/5][/bold cyan] [white]Loading & decoding file...[/white]")
        raw_file = load_raw_file(path, output_dir=self.output_dir)
        delim_info = f", Delimiter: '{raw_file.delimiter}'" if raw_file.delimiter else ""
        self.console.print(
            f"      [dim]• Ingested {len(raw_file.raw_rows)} total rows (Encoding: {raw_file.encoding or 'default'}{delim_info})[/dim]"
        )

        # 2. Structural Analysis and Entity Classification
        self.console.print(f"[bold cyan][2/5][/bold cyan] [white]Analyzing structure & classifying entity schema (LLM)...[/white]")
        analysis = analyze_and_classify_file(raw_file)
        self.console.print(
            f"      [dim]• Detected Schema Target:[/dim] [bold green]{analysis.entity_type}[/bold green]\n"
            f"      [dim]• Table Header Offset: Row #{analysis.header_row_index + 1} | Data Starts: Row #{analysis.data_start_row_index + 1}[/dim]\n"
            f"      [dim]• Footer Rows Excluded: {analysis.footer_rows_to_exclude}[/dim]\n"
            f"      [dim]• Unmapped Legacy Columns:[/dim] [yellow]{', '.join(analysis.unmapped_columns) if analysis.unmapped_columns else 'None'}[/yellow]"
        )

        # 3. Slice table data
        header_idx = analysis.header_row_index
        headers = raw_file.raw_rows[header_idx] if header_idx < len(raw_file.raw_rows) else []

        data_start_idx = analysis.data_start_row_index
        end_idx = len(raw_file.raw_rows) - analysis.footer_rows_to_exclude

        raw_data_rows = raw_file.raw_rows[data_start_idx:end_idx]
        raw_line_numbers = raw_file.row_line_numbers[data_start_idx:end_idx]

        # Filter out purely blank rows while preserving exact row tracking
        indexed_rows: list[tuple[int, list[str]]] = []
        for line_no, row_cells in zip(raw_line_numbers, raw_data_rows):
            if any(cell.strip() for cell in row_cells):
                indexed_rows.append((line_no, row_cells))

        self.console.print(f"      [dim]• Active Data Rows to Process: [bold]{len(indexed_rows)}[/bold][/dim]")
        self.uniqueness_tracker.reset()

        if analysis.entity_type == "patients":
            payload_dict, audit_report = self._process_patients(
                raw_file=raw_file,
                headers=headers,
                indexed_rows=indexed_rows,
                analysis=analysis,
            )
        elif analysis.entity_type == "appointment_categories":
            payload_dict, audit_report = self._process_appointments(
                raw_file=raw_file,
                headers=headers,
                indexed_rows=indexed_rows,
                analysis=analysis,
            )
        else:
            # Entity type is unknown or unsupported
            self.console.print(f"      [yellow]⚠ Unrecognized entity schema: '{analysis.entity_type}'. Flagging entire file for human review.[/yellow]")
            review_items = [
                ReviewItem(
                    row_index=line_no,
                    raw_data={
                        headers[j] if j < len(headers) else f"col_{j}": row_cells[j]
                        if j < len(row_cells)
                        else ""
                        for j in range(max(len(headers), len(row_cells)))
                    },
                    category="UNSUPPORTED_ENTITY_SCHEMA",
                    reason=f"File schema does not match ClinicOS targets ('patients' or 'appointment_categories'). Classified as '{analysis.entity_type}'.",
                )
                for line_no, row_cells in indexed_rows
            ]
            payload_dict = {"unsupported_entity": analysis.entity_type, "records": []}
            audit_report = AuditReport(
                file_name=raw_file.file_path.name,
                detected_entity="unknown",
                total_input_rows=len(indexed_rows),
                valid_records_count=0,
                review_queue_count=len(review_items),
                error_count=0,
                unmapped_columns=analysis.unmapped_columns,
                is_accounted_for=True,
                review_items=review_items,
                row_status=self._build_row_status([], review_items),
            )

        # 5. Save output artifacts
        self.console.print(f"[bold cyan][5/5][/bold cyan] [white]Persisting output JSON artifacts...[/white]")
        stem = path.stem
        payload_file = self.output_dir / f"{stem}.payload.json"
        audit_file = self.output_dir / f"{stem}.audit.json"
        row_status_file = self.output_dir / f"{stem}.row_status.csv"

        with open(payload_file, "w", encoding="utf-8") as f:
            json.dump(payload_dict, f, ensure_ascii=False, indent=2)

        with open(audit_file, "w", encoding="utf-8") as f:
            json.dump(audit_report.model_dump(), f, ensure_ascii=False, indent=2)

        with open(row_status_file, "w", encoding="utf-8", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["row_index", "status", "category", "reason"])
            for entry in audit_report.row_status:
                writer.writerow([entry.row_index, entry.status, entry.category, entry.reason])

        self.console.print(f"      [dim]• Payload JSON saved to: {payload_file}[/dim]")
        self.console.print(f"      [dim]• Audit Report saved to: {audit_file}[/dim]")
        self.console.print(f"      [dim]• Row Status CSV saved to: {row_status_file}[/dim]\n")

        return payload_dict, audit_report

    @staticmethod
    def _build_row_status(
        valid_row_indices: list[int],
        review_items: list[ReviewItem],
    ) -> list[RowStatusEntry]:
        """Assemble the full per-row VALID/REVIEW ledger backing the row-status CSV export."""
        entries = [
            RowStatusEntry(row_index=idx, status="VALID", category="VALID", reason="")
            for idx in valid_row_indices
        ]
        entries.extend(
            RowStatusEntry(row_index=r.row_index, status="REVIEW", category=r.category, reason=r.reason)
            for r in review_items
        )
        entries.sort(key=lambda e: e.row_index)
        return entries

    def _process_patients(
        self,
        raw_file: RawFileData,
        headers: list[str],
        indexed_rows: list[tuple[int, list[str]]],
        analysis: FileAnalysis,
    ) -> tuple[dict[str, Any], AuditReport]:
        """Extract, validate, repair, and assemble patient payload."""
        valid_patients: list[Patient] = []
        valid_row_indices: list[int] = []
        review_items: list[ReviewItem] = []

        # 3. Batch extraction with Instructor
        self.console.print(f"[bold cyan][3/5][/bold cyan] [white]Extracting structured patient records with Instructor...[/white]")
        batch_size = 12
        candidates: list[PatientCandidate] = []
        total_batches = (len(indexed_rows) + batch_size - 1) // batch_size if indexed_rows else 1

        for b_idx in range(0, len(indexed_rows), batch_size):
            batch = indexed_rows[b_idx : b_idx + batch_size]
            cur_b_num = (b_idx // batch_size) + 1
            self.console.print(f"      [dim]• Batch {cur_b_num}/{total_batches}: Parsing rows #{batch[0][0]} to #{batch[-1][0]}...[/dim]")
            batch_candidates = extract_patient_batch(headers, batch)
            candidates.extend(batch_candidates)

        cand_map: dict[int, PatientCandidate] = {}
        if len(candidates) == len(indexed_rows):
            for (line_no, _), cand in zip(indexed_rows, candidates):
                cand.row_index = line_no
                cand_map[line_no] = cand
        else:
            for cand in candidates:
                cand_map[cand.row_index] = cand

        # 4. Deterministic validation, rules engine, and self-repair
        self.console.print(f"[bold cyan][4/5][/bold cyan] [white]Applying deterministic rules, validation & self-repair...[/white]")
        for row_line_no, row_cells in indexed_rows:
            raw_dict = {
                headers[j] if j < len(headers) else f"col_{j}": row_cells[j]
                if j < len(row_cells)
                else ""
                for j in range(max(len(headers), len(row_cells)))
            }

            cand = cand_map.get(
                row_line_no,
                PatientCandidate(
                    row_index=row_line_no,
                    is_ambiguous=True,
                    ambiguity_reason="Extraction failed for row",
                ),
            )

            display_name = f"{cand.first_name or ''} {cand.last_name or ''}".strip() or f"Row #{row_line_no}"

            # 1. Check multi-person
            if cand.is_multi_person:
                self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]MULTI_PERSON_RECORD -> Flagged for review[/dim]")
                review_items.append(
                    ReviewItem(
                        row_index=row_line_no,
                        raw_data=raw_dict,
                        category="MULTI_PERSON_RECORD",
                        reason="Row describes multiple persons (Rule 7: one row, one record)",
                    )
                )
                continue

            # 2. Check missing mandatory schema fields
            missing_fields: list[str] = []
            if not cand.first_name:
                missing_fields.append("first_name")
            if not cand.last_name:
                missing_fields.append("last_name")
            if not cand.email:
                missing_fields.append("email")
            if not cand.gender:
                missing_fields.append("gender")
            if not cand.birthday:
                missing_fields.append("birthday")
            if not cand.address_1:
                missing_fields.append("address_1 (street)")
            if not cand.address_2:
                missing_fields.append("address_2 (house number)")
            if not cand.city:
                missing_fields.append("city")
            if not cand.postal_code:
                missing_fields.append("postal_code")
            if not cand.main_physician:
                missing_fields.append("main_physician (doctor)")

            if missing_fields:
                if missing_fields == ["main_physician (doctor)"]:
                    self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]UNKNOWN_PRACTITIONER -> Missing physician in source data[/dim]")
                    review_items.append(
                        ReviewItem(
                            row_index=row_line_no,
                            raw_data=raw_dict,
                            category="UNKNOWN_PRACTITIONER",
                            reason="Practitioner / Behandler not identified in source data (Rule 15: do not pick one)",
                        )
                    )
                else:
                    self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]MISSING_REQUIRED_FIELDS -> {', '.join(missing_fields)}[/dim]")
                    review_items.append(
                        ReviewItem(
                            row_index=row_line_no,
                            raw_data=raw_dict,
                            category="MISSING_REQUIRED_FIELDS",
                            reason=f"Missing required fields: {', '.join(missing_fields)}",
                        )
                    )
                continue

            # 3. Check practitioner validity
            if cand.main_physician and not is_valid_practitioner(cand.main_physician):
                self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]UNKNOWN_PRACTITIONER -> '{cand.main_physician}' not in master list[/dim]")
                review_items.append(
                    ReviewItem(
                        row_index=row_line_no,
                        raw_data=raw_dict,
                        category="UNKNOWN_PRACTITIONER",
                        reason=f"Practitioner '{cand.main_physician}' is not in practice master list (Rule 15: do not guess)",
                    )
                )
                continue

            # 4. Check invalid calendar date (Rule 1)
            if cand.birthday:
                is_valid_cal, cal_err = validate_birthday(cand.birthday)
                if not is_valid_cal:
                    self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]INVALID_CALENDAR_DATE -> {cal_err}[/dim]")
                    review_items.append(
                        ReviewItem(
                            row_index=row_line_no,
                            raw_data=raw_dict,
                            category="INVALID_CALENDAR_DATE",
                            reason=cal_err or "Invalid birthday date",
                        )
                    )
                    continue

            # Clear spurious practitioner ambiguity if valid canonical physician is mapped
            if cand.main_physician and is_valid_practitioner(cand.main_physician) and cand.is_ambiguous:
                if any(kw in (cand.ambiguity_reason or "").lower() for kw in ("practitioner", "behandler", "doctor", "physician")):
                    cand.is_ambiguous = False
                    cand.ambiguity_reason = None

            # insurance_company is optional: an unresolvable value must never gate the row
            # for review. The LLM may have already nulled the field correctly per the
            # prompt but still self-flagged ambiguity on top of that — clear the flag
            # regardless of the field's current value, then null it if still non-canonical.
            if cand.is_ambiguous and any(
                kw in (cand.ambiguity_reason or "").lower() for kw in ("insurance", "kasse", "krankenkasse")
            ):
                cand.is_ambiguous = False
                cand.ambiguity_reason = None
            if cand.insurance_company and not is_valid_insurance_provider(cand.insurance_company):
                cand.insurance_company = None

            # 5. Check explicitly flagged ambiguity
            if cand.is_ambiguous and cand.ambiguity_reason:
                self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]AMBIGUOUS_DATA -> {cand.ambiguity_reason}[/dim]")
                review_items.append(
                    ReviewItem(
                        row_index=row_line_no,
                        raw_data=raw_dict,
                        category="AMBIGUOUS_DATA",
                        reason=cand.ambiguity_reason,
                    )
                )
                continue

            # 6. Validate and repair loop for repairable schema issues
            patient, review_item = self._validate_and_repair_patient(cand, raw_dict, row_line_no)
            if patient is not None:
                # Check unique email (Rule 2)
                is_unique, col_reason = self.uniqueness_tracker.check_and_record_email(patient.email)
                if not is_unique:
                    self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]DUPLICATE_KEY -> Email '{patient.email}' already exists[/dim]")
                    review_items.append(
                        ReviewItem(
                            row_index=row_line_no,
                            raw_data=raw_dict,
                            category="DUPLICATE_KEY",
                            reason=col_reason or "Duplicate email in payload",
                        )
                    )
                else:
                    self.console.print(f"      [green]✓ Row #{row_line_no} ({display_name}):[/green] [dim]VALID -> {patient.main_physician} ({patient.email})[/dim]")
                    valid_patients.append(patient)
                    valid_row_indices.append(row_line_no)
            elif review_item is not None:
                self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]{review_item.category} -> {review_item.reason}[/dim]")
                review_items.append(review_item)

        if valid_patients:
            payload = PatientPayload(patients=valid_patients)
            payload_dict = payload.model_dump(exclude_none=True)
        else:
            payload_dict = {"patients": []}

        row_status = self._build_row_status(valid_row_indices, review_items)

        audit_report = AuditReport(
            file_name=raw_file.file_path.name,
            detected_entity="patients",
            total_input_rows=len(indexed_rows),
            valid_records_count=len(valid_patients),
            review_queue_count=len(review_items),
            error_count=0,
            unmapped_columns=analysis.unmapped_columns,
            is_accounted_for=(len(indexed_rows) == len(valid_patients) + len(review_items)),
            review_items=review_items,
            row_status=row_status,
        )

        return payload_dict, audit_report

    def _validate_and_repair_patient(
        self,
        candidate: PatientCandidate,
        raw_dict: dict[str, Any],
        row_line_no: int,
    ) -> tuple[Optional[Patient], Optional[ReviewItem]]:
        """Validate candidate patient against Pydantic schema with bounded self-repair."""
        current_cand = candidate
        repairs_attempted: list[str] = []

        for attempt in range(1, MAX_SELF_REPAIR_RETRIES + 1):
            errors = []
            patient_obj = None

            # insurance_company is optional in the schema: an unresolvable value is
            # dropped deterministically rather than blocking the row for review.
            if current_cand.insurance_company and not is_valid_insurance_provider(current_cand.insurance_company):
                if attempt == 1:
                    self.console.print(
                        f"        [dim]• insurance_company '{current_cand.insurance_company}' not in master list — clearing (optional field, no review needed)[/dim]"
                    )
                current_cand.insurance_company = None

            try:
                cand_data = current_cand.model_dump(
                    exclude={"row_index", "is_ambiguous", "ambiguity_reason", "is_multi_person"}
                )
                cleaned = {k: v for k, v in cand_data.items() if v is not None}
                patient_obj = Patient(**cleaned)
            except ValidationError as ve:
                for err in ve.errors():
                    field_name = ".".join(str(loc) for loc in err["loc"])
                    errors.append(f"Field '{field_name}': {err['msg']}")
            except Exception as ex:
                errors.append(f"Schema error: {ex}")

            if not errors and patient_obj is not None:
                if repairs_attempted:
                    self.console.print(f"        [bold green]↳ Self-repair succeeded on attempt #{attempt}![/bold green]")
                return patient_obj, None

            if current_cand.is_ambiguous and current_cand.ambiguity_reason:
                return None, ReviewItem(
                    row_index=row_line_no,
                    raw_data=raw_dict,
                    category="AMBIGUOUS_DATA",
                    reason=current_cand.ambiguity_reason,
                    attempted_repairs=repairs_attempted,
                )

            # Repair attempt
            self.console.print(f"        [cyan]↺ Attempting LLM self-repair ({attempt}/{MAX_SELF_REPAIR_RETRIES}) for formatting errors...[/cyan]")
            repairs_attempted.append(f"Attempt {attempt} errors: {'; '.join(errors)}")
            try:
                current_cand = repair_patient_candidate(
                    candidate=current_cand,
                    raw_row=raw_dict,
                    validation_errors=errors,
                    attempt_num=attempt,
                )
            except Exception as e:
                repairs_attempted.append(f"Repair attempt {attempt} failed: {e}")
                break

        return None, ReviewItem(
            row_index=row_line_no,
            raw_data=raw_dict,
            category="SCHEMA_VALIDATION_ERROR",
            reason=f"Failed validation after {MAX_SELF_REPAIR_RETRIES} repair attempts: {'; '.join(errors)}",
            attempted_repairs=repairs_attempted,
        )

    def _process_appointments(
        self,
        raw_file: RawFileData,
        headers: list[str],
        indexed_rows: list[tuple[int, list[str]]],
        analysis: FileAnalysis,
    ) -> tuple[dict[str, Any], AuditReport]:
        """Extract, validate, repair, and assemble appointment category payload."""
        valid_categories: list[AppointmentCategory] = []
        valid_row_indices: list[int] = []
        review_items: list[ReviewItem] = []

        # 3. Batch extraction with Instructor
        self.console.print(f"[bold cyan][3/5][/bold cyan] [white]Extracting structured appointment categories with Instructor...[/white]")
        batch_size = 12
        candidates: list[AppointmentCategoryCandidate] = []
        total_batches = (len(indexed_rows) + batch_size - 1) // batch_size if indexed_rows else 1

        for b_idx in range(0, len(indexed_rows), batch_size):
            batch = indexed_rows[b_idx : b_idx + batch_size]
            cur_b_num = (b_idx // batch_size) + 1
            self.console.print(f"      [dim]• Batch {cur_b_num}/{total_batches}: Parsing rows #{batch[0][0]} to #{batch[-1][0]}...[/dim]")
            batch_candidates = extract_appointment_batch(headers, batch)
            candidates.extend(batch_candidates)

        cand_map: dict[int, AppointmentCategoryCandidate] = {}
        if len(candidates) == len(indexed_rows):
            for (line_no, _), cand in zip(indexed_rows, candidates):
                cand.row_index = line_no
                cand_map[line_no] = cand
        else:
            for cand in candidates:
                cand_map[cand.row_index] = cand

        # 4. Deterministic validation, rules engine, and self-repair
        self.console.print(f"[bold cyan][4/5][/bold cyan] [white]Applying deterministic rules, validation & self-repair...[/white]")
        for row_line_no, row_cells in indexed_rows:
            raw_dict = {
                headers[j] if j < len(headers) else f"col_{j}": row_cells[j]
                if j < len(row_cells)
                else ""
                for j in range(max(len(headers), len(row_cells)))
            }

            cand = cand_map.get(
                row_line_no,
                AppointmentCategoryCandidate(
                    row_index=row_line_no,
                    is_ambiguous=True,
                    ambiguity_reason="Extraction failed for row",
                ),
            )

            display_name = cand.name or cand.external_code or f"Row #{row_line_no}"

            if cand.is_ambiguous and cand.ambiguity_reason:
                self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]AMBIGUOUS_DATA -> {cand.ambiguity_reason}[/dim]")
                review_items.append(
                    ReviewItem(
                        row_index=row_line_no,
                        raw_data=raw_dict,
                        category="AMBIGUOUS_DATA",
                        reason=cand.ambiguity_reason,
                    )
                )
                continue

            missing_appt_fields: list[str] = []
            if not cand.external_code:
                missing_appt_fields.append("external_code")
            if not cand.name:
                missing_appt_fields.append("name")
            if cand.duration_minutes is None:
                missing_appt_fields.append("duration_minutes")
            if cand.online_bookable is None:
                missing_appt_fields.append("online_bookable")

            if missing_appt_fields:
                self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]MISSING_REQUIRED_FIELDS -> {', '.join(missing_appt_fields)}[/dim]")
                review_items.append(
                    ReviewItem(
                        row_index=row_line_no,
                        raw_data=raw_dict,
                        category="MISSING_REQUIRED_FIELDS",
                        reason=f"Missing required fields: {', '.join(missing_appt_fields)}",
                    )
                )
                continue

            category_obj, review_item = self._validate_and_repair_appointment(
                cand, raw_dict, row_line_no
            )

            if category_obj is not None:
                is_unique, col_reason = self.uniqueness_tracker.check_and_record_external_code(
                    category_obj.external_code
                )
                if not is_unique:
                    self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]DUPLICATE_KEY -> external_code '{category_obj.external_code}' already exists[/dim]")
                    review_items.append(
                        ReviewItem(
                            row_index=row_line_no,
                            raw_data=raw_dict,
                            category="DUPLICATE_KEY",
                            reason=col_reason or "Duplicate external_code in payload",
                        )
                    )
                else:
                    self.console.print(f"      [green]✓ Row #{row_line_no} ({display_name}):[/green] [dim]VALID -> {category_obj.external_code}: {category_obj.duration_minutes}min ({category_obj.color})[/dim]")
                    valid_categories.append(category_obj)
                    valid_row_indices.append(row_line_no)
            elif review_item is not None:
                self.console.print(f"      [yellow]⚠ Row #{row_line_no} ({display_name}):[/yellow] [dim]{review_item.category} -> {review_item.reason}[/dim]")
                review_items.append(review_item)

        if valid_categories:
            payload = AppointmentCategoryPayload(appointment_categories=valid_categories)
            payload_dict = payload.model_dump(exclude_none=True)
        else:
            payload_dict = {"appointment_categories": []}

        row_status = self._build_row_status(valid_row_indices, review_items)

        audit_report = AuditReport(
            file_name=raw_file.file_path.name,
            detected_entity="appointment_categories",
            total_input_rows=len(indexed_rows),
            valid_records_count=len(valid_categories),
            review_queue_count=len(review_items),
            error_count=0,
            unmapped_columns=analysis.unmapped_columns,
            is_accounted_for=(len(indexed_rows) == len(valid_categories) + len(review_items)),
            review_items=review_items,
            row_status=row_status,
        )

        return payload_dict, audit_report

    def _validate_and_repair_appointment(
        self,
        candidate: AppointmentCategoryCandidate,
        raw_dict: dict[str, Any],
        row_line_no: int,
    ) -> tuple[Optional[AppointmentCategory], Optional[ReviewItem]]:
        """Validate appointment category candidate with bounded self-repair."""
        current_cand = candidate
        repairs_attempted: list[str] = []

        for attempt in range(1, MAX_SELF_REPAIR_RETRIES + 1):
            errors = []
            category_obj = None

            try:
                cand_data = current_cand.model_dump(
                    exclude={"row_index", "is_ambiguous", "ambiguity_reason"}
                )
                cleaned = {k: v for k, v in cand_data.items() if v is not None}
                category_obj = AppointmentCategory(**cleaned)
            except ValidationError as ve:
                for err in ve.errors():
                    field_name = ".".join(str(loc) for loc in err["loc"])
                    errors.append(f"Field '{field_name}': {err['msg']}")
            except Exception as ex:
                errors.append(f"Schema error: {ex}")

            if not errors and category_obj is not None:
                if repairs_attempted:
                    self.console.print(f"        [bold green]↳ Self-repair succeeded on attempt #{attempt}![/bold green]")
                return category_obj, None

            if current_cand.is_ambiguous and current_cand.ambiguity_reason:
                return None, ReviewItem(
                    row_index=row_line_no,
                    raw_data=raw_dict,
                    category="AMBIGUOUS_DATA",
                    reason=current_cand.ambiguity_reason,
                    attempted_repairs=repairs_attempted,
                )

            self.console.print(f"        [cyan]↺ Attempting LLM self-repair ({attempt}/{MAX_SELF_REPAIR_RETRIES}) for category formatting...[/cyan]")
            repairs_attempted.append(f"Attempt {attempt} errors: {'; '.join(errors)}")
            try:
                current_cand = repair_appointment_candidate(
                    candidate=current_cand,
                    raw_row=raw_dict,
                    validation_errors=errors,
                    attempt_num=attempt,
                )
            except Exception as e:
                repairs_attempted.append(f"Repair attempt {attempt} failed: {e}")
                break

        return None, ReviewItem(
            row_index=row_line_no,
            raw_data=raw_dict,
            category="SCHEMA_VALIDATION_ERROR",
            reason=f"Failed validation after {MAX_SELF_REPAIR_RETRIES} repair attempts: {'; '.join(errors)}",
            attempted_repairs=repairs_attempted,
        )
