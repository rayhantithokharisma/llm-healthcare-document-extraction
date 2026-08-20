import pandas as pd
import json

# 1. Define the data and create the DataFrame
data = {
    "first_name": ["Alice", "Bob", "Charlie"],
    "last_name": ["Smith", "Johnson", "Brown"],
    "email": ["alice.smith@example.com", "bob.j@example.com", "charlie.b@example.com"],
    "insurance_company": ["Blue Cross", "Aetna", "UnitedHealth"]
}

df = pd.DataFrame(data)

# 2. Convert DataFrame to a list of JSON objects
# As a Python list of dictionaries:
json_list = df.to_dict(orient="records")

# As a formatted JSON array string:
json_string = df.to_json(orient="records", indent=2)

# 3. Save the DataFrame to a CSV file
csv_filename = "./custom_fixtures/insurance_data.csv"
df.to_csv(csv_filename, index=False)

# Display outputs
print("=== Python List of Dicts ===")
print(json_list)

print("\n=== Formatted JSON String ===")
print(json_string)

print(f"\nSuccessfully saved DataFrame to '{csv_filename}'.")