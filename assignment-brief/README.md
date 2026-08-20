# Take-Home Task: Data Import Agent

**NoscAi (ClinicOS) · AI Engineer · take-home exercise**

## Background

Medical practices that switch to ClinicOS bring their existing data with them: patient records, appointment categories and more, exported from a dozen different legacy practice-management systems. These exports are consistently messy. Column names vary by system and language, dates arrive in German formats, phone numbers come in every imaginable style, and encodings mangle umlauts.

Today, converting such files into something our import API accepts is manual work. We want an agent to do it.

## The task

Build an LLM-powered agent that accepts arbitrary CSV or Excel files containing patient or appointment-category data and converts them into payloads that validate against the schemas in `import-spec/`.

The agent should:

1. **Ingest** a CSV or XLSX file it has never seen before.
2. **Infer the mapping** from source columns to the fields of one of the two target schemas. Deciding which entity a file contains is part of the job.
3. **Transform the data**: type coercion, date normalization, enum matching, splitting or merging columns where needed.
4. **Surface ambiguity**: when a column can't be mapped confidently, or a value doesn't fit, the agent must flag it for human review instead of guessing silently. An interactive prompt or a generated review report are both fine.
5. **Validate and repair its own output** against the provided JSON Schema, retrying with the validation errors as feedback. The loop must be bounded.
6. **Account for every row**: each input row ends up either in a valid payload, in the review queue, or in an error report with a reason. Nothing is dropped silently.

You also build an **evaluation harness**: a single command that runs your agent against the provided fixtures (plus at least three test cases you author yourself) and reports mapping-accuracy metrics. How you define and measure accuracy is part of the exercise.

## What's in this repository

- `import-spec/`: JSON Schemas, reference data and import rules for the two target payload types (patients, appointment categories)
- `fixtures/`: sample export files of varying messiness

You will also receive an API key for open-weight models via OpenRouter (sent separately, usage-capped).

## Constraints

- **Open-weight models only.** Llama, Qwen, Mistral, DeepSeek and similar are all fine, whether through the provided OpenRouter key or locally via Ollama/vLLM. Do not use closed APIs (GPT, Claude, Gemini).
- **Use an open-source agent framework** of your choice: LangGraph, PydanticAI, smolagents, AG2, or anything else with an OSI-approved license. Your writeup should explain why you picked it.
- Any programming language. Python or TypeScript will give you the easiest ecosystem.
- AI coding assistants are allowed. You must be able to explain and defend every part of your submission in the follow-up call.

## Bonus (optional)

One fixture is not a spreadsheet at all: `fixtures/beispiel_patientenliste_scan.jpg` is a scanned printed patient list. Extending your agent to handle document images with a vision-capable open-weight model (Qwen2.5-VL, Llama 3.2 Vision, ...) is a bonus, not a requirement. The acceptance criteria below don't depend on it.

## Deliverables

1. **A repository** (private GitHub repo, invite the GitHub user named in our email) with a README that gets us from clone to running agent and eval without guesswork.
2. **A design writeup**, about one page: architecture, framework and model choice, tradeoffs you made, and what you would build next with more time.
3. **An eval report**: the output of your harness on the provided fixtures plus your own cases. Be ready to defend the numbers.

## Acceptance criteria

We consider the task complete when:

- [ ] Setup and run work by following the README alone.
- [ ] The agent produces schema-valid payload files for the provided fixtures.
- [ ] Every input row is accounted for: payload, review queue, or error report with a reason.
- [ ] At least one ambiguous case in the fixtures is demonstrably surfaced for review instead of silently guessed.
- [ ] The validation-repair loop exists, uses validator feedback, and terminates.
- [ ] The eval command runs end to end and reports meaningful accuracy metrics.
- [ ] The writeup covers framework choice, model choice, and known limitations honestly.

## What we are not looking for

- No web UI, no auth, no deployment setup. A CLI is fine.
- No perfect handling of every conceivable file. A clear failure with a good error message beats fake robustness.
- No gold-plating. The task is designed for roughly 8 to 12 focused hours. If you cut scope, say so in the writeup.

## Practicalities

- Submit within 7 days of receiving our email. If you need more time, tell us and we'll extend.
- Questions during the task are welcome and don't count against you: stefan.neumann@nosc.ai
- Next step after submission: a call where you walk us through the system and we dig into your choices.
