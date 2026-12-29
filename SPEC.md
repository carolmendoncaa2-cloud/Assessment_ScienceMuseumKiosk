# Application & Data Specification (`SPEC.md`)

## 1. Exhibition Profile & Design Decisions

* **Project Goal:** Build an engaging, museum-grade interactive exhibition kiosk showcasing the Science Museum Group's *Computing & Data Processing* collection (`Computing and Data Processing Exhibits.csv`).
* **Target Hardware & Orientation:** Landscape single-user touchscreen kiosk (`16:9`, `1920×1080+`), launched in fullscreen browser kiosk mode.
* **Exhibition Setting & Dwell Time:** Dedicated gallery station optimized for **3–7 minute** dwell times with progressive disclosure (quick visual hooks first, optional technical/historical deep dives).
* **Primary Audience:** Mixed general visitors and families (plain-language summaries paired with optional deeper curatorial metadata and component views).
* **Technology Stack (100% Python):**
  * **UI & Server:** **NiceGUI** (pure Python reactive web UI running locally in fullscreen kiosk browser mode, with built-in timers, modals, responsive CSS Grid/Flexbox layouts, and static asset serving).
  * **ETL & Assets:** Python standard library (`csv`, `json`, `re`, `pathlib`, `urllib`) + `qrcode` (in-memory/SVG QR handoff) and `pytest` for ETL/UI verification.
  * **Storage:** Build-time generated `data/exhibits.json` + locally cached thumbnails in `assets/images/` (no external database server required).

---

## 2. Source Data Profile & Curation Rules

* **Source file:** `Computing and Data Processing Exhibits.csv` (`1,089` rows, `16` columns)
* **Strengths:** 100% populated `uid`, `identifier`, `title`, `description`, `object_name`, `image`, and `image_url`; strong `date` (`79.2%`) and `maker` (`78.8%`) coverage; dense sub-collections (CTL 48K minicomputer, BBC micro:bit prototypes, calculators, 3D printing, Manchester/British computing).
* **Default Exclusions (Gated in ETL, Not Deleted from CSV):**
  1. **Unlicensed records (`licence_verified = False`, excluded from kiosk display by default):**
     * `1956-152` (ACE pilot model — NPL/Woodger archive rights unverified)
     * `2010-5003` (iPod 3rd Generation — missing licence, copyright, and credit)
     * `Y2005.95.1` (A.G. Thornton Drawing Set — missing licence)
     * `Y1990.145` (Ferranti Argus 200 Computer — missing licence)
  2. **Sensitive & peripheral off-topic outliers (`curatorial_included = False`, excluded by default):**
     * `2015-255` (*3D Printed Gun* — sensitive exhibit)
     * Set-top TV receivers/accessories: `2006-3/1`–`2006-3/4` (Sky+ receiver, cables, remote, packaging), `2006-2` (Sky Digibox), `2014-40` (BT Voyager 2000 interactive TV), `2014-78 Pt1`/`Pt2` (ONdigital set-top box & keyboard), `2014-111` (YouView box), `2014-139` (Nokia Mediamaster), `2013-206` (ON Digital decoder card)
     * Non-computing industrial/drafting outliers: `2015-252` (offshore oil elastopipe fitting), `Y1977.10` & `Y2005.95.1` (A.G. Thornton Drawing Sets)
     * **Included by curatorial confirmation:** `2021-559` (*£50 banknote featuring Alan Turing*, with `/1` and `/3` nested underneath) remains included for the 2020s timeline and Manchester/British Computing Heritage trail.

---

## 3. Python Data Processing Pipeline (`etl.py`)

Raw CSV rows **must never be modified or hard-deleted**. Running `python etl.py` reads `Computing and Data Processing Exhibits.csv` with Python's RFC-4180 `csv.DictReader` and outputs `data/exhibits.json`.

### 3.1 Field Cleaning & Normalization
1. **`object_name` deduplication & overrides:**
   * Split on `;`, strip whitespace, deduplicate case-insensitively, and merge singular/plural equivalents (e.g., `calculator` / `calculators`, `personal computer` / `personal computers`).
   * Apply explicit tag overrides for known misclassifications documented in [`sometimes-soon/errors.md`](./sometimes-soon/errors.md):
     * `1983-1438` (IBM System 360/195) → `mainframe computer` (instead of `personal computer`)
     * `BBC micro:bit` boards (40 rows) → `microcontroller` (instead of `computer memory`)
     * `2015-263`, `2015-264`, `2015-265` (3D printed ankle-foot orthotics) → `orthotic / medical implant` (instead of `foot`)
