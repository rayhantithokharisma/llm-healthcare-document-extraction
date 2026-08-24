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


