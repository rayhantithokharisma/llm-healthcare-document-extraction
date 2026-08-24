"""Generate custom patient fixture with perfect schema fields but a mix of canonical and unlisted insurance providers."""
from __future__ import annotations

import csv
from pathlib import Path

# Target output path for the generated CSV fixture
OUTPUT_PATH = Path(__file__).resolve().parent / "custom_fixtures" / "perfect_patients_insurance_cases.csv"

# Dataset: All records have 100% complete, valid schema fields (valid doctor, valid DOB, unique email, split address).
# Rows 1-3 have canonical / recognized insurance (or Private).
# Rows 4-5 have non-canonical / unlisted public insurance providers.
RECORDS = [
    {
        "PatNr": "P-101",
        "Anrede": "Herr",
        "Vorname": "Maximilian",
        "Nachname": "Mustermann",
        "Geburtsdatum": "15.05.1985",
        "Strasse_Hausnr": "Gartenstraße 10",
        "PLZ_Ort": "10115 Berlin",
        "Telefon": "030 1234567",
        "Email": "max.mustermann@berlin-tech.de",
        "Krankenkasse": "Techniker Krankenkasse",  # Canonical Provider
        "Behandelnder_Arzt": "Dr. med. Julia Hartmann",
    },
    {
        "PatNr": "P-102",
        "Anrede": "Frau",
        "Vorname": "Erika",
        "Nachname": "Musterfrau",
        "Geburtsdatum": "22.09.1992",
        "Strasse_Hausnr": "Hauptweg 4b",
        "PLZ_Ort": "80331 München",
        "Telefon": "089 9876543",
        "Email": "erika.musterfrau@muc-law.de",
        "Krankenkasse": "Barmer GEK",  # Canonical Provider (Abbreviation)
        "Behandelnder_Arzt": "Dr. med. Thomas Berger",
    },
    {
        "PatNr": "P-103",
        "Anrede": "Herr",
        "Vorname": "Johannes",
        "Nachname": "Weber",
        "Geburtsdatum": "04.11.1978",
        "Strasse_Hausnr": "Kaiserstraße 12",
        "PLZ_Ort": "50667 Köln",
        "Telefon": "0221 4567890",
        "Email": "johannes.weber@cologne-finance.com",
        "Krankenkasse": "Privat (Selbstzahler)",  # Private / Self-Pay (maps to insurance_company = None)
        "Behandelnder_Arzt": "Prof. Dr. med. Sabine Wolf",
    },
    {
        "PatNr": "P-104",
        "Anrede": "Frau",
        "Vorname": "Clara",
        "Nachname": "Schumann",
        "Geburtsdatum": "12.04.1989",
        "Strasse_Hausnr": "Goethestraße 8",
        "PLZ_Ort": "60311 Frankfurt",
        "Telefon": "069 1122334",
        "Email": "clara.schumann@frankfurt-art.org",
        "Krankenkasse": "BKK Fantasy Health AG",  # Unlisted / Non-canonical Provider
        "Behandelnder_Arzt": "Miriam Fuchs",
    },
    {
        "PatNr": "P-105",
        "Anrede": "Herr",
        "Vorname": "Lukas",
        "Nachname": "Bauer",
        "Geburtsdatum": "30.08.1995",
        "Strasse_Hausnr": "Schillerweg 15a",
        "PLZ_Ort": "20095 Hamburg",
        "Telefon": "040 5566778",
        "Email": "lukas.bauer@hamburg-shipping.de",
        "Krankenkasse": "Nordlicht Ersatzkasse e.V.",  # Unlisted / Non-canonical Provider
        "Behandelnder_Arzt": "Dr. med. Julia Hartmann",
    },
]


def generate_csv() -> Path:
    """Generate the CSV file."""
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    fieldnames = list(RECORDS[0].keys())

    with open(OUTPUT_PATH, "w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames, delimiter=";")
        writer.writeheader()
        writer.writerows(RECORDS)

    print(f"✓ Successfully generated fixture at: {OUTPUT_PATH}")
    print(f"  • Total Patient Rows: {len(RECORDS)}")
    print(f"  • Canonical Providers: Techniker Krankenkasse, Barmer GEK, Privat")
    print(f"  • Non-Canonical Providers: BKK Fantasy Health AG, Nordlicht Ersatzkasse e.V.")
    return OUTPUT_PATH


if __name__ == "__main__":
    generate_csv()
