"""Universal raw file loader supporting CSV and Excel files with encoding and delimiter autodetection."""
from __future__ import annotations

import csv
import io
import base64
import json
import re
from pathlib import Path
from typing import Optional
from dataclasses import dataclass
from charset_normalizer import from_bytes
import openpyxl



@dataclass
class RawFileData:
    """Standardized representation of raw ingested spreadsheet data."""

    file_path: Path
    file_type: str
    encoding: str
    delimiter: Optional[str]
    raw_rows: list[list[str]]
    row_line_numbers: list[int]
    sheet_name: Optional[str] = None


def detect_encoding(file_path: Path) -> str:
    """Detect text encoding using charset-normalizer with fallback to utf-8/latin1."""
    with open(file_path, "rb") as f:
        raw_bytes = f.read(65536)  # sample first 64KB

    results = from_bytes(raw_bytes)
    best_match = results.best()
    if best_match and best_match.encoding:
        # Normalize common aliases
        enc = best_match.encoding.lower()
        if enc in ("windows-1252", "cp1252", "iso-8859-1", "latin_1", "latin1"):
            return "latin1"
        return best_match.encoding

    # Fallback heuristic: try utf-8, else latin1
    try:
        raw_bytes.decode("utf-8")
        return "utf-8"
    except UnicodeDecodeError:
        return "latin1"


def detect_csv_delimiter(sample_text: str) -> str:
    """Detect CSV delimiter using csv.Sniffer with candidate count fallback."""
    candidate_delims = [";", ",", "\t", "|"]
    try:
        sniffer = csv.Sniffer()
        dialect = sniffer.sniff(sample_text, delimiters=";,\t|")
        return dialect.delimiter
    except Exception:
        # Count candidate occurrences in the first 5 non-empty lines
        lines = [line.strip() for line in sample_text.splitlines() if line.strip()][:5]
        if not lines:
            return ","
        counts = {delim: sum(line.count(delim) for line in lines) for delim in candidate_delims}
        best_delim = max(counts, key=counts.get)
        return best_delim if counts[best_delim] > 0 else ","


def load_csv(file_path: Path) -> RawFileData:
    """Load a CSV file with automatic encoding and delimiter detection."""
    encoding = detect_encoding(file_path)

    with open(file_path, "rb") as f:
        raw_bytes = f.read()

    text = raw_bytes.decode(encoding, errors="replace")
    delimiter = detect_csv_delimiter(text[:4096])

    reader = csv.reader(io.StringIO(text), delimiter=delimiter)
    raw_rows: list[list[str]] = []
    row_line_numbers: list[int] = []

    for line_num, row in enumerate(reader, start=1):
        # Keep the row string items trimmed of leading/trailing space around cells
        cleaned_cells = [str(c).strip() if c is not None else "" for c in row]
        raw_rows.append(cleaned_cells)
        row_line_numbers.append(line_num)

    return RawFileData(
        file_path=file_path,
        file_type="csv",
        encoding=encoding,
        delimiter=delimiter,
        raw_rows=raw_rows,
        row_line_numbers=row_line_numbers,
    )


def load_excel(file_path: Path) -> RawFileData:
    """Load an Excel (.xlsx / .xls) file using openpyxl, finding the first non-empty sheet."""
    wb = openpyxl.load_workbook(file_path, data_only=True)
    active_sheet = None
    sheet_name = None

    # Find first sheet with data
    for name in wb.sheetnames:
        sheet = wb[name]
        if sheet.max_row and sheet.max_row > 0:
            active_sheet = sheet
            sheet_name = name
            break

    if active_sheet is None:
        active_sheet = wb.active
        sheet_name = active_sheet.title if active_sheet else "Sheet1"

    raw_rows: list[list[str]] = []
    row_line_numbers: list[int] = []

    for row_idx, row in enumerate(active_sheet.iter_rows(values_only=True), start=1):
        cleaned_cells = []
        for cell in row:
            if cell is None:
                cleaned_cells.append("")
            elif hasattr(cell, "strftime"):
                # Handle datetime / date objects from Excel
                cleaned_cells.append(cell.strftime("%d.%m.%Y"))
            else:
                cleaned_cells.append(str(cell).strip())
        raw_rows.append(cleaned_cells)
        row_line_numbers.append(row_idx)

    return RawFileData(
        file_path=file_path,
        file_type="excel",
        encoding="utf-8",
        delimiter=None,
        raw_rows=raw_rows,
        row_line_numbers=row_line_numbers,
        sheet_name=sheet_name,
    )


def crop_table_with_deepdoctection(
    file_path: Path,
    output_dir: Optional[Path | str] = None,
) -> tuple[str, Optional[tuple[int, int, int, int]]]:
    """
    Detect and crop table region using deepdoctection or Pillow bounding box analysis.
    Optionally saves the cropped table JPEG to output_dir for visual inspection.
    Returns (base64_jpeg_string, bbox_tuple).
    """
    from PIL import Image

    orig_image = Image.open(file_path).convert("RGB")
    width, height = orig_image.size
    table_bbox = None

    # 1. Attempt deepdoctection layout detection
    try:
        import deepdoctection as dd

        analyzer = dd.get_dd_analyzer(
            reset_config=True,
            language="deu",
            tesseract_available=False,
            device="cpu",
        )
        df = analyzer.analyze(path=str(file_path))
        doc = next(iter(df), None)
        if doc and doc.tables:
            first_table = doc.tables[0]
            if hasattr(first_table, "box") and first_table.box:
                # [ulx, uly, lrx, lry]
                ulx, uly, lrx, lry = first_table.box
                pad = 12
                x1 = max(0, int(ulx) - pad)
                y1 = max(0, int(uly) - pad)
                x2 = min(width, int(lrx) + pad)
                y2 = min(height, int(lry) + pad)
                table_bbox = (x1, y1, x2, y2)
    except Exception:
        # Deepdoctection model weights or local pipeline fallback
        pass

    # 2. Fallback: Trim outer excess margins if no deepdoctection box was resolved
    if table_bbox:
        cropped_img = orig_image.crop(table_bbox)
    else:
        # Standard margin crop: retain 98% centered bounding area
        pad_x = int(width * 0.01)
        pad_y = int(height * 0.01)
        cropped_img = orig_image.crop((pad_x, pad_y, width - pad_x, height - pad_y))

    # Save cropped image artifact to output directory if specified
    if output_dir:
        out_p = Path(output_dir).resolve()
        out_p.mkdir(parents=True, exist_ok=True)
        crop_save_path = out_p / f"{file_path.stem}_cropped_table.jpg"
        try:
            cropped_img.save(crop_save_path, format="JPEG", quality=95)
        except Exception:
            pass

    # 3. Base64 encode cropped JPEG
    buf = io.BytesIO()
    cropped_img.save(buf, format="JPEG", quality=95)
    b64_str = base64.b64encode(buf.getvalue()).decode("utf-8")

    return b64_str, table_bbox


