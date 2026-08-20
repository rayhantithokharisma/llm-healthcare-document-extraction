import pandas as pd
import json
from pathlib import Path
import openpyxl

# 1. Define messy practice patient export data
rows = [
    # Row 1: Preamble metadata banner
    ["MVZ Nordost Praxissoftware 8.4 - Quartalsexport", "", "", "", "", "", "", ""],
    # Row 2: Metadata timestamp
    ["Exportiert am: 15.08.2026", "", "", "", "", "", "", ""],
    # Row 3: Table Headers
    [
        "Patientenname",
        "Geb-Datum",
        "Geschlecht",
        "Strasse_Hausnr",
        "PLZ_Ort",
        "eMail",
        "Telefon",
        "Hausarzt",
    ],
    # Row 4: Valid compound German patient
    [
        "Lukas Schmidt",
        "12.04.1988",
        "männlich",
        "Kastanienallee 42",
        "10435 Berlin",
        "lukas.schmidt@berlin-online.de",
        "030/1234567",
        "Dr. Hartmann",
    ],
    # Row 5: Valid with reversed name 'Nachname, Vorname' and compound address
    [
        "Fischer, Julia",
        "28.09.1993",
        "w",
        "Hauptstr. 15a",
        "50667 Köln",
        "julia.fischer93@gmx.de",
        "0221 998877",
        "Prof. Wolf",
    ],
    # Row 6: Edge case - missing email
    [
        "Max Mustermann",
        "05.10.1972",
        "Herr",
        "Goethestr. 7",
        "60313 Frankfurt",
        "",
        "069 554433",
        "Dr. Berger",
    ],
    # Row 7: Valid private patient
    [
        "Helena Weber",
        "01.03.1965",
        "Frau",
        "Schillerplatz 3",
        "80336 München",
        "h.weber65@web.de",
        "+49 89 776655",
        "Miriam Fuchs",
    ],
    # Row 8: Footer summary
    ["Gesamt: 4 Patienten exportiert", "", "", "", "", "", "", ""],
]

output_dir = Path("tests/custom_fixtures")
output_dir.mkdir(parents=True, exist_ok=True)
excel_filename = output_dir / "messy_patients.xlsx"

# 2. Write raw rows into Excel workbook
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Patienten_Export"

for r in rows:
    ws.append(r)

wb.save(excel_filename)

# 3. Create JSON representation of data rows (rows 4 to 7) for display
headers = rows[2]
data_rows = [dict(zip(headers, r)) for r in rows[3:7]]
json_list = data_rows
json_string = json.dumps(data_rows, ensure_ascii=False, indent=2)

print("=== Python List of Dicts ===")
print(json_list)

print("\n=== Formatted JSON String ===")
print(json_string)

print(f"\nSuccessfully saved Excel workbook to '{excel_filename}'.")
