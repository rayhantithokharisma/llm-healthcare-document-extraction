import pandas as pd
import json
from pathlib import Path

# 1. Define an unsupported/unknown schema dataset (Medical Supplies Inventory)
data = {
    "Item_SKU": ["MED-1001", "MED-1002", "MED-1003", "MED-1004"],
    "Product_Description": [
        "Sterile Disposable Syringes 5ml (Pack of 100)",
        "Nitrile Examination Gloves Size M (Box of 200)",
        "Digital Infrared Ear Thermometer",
        "Adult Blood Pressure Cuff Standard",
    ],
    "Manufacturer": ["B. Braun", "Hartmann Healthcare", "Omron", "Welch Allyn"],
    "Unit_Price_EUR": [14.99, 18.50, 49.00, 35.20],
    "Stock_Quantity": [250, 120, 15, 28],
    "Reorder_Level": [50, 30, 5, 10],
    "Storage_Location": ["Warehouse A, Shelf 3", "Warehouse A, Shelf 4", "Room 102", "Room 104"],
}

df = pd.DataFrame(data)

# 2. Convert DataFrame to JSON representations
json_list = df.to_dict(orient="records")
json_string = df.to_json(orient="records", indent=2)

# 3. Save to tests/custom_fixtures/medical_inventory.xlsx
output_dir = Path("tests/custom_fixtures")
output_dir.mkdir(parents=True, exist_ok=True)
excel_filename = output_dir / "medical_inventory.xlsx"
df.to_excel(excel_filename, index=False)

print("=== Python List of Dicts ===")
print(json_list)

print("\n=== Formatted JSON String ===")
print(json_string)

print(f"\nSuccessfully saved Excel file to '{excel_filename}'.")
