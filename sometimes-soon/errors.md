# Known Dataset Errors, Anomalies & Pending Cleanup (`sometimes-soon/errors.md`)

Audit of data-quality issues, misclassifications, licensing gaps, and formatting quirks identified in [`Computing and Data Processing Exhibits.csv`](../Computing%20and%20Data%20Processing%20Exhibits.csv) (1,089 total rows). Items logged here should be handled in ETL/normalization or resolved with curatorial review before production kiosk deployment.

---

## 1. Licensing & Copyright Gaps (High Priority for Public Display)

Four records are missing `image_licence` and `image_licence_url` (all other 1,085 rows are `CC BY-NC-SA 4.0`):

| Identifier | UID | Title | `image_copyright` | `image_credit` | Issue |
| :--- | :--- | :--- | :--- | :--- | :--- |
| `1956-152` | `co62349` | Automatic Computing Engine (ACE) pilot model, 1949 | `National Physical Laboratory/Woodger archive  www.npl.co.uk` | `National Physical Laboratory/Woodger archive  www.npl.co.uk` | Missing `image_licence` & `image_licence_url`; third-party archive rights need clearance |
| `2010-5003` | `co8190563` | iPod 3rd Generation | *(blank)* | *(blank)* | Missing `image_licence`, `image_licence_url`, `image_copyright`, and `image_credit` |
| `Y2005.95.1` | `co8413535` | A.G. Thornton Drawing Set | `© The Board of Trustees of the Science Musuem` | `Science Museum Group` | Missing `image_licence` & `image_licence_url`; typo `"Musuem"` in copyright |
| `Y1990.145` | `co8407729` | Ferranti Argus 200 Computer | `© The Board of Trustees of the Science Museum` | `Science Museum Group` | Missing `image_licence` & `image_licence_url` |

### Additional Copyright / Credit Anomalies
* **Typo (`Londonne`):** `2017-161` has `image_copyright = "© The Board of Trustees of the Science Museum, Londonne"`.
* **Typo (`Musuem`):** `Y2005.95.1` has `image_copyright = "© The Board of Trustees of the Science Musuem"`.
* **Missing `©` symbol:** `2022-651` has `The Board of Trustees of the Science Museum` (missing `©`).
* **Inconsistent `image_credit`:** Splits between `Science Museum Group` (565 rows) and `Science Museum Group Collection` (519 rows), while 2 rows contain `© The Board of Trustees of the Science Museum` in the credit column.

---

## 2. Semantic Misclassifications in `object_name`

* **Mainframe tagged as PC:** `1983-1438` (*IBM System 360/195 computer, 1971-1978*) has `object_name = "personal computer; personal computer"`.
* **Microcontrollers tagged as memory:** All **40** `BBC micro:bit` development boards (`2021-77` through `2021-88` variants) have `object_name = "computer memory; computer memory"` instead of microcontroller / single-board computer.
* **Orthotics tagged as body parts:** `2015-263`, `2015-264`, and `2015-265` (*3D printed ankle foot orthotic*) have `object_name = "foot; foot"`.
* **Universal value duplication:** **1,089 / 1,089 rows** repeat the same tag twice with a semicolon (e.g., `calculator; calculator`, `books; books`).
* **Singular/plural fragmentation:** Separate tags exist for the same concept (e.g., `calculator` vs `calculators`, `personal computer` vs `personal computers`, `electronic calculator` vs `electronic calculators`).

---

## 3. Out-of-Scope / Peripheral Outliers Under `Computing & Data Processing`

Some records may be unintended category noise or require explicit curatorial context before appearing in a computing showcase:
* **3D-Printed Firearm:** `2015-255` (*3D Printed Gun*, tagged `deactivated firearm; single shot pistol`) — sensitive exhibit; requires curatorial sign-off if shown to general/school audiences.
* **Set-top TV hardware & packaging:** `2006-3/1`–`2006-3/4` (*Sky+ digital satellite receiver*, cables, and original packaging), `2006-2` (*Sky Digibox*), `2014-40` (*BT Voyager 2000 interactive TV system*).
* **Offshore oil fitting:** `2015-252` (*Titanium elastopipe fitting for offshore oil fire safety system*) — 3D-printed/CAD industrial part, minimal computing context in description.
* **Mechanical drawing sets:** `Y1977.10` and `Y2005.95.1` (*A.G. Thornton Drawing Set*).
* **Banknote & folder:** `2021-559`, `2021-559/1`, `2021-559/3` (*£50 banknote featuring Alan Turing* and presentation folder) — relevant contextually, though physically currency/ephemera.

