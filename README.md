# ClinicOS Data Import Agent

An LLM-powered data migration and validation agent built with **Instructor** and **Pydantic V2** to ingest legacy practice management exports (`.csv`, `.xlsx`, `.jpg` document scans) and transform them into schema-compliant payloads matching ClinicOS specifications with 100% row accounting.

---

## Setup & Installation

### 1. Environment Setup
```bash
conda create -n my_env python=3.11
conda activate my_env
pip install -r requirements.txt
```

### 2. Configure API Key
Create a `.env` file in the project root:
```env
OPEN_ROUTER_API_KEY=your_openrouter_api_key_here
```

---

## Usage

### 1. Process Individual Files
```bash
# Ingest and convert a patient CSV file
python -m src.cli import-file assignment-brief/fixtures/beispiel_patientenstamm.csv --output-dir outputs/

# Ingest and convert an appointment categories Excel file
python -m src.cli import-file assignment-brief/fixtures/beispiel_terminarten.xlsx --output-dir outputs/

# Ingest and transcribe a scanned printed document image (VLM pipeline)
python -m src.cli import-file assignment-brief/fixtures/beispiel_patientenliste_scan.jpg --output-dir outputs/
```

Outputs generated in `outputs/`:
- `<filename>.payload.json`: Schema-valid ClinicOS JSON payload.
- `<filename>.audit.json`: Execution summary, accounting status, unmapped columns, and itemized review queue.
- `<filename>.row_status.csv`: One row per input row — `row_index, status (VALID/REVIEW), category, reason`. Opens directly in Excel; this is the flat, row-accounting-friendly counterpart to the nested `audit.json`.

---

### 1b. Example Cases (Custom Fixtures)
A representative sample from `tests/custom_fixtures/` — two patient cases, one non-clinical/unsupported case, and two appointment-category cases — each already covered by an assertion in [tests/test_pipeline_e2e.py](tests/test_pipeline_e2e.py):

```bash
# Patients — clean file, all 5 rows valid; exercises insurance resolution end-to-end:
# an exact canonical name, an abbreviation ('Barmer GEK' -> 'BARMER'), an explicit
# private/self-pay status, and two entirely fictional insurance names — none of
# which block the row, since insurance_company is optional and an unresolvable
# value is dropped deterministically rather than sent to review
python -m src.cli import-file tests/custom_fixtures/perfect_patients_insurance_cases.csv --output-dir outputs/

# Patients — multilingual EHR export (English headers/aliases); 3 of 4 rows valid,
# 1 row correctly routed to review for an unresolvable doctor name ('Dr. Watson')
python -m src.cli import-file tests/custom_fixtures/multilingual_patients.csv --output-dir outputs/

# Neither schema — medical equipment inventory; classifier correctly detects
# entity='unknown' and routes all rows to review as UNSUPPORTED_ENTITY_SCHEMA
# rather than force-fitting them into patients/appointment_categories
python -m src.cli import-file tests/custom_fixtures/medical_inventory.xlsx --output-dir outputs/

# Appointment categories — multilingual export (English/French headers, color
# names, compound durations like '1h 15m'); 4 of 5 rows valid, 1 correctly
# routed to review for an ambiguous duration ('TBD / variable')
python -m src.cli import-file tests/custom_fixtures/multilingual_appointments.xlsx --output-dir outputs/

# Appointment categories — duration edge cases (ranges, <5min, >480min);
# demonstrates the schema boundary and "don't guess a range" rules
python -m src.cli import-file tests/custom_fixtures/edgecase_durations_appointments.csv --output-dir outputs/
```

Run just these five as an integration check without the full suite:
```bash
pytest tests/test_pipeline_e2e.py -k "perfect_patients_insurance_cases_csv or multilingual_patients_csv or unknown_medical_inventory_excel or multilingual_appointments_excel or edgecase_durations_appointments_csv" -v
```

**Insurance handling note:** `insurance_company` is optional in `patients.schema.json`. An unresolvable value (not an exact match to `import-spec/insurance-providers.json` and not a recognized abbreviation) is dropped deterministically rather than sent to the review queue — the row still becomes a valid patient record, just without an insurance company on file. This is checked against the canonical whitelist in code (`src/rules/insurance.py::is_valid_insurance_provider`), not left to the LLM's self-assessment alone.

---

### 2. Run Evaluation Harness
Run the evaluation scorecard against all provided fixtures and custom edge-case files:
```bash
python -m src.cli eval
```

> [!WARNING]
> Running the evaluation harness (`python -m src.cli eval`) processes all 12 official and custom test fixtures sequentially through the full LLM extraction and validation pipeline, taking approximately **8 to 10 minutes** to complete depending on API network latency.


---

### 3. Run Model Exploration & Benchmark Report
Query live OpenRouter and Hugging Face APIs and generate the benchmark report (`model_exploration/model_benchmark_report.pdf`):
```bash
python -m model_exploration.benchmark run
```

---

### 4. Run Test Suite
```bash
pytest tests/
```

> [!WARNING]
> Running the full test suite (`pytest tests/`) executes 25 end-to-end integration and self-repair scenarios against live LLM endpoints (including table extraction, multi-lingual normalization, and document scan OCR). This typically takes **15 to 20 minutes** to complete.


---

## Project Structure

```text
clinicos-assignment/
├── assignment-brief/              # Target schemas, reference data, and original fixtures
│   ├── import-spec/               # patients & appointment-categories JSON schemas
│   └── fixtures/                  # CSV, XLSX, and JPG fixtures
├── src/
│   ├── config.py                  # OpenRouter & model configurations
│   ├── pipeline.py                # End-to-end import orchestrator
│   ├── cli.py                     # CLI commands (import-file, eval)
│   ├── models/                    # Pydantic models matching JSON schemas
│   ├── ingest/                    # File I/O, encoding detection, VLM image loader
│   ├── agent/                     # LLM classifier, batch extractor & self-repair
│   ├── rules/                     # Deterministic business rules & whitelist checks
│   └── eval/                      # Evaluation harness & metrics
├── model_exploration/             # Multi-source benchmark runner & PDF generator
│   ├── benchmark.py
│   ├── pdf_generator.py
│   └── model_benchmark_report.pdf
├── notebooks/                     # Interactive exploration & walkthrough notebooks
│   └── pipeline_walkthrough.ipynb
├── tests/                         # Test suite & 12 custom edge-case fixtures
│   ├── custom_fixtures/
│   ├── test_loader.py
│   ├── test_models.py
│   ├── test_pipeline_e2e.py
│   ├── test_repair_loop.py
│   └── test_rules.py
├── docs/
│   ├── DESIGN_WRITELOG.md         # Architecture & design writeup
│   └── image_support/             # Architecture diagrams
├── requirements.txt
└── pyproject.toml
```

---

## In-Depth Documentation
For detailed architectural diagrams, framework and model selection rationale, trade-offs, and future roadmaps, see [docs/DESIGN_WRITELOG.md](docs/DESIGN_WRITELOG.md).


## (After Submission Push)
- modify src/cli.py & src/eval/harness.py
- trim test cases


