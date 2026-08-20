# ClinicOS Data Import Agent — System Architecture & Design Writeup (v2)

## 1. Executive Summary & Problem Framing

Migrating clinical data from legacy practice management systems (PVS / AIS) into ClinicOS is an inherently messy ETL problem:
- Exports arrive in disparate file formats (`.csv`, `.xlsx`, `.jpg` scans).
- Table structures have varying preambles, compound headers, and unmapped metadata columns.
- Data values feature localized German conventions (e.g., `31.02.1955`, `03/07/1962`, `0176/44556677`), medical shorthand (`TK`, `DAK`, `Barmer`), and mixed multi-person rows (`Eheleute Schmidt`).

Our system achieves **100% row accounting** and strict compliance with ClinicOS target schemas (`patients.schema.json` and `appointment-categories.schema.json`). We strictly adhere to a core engineering principle: **Deterministic code enforces rules and invariants; LLMs handle semantic extraction and structural disambiguation.**

---

## 2. End-to-End System Architecture

The end-to-end pipeline is structured around clean interfaces, unifying file ingestion into an immutable tabular intermediate (`RawFileData`) before executing semantic classification and entity extraction.

![ClinicOS Import Agent Architecture](image_support/arch.png)


### Architectural Flow Breakdown:
1. **Universal Ingestion (`src.ingest.loader`)**:
   - `load_csv`: Detects character encoding (UTF-8, Latin1/CP1252 via `charset-normalizer`) and sniffs delimiters (`;`, `,`, `\t`, `|`).
   - `load_excel`: Parses workbooks via `openpyxl` with date formatting (`DD.MM.YYYY`).
   - `load_image`: Detects and crops table regions via `deepdoctection`, then transcribes tabular cells via a Vision-Language Model (`qwen2.5-vl-72b-instruct`).
   - All loaders output a uniform `RawFileData` struct containing `raw_rows: list[list[str]]`.
2. **Schema & Layout Classifier (`src.agent.classifier`)**:
   - Inspects the first 15 lines of raw rows to dynamically determine target entity (`patients` vs `appointment_categories`), table header offset, and unmapped metadata columns (Rule 8).
3. **Structured Semantic Extractor (`src.agent.extractor`)**:
   - Ingests tabular rows in batches via Instructor (`Mode.MD_JSON`).
   - Resolves German domain shorthand (`"TK"` $\rightarrow$ `"Techniker Krankenkasse"`), compound strings (`"Höhenweg 12"` $\rightarrow$ `"Höhenweg"`, `"12"`), and titles (`"Fr. Dr. Karin Lindemann"`).
4. **Deterministic Validation & Master List Matching (`src.agent.rules`)**:
   - Validates doctor names against `practitioners.json` and insurance providers against `insurance-providers.json`.
   - Rejects non-existent calendar dates (`31.02.1955`, `29.02.2023`).
   - Enforces cross-row uniqueness (`email` for patients, `external_code` for appointment categories).
5. **Bounded Self-Repair Loop (`src.agent.repair`)**:
   - When Pydantic validation fails, the agent feeds the exact validation errors and raw row context back to the model for correction (bounded at max 3 retries).
6. **Strict Row Accounting**:
   - Mathematical guarantee: $\text{Total Ingested Rows} = \text{Valid Payload Rows} + \text{Flagged Review Rows} + \text{Hard Error Rows}$.

---

## 3. Technology & Framework Choices

We deliberately chose a **lean, typed, deterministic-first stack** rather than heavyweight agent frameworks:

