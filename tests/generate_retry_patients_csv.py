import pandas as pd
import json
from pathlib import Path

# 1. Define patient data with unnormalized formatting designed to trigger schema validation & self-repair
data = {
    "Patientenname": [
        "Maximilian Schulz",
        "Laura Müller",
        "Dr. Felix von Berg",
    ],
    "Anrede": ["Herr", "Frau", "Herr"],
    "Geburtsdatum_Raw": [
        "1987-11-20T08:30:00Z",  # ISO timestamp requiring self-repair normalization to 20.11.1987
        "04/18/1991",  # US MM/DD/YYYY format requiring normalization to 18.04.1991
        "1979.05.12",  # YYYY.MM.DD format requiring normalization to 12.05.1979
    ],
    "Strasse_und_Hausnummer": [
        "Friedrichstraße 104b",  # Compound address requiring separation into address_1 and address_2
        "Kurfürstendamm No. 25",  # Compound address with 'No.' prefix
        "Am Kaiserkai 56a",  # Compound address with letter suffix
    ],
    "PLZ_Ort": [
        "10117 Berlin",
        "10707 Berlin",
        "20457 Hamburg",
    ],
    "Email": [
        "max.schulz@tech-berlin.de",
        "laura.mueller91@gmx.de",
        "felix.berg@hamburg-law.de",
    ],
    "Telefon_Lokal": [
        "030 / 99887766",
        "0170 1234567",
        "040-123456",
    ],
    "Behandelnder_Arzt": [
        "Hartmann",
        "Prof. Dr. Wolf",
        "Thomas Berger",
    ],
    "Versicherung_Status": [
        "TK",
        "BARMER",
        "privat",
    ],
    "Versicherung_Gueltig_Bis": [
        "2028-12-31",  # ISO format requiring self-repair to 31.12.2028
        "31.10.2027",
        "",
    ],
}

df = pd.DataFrame(data)

# 2. Convert DataFrame to JSON representations
json_list = df.to_dict(orient="records")
json_string = df.to_json(orient="records", indent=2)

# 3. Save to tests/custom_fixtures/retry_patient_data.csv
output_dir = Path("tests/custom_fixtures")
output_dir.mkdir(parents=True, exist_ok=True)
csv_filename = output_dir / "retry_patient_data.csv"
df.to_csv(csv_filename, index=False)

print("=== Python List of Dicts ===")
print(json_list)

print("\n=== Formatted JSON String ===")
print(json_string)

print(f"\nSuccessfully saved DataFrame to '{csv_filename}'.")
