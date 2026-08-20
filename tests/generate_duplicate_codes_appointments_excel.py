import pandas as pd
import json
from pathlib import Path

# 1. Define appointment categories with key collision edge cases (Rule 5: Unique external_code)
data = {
    "Code": ["CHECKUP", "checkup", "IMP", "IMP ", "SONO"],
    "Kategorie_Name": [
        "Gesundheits-Checkup Standard",
        "Checkup Nachbesprechung",  # Case-insensitive collision with CHECKUP
        "Grippeimpfung",
        "COVID-19 Auffrischungsimpfung",  # Trailing space duplicate with IMP
        "Ultraschall Abdomen",
    ],
    "Dauer": ["30 min", "15", "10", "10 min", "25 min"],
    "Farbe_Hex": ["#4A90D9", "#50E3C2", "#F5A623", "#F5A623", "#9013FE"],
    "Online": ["ja", "ja", "ja", "ja", "nein"],
    "Hinweis": ["Nüchtern kommen", "Nur Befunde", "Impfpass mitbringen", "Impfpass mitbringen", "Viel trinken"],
}

df = pd.DataFrame(data)

# 2. Convert DataFrame to JSON representations
json_list = df.to_dict(orient="records")
json_string = df.to_json(orient="records", indent=2)

# 3. Save to tests/custom_fixtures/duplicate_codes_appointments.xlsx
output_dir = Path("tests/custom_fixtures")
output_dir.mkdir(parents=True, exist_ok=True)
excel_filename = output_dir / "duplicate_codes_appointments.xlsx"
df.to_excel(excel_filename, index=False)

print("=== Python List of Dicts ===")
print(json_list)

print("\n=== Formatted JSON String ===")
print(json_string)

print(f"\nSuccessfully saved Excel file to '{excel_filename}'.")
