import pandas as pd
import json
from pathlib import Path

# 1. Define multilingual appointment categories export (English & French headers/values)
data = {
    "Appointment_Code": ["INIT_ENG", "CTRL_FR", "SURG_INT", "TEL_ENG", "AMBIG_DUR"],
    "Service_Name": [
        "Initial Patient Consultation",
        "Consultation de Contrôle",
        "Minor Ambulatory Surgery",
        "Telemedicine Video Call",
        "Emergency Walk-in Triage",
    ],
    "Duration_Format": [
        "45 mins",  # 45
        "0:20",  # 20
        "1h 15m",  # 75
        "15 min",  # 15
        "TBD / variable",  # Ambiguous range/unparseable -> Review Queue
    ],
    "Color_Tag": [
        "Navy Blue",  # Hex conversion -> #000080
        "Rouge",  # Hex conversion -> #FF0000
        "#4A90E2",  # Direct hex
        "Green",  # Hex conversion -> #008000
        "Yellow",  # Hex conversion -> #FFFF00
    ],
    "Online_Booking_Enabled": [
        "Yes",
        "Oui",
        "False",
        "True",
        "No",
    ],
    "Internal_Notes": [
        "English speaking clinician required",
        "Patient francophone",
        "Sterile room prep needed",
        "Via Zoom or ClinicOS Telehealth",
        "Triaged at reception desk",
    ],
}

df = pd.DataFrame(data)

# 2. Convert DataFrame to JSON representations
json_list = df.to_dict(orient="records")
json_string = df.to_json(orient="records", indent=2)

# 3. Save to tests/custom_fixtures/multilingual_appointments.xlsx
output_dir = Path("tests/custom_fixtures")
output_dir.mkdir(parents=True, exist_ok=True)
excel_filename = output_dir / "multilingual_appointments.xlsx"
df.to_excel(excel_filename, index=False)

print("=== Python List of Dicts ===")
print(json_list)

print("\n=== Formatted JSON String ===")
print(json_string)

print(f"\nSuccessfully saved Excel file to '{excel_filename}'.")