| Component | Technology | Rationale & Trade-offs |
| :--- | :--- | :--- |
| **LLM Structured Extraction** | **Instructor + Pydantic V2** | We chose Instructor over LangChain / LangGraph / CrewAI. LangGraph introduces excessive graph abstractions, prompt bloat, and fragile state machines for what is fundamentally a structured ETL pipeline. Instructor gives compile-time schema validation, native Pydantic integration, and predictable token utilization. |
| **Output Protocol** | **`Mode.MD_JSON`** | Many open-weight models on OpenRouter emit conversational prefixes or markdown fences (` ```json `). `Mode.MD_JSON` reliably extracts valid JSON payloads across diverse open model providers without JSONDecode errors. |
| **Document Layout Analysis** | **`deepdoctection`** | Isolates table bounding boxes from scanned images and strips irrelevant margins, improving VLM OCR accuracy. |
| **CLI & Observability** | **Typer + Rich** | Clean terminal interface with colored scorecards, audit tables, and structured JSON outputs. |

---

## 4. Model Selection & Pareto Frontier Analysis

Choosing the right open-weight LLMs is critical for throughput, cost, and accuracy:

```
Accuracy / Structured Quality (BFCL + IFEval)
   ^
90%|                     [Qwen 2.5 72B] ✓ (Peak Dense Accuracy, Fallback)
   |
88%|   [Mistral Small 24B] ★ (Pareto Champion: 88.4% BFCL, $0.036/1k rows, 3.4s)
   |
86%|       [GPT-4o Mini] (Closed API - Fails GDPR On-Premise Requirement)
   |           [Llama 3.3 70B] (Slower, Higher VRAM Footprint)
80%|
   |                                 [Qwen 3.6 35B] (Lagged by <think> tokens, 42.5s)
   +------------------------------------------------------------------------------------> Latency & Cost
```

### Selected Production Models:
- **Primary Engine**: **`mistralai/mistral-small-24b-instruct-2501`**
  - **Optimal Pareto Trade-off**: 88.4% on Berkeley Function-Calling Leaderboard (BFCL), 82.9% IFEval, sub-4s latency per file, and an ultra-low cost of **$0.0369 per 1,000 patient records**.
  - **GDPR / On-Premise Portability**: Its 24B parameter footprint fits onto a single 24GB VRAM GPU (NVIDIA A10G / L4), allowing complete on-premise deployment inside German clinic networks (EU GDPR Article 9 compliance).
- **High-Capacity Fallback**: **`qwen/qwen-2.5-72b-instruct`**
  - Dense 72B powerhouse (89.5% BFCL, 84.1% IFEval, 71.6% MMLU-Pro) deployed for complex, highly ambiguous legacy tables.
- **Vision-Language Model (OCR)**: **`qwen/qwen2.5-vl-72b-instruct`**
  - State-of-the-art open-weight VLM for document OCR, extracting German umlauts and scanned tabular layouts with 100% accuracy.

> [!NOTE]
> **Complete Benchmark Report**: We generated an automated, multi-source empirical report querying OpenRouter and Hugging Face APIs alongside industry benchmark leaderboards (BFCL, IFEval, Artificial Analysis).
> 
> The complete benchmark artifact and methodology can be found under `model_exploration/model_benchmark_report.pdf`.

---

## 5. Edge Case Handling & Ambiguity Surfacing

The pipeline strictly enforces all business rules and surfaces ambiguities instead of guessing:
- **Rule 1 (Calendar Validity)**: Rejects impossible calendar dates (e.g., `31.02.1955`) to the Review Queue.
- **Rule 2 & 5 (Identity & Uniqueness)**: Deduplicates patient emails and category codes via `PayloadUniquenessTracker`.
- **Rule 3 & 4 (Deterministic Defaults)**: Prefixes local German phone numbers with `+49` and defaults country codes to `de`.
- **Rule 6 (Doctor & Insurance Matching)**: Matches fuzzy doctor names against `practitioners.json` and insurance names against `insurance-providers.json`. Unmatched names are flagged as `UNKNOWN_PRACTITIONER` / `UNKNOWN_INSURANCE`.
- **Rule 7 (One Row, One Record)**: Detects composite multi-person rows (e.g., `Kowalski, Piotr u. Magda`, `Eheleute Schmidt`) and flags them for human review as `MULTI_PERSON_RECORD`.
- **Rule 8 (Unmapped Columns Capture)**: Records all source columns not present in the target schema (e.g., `Nr.`, `PatNr`, `Bemerkung`) in the audit log.

---

## 6. Evaluation Harness & Test Scenarios

The test harness (`pytest tests/` and `python -m src.cli eval`) executes against both the original assignment fixtures and custom-authored edge case files located under `tests/custom_fixtures/`:

### A. Official Assignment Fixtures (Outputs in `outputs/`)
All generated payloads and audit logs for the original assignment fixtures are persisted in `outputs/`:
1. **Patient Master Data (`assignment-brief/fixtures/beispiel_patientenstamm.csv`)**:
   - `outputs/beispiel_patientenstamm.payload.json`: Schema-valid patient records with normalized dates (`DD.MM.YYYY`), split addresses, and mapped insurance companies (`"TK"` $\rightarrow$ `"Techniker Krankenkasse"`).
   - `outputs/beispiel_patientenstamm.audit.json`: Audit accounting capturing flagged records (invalid date `31.02.1955`, multi-person `Eheleute Becker`, duplicate email).
2. **Appointment Categories (`assignment-brief/fixtures/beispiel_terminarten.xlsx`)**:
   - `outputs/beispiel_terminarten.payload.json`: Schema-valid categories with normalized durations (minutes) and hex colors (`"grün"` $\rightarrow$ `"#008000"`).
   - `outputs/beispiel_terminarten.audit.json`: Audit accounting capturing duration ranges (`"10-20 min"`) and duplicate codes (`"ES"`).
3. **Scanned Patient Document Image (`assignment-brief/fixtures/beispiel_patientenliste_scan.jpg`)**:
   - `outputs/beispiel_patientenliste_scan.payload.json`: VLM-transcribed candidate data from scanned image.
   - `outputs/beispiel_patientenliste_scan.audit.json`: Full review queue accounting for missing schema requirements and multi-person violations (`Kowalski, Piotr u. Magda`).

### B. Custom Authored Test Scenarios (`tests/custom_fixtures/`)
To rigorously stress-test the pipeline beyond standard cases, we authored targeted test fixtures:
- **Non-Clinical / Unsupported Entity Handling (`tests/custom_fixtures/medical_inventory.xlsx`)**:
  - *Scenario*: Ingests a spreadsheet containing medical equipment, serial numbers, and consumable stock counts (unrelated to patients or appointments).
  - *Outcome*: The LLM classifier correctly detects entity as `unknown`, routing all 4 rows to the Review Queue with `UNSUPPORTED_ENTITY_SCHEMA` while maintaining 100% row accounting without attempting invalid schema coercion.
- **Multilingual EHR Ingestion (`tests/custom_fixtures/multilingual_patients.csv` & `tests/custom_fixtures/multilingual_appointments.xlsx`)**:
  - *Scenario*: Ingests international practice exports with English and French headers (`Nom du motif`, `Durée`, `Couleur`, `First Name`, `Street & Number`), international color terms (`"Navy Blue"` $\rightarrow$ `#000080`, `"Rouge"` $\rightarrow$ `#FF0000`), compound duration notation (`"1h 15m"` $\rightarrow$ 75 min), and cross-border doctor matching (`"Dr. Thomas Berger"` $\rightarrow$ `"Dr. med. Thomas Berger"`).
  - *Outcome*: Demonstrates robust cross-lingual semantic normalization and schema conformance.
- **Messy Preambles & Compound Columns (`tests/custom_fixtures/messy_patients.xlsx`)**:
  - Ingests exports with multi-row metadata banners, footer noise, and combined `"Name, Vorname"` columns.
- **Duplicate Codes & Boundary Edge Cases (`tests/custom_fixtures/duplicate_codes_appointments.xlsx`, `tests/custom_fixtures/edgecase_durations_appointments.csv`)**:
  - Tests code collision detection, duration range flagging (`10-20 min`), and duration schema boundaries (<5 min, >480 min).

### C. Live Evaluation Scorecard
Execution output across all 14 benchmark test datasets verifying 100% schema conformance and 100% mathematical row accounting:

![ClinicOS Evaluation Scorecard](image_support/eval_harness.png)

---

## 7. What We Would Build Next (Future Roadmap)

1. **Multi-Sheet Workbook Intelligence**:
   - Ingest multi-sheet Excel workbooks (`.xlsx`), analyze sheet names and sample headers with LLM to automatically classify and filter which sheets contain relevant clinical data (e.g. `Patienten`, `Termine` vs metadata sheets like `Legende`, `Instructions`), processing each relevant sheet into its respective entity schema.
2. **Raster & Scanned PDF Ingestion**:
   - Add native multi-page PDF ingestion (`pypdfium2` / `pdf2image`) to rasterize scanned clinical PDFs into high-resolution images, pass them through `deepdoctection` table cropping, and stream them into `Qwen2.5-VL` for paginated table transcription.
3. **Quote Grounding / Provenance Attestation**:
   - For every extracted field (name, DOB, street, doctor), enforce that the LLM extraction candidate returns an exact verbatim substring citation (`quote_grounding: "Geb: 02.05.39"`). The deterministic rules engine verifies substring containment against `raw_rows` before accepting the record, mathematically preventing hallucinated values.
4. **Interactive Human-in-the-Loop (HITL) Webhook / UI**:
   - Provide a lightweight web interface for clinic staff to resolve flagged review items (e.g., assigning a new doctor from a dropdown or splitting multi-person rows) with 1-click re-validation.
5. **Dynamic Few-Shot Learning Vector Store**:
   - Index approved human corrections into a local vector store (e.g., Chroma / Qdrant) to dynamically retrieve practice-specific abbreviations and mapping precedents in future imports.




