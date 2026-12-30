"""ETL pipeline for Computing and Data Processing Exhibits.csv.

Reads the canonical raw CSV using Python's RFC-4180 csv.DictReader without
modifying it, cleans and normalizes metadata, applies curatorial/licensing gates,
groups parent-child and batch records, assigns Story Trails, and writes
data/exhibits.json (optionally caching verified thumbnails to assets/images/).
"""

from __future__ import annotations

import argparse
import collections
import concurrent.futures
import csv
import json
import re
import shutil
import subprocess
import urllib.error
import urllib.parse
import urllib.request
from pathlib import Path
from typing import Any

# ---------------------------------------------------------------------------
# Constants
# ---------------------------------------------------------------------------

BASE_DIR = Path(__file__).resolve().parent
RAW_CSV_PATH = BASE_DIR / "Computing and Data Processing Exhibits.csv"
OUTPUT_JSON_PATH = BASE_DIR / "data" / "exhibits.json"
IMAGE_CACHE_DIR = BASE_DIR / "assets" / "images"
PLACEHOLDER_IMAGE_WEB_PATH = "/assets/placeholder.svg"
ALLOWED_IMAGE_HOST = "coimages.sciencemuseumgroup.org.uk"
SAFE_UID_RE = re.compile(r"^[A-Za-z0-9_-]+$")

OBJECT_NAME_SINGULAR_MAP: dict[str, str] = {
    "personal computers": "personal computer",
    "components": "component",
    "calculators": "calculator",
    "electronic calculators": "electronic calculator",
    "electronic pocket calculators": "electronic pocket calculator",
    "microcomputers": "microcomputer",
    "computer components": "computer component",
    "circuit boards": "circuit board",
    "manuals": "manual",
    "computer rams": "computer ram",
    "cables": "cable",
    "microprocessors": "microprocessor",
    "punched cards": "punched card",
    "gloves": "glove",
    "difference engines": "difference engine",
    "memory devices": "memory device",
    "minicomputers": "minicomputer",
    "computers": "computer",
    "telephones": "telephone",
    "calculating machines": "calculating machine",
    "models": "model",
    "mainframes": "mainframe",
}

OBJECT_NAME_OVERRIDES: dict[str, list[str]] = {
    "1983-1438": ["mainframe computer"],
    "2015-263": ["orthotic / medical implant"],
    "2015-264": ["orthotic / medical implant"],
    "2015-265": ["orthotic / medical implant"],
}

MAKER_CANONICAL_MAP: dict[str, str] = {
    "international business machines corporation": "IBM",
    "ibm": "IBM",
    "ferranti computer systems limited": "Ferranti",
    "ferranti computer systems ltd": "Ferranti",
    "ferranti international plc": "Ferranti",
    "ferranti limited": "Ferranti",
    "ferranti ltd.": "Ferranti",
    "casio computer company limited": "Casio",
    "casio computer company ltd": "Casio",
    "hewlett-packard limited": "Hewlett-Packard",
    "hewlett-packard company": "Hewlett-Packard",
    "hewlett packard": "Hewlett-Packard",
    "apple inc": "Apple",
    "apple": "Apple",
    "sinclair research limited": "Sinclair",
    "sinclair radionics limited": "Sinclair",
    "acorn computers limited": "Acorn Computers",
    "acorn computers ltd": "Acorn Computers",
    "acorn computers": "Acorn Computers",
    "international computers limited": "ICL",
    "international computers & tabulators ltd": "ICT",
    "international computers and tabulators": "ICT",
    "english electric co. ltd": "English Electric",
    "elliott-automation limited": "Elliott-Automation",
    "elliott brothers (london) limited": "Elliott-Automation",
    "elliott brothers (london) ltd.": "Elliott-Automation",
    "texas instruments": "Texas Instruments",
    "texas instruments incorporated": "Texas Instruments",
    "control data corporation": "Control Data Corporation",
    "control data limited": "Control Data Corporation",
    "computer technology ltd": "Computer Technology Ltd",
    "commodore business machines": "Commodore",
    "sharp corporation": "Sharp Corporation",
    "intel corporation": "Intel Corporation",
}

