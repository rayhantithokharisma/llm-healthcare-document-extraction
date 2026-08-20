import pandas as pd
import json
from pathlib import Path

# 1. Define appointment categories with complex/edge-case duration strings & boundary tests
# Schema requires: duration_minutes as integer between 5 and 480.
data = {
    "Kuerzel": ["DUR_STD", "DUR_RANGE", "DUR_MIN_ERR", "DUR_MAX_ERR", "DUR_HALF_H"],
    "Bezeichnung": [
        "Große Untersuchung",
        "Akutsprechstunde Flexibel",
        "Kurzer Blick / Rezeptabholung",
        "Ganztages-Schulung Diabetologie",
        "Ernährungsberatung",
    ],
    "Dauer_Angabe": [
        "2.5 Stunden",  # 150 minutes -> Valid
        "10-20 min",  # Range string -> Ambiguous, must flag to Review Queue
        "2 min",  # 2 minutes < 5 minutes schema lower bound -> Review Queue
        "9 Stunden",  # 540 minutes > 480 minutes schema upper bound -> Review Queue
        "1h 30min",  # 90 minutes -> Valid
    ],
    "Farbe": ["#336699", "rot", "grau", "blau", "gelb"],
    "Online_Buchung": ["ja", "nein", "ja", "nein", "ja"],
    "Bemerkung": [
        "Umfassende Diagnostik",
        "Je nach Andrang",
        "Nur am Tresen",
        "Tagesseminar",
        "Mit Protokoll",
    ],
}

df = pd.DataFrame(data)

# 2. Convert DataFrame to JSON representations
json_list = df.to_dict(orient="records")
json_string = df.to_json(orient="records", indent=2)

# 3. Save to tests/custom_fixtures/edgecase_durations_appointments.csv
output_dir = Path("tests/custom_fixtures")
output_dir.mkdir(parents=True, exist_ok=True)
csv_filename = output_dir / "edgecase_durations_appointments.csv"
df.to_csv(csv_filename, index=False)

print("=== Python List of Dicts ===")
print(json_list)

print("\n=== Formatted JSON String ===")
print(json_string)

print(f"\nSuccessfully saved DataFrame to '{csv_filename}'.")
