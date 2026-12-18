# Application & Data Specification (`SPEC.md`)

## 1. Purpose & Target Context

Build an engaging, accessible, museum-grade interactive kiosk application showcasing the **1,089** computing and data-processing artifacts in `Computing and Data Processing Exhibits.csv`. The application should serve walk-up museum visitors, families, and school groups while preserving curatorial accuracy, parent–child artifact relationships, and image attribution requirements.

---

## 2. Source Data Profile & Gaps

* **Source file:** `Computing and Data Processing Exhibits.csv` (1,089 rows, 16 columns)
* **Strengths:**
  * 100% populated `uid`, `identifier`, `title`, `description`, `object_name`, `image`, and `image_url`.
  * Strong `date` (79.2%) and `maker` (78.8%) coverage.
  * Rich sub-collections (CTL 48K minicomputer parts, BBC micro:bit prototypes, calculators, 3D printing, Manchester/British computing).
* **Constraints to handle in software:**
  * `20.8%` (226 rows) lack `date`; `33.2%` (362 rows) lack `place`; `45.5%` (496 rows) lack `material`.
  * `object_name` repeats its term on `100%` of rows (e.g., `personal computer; personal computer`).
  * `95` rows have identical `title` and `description`.
  * `227` rows share a `title` with at least one other row (including `126` rows across 31 exact `(title, description)` batch pairs).
  * `4` records lack `image_licence` / `image_licence_url` (see `sometimes-soon/errors.md`).

---

## 3. Data Processing & Deduplication Pipeline

Raw CSV rows **must not be hard-deleted**. Instead, a build-time or ingestion ETL script should generate a normalized exhibition dataset (e.g., JSON or SQLite) applying these rules:

### 3.1 Field Cleaning & Normalization
1. **`object_name` deduplication:** Split on `;`, trim whitespace, deduplicate case-insensitively, and map singular/plural equivalents (e.g., `calculator` / `calculators`, `personal computer` / `personal computers`) to canonical display tags.
2. **Delimiter normalization (`material`, `place`, `maker`):** Handle both `;` and `,`-separated lists without breaking hierarchical place strings (e.g., `"Salford, Greater Manchester, England, United Kingdom"`).
3. **Date parsing:** Extract structured `year_start`, `year_end`, `decade`, and `is_circa` boolean from free-text `date` strings (including special handling for `circa 1940s-circa 1950s` and semicolon-separated years like `1984; 1983`). Keep raw `date` for display.
4. **Maker & place canonicalization:** Map alias variants (e.g., `IBM` ↔ `International Business Machines Corporation`, `Ferranti Computer Systems Ltd` ↔ `Ferranti Computer Systems Limited`) to canonical filter keys while preserving original labels.
5. **Whitespace cleanup:** Collapse double spaces (present in 114 rows) and normalize embedded `\r`/`\n` characters in `description`.

### 3.2 Grouping & Hierarchy (Instead of Row Deletion)
1. **Batch collapsing:** Group exact `(title, description)` series (31 pairs covering 126 rows, e.g., 18 TI-59 programme card books, 15 CTL cables, 12 CTL PCB retention bars) into a single browse card with a *"18 items in set"* gallery drawer.
2. **Parent–child nesting:** Link sub-parts (`/` or `Pt` or `.N` suffixes where a parent `identifier` exists—31 families, including the 86-row `Y1984.170` CTL minicomputer family) under a `parent_id` so top-level browsing shows curated exhibits while allowing drill-down into components.
3. **Distinct artifact preservation:** Keep separate items that share generic titles (e.g., 8 distinct `Mechanical Calculator` items with different descriptions, makers, and dates).
4. **Series showcase option:** Tag the 39 `BBC micro:bit computer memory` prototype rows (across 34 descriptions) as a sequenceable prototype gallery.

### 3.3 Licensing & Asset Caching
* Attach `image_licence`, `image_licence_url`, `image_copyright`, and `image_credit` to every exhibit record.
* Flag records missing `image_licence` (`1956-152`, `2010-5003`, `Y2005.95.1`, `Y1990.145`) via a `licence_verified: false` flag so kiosks can exclude them unless cleared by museum staff.
* Support pre-fetching/caching `image_url` thumbnails locally for offline kiosk reliability.

---

## 4. Proposed Interactive Kiosk Modes

### Mode A: Visual "Curiosity Wall" & Faceted Explorer *(Primary Browse)*
* Full-screen responsive image grid with a **silent Attract Mode** loop (slow-moving collection highlights + *"Touch to explore"* prompt) and a *"Surprise Me"* random spotlight.
* **Progressive disclosure & shallow navigation:** Keep navigation flat (2–3 taps max from Home with persistent **Home** and **Back** buttons). Show a photo + concise 1–2 sentence hook first, letting visitors expand full specifications, provenance, and related items on demand.
* Touch-friendly filter chips: **Era/Decade**, **Object Type** (normalized `object_name`), **Maker**, **Material**, and full-text search across `title`/`description`.
* Default view hides collapsed sub-parts/batches behind parent cards to avoid clutter, offering **component drill-down** inside parent cards (preferable over deep pinch-to-zoom because source images are `medium_thumbnail_*` resolution).
* **QR Code "Send to Phone" handoff:** Every exhibit detail card generates a QR code (linking to the corresponding Science Museum Group Collection record via `uid`) so visitors can bookmark items for reading after leaving the kiosk.