2. **Delimiter normalization (`material`, `place`, `maker`):** Parse both `;` and `,`-separated lists without splitting hierarchical place strings (e.g., `"Salford, Greater Manchester, England, United Kingdom"`). Map `Unknown place` / `Unknown maker` / blank fields cleanly to `None` or `"Unknown"` display fallbacks.
3. **Date parsing:** Extract `year_start`, `year_end`, `decade`, and `is_circa` boolean from free-text `date` strings (handling `circa 1940s-circa 1950s`, ranges like `1971-1978`, and multi-year strings like `1984; 1983`). Preserve raw `date` string for display.
4. **Maker canonicalization:** Group alias variants (e.g., `IBM` ↔ `International Business Machines Corporation`, `Ferranti Computer Systems Ltd` ↔ `Ferranti Computer Systems Limited`, `Casio Computer Company Ltd` ↔ `Casio Computer Company Limited`) into canonical filter keys.
5. **Text & attribution cleanup:** Collapse double spaces (114 rows), normalize embedded `\r`/`\n` in descriptions, and standardize `image_copyright` typos (`Londonne`, `Musuem`) in display strings.

### 3.2 Grouping & Parent–Child Hierarchy
1. **Batch collapsing:** Group exact `(title, description)` series (31 pairs covering 126 rows, e.g., 18 TI-59 programme card books, 15 CTL cables, 12 CTL PCB retention bars) into one representative record with `batch_children` for gallery inspection.
2. **Parent–child nesting:** Link child parts (`/` or `Pt` or `.N` suffixes where a parent `identifier` exists—31 families, including the 86-row `Y1984.170` CTL 48K minicomputer family) under `parent_uid` so top-level browse views stay uncluttered while supporting component drill-down.
3. **Distinct artifacts kept separate:** Preserve separate items sharing generic titles (e.g., 8 distinct `Mechanical Calculator` records with different dates/makers).

### 3.3 Processed JSON Record Schema (`data/exhibits.json`)
```json
{
  "uid": "co8405935",
  "identifier": "Y1984.170",
  "title": "minicomputer",
  "summary": "48K minicomputer, made by Computer Technology Ltd...",
  "description": "...",
  "broad_category": "Computers & Micros",
  "object_types": ["minicomputer"],
  "materials": [],
  "date_display": "1972",
  "year_start": 1972,
  "year_end": 1972,
  "decade": 1970,
  "is_circa": false,
  "places": ["Hemel Hempstead, Hertfordshire, England, United Kingdom"],
  "makers_display": ["Computer Technology Ltd"],
  "makers_canonical": ["Computer Technology Ltd"],
  "local_image": "/assets/images/co8405935.jpg",
  "image_url": "https://coimages.sciencemuseumgroup.org.uk/...",
  "image_licence": "CC BY-NC-SA 4.0",
  "image_licence_url": "https://creativecommons.org/licenses/by-nc-sa/4.0/",
  "image_copyright": "© The Board of Trustees of the Science Museum",
  "image_credit": "Science Museum Group",
  "licence_verified": true,
  "curatorial_included": true,
  "parent_uid": null,
  "child_uids": ["co8405864", "..."],
  "batch_uids": [],
  "story_trails": ["ctl-minicomputer", "manchester-british-heritage"]
}
```

---

## 4. Kiosk Screen Architecture & Core Views (16:9 Landscape)

Navigation stays **flat (2–3 taps max)** with a persistent top bar containing **Home**, **Back**, current mode tabs (**Curiosity Wall**, **Timeline**, **Story Trails**), **Accessibility Controls** (Text Size, High Contrast), and **Language Toggle** (when localized strings are enabled).

### View 1: Silent Attract Screen
* High-contrast, slow-motion visual mosaic cycling curated exhibit thumbnails and short curiosity prompts (e.g., *"From brass gears to pocket computers — Touch anywhere to explore"*).
* Zero audio output so nearby gallery exhibits remain undisturbed.

### View 2: Visual Curiosity Wall & Faceted Explorer *(Primary Browse)*
* Landscape multi-column image card grid (`16:9` optimized, e.g., 4 cards across) with a **"Surprise Me"** random spotlight button and zero-typing discovery UX (no free-text search bar or material dropdown).
* Touch-friendly filter bar:
  * **One-tap Object Type pills** consolidating `361` raw tags into 8 visitor-friendly categories (`Computers & Micros`, `Calculators`, `Components & Storage`, `Peripherals & Input`, `Software & Documents`, `3D Printing & Medical`, `Biometrics & Robotics`, `Memorabilia & Other`) with live counts.
  * **Era** selector (`All Eras`, 6 historical eras, `Undated`) and **Maker** selector (canonical makers with `≥3` exhibits and counts).
* Defaults to top-level curated exhibits (`licence_verified == True`, `curatorial_included == True`, child/batch parts collapsed behind parent cards).

### View 3: Interactive Computing Timeline (`1830`–`2023`)
* Horizontal scrubbable timeline tailored to `16:9` landscape width, grouped into 6 eras:
  1. `1830–1949` Mechanical & Early Computing
  2. `1950–1969` Mainframes & Valves
  3. `1970–1979` Minicomputers & Calculators
  4. `1980–1989` Home Micros & Personal Computers
  5. `1990–2009` Portables, Web & Biometrics
  6. `2010–2023` Making, 3D Printing & Connected Tech
