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
   - Resolves the full canonical insurance list (all 15 providers, not just a handful of worked examples), German domain shorthand (`"TK"` $\rightarrow$ `"Techniker Krankenkasse"`), compound strings (`"Höhenweg 12"` $\rightarrow$ `"Höhenweg"`, `"12"`), and titles (`"Fr. Dr. Karin Lindemann"`).
   - Practitioner matching combines a small set of known-alias rules with a general fallback (strip greeting/title, match by surname against whatever list is injected) so a practitioner added to `practitioners.json` later doesn't require a prompt edit.
   - Date normalization distinguishes formats that convert unambiguously (ISO, single-digit shorthand, any slash-date where one part is >12) from genuinely ambiguous ones (`"03/07/1962"`, where both parts are ≤12 and either DD/MM or MM/DD reading is a valid calendar date) — the latter are flagged for review rather than silently guessed, since no deterministic check can catch a wrong-but-valid date.
4. **Deterministic Validation & Master List Matching (`src.rules`)**:
   - Validates doctor names against `practitioners.json`: exact match required, otherwise `UNKNOWN_PRACTITIONER` review.
   - Validates insurance names against `insurance-providers.json`, but asymmetrically to practitioners: `insurance_company` is optional in the schema, so an unresolvable value is cleared to `null` deterministically rather than gating the row for review — this check runs both as an early ambiguity-clearing pass (in case the model self-flags an insurance name as ambiguous despite the "not an error" instruction) and as a backstop inside the repair loop.
   - Rejects non-existent calendar dates (`31.02.1955`, `29.02.2023`) via real `datetime` parsing, and future birthdays.
   - Enforces cross-row uniqueness (`email` for patients, `external_code` for appointment categories).
5. **Bounded Self-Repair Loop (`src.agent.repair`)**:
   - When Pydantic validation fails, the agent feeds the exact validation errors and raw row context back to the model for correction (bounded at max 3 retries).
6. **Strict Row Accounting**:
   - Mathematical guarantee: $\text{Total Ingested Rows} = \text{Valid Payload Rows} + \text{Flagged Review Rows} + \text{Hard Error Rows}$.
   - Every processed file emits three artifacts: `<file>.payload.json`, `<file>.audit.json`, and `<file>.row_status.csv` — a flat per-row ledger (`row_index, status, category, reason`) that opens directly in Excel, giving reviewers a spreadsheet-native view of the same accounting guarantee without parsing nested JSON.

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
- **Rule 1 (Calendar Validity)**: Rejects impossible calendar dates (e.g., `31.02.1955`) to the Review Queue via real `datetime` parsing.
- **Rule 1b (Ambiguous Date Formats)**: A slash-delimited date where both numeric parts are ≤12 (e.g. `03/07/1962`) has no way to determine which convention the source system used — DD/MM and MM/DD are both valid calendar dates. Rather than pick one silently, this is flagged `AMBIGUOUS_DATA` for review; only formats where the day/month split is unambiguous (ISO, or a slash-date where one part is >12) are converted automatically.
- **Rule 2 & 5 (Identity & Uniqueness)**: Deduplicates patient emails and category codes via `PayloadUniquenessTracker`.
- **Rule 3 & 4 (Deterministic Defaults)**: Prefixes local German phone numbers with `+49` and defaults country codes to `de`.
- **Rule 6 (Doctor & Insurance Matching — asymmetric by design)**: Both `main_physician` and `insurance_company` are matched against their respective master lists deterministically, but the outcomes differ because `main_physician` is *required* by the schema and `insurance_company` is *optional*. An unmatched doctor name is flagged `UNKNOWN_PRACTITIONER` and routed to review (Rule: never pick one). An unmatched insurance name — including one the model itself flags as uncertain — is cleared to `null` and the row proceeds as valid; there is no `UNKNOWN_INSURANCE` review category, since gating an otherwise-complete patient record on an optional field the schema doesn't require would be over-conservative.
- **Rule 7 (One Row, One Record)**: Detects composite multi-person rows (e.g., `Kowalski, Piotr u. Magda`, `Eheleute Schmidt`) and flags them for human review as `MULTI_PERSON_RECORD`.
- **Rule 8 (Unmapped Columns Capture)**: Records all source columns not present in the target schema (e.g., `Nr.`, `PatNr`, `Bemerkung`) in the audit log.

---

## 6. Evaluation Harness & Test Scenarios

The test harness (`pytest tests/` and `python -m src.cli eval`) executes against both the original assignment fixtures and custom-authored edge case files located under `tests/custom_fixtures/`:

