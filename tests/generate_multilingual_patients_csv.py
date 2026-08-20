import pandas as pd
import json
from pathlib import Path

# 1. Define multilingual EHR export data with English headers and German/International records
data = {
    "First Name": ["Oliver", "Sophie", "Liam", "Emma"],
    "Surname": ["Taylor", "Dubois", "Schmidt", "Watson"],
    "Gender": ["Male", "Female", "M", "Female"],
    "Date of Birth": ["14.07.1982", "1995-11-23", "05/03/1970", "30.01.1988"],
    "Street": ["Kurfürstendamm", "Königsallee", "Marienplatz", "Baker Street"],
    "House Number": ["102", "15b", "4", "221b"],
    "City": ["Berlin", "Düsseldorf", "München", "London"],
    "Postal Code": ["10711", "40212", "80331", "NW1 6XE"],
    "Email Address": [
        "oliver.taylor@gmail.com",
        "sophie.dubois@web.de",
        "liam.schmidt@gmx.de",
        "emma.watson@uk-med.co.uk",
    ],
    "Phone Number": ["+49 30 9876543", "0211 445566", "+49 89 123456", "+44 20 7946 0912"],
    "Attending Physician": ["Hartmann", "Prof. Wolf", "Dr. Berger", "Dr. Watson"],
    "Insurance Provider": ["Techniker Krankenkasse", "BARMER", "privat", "NHS"],
}

df = pd.DataFrame(data)

# 2. Convert DataFrame to JSON representations
json_list = df.to_dict(orient="records")
json_string = df.to_json(orient="records", indent=2)

# 3. Save to tests/custom_fixtures/multilingual_patients.csv
output_dir = Path("tests/custom_fixtures")
output_dir.mkdir(parents=True, exist_ok=True)
csv_filename = output_dir / "multilingual_patients.csv"
df.to_csv(csv_filename, index=False)

print("=== Python List of Dicts ===")
print(json_list)

print("\n=== Formatted JSON String ===")
print(json_string)

print(f"\nSuccessfully saved DataFrame to '{csv_filename}'.")