COPYRIGHT_FIXES: dict[str, str] = {
    "© The Board of Trustees of the Science Museum, Londonne": "© The Board of Trustees of the Science Museum, London",
    "© The Board of Trustees of the Science Musuem": "© The Board of Trustees of the Science Museum",
    "The Board of Trustees of the Science Museum": "© The Board of Trustees of the Science Museum",
}

UNLICENSED_IDENTIFIERS: set[str] = {
    "1956-152",
    "2010-5003",
    "Y2005.95.1",
    "Y1990.145",
}

CURATORIAL_EXCLUDED_IDENTIFIERS: set[str] = {
    "2015-255",    # 3D Printed Gun
    "2015-252",    # Titanium elastopipe fitting for offshore oil fire safety system
    "Y1977.10",    # A.G. Thornton Drawing Set
    "Y2005.95.1",  # A.G. Thornton Drawing Set
    "2006-2",      # Sky Digibox satellite television receiver
    "2006-3/1",    # Sky+ digital satellite receiver and recorder
    "2006-3/2",    # Cables for Sky+ receiver
    "2006-3/3",    # Remote control for Sky+ receiver
    "2006-3/4",    # Original packaging for Sky+ receiver
    "2014-40",     # BT Voyager 2000 interactive TV system
    "2014-78 Pt1", # ONdigital television set top box
    "2014-78 Pt2", # Infrared cordless keyboard (TV set-top accessory)
    "2014-111",    # YouView set top television box
    "2014-139",    # Nokia Mediamaster set-top box
    "2013-206",    # ON Digital set top box decoder card
}

ERA_DEFINITIONS: list[dict[str, Any]] = [
    {"id": "1830-1949", "label": "1830–1949", "title": "Mechanical & Early Theory", "start": 1830, "end": 1949},
    {"id": "1950-1969", "label": "1950–1969", "title": "Mainframes & Valves", "start": 1950, "end": 1969},
    {"id": "1970-1979", "label": "1970–1979", "title": "Minicomputers & Calculators", "start": 1970, "end": 1979},
    {"id": "1980-1989", "label": "1980–1989", "title": "Home Micros & PCs", "start": 1980, "end": 1989},
    {"id": "1990-2009", "label": "1990–2009", "title": "Portables, Web & Biometrics", "start": 1990, "end": 2009},
    {"id": "2010-2023", "label": "2010–2023", "title": "Making, 3D Printing & Connected Tech", "start": 2010, "end": 2023},
]

STORY_TRAILS: list[dict[str, str]] = [
    {
        "id": "ctl-minicomputer",
        "title": "Anatomy of a 1970s Minicomputer",
        "subtitle": "Explore the 86-part Computer Technology Ltd 48K minicomputer system (Y1984.170).",
    },
    {
        "id": "bbc-microbit",
        "title": "How Prototypes Become Products",
        "subtitle": "Step through BBC micro:bit hardware iterations from early Green Boards to Launch.",
    },
    {
        "id": "calculators",
        "title": "Desk to Pocket: Evolution of Calculators",
        "subtitle": "From heavy mechanical brass levers to the sectioned Sinclair Executive and LCD pocket tools.",
    },
    {
        "id": "shrinking-memory",
        "title": "Shrinking Memory & Storage",
        "subtitle": "Follow data storage from punched cards and mercury delay tubes to magnetic drums and silicon wafers.",
    },
    {
        "id": "beyond-the-screen",
        "title": "Beyond the Screen: 3D Printing, Biometrics & Robotics",
        "subtitle": "See computing move into medicine, prosthetics, robotics, and biometric security.",
    },
    {
        "id": "manchester-british-heritage",
        "title": "Manchester & British Computing Heritage",
        "subtitle": "Discover Ferranti, Sinclair, Acorn, CTL, Babbage, Alan Turing, DEUCE, LEO, and ERNIE I.",
    },
]