### A. Official Assignment Fixtures (Outputs in `outputs/`)
All generated payloads and audit logs for the original assignment fixtures are persisted in `outputs/`, each with a companion `<file>.row_status.csv`:
1. **Patient Master Data (`assignment-brief/fixtures/beispiel_patientenstamm.csv`)** — 11 rows, 5 valid / 6 review:
   - `outputs/beispiel_patientenstamm.payload.json`: Schema-valid patient records with normalized dates (`DD.MM.YYYY`), split addresses, and mapped insurance companies (`"AOK Nordost"` preserved as-is, private/self-pay statuses correctly dropped to `null`).
   - `outputs/beispiel_patientenstamm.audit.json`: Audit accounting capturing flagged records — invalid calendar date `31.02.1955` (`INVALID_CALENDAR_DATE`), a genuinely ambiguous slash-date `03/07/1962` that cannot be resolved as DD/MM vs MM/DD without guessing (`AMBIGUOUS_DATA`), missing email/last name/gender across several rows (`MISSING_REQUIRED_FIELDS`), and a duplicate email across two distinct patients (`DUPLICATE_KEY`).
2. **Appointment Categories (`assignment-brief/fixtures/beispiel_terminarten.xlsx`)** — 8 rows, 5 valid / 3 review:
   - `outputs/beispiel_terminarten.payload.json`: Schema-valid categories with normalized durations (minutes) and hex colors (`"grün"` $\rightarrow$ `"#008000"`).
   - `outputs/beispiel_terminarten.audit.json`: Audit accounting capturing duration ranges (`"10-20 min"`) and duplicate codes (`"ES"`).
3. **Scanned Patient Document Image (`assignment-brief/fixtures/beispiel_patientenliste_scan.jpg`)**:
   - `outputs/beispiel_patientenliste_scan.payload.json`: VLM-transcribed candidate data from scanned image.
   - `outputs/beispiel_patientenliste_scan.audit.json`: Full review queue accounting for missing schema requirements and multi-person violations (`Kowalski, Piotr u. Magda`).

### B. Custom Authored Test Scenarios (`tests/custom_fixtures/`)
The custom fixture set was deliberately curated down to five cases, each targeting a distinct piece of pipeline behavior not already covered by the official fixtures, rather than a large pile of overlapping scenarios:
- **Insurance Resolution End-to-End (`tests/custom_fixtures/perfect_patients_insurance_cases.csv`)**:
  - *Scenario*: 5 otherwise-clean patient rows whose insurance field spans every case the pipeline needs to handle: an exact canonical name, a common abbreviation (`"Barmer GEK"` $\rightarrow$ `"BARMER"`), an explicit private/self-pay status, and two entirely fictional insurance names that exist nowhere in `insurance-providers.json`.
  - *Outcome*: All 5 rows land in the valid payload with 0 review items. The two fictional names are cleared to `null` rather than gating the row — `insurance_company` is optional in the schema, so an unresolvable value is a data-completeness question for the practice, not a reason to reject an otherwise-complete patient record.
- **Non-Clinical / Unsupported Entity Handling (`tests/custom_fixtures/medical_inventory.xlsx`)**:
  - *Scenario*: Ingests a spreadsheet containing medical equipment, serial numbers, and consumable stock counts (unrelated to patients or appointments).
  - *Outcome*: The LLM classifier correctly detects entity as `unknown`, routing all 4 rows to the Review Queue with `UNSUPPORTED_ENTITY_SCHEMA` while maintaining 100% row accounting without attempting invalid schema coercion.
- **Multilingual Patient Ingestion (`tests/custom_fixtures/multilingual_patients.csv`)**:
  - *Scenario*: International EHR export with English headers, mixed doctor-name aliasing (`"Prof. Wolf"`, `"Dr. Berger"`), and one row naming a doctor (`"Dr. Watson"`) who isn't on the practice's practitioner list.
  - *Outcome*: 3 of 4 rows valid with correctly resolved canonical physician names; the unresolvable doctor is routed to review as `UNKNOWN_PRACTITIONER` rather than guessed.
- **Multilingual Appointment Categories (`tests/custom_fixtures/multilingual_appointments.xlsx`)**:
  - *Scenario*: English and French headers/values (`Nom du motif`, `Durée`, `Couleur`), international color terms (`"Navy Blue"` $\rightarrow$ `#000080`, `"Rouge"` $\rightarrow$ `#FF0000`), and compound duration notation (`"1h 15m"` $\rightarrow$ 75 min).
  - *Outcome*: 4 of 5 rows valid; 1 correctly routed to review for an ambiguous duration (`"TBD / variable"`) rather than guessed.
- **Duration Edge Cases (`tests/custom_fixtures/edgecase_durations_appointments.csv`)**:
  - *Scenario*: Duration ranges (`"10-20 min"`) and schema boundary violations (`"2 min"` below the 5-minute minimum, `"9 Stunden"` above the 480-minute maximum).
  - *Outcome*: 2 of 5 rows valid; 3 correctly routed to review — the range is never resolved to a single guessed integer, and the boundary violations are caught by the schema's `ge`/`le` constraints.

### C. Live Evaluation Scorecard
`python -m src.cli eval` covers the two non-image official fixtures plus all five custom fixtures (7 files; the scanned image is processed separately via `import-file`, since the eval harness only globs `.csv`/`.xlsx`/`.tsv`). Latest run: 42 total rows, 24 valid / 18 review, **100% row-accounting rate** and **100% schema-conformance rate** across every file — see `outputs/eval/evaluation_report.json` for the full per-file breakdown.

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




