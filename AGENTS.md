# Agent Guidelines (`AGENTS.md`)

Instructions and repository invariants for AI coding agents and developers working in `Assessment_ScienceMuseumKiosk`.

---

## 1. Repository Purpose & Source of Truth

* This repository houses the dataset and planning/specification artifacts for a **100% Python (NiceGUI)** museum exhibition kiosk targeting a **16:9 landscape touchscreen**, based on the Science Museum Group Collection.
* **`Computing and Data Processing Exhibits.csv` is the canonical raw input.** Never overwrite, row-delete, or manually mutate it in-place when building application features. Write a separate Python ETL script (`etl.py`) that outputs processed data (`data/exhibits.json`) while leaving the raw CSV untouched.

---

## 2. Data Invariants & Known Pitfalls

Before writing parsers, UI components, or analytics for `Computing and Data Processing Exhibits.csv`, account for these verified facts:

1. **No row-level duplicates, heavy part nesting:**
   * All `1,089` rows have unique `uid` and `identifier` values. Do **not** drop rows by title.
   * Group exact `(title, description)` batches (31 pairs, 126 rows) and parent–child accession hierarchies (31 families, including the 86-row `Y1984.170` CTL minicomputer set) in the presentation/data layer instead.
2. **`object_name` duplication & misclassifications:**
   * `1,089/1,089` rows repeat their `object_name` token via `;` (e.g., `calculator; calculator`). Always split and deduplicate.
   * Some `object_name` tags in the raw data are known to be inaccurate (e.g., `1983-1438` IBM System 360/195 tagged as `personal computer`; 40 `BBC micro:bit` boards tagged as `computer memory`; 3 ankle-foot orthotics tagged as `foot`). Apply explicit override mappings in ETL rather than trusting raw `object_name` blindly. See [`sometimes-soon/errors.md`](./sometimes-soon/errors.md).
3. **High missingness in secondary metadata:**
   * `material` is empty on `45.5%` of rows, `place` on `33.2%`, `maker` on `21.2%`, and `date` on `20.8%`. UI filters, maps, and timelines **must** gracefully handle empty/unknown values without crashing or silently hiding records.
4. **Inconsistent delimiters & date formats:**
   * `material`, `place`, and `maker` mix `;` and `,` delimiters; `place` uses commas inside hierarchical addresses (`City, County, Country`).
   * `date` includes ranges (`1971-1978`), `circa` prefixes, semicolon-separated years (`1984; 1983`), and textual decades (`circa 1940s-circa 1950s`). Never assume `date` casts cleanly to `int`.
5. **Multiline CSV fields:**
   * `15` descriptions contain embedded newline/carriage-return characters. Always use Python's RFC-4180 `csv` module (`csv.DictReader`), never naive `line.split(',')`.
6. **Image licensing, attribution & default exclusions:**
   * `1,085/1,089` images are licensed `CC BY-NC-SA 4.0`. Always render `image_credit` and `image_copyright` on detail views.
   * `4` records (`1956-152`, `2010-5003`, `Y2005.95.1`, `Y1990.145`) lack `image_licence`—gate them behind `licence_verified: false` and exclude them from the public kiosk by default alongside sensitive/off-topic outliers (`curatorial_included: false`, see [`SPEC.md`](./SPEC.md)).

---

## 3. Agent Rules & Behavioral Standards

### 3.1 Coding Standards
* **Clean, readable, standard module layout:** Structure Python modules consistently in the following order:
  1. Module docstring and imports
  2. Constants (`UPPER_SNAKE_CASE`)
  3. Module-level / global configuration variables (kept minimal)
  4. Helper functions and classes (`snake_case` for functions/variables, `PascalCase` for classes, with concise docstrings)
  5. `main()` entrypoint function
  6. `if __name__ == "__main__": main()` guard
* **Consistent naming & zero duplication:** Follow PEP 8 naming conventions across all files, reuse existing helper functions and NiceGUI UI components wherever possible, and extract shared logic rather than duplicating code blocks.
* **Accessible, offline-resilient kiosk code:** Ensure UI components support large touch targets, keyboard/screen-reader accessibility, idle inactivity resets, and local cached image fallbacks.

### 3.2 General Behavior
* **Understand before editing:** Read relevant code, documentation, and dataset constraints before making changes.
* **Do not make assumptions:** Always consult [`README.md`](./README.md), [`SPEC.md`](./SPEC.md), and [`sometimes-soon/errors.md`](./sometimes-soon/errors.md) to confirm requirements, data shapes, and curatorial exclusions.
* **Propose first & clarify ambiguity:** Explain the proposed implementation approach prior to editing files, and ask the user for clarification whenever requirements or edge cases are ambiguous.

### 3.3 Project Structure
* **Follow existing layout & keep docs in sync:** Adhere to the project folder and module layout defined in [`SPEC.md`](./SPEC.md) (`etl.py`, `app.py`, `ui/`, `data/`, `assets/`, `tests/`), and update [`README.md`](./README.md), [`SPEC.md`](./SPEC.md), and [`sometimes-soon/errors.md`](./sometimes-soon/errors.md) whenever functionality or newly discovered data issues change.
* **No unnecessary files or folders:** Do not create extra directories, temporary scratch files, or redundant modules outside the agreed structure.
* **Keep the stack pure Python:** Implement ETL, UI (**NiceGUI**), QR generation, and tests in Python without introducing a separate JavaScript/Node build unless explicitly requested.

### 3.4 Restrictions
* **Preserve existing functionality:** Never delete or disable existing features without explicit user permission.
* **Protect existing files & dependencies:** Do not overwrite existing files unintentionally (especially `Computing and Data Processing Exhibits.csv`, checking `git diff` before commits) and do not introduce new third-party dependencies without permission or clear explanation.
* **Protect sensitive information:** Never expose credentials, API keys, tokens, private paths, or visitor PII in code, logs, analytics, or commits.

### 3.5 Testing & Verification
* **Test all significant changes:** Write and run automated tests (`pytest`) and runtime/smoke checks for ETL, grouping, licensing filters, and UI behavior after changes.
* **Verify before claiming completion:** Check for syntax, runtime, and data-invariant errors before marking any task complete.
* **Report tests & limitations transparently:** Explicitly explain which tests were executed, their exact scope/results, and any remaining limitations, edge cases, or errors.

### 3.6 Communication
* **Summarize changes clearly:** Provide a concise summary of all modified/created files and behaviors after completing a task.
* **Explain technical decisions:** Document and explain meaningful architectural choices, trade-offs, and data-handling rules.
* **Never claim unverified success:** Never state that code, tests, or builds work until you have run and directly observed the verification output.
