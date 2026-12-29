# Science Museum Kiosk — Computing & Data Processing Exhibition

An interactive **100% Python** museum exhibition kiosk project (using **NiceGUI**) built around the Science Museum Group Collection dataset (`Computing and Data Processing Exhibits.csv`), targeting a **16:9 landscape touchscreen** at a dedicated gallery station.

## Quick Start (100% Python / NiceGUI)

```bash
# 1. Create and activate virtual environment
python3 -m venv .venv
source .venv/bin/activate

# 2. Install dependencies
pip install -r requirements.txt

# 3. Build cleaned dataset & cache verified exhibit thumbnails locally
python etl.py --fetch-images

# 4. Run automated tests
python -m pytest -v

# 5. Launch the 16:9 kiosk application (http://127.0.0.1:8080)
python app.py
```

---

## Repository Contents

* [`Computing and Data Processing Exhibits.csv`](./Computing%20and%20Data%20Processing%20Exhibits.csv) — Source dataset containing **1,089** catalogued exhibit records from the Science Museum Group Collection.
* [`SPEC.md`](./SPEC.md) — Functional, curatorial, and data-pipeline specification for the interactive kiosk application.
* [`AGENTS.md`](./AGENTS.md) — Repository guidelines, data invariants, and workflow rules for AI coding agents and contributors.
* [`sometimes-soon/errors.md`](./sometimes-soon/errors.md) — Audit of known dataset errors, typos, misclassifications, licensing gaps, and pending data-hygiene tasks.

---

## Dataset Overview

* **Total Records:** 1,089 exhibits (`uid` and `identifier` are 100% unique)
* **Category:** `Computing & Data Processing` (all 1,089 rows)
* **Time Span:** `circa 1830` to `2023` (863 dated rows; peak eras in the 1970s, 1980s, and 2010s)
* **Geography:** 727 place-tagged records across 142 place strings (led by the United States, United Kingdom—especially Manchester, Salford, Hemel Hempstead, London, and Cambridge—and Japan)
* **Makers:** 858 maker-tagged records across 379 maker strings (including Computer Technology Ltd, Ferranti, Casio, Sinclair, IBM, Sharp, Intel, and Apple)
* **Media:** 100% of rows include `image` and `image_url` (`medium_thumbnail_*.jpg` on `coimages.sciencemuseumgroup.org.uk`); 1,085 of 1,089 carry `CC BY-NC-SA 4.0`

### Column Completeness

| Column | Populated | Unique | Notes |
| :--- | :--- | :--- | :--- |
| `uid` | 1,089 (100.0%) | 1,089 | Unique Science Museum object ID |
| `identifier` | 1,089 (100.0%) | 1,089 | Accession / part identifier |
| `title` | 1,089 (100.0%) | 913 | 4–137 chars (median 36) |
| `description` | 1,089 (100.0%) | 989 | 10–1,059 chars (median 85) |
| `category` | 1,089 (100.0%) | 1 | Always `Computing & Data Processing` |
| `object_name` | 1,089 (100.0%) | 427 | Object type tags (duplicated with `;` on every row) |
| `material` | 593 (54.5%) | 252 | Materials list (mixed `;` and `,` delimiters) |
| `date` | 863 (79.2%) | 233 | Years, ranges, and `circa` text |
| `place` | 727 (66.8%) | 142 | Country/city hierarchies (`13` are `Unknown place`) |
| `maker` | 858 (78.8%) | 379 | Manufacturers, designers, institutions |
| `image` | 1,089 (100.0%) | 1,072 | Relative image path |
| `image_url` | 1,089 (100.0%) | 1,072 | Full remote thumbnail URL |
| `image_licence` | 1,085 (99.6%) | 1 | `CC BY-NC-SA 4.0` (4 blank) |
| `image_licence_url` | 1,085 (99.6%) | 1 | Creative Commons URL (4 blank) |
| `image_copyright` | 1,088 (99.9%) | 8 | Mostly `© The Board of Trustees of the Science Museum` |
| `image_credit` | 1,088 (99.9%) | 5 | `Science Museum Group` / `Science Museum Group Collection` |

---

## Major Themes & Interactive Potential

The dataset naturally supports several exhibition stories and kiosk interactions (detailed in [`SPEC.md`](./SPEC.md)):

1. **Interactive Computing Timeline (`1830`–`2023`)** — Scrub from Babbage's Difference Engine and NPL's ACE pilot model to mainframes, 1980s home microcomputers, and modern hardware.
2. **Visual Curiosity Wall & Faceted Explorer** — Touch-friendly mosaic backed by cleaned `object_name`, `maker`, `material`, and era filters.
3. **Curated Story Trails:**
   * *Anatomy of a 1970s Minicomputer* (86 linked `Y1984.170*` CTL 48K minicomputer parts)
   * *How Prototypes Become Products* (40 `BBC micro:bit` development boards)
   * *Desk to Pocket: Evolution of Calculators* (~150 calculator items)
   * *Shrinking Memory & Storage* (punched cards, mercury delay lines, magnetic drums, ferrite core, silicon wafers)
   * *Beyond the Screen: 3D Printing, Biometrics & Robotics* (65 3D-printed artifacts, 24+ biometric readers, Salford robotic arm)
   * *Manchester & British Computing Heritage* (87 Manchester/Salford/Wythenshawe items, Ferranti, Sinclair, CTL, NPL, LEO)
4. **"Guess the Artifact / Era" Quiz & "Then vs. Now" Comparisons** — Family- and school-friendly kiosk hooks.

---

## Kiosk UX & Market Research Alignment

Informed by museum interactive benchmarks (such as the Science Museum London and Computer History Museum) and universal design standards, [`SPEC.md`](./SPEC.md) specifies a **NiceGUI (Python)** kiosk tailored for mixed visitors and families (`3–7 min` dwell time):
* **Core MVP Views:** Silent **Attract Loop**, **Visual Curiosity Wall** (one-tap broad Object Type pills, Era, Maker, and Surprise Me), **Interactive Computing Timeline (`1830`–`2023`)**, and **6 Curated Story Trails**.
* **Progressive Disclosure & QR Handoff:** Short initial cards (2–3 taps deep max) with expandable details, parent–child component drill-down suited to `medium_thumbnail_*` imagery, and QR codes to save items to a visitor's phone.
* **Accessibility & Offline Resilience:** `60s` inactivity reset (*"Still exploring?"*), large touch targets, high-contrast/font-scaling toggles, ADA reach-zone layout, local image caching, and anonymous usage analytics.
* **Default Curatorial Filtering:** Excludes the 4 records missing `image_licence` and sensitive/off-topic outliers by default in ETL while preserving the raw CSV untouched.

---

## Data Curation Principles

* **Do not hard-delete rows:** All 1,089 `uid` and `identifier` values represent distinct catalogued artifacts or sub-parts.
* **Clean within fields & group related items:** Strip duplicated `object_name` tokens, normalize delimiters/makers/dates, collapse exact `(title, description)` batch series (126 rows across 31 pairs), and nest child parts under parent exhibits (31 parent–child accession families).
* **Respect image licensing:** Attribute all `CC BY-NC-SA 4.0` images using `image_credit`/`image_copyright`, and review or exclude the 4 records missing `image_licence` before public display. See [`sometimes-soon/errors.md`](./sometimes-soon/errors.md) for the full list.
