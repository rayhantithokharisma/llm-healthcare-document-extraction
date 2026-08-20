"""Generates custom test fixtures for evaluation harness."""
import csv
from pathlib import Path
import openpyxl

CUSTOM_DIR = Path(__file__).resolve().parent / "custom_fixtures"
CUSTOM_DIR.mkdir(parents=True, exist_ok=True)

# 1. custom_patients_messy.csv
patients_csv = CUSTOM_DIR / "custom_patients_messy.csv"
with open(patients_csv, "w", encoding="latin1", newline="") as f:
    writer = csv.writer(f, delimiter=";")
    writer.writerow(["Patientenakte_ID", "Anrede", "Vorname", "Name", "Geburtsdatum", "Anschrift", "PLZ_Ort", "Telefon", "Email", "Krankenkasse", "Arzt", "Letzter_Besuch", "Allergien"])
    writer.writerow(["P101", "Herr", "Maximilian", "Mustermann", "15.05.1980", "Hauptstraße 45a", "80333 München", "089-123456", "max.mustermann@example.de", "Techniker Krankenkasse", "Dr. med. Thomas Berger", "10.01.2026", "Penicillin"])
    writer.writerow(["P102", "Frau", "Laura", "Weber", "14.07.78", "Kurfürstendamm 195", "10707 Berlin", "030 998877", "laura.weber78@web.de", "BARMER", "Prof. Dr. med. Sabine Wolf", "02.02.2026", "Keine"])
    writer.writerow(["P103", "Herr", "", "", "20.08.1992", "Goethestr. 12", "60313 Frankfurt", "069 554433", "unbekannt@test.de", "AOK Bayern", "Dr. med. Julia Hartmann", "", ""])
    writer.writerow(["P104", "Frau", "Sophie", "Klein", "30.02.1995", "Bahnhofstr. 8", "50667 Köln", "0221 112233", "sophie.klein95@gmail.com", "DAK-Gesundheit", "Miriam Fuchs", "", ""])
    writer.writerow(["P105", "Herr", "Felix", "Bauer", "01.12.1985", "Ringstr. 3", "70173 Stuttgart", "0711 334455", "felix.bauer@posteo.de", "Debeka Krankenversicherung", "Dr. Frankenstein", "", ""])
    writer.writerow(["P106", "Herr", "Maximilian", "Mustermann", "15.05.1980", "Hauptstraße 45a", "80333 München", "089-123456", "max.mustermann@example.de", "Techniker Krankenkasse", "Dr. med. Thomas Berger", "", ""])
    writer.writerow(["P107", "Frau", "Clara", "Zimmermann", "03.04.1999", "Marktplatz 1", "01067 Dresden", "0351 778899", "clara.z@dresden-mail.de", "AOK PLUS", "Dr. med. Julia Hartmann", "12.03.2026", "Laktoseintoleranz"])

print(f"Generated {patients_csv}")

# 2. custom_terminarten_edgecases.xlsx
termin_xlsx = CUSTOM_DIR / "custom_terminarten_edgecases.xlsx"
wb = openpyxl.Workbook()
ws = wb.active
ws.title = "Export_Termine"

ws.append(["Medistar Praxis Export 2026 — Praxis Dr. Hartmann (generiert am 10.08.2026)"])
ws.append([])
ws.append(["Code", "Titel", "Minuten", "Farbcode", "Online", "Kommentar"])
ws.append(["AKUT", "Akutbehandlung", "15 min", "#FF5733", "ja", "Tagestermine"])
ws.append(["CHECK", "Gesundheits-Check 35+", "1:00", "blau", "true", "Nüchtern kommen"])
ws.append(["OP", "Kleiner Eingriff", "45", "grün", "nein", "Nur nach Rücksprache"])
ws.append(["NOTF", "", "30", "rot", "nein", "Notfallslot"])
ws.append(["CONS", "Spezialberatung", "10-30 min", "#AABBCC", "ja", "Zeitfenster flexibel"])
ws.append(["AKUT", "Akutbehandlung Zweittermin", "20", "#FF5733", "ja", "Duplikatcode"])
ws.append(["TEL", "Telefontermin", "10", "gelb", "1", "Rückruf durch Arzt"])
ws.append([])
ws.append(["Gesamtanzahl: 7 Einträge"])

wb.save(termin_xlsx)
print(f"Generated {termin_xlsx}")

# 3. custom_ambiguous_records.csv
ambig_csv = CUSTOM_DIR / "custom_ambiguous_records.csv"
with open(ambig_csv, "w", encoding="utf-8", newline="") as f:
    writer = csv.writer(f, delimiter=",")
    writer.writerow(["ID", "Name", "Geburtsdatum", "Geschlecht", "Adresse", "PLZ_Ort", "Telefon", "Email", "Versicherung", "Behandler", "Hinweis"])
    writer.writerow(["A1", "Eheleute Thomas und Claudia Becker", "12.05.1970", "Herr/Frau", "Lindenweg 4", "20095 Hamburg", "040 123456", "familie.becker@web.de", "TK", "Dr. Hartmann", "Gemeinsamer Datensatz"])
    writer.writerow(["A2", "Alex Schneider", "09.09.1990", "Divers", "Kaiserstr. 10", "60311 Frankfurt", "069 987654", "alex.s@posteo.net", "BARMER", "Dr. Berger", "Geschlecht Divers"])
    writer.writerow(["A3", "Daniel König", "15.08.2030", "männlich", "Bergstr. 18", "80331 München", "089 556677", "daniel.k@gmx.de", "AOK Bayern", "Prof. Wolf", "Geburtsdatum in Zukunft"])
    writer.writerow(["A4", "Sabine Vogel", "22.11.1983", "weiblich", "Schillerstr. 7", "70173 Stuttgart", "0151 98765432", "sabine.vogel@stuttgart-online.de", "DAK", "Miriam Fuchs", ""])
    writer.writerow(["A5", "Tobias Jung", "05.02.1975", "Herr", "Waldweg 22", "50667 Köln", "0221 445566", "t.jung@netcologne.de", "Techniker Krankenkasse", "Dr. Julia Hartmann", "Privatrezept erwünscht"])

print(f"Generated {ambig_csv}")
