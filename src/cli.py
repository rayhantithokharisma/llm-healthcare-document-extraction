"""Command-line interface for the ClinicOS Data Import Agent."""
from __future__ import annotations

import sys
import json
from pathlib import Path
from typing import Optional
import typer
from rich.console import Console
from rich.table import Table
from rich.panel import Panel

from src.pipeline import ImportPipeline
from src.config import WORKSPACE_ROOT

app = typer.Typer(
    help="ClinicOS LLM-powered Data Import Agent CLI",
    add_completion=False,
)
console = Console()


@app.command(name="import-file")
def import_file_cmd(
    file_path: Path = typer.Argument(
        ...,
        help="Path to the input CSV or Excel file to process",
        exists=True,
        file_okay=True,
        dir_okay=False,
        readable=True,
    ),
    output_dir: Path = typer.Option(
        Path("outputs"),
        "--output-dir",
        "-o",
        help="Directory where output payload and audit JSON files will be saved",
    ),
) -> None:
    """Ingest, transform, validate, and convert a raw spreadsheet into a ClinicOS schema-compliant JSON payload."""
    console.print(f"[bold cyan]ClinicOS Import Agent[/bold cyan] processing: [yellow]{file_path}[/yellow]...")

    pipeline = ImportPipeline(output_dir=output_dir)

    try:
        payload, audit = pipeline.process_file(file_path)
    except Exception as e:
        console.print(f"[bold red]Pipeline Error:[/bold red] {e}")
        sys.exit(1)

    # Print summary results table
    table = Table(title=f"Import Summary: {audit.file_name}", show_header=True, header_style="bold magenta")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Detected Entity", str(audit.detected_entity))
    table.add_row("Total Data Rows", str(audit.total_input_rows))
    table.add_row("Valid Records in Payload", str(audit.valid_records_count))
    table.add_row("Flagged for Review", str(audit.review_queue_count))
    table.add_row("Hard Errors", str(audit.error_count))
    table.add_row(
        "100% Accounting Check",
        "[bold green]PASSED[/bold green]" if audit.is_accounted_for else "[bold red]FAILED[/bold red]",
    )
    table.add_row(
        "Unmapped Source Columns",
        ", ".join(audit.unmapped_columns) if audit.unmapped_columns else "None",
    )

    console.print(table)

    if audit.review_items:
        review_table = Table(
            title=f"Review Queue ({len(audit.review_items)} records require attention)",
            show_header=True,
            header_style="bold yellow",
        )
        review_table.add_column("Row #", style="dim", width=8)
        review_table.add_column("Category", style="cyan", width=22)
        review_table.add_column("Reason", style="white")

        for item in audit.review_items:
            review_table.add_row(
                str(item.row_index),
                item.category,
                item.reason,
            )
        console.print(review_table)

    console.print(
        Panel(
            f"[bold green]Output Payload saved to:[/bold green]   {output_dir / (file_path.stem + '.payload.json')}\n"
            f"[bold green]Audit Report saved to:[/bold green]     {output_dir / (file_path.stem + '.audit.json')}\n"
            f"[bold green]Row Status CSV saved to:[/bold green]   {output_dir / (file_path.stem + '.row_status.csv')}",
            title="Artifacts Generated",
        )
    )


@app.command(name="eval")
def eval_cmd(
    fixtures_dir: Path = typer.Option(
        Path("assignment-brief/fixtures"),
        "--fixtures-dir",
        "-f",
        help="Path to fixture directory",
    ),
    custom_dir: Path = typer.Option(
        Path("tests/custom_fixtures"),
        "--custom-dir",
        "-c",
        help="Path to custom test fixtures directory",
    ),
    output_dir: Path = typer.Option(
        Path("outputs/eval"),
        "--output-dir",
        "-o",
        help="Path to store evaluation results",
    ),
    filter_pattern: Optional[str] = typer.Option(
        None,
        "--filter",
        "-k",
        help="Filter fixtures matching substring or filename (e.g. 'medical_inventory', 'multilingual')",
    ),
) -> None:
    """Run evaluation harness across all standard and custom fixtures and generate metrics."""
    from src.eval.harness import run_evaluation_suite

    console.print("[bold cyan]Running ClinicOS Import Agent Evaluation Harness...[/bold cyan]")
    run_evaluation_suite(
        fixtures_dir=fixtures_dir,
        custom_dir=custom_dir,
        output_dir=output_dir,
        filter_pattern=filter_pattern,
        console=console,
    )



if __name__ == "__main__":
    app()
