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

## 3. Working Conventions

* **Keep the stack pure Python:** Implement ETL, UI (**NiceGUI**), QR generation, and tests in Python without introducing a separate JavaScript/Node frontend build unless explicitly requested.

* **Keep raw data clean in git:** Check `git diff` before committing to ensure editor line-ending changes to `Computing and Data Processing Exhibits.csv` are not accidentally committed.
* **Track newly discovered data bugs:** Log any newly spotted dataset errors, broken image URLs, or curatorial anomalies in [`sometimes-soon/errors.md`](./sometimes-soon/errors.md).
* **Verify claims against actual files/scripts:** Do not hardcode exhibit counts or metadata assumptions without running a script against the CSV.
* **Keep UI/kiosk code accessible and offline-resilient:** Support local image caching/fallbacks, keyboard/touch accessibility, and idle reset for museum floor hardware.