BROAD_CATEGORIES: list[str] = [
    "Computers & Micros",
    "Calculators",
    "Components & Storage",
    "Peripherals & Input",
    "Software & Documents",
    "3D Printing & Medical",
    "Biometrics & Robotics",
    "Memorabilia & Other",
]

YEAR_RE = re.compile(r"\b(1[6-9]\d{2}|20[0-2]\d)\b")
DECADE_RE = re.compile(r"\b(1[6-9]\d0|20[0-2]0)s\b", re.IGNORECASE)
WHITESPACE_RE = re.compile(r"\s+")
MATERIAL_MODIFIER_RE = re.compile(r"\s*\((?:unidentified|unknown)\)\s*", re.IGNORECASE)


# ---------------------------------------------------------------------------
# Cleaning & Normalization Helpers
# ---------------------------------------------------------------------------


def validate_uid(uid: str) -> str:
    """Validate that a catalog UID is safe for filenames, URLs, and HTML attributes."""
    if not SAFE_UID_RE.match(uid):
        raise ValueError(f"Unsafe or invalid exhibit uid: {uid!r}")
    return uid


def is_allowed_image_url(url: str) -> bool:
    """Verify image URL uses HTTPS and points to the Science Museum image host."""
    parsed = urllib.parse.urlparse(url)
    return parsed.scheme == "https" and parsed.netloc.lower() == ALLOWED_IMAGE_HOST


def clean_text(value: str) -> str:
    """Normalize internal whitespace and embedded line breaks in text fields."""
    if not value:
        return ""
    return WHITESPACE_RE.sub(" ", value).strip()


def make_summary(title: str, description: str, max_chars: int = 180) -> str:
    """Create a concise progressive-disclosure hook distinct from bare titles."""
    cleaned_desc = clean_text(description)
    cleaned_title = clean_text(title)
    if not cleaned_desc or cleaned_desc.lower() == cleaned_title.lower():
        return cleaned_title
    if len(cleaned_desc) <= max_chars:
        return cleaned_desc
    cutoff = cleaned_desc[:max_chars].rsplit(" ", 1)[0]
    return f"{cutoff}…"


def normalize_object_types(identifier: str, title: str, raw_object_name: str) -> list[str]:
    """Deduplicate semicolon-separated object_name tokens and apply overrides."""
    if identifier in OBJECT_NAME_OVERRIDES:
        return list(OBJECT_NAME_OVERRIDES[identifier])
    if "micro:bit" in title.lower():
        return ["microcontroller"]

    seen: set[str] = set()
    result: list[str] = []
    for part in raw_object_name.split(";"):
        token = clean_text(part).lower()
        if not token:
            continue
        token = OBJECT_NAME_SINGULAR_MAP.get(token, token)
        if token not in seen:
            seen.add(token)
            result.append(token)
    return result or ["computing object"]


def parse_materials(raw_material: str) -> list[str]:
    """Parse mixed semicolon/comma-separated material strings into clean unique tags."""
    if not raw_material or not raw_material.strip():
        return []
    raw_items = raw_material.split(";") if ";" in raw_material else raw_material.split(",")
    seen: set[str] = set()
    materials: list[str] = []
    for item in raw_items:
        cleaned = MATERIAL_MODIFIER_RE.sub(" ", item)
        cleaned = clean_text(cleaned).strip(",; ").lower()
        if not cleaned or cleaned in {"unknown", "unidentified"}:
            continue
        if cleaned not in seen:
            seen.add(cleaned)
            materials.append(cleaned)
    return materials


def parse_places(raw_place: str) -> list[str]:
    """Parse semicolon-delimited place hierarchies while preserving internal commas."""
    if not raw_place or not raw_place.strip():
        return []
    seen: set[str] = set()
    places: list[str] = []
    for item in raw_place.split(";"):
        cleaned = clean_text(item).strip(",; ")
        if not cleaned or cleaned.lower() == "unknown place":
            continue
        if cleaned not in seen:
            seen.add(cleaned)
            places.append(cleaned)
    return places


