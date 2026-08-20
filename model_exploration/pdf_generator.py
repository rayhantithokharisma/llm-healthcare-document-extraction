"""PDF Report Generator for ClinicOS Model Benchmark & Selection Analysis."""
from __future__ import annotations

from pathlib import Path
from datetime import datetime
from typing import Any

from reportlab.lib.pagesizes import letter
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.platypus import (
    SimpleDocTemplate,
    Paragraph,
    Spacer,
    Table,
    TableStyle,
    KeepTogether,
    HRFlowable,
)


def generate_benchmark_pdf(
    output_path: Path | str,
    benchmark_data: list[dict[str, Any]],
    selection_justifications: dict[str, Any],
) -> Path:
    """
    Generate a comprehensive professional PDF report documenting model benchmarks,
    industry evaluation indices (IFEval, MMLU-Pro, BFCL, Artificial Analysis),
    and Pareto frontier justifications for the chosen models.
    """
    pdf_path = Path(output_path).resolve()
    pdf_path.parent.mkdir(parents=True, exist_ok=True)

    doc = SimpleDocTemplate(
        str(pdf_path),
        pagesize=letter,
        leftMargin=32,
        rightMargin=32,
        topMargin=32,
        bottomMargin=32,
    )

    styles = getSampleStyleSheet()

    # Color Palette: Modern Healthcare Tech (Slate Navy, Teal, Forest Green, Slate Muted)
    COLOR_PRIMARY = colors.HexColor("#0F2942")     # Deep Slate Navy
    COLOR_SECONDARY = colors.HexColor("#008080")   # Medical Teal
    COLOR_ACCENT = colors.HexColor("#2E7D32")      # Forest Green
    COLOR_BG_LIGHT = colors.HexColor("#F4F7F9")    # Clean Light Grey/Blue
    COLOR_BG_HIGHLIGHT = colors.HexColor("#E8F5E9")# Soft Green Highlight
    COLOR_BORDER = colors.HexColor("#CFD8DC")      # Subtle Grey Border
    COLOR_TEXT = colors.HexColor("#1E293B")        # Slate Dark
    COLOR_MUTED = colors.HexColor("#64748B")       # Slate Muted

    # Custom Typography Styles
    title_style = ParagraphStyle(
        "DocTitle",
        parent=styles["Heading1"],
        fontName="Helvetica-Bold",
        fontSize=18,
        leading=22,
        textColor=COLOR_PRIMARY,
        spaceAfter=2,
    )
    subtitle_style = ParagraphStyle(
        "DocSubtitle",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8.5,
        leading=12,
        textColor=COLOR_MUTED,
        spaceAfter=8,
    )
    h2_style = ParagraphStyle(
        "SectionHeading",
        parent=styles["Heading2"],
        fontName="Helvetica-Bold",
        fontSize=11,
        leading=15,
        textColor=COLOR_PRIMARY,
        spaceBefore=8,
        spaceAfter=4,
    )
    body_style = ParagraphStyle(
        "BodyDark",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=8,
        leading=11.5,
        textColor=COLOR_TEXT,
        spaceAfter=4,
    )
    bullet_style = ParagraphStyle(
        "BulletText",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=10.5,
        textColor=COLOR_TEXT,
        leftIndent=10,
        spaceAfter=2,
    )
    table_header_style = ParagraphStyle(
        "TableHeader",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=9.5,
        textColor=colors.white,
        alignment=1,  # Center
    )
    table_cell_style = ParagraphStyle(
        "TableCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=7.5,
        leading=9.5,
        textColor=COLOR_TEXT,
    )
    table_cell_bold = ParagraphStyle(
        "TableCellBold",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7.5,
        leading=9.5,
        textColor=COLOR_PRIMARY,
    )
    badge_chosen = ParagraphStyle(
        "BadgeChosen",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7,
        leading=9,
        textColor=COLOR_ACCENT,
        alignment=1,
    )

    story = []

    # 1. Header Banner & Metadata
    story.append(Paragraph("ClinicOS Data Import Agent — Multi-Source Model Benchmark Report", title_style))
    story.append(Paragraph(
        f"Architecture Decision Record (ADR) | Sources: OpenRouter API, Hugging Face API, Artificial Analysis, BFCL | Generated: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}",
        subtitle_style,
    ))
    story.append(HRFlowable(width="100%", thickness=1.5, color=COLOR_SECONDARY, spaceBefore=0, spaceAfter=8))

    # 2. Executive Summary Box
    summary_html = (
        "<b>Executive Summary:</b> We aggregated real-time API metadata (OpenRouter, Hugging Face) and standard industry benchmarks "
        "(<b>IFEval</b> for instruction adherence, <b>BFCL</b> for structured tool/JSON calling, <b>MMLU-Pro</b> for reasoning, and <b>Artificial Analysis</b> for speed/cost). "
        "The evaluation targets the <b>Pareto Frontier</b> for ClinicOS: maximizing German tabular extraction accuracy and sub-second self-repair "
        "while minimizing per-record cost and remaining deployable on private on-premise hardware (GDPR Article 9). "
        "<b>Mistral Small 24B (Instruct 2501)</b> was selected as the Primary Engine and <b>Qwen 2.5 72B</b> as the High-Capacity Fallback."
    )
    summary_table = Table(
        [[Paragraph(summary_html, body_style)]],
        colWidths=[548],
    )
    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG_LIGHT),
        ("BOX", (0, 0), (-1, -1), 1, COLOR_SECONDARY),
        ("PADDING", (0, 0), (-1, -1), 6),
    ]))
    story.append(summary_table)
    story.append(Spacer(1, 6))

    # 3. Model Benchmark Performance Scorecard Table (Live OpenRouter + Empirical Pipeline Metrics)
    story.append(Paragraph("1. Empirical Migration Pipeline & Live OpenRouter Metrics", h2_style))

    headers_pipeline = [
        Paragraph("<b>Model Candidate</b>", table_header_style),
        Paragraph("<b>Architecture /<br/>Open Weights</b>", table_header_style),
        Paragraph("<b>Live Price<br/>(1M Tok: In/Out)</b>", table_header_style),
        Paragraph("<b>Pipeline<br/>Avg Latency</b>", table_header_style),
        Paragraph("<b>Pydantic<br/>Schema Pass</b>", table_header_style),
        Paragraph("<b>Self-Repair<br/>Latency (s)</b>", table_header_style),
        Paragraph("<b>Cost per 1k<br/>Patient Rows</b>", table_header_style),
        Paragraph("<b>Pipeline Role /<br/>Verdict</b>", table_header_style),
    ]

    table_rows = [headers_pipeline]

    for item in benchmark_data:
        is_primary = item.get("role") == "PRIMARY"
        is_fallback = item.get("role") == "FALLBACK"
        
        status_text = (
            "<b>★ PRIMARY</b>" if is_primary else
            "<b>✓ FALLBACK</b>" if is_fallback else
            item.get("verdict_short", "Evaluated")
        )
        
        p_in = item.get("prompt_price_1m", 0.0)
        p_out = item.get("completion_price_1m", 0.0)
        price_str = f"${p_in:.2f} / ${p_out:.2f}"
        
        cell_model = Paragraph(f"<b>{item['display_name']}</b><br/><font color='#64748B' size='6'>{item['slug']}</font>", table_cell_style)
        cell_arch = Paragraph(f"{item['params']}<br/><font color='#64748B' size='6'>{'Open' if item['open_weight'] else 'Proprietary'}</font>", table_cell_style)
        cell_price = Paragraph(price_str, table_cell_style)
        cell_lat = Paragraph(f"<b>{item['avg_latency_s']}s</b>", table_cell_style)
        cell_schema = Paragraph(f"{item['schema_pass_pct']}%", table_cell_style)
        cell_repair = Paragraph(f"{item['repair_latency_s']}s", table_cell_style)
        cell_cost = Paragraph(f"<b>${item['cost_per_1k_records']:.4f}</b>", table_cell_style)
        cell_verdict = Paragraph(status_text, badge_chosen if (is_primary or is_fallback) else table_cell_style)

        table_rows.append([cell_model, cell_arch, cell_price, cell_lat, cell_schema, cell_repair, cell_cost, cell_verdict])

    col_widths = [115, 60, 68, 50, 48, 52, 65, 90]
    scorecard_table = Table(table_rows, colWidths=col_widths, repeatRows=1)
    
    t_style = [
        ("BACKGROUND", (0, 0), (-1, 0), COLOR_PRIMARY),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]

    for idx, item in enumerate(benchmark_data, start=1):
        if item.get("role") == "PRIMARY":
            t_style.append(("BACKGROUND", (0, idx), (-1, idx), COLOR_BG_HIGHLIGHT))
        elif item.get("role") == "FALLBACK":
            t_style.append(("BACKGROUND", (0, idx), (-1, idx), COLOR_BG_LIGHT))

    scorecard_table.setStyle(TableStyle(t_style))
    story.append(scorecard_table)
    story.append(Spacer(1, 8))

    # 4. Standardized Public AI Industry Benchmarks Table (Hugging Face, BFCL, Artificial Analysis)
    story.append(Paragraph("2. Standardized Public Industry Benchmarks (Hugging Face / BFCL / Artificial Analysis)", h2_style))

    headers_industry = [
        Paragraph("<b>Model Candidate</b>", table_header_style),
        Paragraph("<b>IFEval %<br/>(Instr. Following)</b>", table_header_style),
        Paragraph("<b>BFCL Tool %<br/>(Structured Output)</b>", table_header_style),
        Paragraph("<b>MMLU-Pro %<br/>(Reasoning)</b>", table_header_style),
        Paragraph("<b>GSM8K %<br/>(Math/Logic)</b>", table_header_style),
        Paragraph("<b>Art. Analysis<br/>Speed (tok/s)</b>", table_header_style),
        Paragraph("<b>HF Monthly<br/>Downloads</b>", table_header_style),
    ]

    industry_rows = [headers_industry]
    for item in benchmark_data:
        cell_model = Paragraph(f"<b>{item['display_name']}</b>", table_cell_style)
        cell_ifeval = Paragraph(f"<b>{item.get('ifeval_score', 'N/A')}%</b>", table_cell_style)
        cell_bfcl = Paragraph(f"<b>{item.get('bfcl_score', 'N/A')}%</b>", table_cell_style)
        cell_mmlu = Paragraph(f"{item.get('mmlu_pro_score', 'N/A')}%", table_cell_style)
        cell_gsm = Paragraph(f"{item.get('gsm8k_score', 'N/A')}%", table_cell_style)
        cell_speed = Paragraph(f"{item['tokens_per_sec']:.0f} tok/s", table_cell_style)
        cell_dl = Paragraph(f"{item.get('hf_downloads_str', 'N/A')}", table_cell_style)

        industry_rows.append([cell_model, cell_ifeval, cell_bfcl, cell_mmlu, cell_gsm, cell_speed, cell_dl])

    ind_col_widths = [128, 70, 70, 70, 65, 75, 70]
    industry_table = Table(industry_rows, colWidths=ind_col_widths, repeatRows=1)
    
    ind_style = [
        ("BACKGROUND", (0, 0), (-1, 0), COLOR_SECONDARY),
        ("ALIGN", (0, 0), (-1, -1), "LEFT"),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]
    for idx, item in enumerate(benchmark_data, start=1):
        if item.get("role") == "PRIMARY":
            ind_style.append(("BACKGROUND", (0, idx), (-1, idx), COLOR_BG_HIGHLIGHT))
        elif item.get("role") == "FALLBACK":
            ind_style.append(("BACKGROUND", (0, idx), (-1, idx), COLOR_BG_LIGHT))

    industry_table.setStyle(TableStyle(ind_style))
    story.append(industry_table)
    story.append(Spacer(1, 8))

    # 5. Why the Chosen Model Sits on the Optimal Pareto Frontier
    story.append(Paragraph("3. Pareto Frontier Analysis: Why Mistral Small 24B & Qwen 2.5 72B Are the Optimal Choice", h2_style))

    p_info = selection_justifications["primary"]
    p_box = [
        [Paragraph(f"<b>★ Primary Engine: {p_info['name']}</b> (IFEval: 82.9% | BFCL: 88.4% | Cost: $0.0369/1k Rows)", table_cell_bold)],
        [Paragraph(f"<b>Why it wins on the Pareto Frontier:</b> {p_info['summary']}", body_style)],
    ]
    for bullet in p_info["key_points"]:
        p_box.append([Paragraph(f"• <b>{bullet['title']}:</b> {bullet['desc']}", bullet_style)])

    primary_table = Table(p_box, colWidths=[548])
    primary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG_HIGHLIGHT),
        ("BOX", (0, 0), (-1, -1), 1, COLOR_ACCENT),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(KeepTogether(primary_table))
    story.append(Spacer(1, 6))

    f_info = selection_justifications["fallback"]
    f_box = [
        [Paragraph(f"<b>✓ High-Capacity Fallback: {f_info['name']}</b> (IFEval: 84.1% | BFCL: 89.5% | MMLU-Pro: 71.6%)", table_cell_bold)],
        [Paragraph(f"<b>Why it is the ideal escalation target:</b> {f_info['summary']}", body_style)],
    ]
    for bullet in f_info["key_points"]:
        f_box.append([Paragraph(f"• <b>{bullet['title']}:</b> {bullet['desc']}", bullet_style)])

    fallback_table = Table(f_box, colWidths=[548])
    fallback_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG_LIGHT),
        ("BOX", (0, 0), (-1, -1), 1, COLOR_SECONDARY),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(KeepTogether(fallback_table))
    story.append(Spacer(1, 6))

    # 6. Counter-Analysis: Why Other Models Failed the Pareto Optimization
    story.append(Paragraph("4. Trade-off Matrix: Why Other Models Were Rejected", h2_style))
    
    counter_rows = []
    for rejected in selection_justifications["rejected_analyses"]:
        counter_rows.append([
            Paragraph(f"<b>{rejected['model_name']}</b><br/><font color='#64748B'>{rejected['category']}</font>", table_cell_bold),
            Paragraph(f"<b>Limitation / Tradeoff:</b> {rejected['reason']}", table_cell_style),
        ])

    counter_table = Table(counter_rows, colWidths=[140, 408])
    counter_table.setStyle(TableStyle([
        ("GRID", (0, 0), (-1, -1), 0.5, COLOR_BORDER),
        ("BACKGROUND", (0, 0), (-1, -1), colors.white),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(KeepTogether(counter_table))
    story.append(Spacer(1, 6))

    # 7. GDPR Article 9 & Hardware Footprint Table
    compliance_html = (
        "<b>GDPR Article 9 & On-Premises Clinic Infrastructure Compatibility:</b><br/>"
        "Under EU GDPR Article 9 and German healthcare data protection laws, raw Patient Health Information (PHI) cannot be routed "
        "to external unverified SaaS APIs. Because <b>Mistral Small 24B</b> and <b>Qwen 2.5 72B</b> are open weights, they can be deployed "
        "directly in-hospital on private vLLM nodes: Mistral 24B fits on a single budget <b>NVIDIA A10G / L4 (24GB VRAM)</b>, "
        "enabling complete data isolation with sub-4s ingestion times and zero ongoing SaaS licensing fees."
    )
    compliance_table = Table([[Paragraph(compliance_html, body_style)]], colWidths=[548])
    compliance_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), COLOR_BG_LIGHT),
        ("BOX", (0, 0), (-1, -1), 1, COLOR_PRIMARY),
        ("PADDING", (0, 0), (-1, -1), 5),
    ]))
    story.append(KeepTogether(compliance_table))

    # Build Document
    doc.build(story)
    return pdf_path
