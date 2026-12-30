"""Automated tests for etl.py data invariants, cleaning, and curatorial gates."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

import etl

# ---------------------------------------------------------------------------
# Fixtures
# ---------------------------------------------------------------------------


@pytest.fixture(scope="module")
def etl_payload(tmp_path_factory: pytest.TempPathFactory) -> dict:
    """Run ETL into a temporary JSON file so source data stays untouched."""
    tmp_dir = tmp_path_factory.mktemp("etl_out")
    out_file = tmp_dir / "exhibits.json"
    return etl.run_etl(
        csv_path=etl.RAW_CSV_PATH,
        output_path=out_file,
        cache_dir=tmp_dir / "images",
        fetch_images=False,
    )


# ---------------------------------------------------------------------------
# Dataset Invariant Tests
# ---------------------------------------------------------------------------


def test_preserves_all_raw_rows_with_unique_ids(etl_payload: dict) -> None:
    """All 1,089 rows are preserved with unique uid and identifier values."""
    exhibits = etl_payload["exhibits"]
    assert len(exhibits) == 1089
    assert len({e["uid"] for e in exhibits}) == 1089
    assert len({e["identifier"] for e in exhibits}) == 1089


def test_unlicensed_and_curatorial_exclusions(etl_payload: dict) -> None:
    """Unlicensed records and peripheral/sensitive outliers are gated by default."""
    by_ident = {e["identifier"]: e for e in etl_payload["exhibits"]}

    for ident in ("1956-152", "2010-5003", "Y2005.95.1", "Y1990.145"):
        assert by_ident[ident]["licence_verified"] is False

    for ident in ("2015-255", "2015-252", "Y1977.10", "2006-2", "2006-3/1", "2014-40"):
        assert by_ident[ident]["curatorial_included"] is False

    # Alan Turing £50 banknote family stays included per curatorial confirmation.
    assert by_ident["2021-559"]["licence_verified"] is True
    assert by_ident["2021-559"]["curatorial_included"] is True
    assert by_ident["2021-559/1"]["parent_uid"] == by_ident["2021-559"]["uid"]


def test_object_name_deduplication_and_overrides(etl_payload: dict) -> None:
    """Semicolon-duplicated object names are cleaned and misclassifications fixed."""
    by_ident = {e["identifier"]: e for e in etl_payload["exhibits"]}

    assert by_ident["1983-1438"]["object_types"] == ["mainframe computer"]
    assert by_ident["2021-79/2"]["object_types"] == ["microcontroller"]
    assert by_ident["2015-264"]["object_types"] == ["orthotic / medical implant"]
    assert by_ident["Y1986.347.2"]["object_types"] == ["calculator"]
    assert by_ident["1997-2104"]["object_types"] == ["personal computer"]

    valid_cats = set(etl.BROAD_CATEGORIES)
    assert all(e["broad_category"] in valid_cats for e in etl_payload["exhibits"])
    assert by_ident["Y1986.347.2"]["broad_category"] == "Calculators"
    assert by_ident["1983-1438"]["broad_category"] == "Computers & Micros"
    assert by_ident["2021-79/2"]["broad_category"] == "Computers & Micros"
    assert by_ident["2015-264"]["broad_category"] == "3D Printing & Medical"
    assert by_ident["2009-138"]["broad_category"] == "Biometrics & Robotics"


def test_date_parsing_edge_cases(etl_payload: dict) -> None:
    """Textual decades, ranges, circa prefixes, and empty dates parse safely."""
    by_ident = {e["identifier"]: e for e in etl_payload["exhibits"]}

    yinc = by_ident["YINC28.1"]
    assert yinc["year_start"] == 1940
    assert yinc["year_end"] == 1959
    assert yinc["decade"] == 1940
    assert yinc["is_circa"] is True

    ibm = by_ident["1983-1438"]
    assert ibm["year_start"] == 1971
    assert ibm["year_end"] == 1978
    assert ibm["era_id"] == "1970-1979"

    undated = by_ident["1992-971"]
    assert undated["date_display"] == "Undated"
    assert undated["year_start"] is None
    assert undated["era_id"] is None


def test_parent_child_and_batch_grouping(etl_payload: dict) -> None:
    """CTL 48K minicomputer hierarchy and TI-59 card batch collapse cleanly."""
    meta = etl_payload["metadata"]
    by_ident = {e["identifier"]: e for e in etl_payload["exhibits"]}

    assert meta["parent_families"] == 31
    assert meta["child_records"] == 159
    ctl_parent = by_ident["Y1984.170"]
    assert len(ctl_parent["child_uids"]) == 85

    all_2006_88 = [e for e in etl_payload["exhibits"] if e["identifier"].startswith("2006-88/")]
    assert len(all_2006_88) == 19
    ti59_group = [e for e in all_2006_88 if e["title"].startswith("One of 18 books")]
    assert len(ti59_group) == 18
    reps = [e for e in ti59_group if e["batch_uids"]]
    collapsed = [e for e in ti59_group if e["batch_representative_uid"] is not None]
    assert len(reps) == 1
    assert len(reps[0]["batch_uids"]) == 17
    assert len(collapsed) == 17


def test_story_trails_populated_without_excluded_records(etl_payload: dict) -> None:
    """Every Story Trail has exhibits and excludes unverified/excluded records."""
    trail_counts = {t["id"]: 0 for t in etl_payload["metadata"]["story_trails"]}
    for rec in etl_payload["exhibits"]:
        for tid in rec["story_trails"]:
            assert rec["licence_verified"] is True
            assert rec["curatorial_included"] is True
            trail_counts[tid] += 1

    for tid, count in trail_counts.items():
        assert count > 0, f"Story trail {tid} has no items"


def test_copyright_typo_fixes(etl_payload: dict) -> None:
    """Known spelling mistakes in image_copyright are normalized."""
    by_ident = {e["identifier"]: e for e in etl_payload["exhibits"]}
    assert "Londonne" not in by_ident["2017-161"]["image_copyright"]
    assert "Musuem" not in by_ident["Y2005.95.1"]["image_copyright"]
    assert by_ident["2022-651"]["image_copyright"].startswith("© ")


def test_etl_writes_valid_json_file(tmp_path: Path) -> None:
    """Generated exhibits.json is valid UTF-8 JSON with expected top-level keys."""
    out_file = tmp_path / "exhibits.json"
    etl.run_etl(output_path=out_file, cache_dir=tmp_path / "imgs", fetch_images=False)
    loaded = json.loads(out_file.read_text(encoding="utf-8"))
    assert set(loaded.keys()) == {"metadata", "exhibits"}


def test_uid_and_image_url_validation() -> None:
    """Unsafe UIDs and non-HTTPS or off-domain image URLs are rejected."""
    assert etl.validate_uid("co8415027") == "co8415027"
    with pytest.raises(ValueError):
        etl.validate_uid("../evil")
    with pytest.raises(ValueError):
        etl.validate_uid("co123/4")

    assert etl.is_allowed_image_url(
        "https://coimages.sciencemuseumgroup.org.uk/128/792/test.jpg"
    )
    assert not etl.is_allowed_image_url("http://coimages.sciencemuseumgroup.org.uk/test.jpg")
    assert not etl.is_allowed_image_url("https://example.com/test.jpg")