def parse_makers(raw_maker: str) -> tuple[list[str], list[str]]:
    """Return (makers_display, makers_canonical) from semicolon-separated makers."""
    if not raw_maker or not raw_maker.strip():
        return [], []
    display_seen: set[str] = set()
    canon_seen: set[str] = set()
    makers_display: list[str] = []
    makers_canonical: list[str] = []
    for item in raw_maker.split(";"):
        cleaned = clean_text(item).strip(",; ")
        if not cleaned or cleaned.lower() in {"unknown", "unknown maker"}:
            continue
        if cleaned not in display_seen:
            display_seen.add(cleaned)
            makers_display.append(cleaned)
        canon = MAKER_CANONICAL_MAP.get(cleaned.lower(), cleaned)
        if canon not in canon_seen:
            canon_seen.add(canon)
            makers_canonical.append(canon)
    return makers_display, makers_canonical


def parse_date_field(raw_date: str) -> dict[str, Any]:
    """Extract year_start, year_end, decade, era_id, and is_circa from raw date."""
    cleaned = clean_text(raw_date)
    if not cleaned:
        return {
            "date_display": "Undated",
            "year_start": None,
            "year_end": None,
            "decade": None,
            "era_id": None,
            "is_circa": False,
        }

    is_circa = "circa" in cleaned.lower() or "c." in cleaned.lower()
    years = [int(y) for y in YEAR_RE.findall(cleaned)]
    if not years:
        decade_hits = [int(d) for d in DECADE_RE.findall(cleaned)]
        if decade_hits:
            year_start = min(decade_hits)
            year_end = max(decade_hits) + 9
        else:
            return {
                "date_display": cleaned,
                "year_start": None,
                "year_end": None,
                "decade": None,
                "era_id": None,
                "is_circa": is_circa,
            }
    else:
        year_start = min(years)
        year_end = max(years)

    decade = (year_start // 10) * 10
    era_id = next(
        (era["id"] for era in ERA_DEFINITIONS if era["start"] <= year_start <= era["end"]),
        None,
    )
    return {
        "date_display": cleaned,
        "year_start": year_start,
        "year_end": year_end,
        "decade": decade,
        "era_id": era_id,
        "is_circa": is_circa,
    }


def _has_term(text: str, terms: tuple[str, ...]) -> bool:
    """Return True if any term matches on a word boundary inside text."""
    pattern = "|".join(re.escape(term) for term in terms)
    return bool(re.search(rf"\b(?:{pattern})\b", text))


def classify_broad_category(title: str, object_types: list[str]) -> str:
    """Map granular museum object tags into 8 visitor-friendly Curiosity Wall categories."""
    objs = " ".join(object_types).lower()
    lower_title = title.lower()
    combined = f"{objs} {lower_title}"

    if _has_term(objs, ("calculator", "comptometer", "calculating machine", "abacus", "adding machine", "slide rule")):
        return "Calculators"
    if any(k in combined for k in ("3d print", "orthotic", "surgical implant", "artificial hand", "bone scaffold", "architectural model", "sculpture", "prosthe")):
        return "3D Printing & Medical"
    if _has_term(combined, ("fingerprint", "biometric", "biometrics", "hand geometry", "robotic", "robot")):
        return "Biometrics & Robotics"
    if _has_term(objs, ("software", "manual", "book", "books", "magazine", "ephemera", "archive", "documentation", "programme", "document", "cassette", "floppy")):
        return "Software & Documents"
    if _has_term(objs, ("keyboard", "printer", "monitor", "terminal", "mouse", "scanner", "plotter", "display", "teleprinter", "console", "cashiers till", "modem", "data recorder", "punch", "tape reader", "card reader")):
        return "Peripherals & Input"
    if _has_term(objs, ("circuit board", "microprocessor", "memory", "drum", "delay", "tape", "disk", "disc", "cable", "power supply", "component", "valve", "silicon", "ingot", "chip", "tube", "ram", "connector", "babbage trial piece", "plug board", "card")):
        return "Components & Storage"
    if _has_term(combined, ("computer", "microcomputer", "minicomputer", "mainframe", "laptop", "portable computer", "microcontroller", "pda", "word processor", "word processing", "workstation", "emulator", "simulator", "netbook", "asus eee", "difference engine", "analytical engine", "smart speaker", "mobile telephone", "mobile phone", "micro:bit", "raspberry pi")):
        return "Computers & Micros"
    return "Memorabilia & Other"


def assign_story_trails(record: dict[str, Any]) -> list[str]:
    """Assign curated Story Trail IDs based on identifier and normalized metadata."""
    if not record["licence_verified"] or not record["curatorial_included"]:
        return []

    ident = record["identifier"]
    haystack = " ".join(
        [
            record["title"],
            record["description"],
            " ".join(record["object_types"]),
            " ".join(record["places"]),
            " ".join(record["makers_display"]),
        ]
    ).lower()

    trails: list[str] = []

    if ident.startswith("Y1984.170"):
        trails.append("ctl-minicomputer")

    if "micro:bit" in haystack:
        trails.append("bbc-microbit")

    if any(t in record["object_types"] for t in ("calculator", "electronic calculator", "electronic pocket calculator", "pocket calculator", "comptometer", "calculating machine")):
        trails.append("calculators")

    if "micro:bit" not in haystack and any(
        kw in haystack
        for kw in (
            "mercury delay",
            "magnetic drum",
            "delay line",
            "ferrite core",
            "punched card",
            "punch card",
            "paper tape",
            "magnetic tape",
            "silicon wafer",
            "floppy",
            "ram expansion",
            "computer memory",
            "valve computer storage",
        )
    ):
        trails.append("shrinking-memory")

    if any(
        kw in haystack
        for kw in (
            "3d print",
            "surgical implant",
            "orthotic",
            "artificial hand",
            "bone scaffold",
            "fingerprint",
            "hand geometry",
            "biometric",
            "robotic",
        )
    ):
        trails.append("beyond-the-screen")

    if any(
        kw in haystack
        for kw in (
            "manchester",
            "salford",
            "wythenshawe",
            "ferranti",
            "sinclair",
            "acorn",
            "babbage",
            "alan turing",
            "deuce",
            "leo ",
            "ernie i",
            "edsac",
            "computer technology ltd",
            "national physical laboratory",
        )
    ):
        trails.append("manchester-british-heritage")

    return trails


# ---------------------------------------------------------------------------
# Pipeline Transformation & Asset Caching
# ---------------------------------------------------------------------------


def transform_rows(rows: list[dict[str, str]], cache_dir: Path = IMAGE_CACHE_DIR) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Transform raw CSV rows into normalized exhibits with parent/batch links."""
    records: list[dict[str, Any]] = []
    by_identifier: dict[str, dict[str, Any]] = {}

    for row in rows:
        uid = validate_uid(clean_text(row["uid"]))
        identifier = clean_text(row["identifier"])
        title = clean_text(row["title"])
        description = clean_text(row["description"])
        date_info = parse_date_field(row.get("date", ""))
        makers_display, makers_canonical = parse_makers(row.get("maker", ""))
        object_types = normalize_object_types(identifier, title, row.get("object_name", ""))

        raw_licence = clean_text(row.get("image_licence", ""))
        licence_verified = bool(raw_licence) and identifier not in UNLICENSED_IDENTIFIERS
        curatorial_included = identifier not in CURATORIAL_EXCLUDED_IDENTIFIERS

        raw_copyright = clean_text(row.get("image_copyright", ""))
        image_copyright = COPYRIGHT_FIXES.get(raw_copyright, raw_copyright)
        image_credit = clean_text(row.get("image_credit", ""))
        local_file = cache_dir / f"{uid}.jpg"
        local_image_path = f"/assets/images/{uid}.jpg" if local_file.exists() else None

        record: dict[str, Any] = {
            "uid": uid,
            "identifier": identifier,
            "title": title,
            "summary": make_summary(title, description),
            "description": description,
            "broad_category": classify_broad_category(title, object_types),
            "object_types": object_types,
            "materials": parse_materials(row.get("material", "")),
            **date_info,
            "places": parse_places(row.get("place", "")),
            "makers_display": makers_display,
            "makers_canonical": makers_canonical,
            "image_url": clean_text(row.get("image_url", "")),
            "local_image": local_image_path,
            "image_licence": raw_licence,
            "image_licence_url": clean_text(row.get("image_licence_url", "")),
            "image_copyright": image_copyright,
            "image_credit": image_credit,
            "licence_verified": licence_verified,
            "curatorial_included": curatorial_included,
            "parent_uid": None,
            "child_uids": [],
            "batch_uids": [],
            "batch_representative_uid": None,
            "story_trails": [],
        }
        records.append(record)
        by_identifier[identifier] = record

    # 1. Link parent-child accession families (longest matching prefix wins).
    sorted_identifiers = sorted(by_identifier.keys(), key=len)
    for ident, record in by_identifier.items():
        parent_ident = None
        for candidate in sorted_identifiers:
            if len(candidate) >= len(ident):
                break
            if (
                ident.startswith(f"{candidate}/")
                or ident.startswith(f"{candidate} Pt")
                or ident.startswith(f"{candidate}.")
            ):
                parent_ident = candidate
        if parent_ident:
            parent_rec = by_identifier[parent_ident]
            record["parent_uid"] = parent_rec["uid"]
            parent_rec["child_uids"].append(record["uid"])

    # 2. Collapse exact (title, description) batch series for records without a parent.
    batch_groups: dict[tuple[str, str], list[dict[str, Any]]] = collections.defaultdict(list)
    for record in records:
        if record["parent_uid"] is None:
            batch_groups[(record["title"], record["description"])].append(record)

    batch_group_count = 0
    for group in batch_groups.values():
        if len(group) > 1:
            batch_group_count += 1
            group.sort(key=lambda r: r["identifier"])
            rep = group[0]
            sibling_uids = [r["uid"] for r in group[1:]]
            rep["batch_uids"] = sibling_uids
            for sibling in group[1:]:
                sibling["batch_representative_uid"] = rep["uid"]

    # 3. Assign Story Trails after flags & hierarchy are finalized.
    for record in records:
        record["story_trails"] = assign_story_trails(record)

    visible_top_level = sum(
        1
        for r in records
        if r["licence_verified"]
        and r["curatorial_included"]
        and r["parent_uid"] is None
        and r["batch_representative_uid"] is None
    )

    metadata = {
        "total_raw": len(records),
        "visible_top_level": visible_top_level,
        "unlicensed_excluded": sum(1 for r in records if not r["licence_verified"]),
        "curatorial_excluded": sum(1 for r in records if not r["curatorial_included"]),
        "parent_families": sum(1 for r in records if r["child_uids"]),
        "child_records": sum(1 for r in records if r["parent_uid"] is not None),
        "batch_groups": batch_group_count,
        "broad_categories": BROAD_CATEGORIES,
        "eras": ERA_DEFINITIONS,
        "story_trails": STORY_TRAILS,
    }
    return records, metadata


def _download_single_image(record: dict[str, Any], cache_dir: Path, timeout: float = 12.0) -> tuple[str, bool, str]:
    """Download one exhibit thumbnail if verified, URL-safe, and not already cached."""
    uid = validate_uid(record["uid"])
    target = cache_dir / f"{uid}.jpg"
    if target.exists() and target.stat().st_size > 0:
        return uid, True, "cached"
    url = record["image_url"]
    if not url:
        return uid, False, "empty_url"
    if not is_allowed_image_url(url):
        return uid, False, "disallowed_image_url"
    req = urllib.request.Request(url, headers={"User-Agent": "ScienceMuseumKioskETL/1.0"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            if resp.status != 200:
                return uid, False, f"http_{resp.status}"
            data = resp.read()
        if not data:
            return uid, False, "empty_body"
        target.write_bytes(data)
        return uid, True, "downloaded"
    except (urllib.error.URLError, urllib.error.HTTPError, TimeoutError, OSError) as exc:
        # Fallback to system curl on macOS LibreSSL 2.8.3 where TLS 1.3 is unavailable.
        curl_bin = shutil.which("curl")
        if curl_bin:
            proc = subprocess.run(
                [curl_bin, "-fsSL", "--max-time", str(int(timeout)), "-o", str(target), url],
                capture_output=True,
                text=True,
            )
            if proc.returncode == 0 and target.exists() and target.stat().st_size > 0:
                return uid, True, "downloaded"
            if target.exists():
                target.unlink()
            return uid, False, proc.stderr.strip() or str(exc)
        return uid, False, str(exc)


def fetch_verified_images(
    records: list[dict[str, Any]],
    cache_dir: Path = IMAGE_CACHE_DIR,
    max_workers: int = 12,
) -> dict[str, Any]:
    """Download thumbnails for licence-verified and included records into cache_dir."""
    cache_dir.mkdir(parents=True, exist_ok=True)
    targets = [
        r for r in records
        if r["licence_verified"] and r["curatorial_included"]
    ]
    downloaded = 0
    already_cached = 0
    failures: list[dict[str, str]] = []

    with concurrent.futures.ThreadPoolExecutor(max_workers=max_workers) as pool:
        futures = [pool.submit(_download_single_image, rec, cache_dir) for rec in targets]
        for fut in concurrent.futures.as_completed(futures):
            uid, ok, status = fut.result()
            if ok:
                if status == "cached":
                    already_cached += 1
                else:
                    downloaded += 1
            else:
                failures.append({"uid": uid, "error": status})

    for rec in records:
        local_file = cache_dir / f"{rec['uid']}.jpg"
        rec["local_image"] = f"/assets/images/{rec['uid']}.jpg" if local_file.exists() else None

    return {
        "attempted": len(targets),
        "downloaded": downloaded,
        "already_cached": already_cached,
        "failed": len(failures),
        "failures": failures,
    }


def run_etl(
    csv_path: Path = RAW_CSV_PATH,
    output_path: Path = OUTPUT_JSON_PATH,
    cache_dir: Path = IMAGE_CACHE_DIR,
    fetch_images: bool = False,
) -> dict[str, Any]:
    """Execute the full ETL pipeline and write output_path."""
    with csv_path.open("r", encoding="utf-8", newline="") as handle:
        rows = list(csv.DictReader(handle))

    records, metadata = transform_rows(rows, cache_dir=cache_dir)

    if fetch_images:
        fetch_stats = fetch_verified_images(records, cache_dir=cache_dir)
        metadata["image_fetch"] = {
            k: v for k, v in fetch_stats.items() if k != "failures"
        }
        if fetch_stats["failures"]:
            metadata["image_fetch_failures"] = fetch_stats["failures"]

    output_path.parent.mkdir(parents=True, exist_ok=True)
    payload = {"metadata": metadata, "exhibits": records}
    output_path.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    return payload


def main() -> None:
    """CLI entrypoint for building data/exhibits.json and optionally caching images."""
    parser = argparse.ArgumentParser(description="Build cleaned museum kiosk dataset from raw CSV.")
    parser.add_argument(
        "--fetch-images",
        action="store_true",
        help="Download verified exhibit thumbnails to assets/images/ for offline kiosk use.",
    )
    args = parser.parse_args()

    payload = run_etl(fetch_images=args.fetch_images)
    meta = payload["metadata"]
    print(
        f"ETL complete: {meta['total_raw']} total rows -> "
        f"{meta['visible_top_level']} top-level exhibits "
        f"({meta['unlicensed_excluded']} unlicensed, {meta['curatorial_excluded']} curatorial excluded, "
        f"{meta['parent_families']} parent families, {meta['batch_groups']} batch groups)."
    )
    if "image_fetch" in meta:
        img = meta["image_fetch"]
        print(
            f"Image cache: {img['downloaded']} downloaded, "
            f"{img['already_cached']} already cached, {img['failed']} failed."
        )


if __name__ == "__main__":
    main()
