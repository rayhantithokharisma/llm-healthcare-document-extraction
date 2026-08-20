"""Unit tests for the raw file loader and delimiter/encoding detection."""
from pathlib import Path
from src.ingest.loader import load_raw_file, detect_encoding, detect_csv_delimiter
from src.config import WORKSPACE_ROOT


def test_load_patient_csv():
    csv_path = WORKSPACE_ROOT / "assignment-brief" / "fixtures" / "beispiel_patientenstamm.csv"
    assert csv_path.exists()

    raw_data = load_raw_file(csv_path)
    assert raw_data.file_type == "csv"
    assert raw_data.delimiter == ";"
    assert len(raw_data.raw_rows) > 0
    # First row should be headers
    assert "PatNr" in raw_data.raw_rows[0] or "Anrede" in raw_data.raw_rows[0]


def test_load_terminarten_excel():
    xlsx_path = WORKSPACE_ROOT / "assignment-brief" / "fixtures" / "beispiel_terminarten.xlsx"
    assert xlsx_path.exists()

    raw_data = load_raw_file(xlsx_path)
    assert raw_data.file_type == "excel"
    assert len(raw_data.raw_rows) > 0
    assert raw_data.sheet_name == "Terminarten"


def test_delimiter_sniffer():
    sample_semicolon = "Col1;Col2;Col3\nVal1;Val2;Val3\n"
    assert detect_csv_delimiter(sample_semicolon) == ";"

    sample_comma = "Col1,Col2,Col3\nVal1,Val2,Val3\n"
    assert detect_csv_delimiter(sample_comma) == ","

    sample_tab = "Col1\tCol2\tCol3\nVal1\tVal2\tVal3\n"
    assert detect_csv_delimiter(sample_tab) == "\t"


def test_load_image_scan():
    img_path = WORKSPACE_ROOT / "assignment-brief" / "fixtures" / "beispiel_patientenliste_scan.jpg"
    assert img_path.exists()

    raw_data = load_raw_file(img_path)
    assert raw_data.file_type == "image"
    assert len(raw_data.raw_rows) >= 7
    # Header check
    headers = " ".join(raw_data.raw_rows[0])
    assert "Name" in headers or "Nr" in headers or "geb" in headers