---

## 4. Missing Data & Unstandardized Metadata

* **Missing fields:**
  * `material`: **496** rows missing (45.5%); **396** populated rows include vague modifiers like `(unidentified)` or `(unknown)`.
  * `place`: **362** rows missing (33.2%) + **13** rows literally set to `Unknown place`.
  * `maker`: **231** rows missing (21.2%) + **6** rows literally set to `Unknown maker`.
  * `date`: **226** rows missing (20.8%).
* **Unparsed / non-numeric date strings:**
  * `YINC28.1` and `YINC28.2` use `"circa 1940s-circa 1950s"` (no 4-digit year).
  * Mixed formats across other rows: `circa 1972`, `1971-1978`, `1984; 1983`.
* **Inconsistent maker names (fragmented facets):**
  * `IBM` (18) vs `International Business Machines Corporation`
  * `Ferranti Computer Systems Limited` (32) vs `Ferranti Computer Systems Ltd; Ferranti International plc` (12) vs `Ferranti Limited` (20)
  * `Casio Computer Company Limited` (29) vs `Casio Computer Company Ltd`
  * `Hewlett-Packard Limited` vs `Hewlett Packard`
  * `Leo (maker)`
* **Ambiguous / mixed-granularity `place` values:**
  * Mixes country-level (`United States`, `Japan`, `United Kingdom`) with granular local hierarchies (`Wythenshawe, Manchester, Manchester urban district, Greater Manchester, England, United Kingdom`).
  * `Y1987.204.2` (*Photocomposer Tape Reader*) lists two different US states for Wilmington (`Wilmington, New Castle county, Delaware, United States; Wilmington, New Hanover county, North Carolina, United States`).
* **Mixed delimiters:** `material`, `place`, and `maker` inconsistently separate items with `;` vs `,`.

---

## 5. Redundancy, Grouping & Text/CSV Formatting Issues

* **Identical `(title, description)` batches:** **31** pairs cover **126 rows** (e.g., 18 TI-59 programme card books, 15 CTL cables, 12 CTL PCB retention bars, 8 CTL circuit boards, 8 CTL blanking plates, 5 MTS780 magnetic tapes).
* **Parent–child accession overlap:** **31** parent `identifier`s appear alongside child records (notably **86 rows** in the `Y1984.170*` CTL 48K minicomputer family).
* **Duplicate `image_url` values:** **15** URLs are shared across multiple rows (e.g., `2014-131` and `2014-131/1` IBM ThinkPad 365e; `1992-971` and `1992-971 Pt12`).
* **Identical `title` and `description`:** **95** rows repeat the exact `title` as the `description`.
* **Text typos & spacing:**
  * **114** rows contain double spaces in `title` or `description`.
  * Source spelling typos observed in titles/descriptions: `reciept` (`YINC18`), `mecahnical` (`Y1984.266.4`), `cicuit` (`1997-2104`).
* **Embedded newlines & local working-tree CSV diff:**
  * **15** rows contain embedded line breaks inside `description`.
  * Note: The local workspace copy of `Computing and Data Processing Exhibits.csv` currently shows an unstaged git diff across 15 multiline descriptions where standalone `\r` characters were converted to `\r\n` (e.g., `YINC18`, `Y1985.124`, `Y1984.61.9`). That working-tree modification was intentionally **not** committed so the upstream dataset stays untouched unless explicitly normalized.
* **Verified remote URLs (with LibreSSL caveat):** All **1,071** licence-verified and included `image_url` endpoints (`https://coimages.sciencemuseumgroup.org.uk/...`) downloaded cleanly (`0` HTTP errors) during `python etl.py --fetch-images`. Note that macOS system Python 3.9.6 uses `LibreSSL 2.8.3`, which triggers `TLSV1_ALERT_PROTOCOL_VERSION` against CloudFront via `urllib`; `etl.py` includes a `curl` fallback to handle this cleanly. (The 18 excluded/unlicensed image URLs were intentionally skipped.)
* **Thumbnail-only image resolution & no AV media:** Every `image_url` points to a `medium_thumbnail_*.jpg` asset, and the CSV contains no audio or video URLs. Deep pinch-to-zoom or rich media playback would require fetching higher-resolution assets or curating external media separately.
