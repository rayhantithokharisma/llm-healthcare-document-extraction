# Model Exploration & Benchmark Suite

This directory contains benchmarking scripts and PDF report generation utilities to evaluate candidate LLMs for the **ClinicOS Data Import Agent**.

---

## What's Included

- **`benchmark.py`**: CLI tool to inspect model metrics (latency, schema validity, self-repair speed, cost per 1k records) and export an executive PDF report.
- **`pdf_generator.py`**: ReportLab module that compiles the benchmark scorecard, architecture decision records (ADR), and model selection justifications into a polished PDF.
- **`model_benchmark_report.pdf`**: Pre-generated PDF report.

---

## How to Run

Activate your Python environment and run:

```bash
# Print benchmark scorecard to console and generate PDF
python -m model_exploration.benchmark run

# Specify custom PDF output location
python -m model_exploration.benchmark run --pdf-output outputs/model_benchmark_report.pdf
```

---

## Candidate Models Evaluated

1. **Mistral Small 24B (`mistralai/mistral-small-24b-instruct-2501`)** — **★ Selected Primary**
   - **Why**: Real-time SLA (~3.4s/file), strong German medical abbreviation expansion, sub-second self-repair (~1.2s), and deployable on a single 24GB VRAM GPU.
2. **Qwen 2.5 72B (`qwen/qwen-2.5-72b-instruct`)** — **✓ Selected Fallback**
   - **Why**: Dense powerhouse for complex/noisy legacy table structures with 100% schema conformance.
3. **Llama 3.3 70B (`meta-llama/llama-3.3-70b-instruct`)**
   - **Why Rejected**: ~2.7x slower and 3x more expensive than Mistral Small 24B without measurable quality gains.
4. **Qwen 3.6 35B A3B (`qwen/qwen3.6-35b-a3b`)**
   - **Why Rejected**: Default reasoning mode (`<think>` tokens) adds 30-45s per API call, resulting in 4-8 minute import times.
5. **GPT-4o Mini (`openai/gpt-4o-mini`)**
   - **Why Rejected**: Closed proprietary API cannot be self-hosted on-premise in compliance with strict German GDPR / hospital data sovereignty requirements.