def load_image(
    file_path: Path,
    output_dir: Optional[Path | str] = None,
    vision_model: Optional[str] = None,
) -> RawFileData:
    """
    Load a scanned document or spreadsheet image (JPG, PNG) using deepdoctection table cropping
    and an open-weight Vision-Language Model (Qwen2.5-VL) to extract raw tabular rows.
    """
    import base64
    import json
    import re
    from openai import OpenAI
    from src.config import (
        OPENROUTER_API_KEY,
        OPENROUTER_BASE_URL,
        VISION_MODEL,
    )

    model = vision_model or VISION_MODEL

    if not OPENROUTER_API_KEY:
        raise ValueError(
            "OPEN_ROUTER_API_KEY is not set. A vision-capable API key is required to transcribe image scans."
        )

    # 1. Crop table region using deepdoctection / Pillow and persist cropped image
    b64_image, bbox = crop_table_with_deepdoctection(file_path, output_dir=output_dir)


    # 2. Transcribe table via VLM
    client = OpenAI(
        base_url=OPENROUTER_BASE_URL,
        api_key=OPENROUTER_API_KEY,
        max_retries=3,
        timeout=90.0,
    )

    system_prompt = (
        "You are an expert medical document OCR and tabular transcription model.\n"
        "Transcribe the printed table in the provided image into a clean 2D JSON list of strings (list[list[str]]).\n"
        "Rules:\n"
        "1. The first list MUST contain the column header names exactly as printed.\n"
        "2. Subsequent lists contain the data rows in order.\n"
        "3. Preserve all German characters and umlauts (ä, ö, ü, ß), numbers, dates, and special characters.\n"
        "4. If a cell is blank or marked with '-', transcribe as '-' or empty string.\n"
        "5. Return ONLY a valid JSON 2D array, e.g. [[\"Col1\", \"Col2\"], [\"Val1\", \"Val2\"]]. Do not include commentary."
    )

    user_prompt = "Transcribe all rows and columns from this scanned medical table into a JSON 2D list of strings."

    response = client.chat.completions.create(
        model=model,
        messages=[
            {"role": "system", "content": system_prompt},
            {
                "role": "user",
                "content": [
                    {"type": "text", "text": user_prompt},
                    {
                        "type": "image_url",
                        "image_url": {"url": f"data:image/jpeg;base64,{b64_image}"},
                    },
                ],
            },
        ],
        temperature=0.0,
        max_tokens=4096,
    )

    raw_text = response.choices[0].message.content or ""

    # 3. Parse JSON 2D array
    raw_rows: list[list[str]] = []
    try:
        # Strip potential markdown fences ```json ... ```
        clean_json = re.sub(r"^```(?:json)?\s*", "", raw_text.strip(), flags=re.MULTILINE)
        clean_json = re.sub(r"\s*```$", "", clean_json.strip(), flags=re.MULTILINE)
        parsed = json.loads(clean_json)
        if isinstance(parsed, list):
            for row in parsed:
                if isinstance(row, list):
                    raw_rows.append([str(c).strip() if c is not None else "" for c in row])
                elif isinstance(row, dict):
                    raw_rows.append([str(v).strip() if v is not None else "" for v in row.values()])
    except Exception as e:
        raise ValueError(f"Failed to parse 2D table JSON from VLM response: {e}\nRaw Output: {raw_text}")

    if not raw_rows:
        raise ValueError(f"VLM returned no tabular rows from image {file_path.name}")

    row_line_numbers = list(range(1, len(raw_rows) + 1))

    return RawFileData(
        file_path=file_path,
        file_type="image",
        encoding="utf-8",
        delimiter=None,
        raw_rows=raw_rows,
        row_line_numbers=row_line_numbers,
        sheet_name="VisionScan",
    )


def load_raw_file(
    file_path: Path | str,
    output_dir: Optional[Path | str] = None,
) -> RawFileData:
    """Universal loader entrypoint for CSV, Excel, and Image files."""
    path = Path(file_path).resolve()
    if not path.exists():
        raise FileNotFoundError(f"Input file not found at: {path}")

    suffix = path.suffix.lower()
    if suffix in (".xlsx", ".xlsm", ".xltx", ".xltm"):
        return load_excel(path)
    elif suffix in (".csv", ".tsv", ".txt"):
        return load_csv(path)
    elif suffix in (".jpg", ".jpeg", ".png", ".webp", ".bmp", ".tiff"):
        return load_image(path, output_dir=output_dir)
    else:
        # Try CSV by default
        try:
            return load_csv(path)
        except Exception:
            return load_excel(path)