* Includes an **"Undated Archive"** drawer so the `226` undated items remain browsable.

### View 4: Curated Story Trails *(Guided Narratives)*
Six themed trails built directly from dense collection clusters:
1. **Anatomy of a Minicomputer (`Y1984.170`):** Explore the 86-part CTL 48K minicomputer family (CPU boards, disk drives, cables, retention bars, rollers).
2. **How Prototypes Become Products (`BBC micro:bit`):** Step through the development boards (`Green Boards` → `Anon Board` → `Farnell 550` → `Noir` → `Snow` → `Launch Board`).
3. **Desk to Pocket (Calculators):** Mechanical Brunsviga → ANITA Sumlock prototype → HP-35 → sectioned Sinclair Executive → LCD pocket calculators.
4. **Shrinking Memory & Storage:** Punched cards → EDSAC mercury delay tube → DEUCE magnetic drum → IBM ferrite core → Intel 8008/8080 silicon wafers.
5. **Computing in the Physical World:** 3D-printed bone scaffolds/orthotics, Salford robotic arm (`2003`), and biometric readers.
6. **Manchester & British Computing Heritage:** Ferranti, Manchester/Salford/Wythenshawe, CTL, Sinclair, Acorn, NPL ACE, LEO, and ERNIE I.

### View 5: Exhibit Detail Modal *(Progressive Disclosure & QR Handoff)*
* **Two-column 16:9 layout:** Left column displays the cached photo + attribution (`image_credit`, `image_copyright`, `CC BY-NC-SA 4.0`); right column shows a concise hook, structured metadata badges (`date`, `maker`, `place`, `material`), and expandable **"More Details"** / **"Parts in This Set"** component drill-down (chosen instead of extreme micro-zoom due to `medium_thumbnail_*` resolution).
* **QR Code "Send to Phone":** Generates a QR code linking to the exhibit's Science Museum Group Collection record (`https://collection.sciencemuseumgroup.org.uk/objects/{uid}`) so visitors can save it for later reading.

### Out of Scope for v1 *(Future Enhancements)*
* **"Guess the Artifact / Era" Quiz** & **"Then vs. Now" Split-Screen** comparisons.
* **Geographic Innovation Map** (deferred because `33.2%` of rows lack `place` metadata and granularity varies).

---

## 5. UX, Ergonomics & Non-Functional Requirements

* **Dwell Time & Inactivity Reset:**
  * Designed for **3–7 minute** unhurried exploration with progressive disclosure.
  * NiceGUI `ui.timer` tracks inactivity; after **60 seconds** (configurable `45–90s`) with no touch/click events, shows a **10-second *"Still exploring?"*** modal before resetting filters/scroll and returning to the Attract Screen.
* **Touch Ergonomics & ADA / WCAG Alignment:**
  * Touch targets `≥48×48px` minimum (`~75 mm` / `3 in` for primary navigation and filter pills) with generous spacing.
  * Primary controls positioned within comfortable reach (`15–48 in` on physical 16:9 kiosk mounts).
  * Built-in **High Contrast** mode, **Font Size** toggle (`Normal` / `Large`), non-color-only status indicators, and plain-language labels.
* **Offline-First Media & Caching:**
  * Run a Python asset pre-fetcher to cache `image_url` thumbnails locally under `assets/images/` (excluding unverified items), with graceful local SVG fallback if an image fails to load.
* **Privacy-Safe Analytics:**
  * Log anonymous local session events (view switches, trail opens, top exhibits, idle resets) to a local JSONL/SQLite log—no visitor PII stored.

---

## 6. Proposed Python Repository Layout

```text
Assessment_ScienceMuseumKiosk/
├── Computing and Data Processing Exhibits.csv   # Read-only raw source data
├── etl.py                                       # Python CSV cleaner, grouper & image cacher
├── app.py                                       # NiceGUI kiosk entrypoint (16:9 fullscreen)
├── requirements.txt                             # nicegui, qrcode, pillow, pytest
├── data/
│   └── exhibits.json                            # Generated normalized exhibition dataset
├── assets/
│   ├── placeholder.svg                          # Offline SVG fallback image
│   └── images/                                  # Locally cached exhibit thumbnails (gitignored)
├── ui/
│   ├── __init__.py
│   ├── attract.py                               # Silent attract-mode loop
│   ├── wall.py                                  # Visual Curiosity Wall & facet filters
│   ├── timeline.py                              # 1830–2023 horizontal timeline view
│   ├── trails.py                                # 6 curated Story Trails
│   ├── detail_modal.py                          # Progressive detail, component drill-down & QR
│   └── state.py                                 # Inactivity timer, accessibility & analytics
├── tests/
│   ├── test_etl.py                              # ETL invariant tests
│   └── test_app.py                              # Catalog, state, QR & UI render tests
├── README.md
├── SPEC.md
├── AGENTS.md
└── sometimes-soon/
    └── errors.md
```
