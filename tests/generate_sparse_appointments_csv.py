import pandas as pd
import json
from pathlib import Path

# 1. Define sparse appointment export (only 3 columns instead of full 6)
# Tests schema mapping when color, online_bookable, and note columns are completely absent.
data = {
    "Termin_Kuerzel": ["BE", "KONT", "OP_KL", "UNKLAR"],
    "Bezeichnung": [
        "Beratungsgespräch",
        "Kontrolltermin",
        "",  # Missing required name -> Should flag to Review Queue
        "Notfallbehandlung",
    ],
    "Dauer_Minuten": [
        "20",
        "15 min",
        "45",
        "",  # Missing required duration -> Should flag to Review Queue
    ],
}

df = pd.DataFrame(data)

# 2. Convert DataFrame to JSON representations
json_list = df.to_dict(orient="records")
json_string = df.to_json(orient="records", indent=2)

# 3. Save to tests/custom_fixtures/sparse_appointments.csv
output_dir = Path("tests/custom_fixtures")
output_dir.mkdir(parents=True, exist_ok=True)
csv_filename = output_dir / "sparse_appointments.csv"
df.to_csv(csv_filename, index=False)

print("=== Python List of Dicts ===")
print(json_list)

print("\n=== Formatted JSON String ===")
print(json_string)

print(f"\nSuccessfully saved DataFrame to '{csv_filename}'.")