### Mode B: Interactive Computing Timeline (`1830`–`2023`)
* Scrubbable era bands: *1830–1949 Mechanical & Early Theory*, *1950–1969 Mainframes & Valves*, *1970–1979 Minicomputers & Calculators*, *1980–1989 Home Micros & PCs*, *1990–2009 Portables, Web & Biometrics*, *2010–2023 Making, 3D Printing & AI/IoT*.
* Optional *"Undated Archive"* drawer so the 226 undated records remain discoverable.

### Mode C: Curated Story Trails *(Guided Narratives)*
1. **Anatomy of a Minicomputer (`Y1984.170`):** Interactive component explorer across the 86 CTL 48K minicomputer records.
2. **Prototyping in Action (`BBC micro:bit`):** Step through the 40 prototype boards (`Green Boards` → `Anon Board` → `Farnell 550` → `Noir` → `Snow` → `Launch Board`).
3. **Desk to Pocket (Calculators):** Mechanical → ANITA Sumlock → HP-35 → sectioned Sinclair Executive → LCD pocket calculators.
4. **Shrinking Memory:** Punched cards → mercury delay tubes → magnetic drum → ferrite core → silicon wafers → flash/micro:bit.
5. **Computing in the Physical World:** 3D-printed medical implants/orthotics, robotic arm, and biometric readers.
6. **Manchester & British Computing Heritage:** Ferranti, Manchester/Salford/Wythenshawe, CTL, Sinclair, Acorn, NPL ACE, LEO, ERNIE I.

### Mode D: Interactive Engagement Hooks
* **"Guess the Artifact / Era" Mini-Game:** Present an image + material/maker clue; visitor guesses decade or purpose and unlocks the full museum story.
* **"Then vs. Now" Split-Screen Comparison:** Curated pairs (e.g., *CDC 6600 (1968)* vs. *Raspberry Pi Zero (2015)*; *IBM Hand Card Punch (c.1950)* vs. *Capacitive Fingerprint Reader*).

### Mode E: Geographic Innovation Map *(Secondary Filter)*
* World map + UK regional zoom built from the 727 `place`-tagged records.
* Must clearly label coverage (`66.8%` of collection mapped) and normalize country vs. city granularity before plotting.

---

## 5. Market Research & Museum Kiosk UX Standards

Informed by interactive installations at technology museums (including the Science Museum London and Computer History Museum) and museum kiosk accessibility standards:

* **Attract Mode & Audio Discipline:**
  * Run a silent-by-default, high-contrast visual attract loop with slow motion and clear touch affordances (*"Touch to explore"*); avoid flashing animations or open-speaker audio that bleeds into the gallery.
* **Dwell Time & Auto-Reset:**
  * Support both **45–90 second** quick exploration loops (high-traffic browse/quiz) and **3–7 minute** deep dives (Story Trails), without requiring long standing reads.
  * Trigger an **inactivity reset** after **45–90 seconds** of no input, displaying a ~10-second *"Still exploring?"* countdown before returning cleanly to the attract screen.
* **Touch Ergonomics & Universal Accessibility (ADA / WCAG Alignment):**
  * **Generous touch targets:** Minimum `48×48px` hit areas with ample padding; target ~`75 mm` (`3 in`) width for primary kiosk actions to accommodate tremors and varying touch precision.
  * **Reachability:** Place primary navigation and interactive controls within ADA wheelchair reach ranges (`15–48 in` from the floor) on physical kiosk hardware.
  * **Visual & language inclusivity:** Provide a high-contrast mode, dynamic font-size scaling, non-color-only status cues, plain-language copy, and a top-bar **multilingual toggle** where relevant. Any future audio/video additions must include captions and headphone/directional audio support.
* **Offline-First Reliability & Attribution:**
  * Pre-cache `image_url` thumbnails locally so the kiosk never fails if external network access to `coimages.sciencemuseumgroup.org.uk` is unavailable.
  * Every image modal/card must display `image_credit`, `image_copyright`, and `image_licence` (`CC BY-NC-SA 4.0`).
* **Privacy-Safe Analytics & Data Integrity:**
  * Log anonymous interaction metrics (most-tapped exhibits, story trail completion, idle resets, language selection) to guide curatorial updates without collecting visitor PII.
  * Preserve `Computing and Data Processing Exhibits.csv` as read-only source data; keep all ETL transformations deterministic and reproducible.
