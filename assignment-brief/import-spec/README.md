# Import spec

Each input file your agent processes becomes **one payload JSON file**:

- A file containing patient data → a payload validating against [`patients.schema.json`](patients.schema.json)
- A file containing appointment categories → a payload validating against [`appointment-categories.schema.json`](appointment-categories.schema.json)

Deciding which of the two entities an input file contains is part of your agent's job.

The patient schema mirrors the field set of the ClinicOS production patient import. The appointment category schema is modeled after ClinicOS concepts but simplified for this task.

## Reference data

- [`insurance-providers.json`](insurance-providers.json): the insurance companies known to the system. `insurance_company` must exactly match one of these names. Source files often carry abbreviations or outdated names ("TK", "Barmer GEK") — resolving them is your agent's job; an unresolvable value belongs in the review queue.
- [`practitioners.json`](practitioners.json): the practice's active practitioners. `main_physician` must exactly match one of these entries. When the source data does not identify a practitioner, the row belongs in the review queue — do not pick one.

## Import rules beyond the schemas

The schemas are necessary but not sufficient. A payload is only importable when it also satisfies these rules:

1. **Dates are real.** `birthday` must be an actual calendar date in the past. `31.02.1955` matches the pattern but is not importable.
2. **`email` is the unique patient key.** No two rows in a payload may share an email address.
3. **Phone numbers carry a country prefix.** When a source number has none, assume Germany (`+49`).
4. **Country defaults to the practice country.** When a source file carries no country information, use `de`.
5. **No duplicate appointment categories.** `external_code` must be unique within a payload.
6. **Trim whitespace** on every string value.
7. **One row, one record.** A source row describing more than one person cannot be imported as-is and belongs in the review queue.
8. **Unmapped source columns are reported.** Columns with no target field (free-text remarks, internal flags, ...) must be listed as unmapped in your review report, never silently dropped.

Anything that cannot be made to satisfy the schemas plus these rules without guessing belongs in your review queue or error report, with a reason.
