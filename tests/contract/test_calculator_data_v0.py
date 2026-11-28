"""The calculator data v0 of the library (the narrow scope N1, K97, K211).

Every file loads, the hashes match the provenance, the ids are unique, every reference of a ready
variant or a rule resolves, the synthetic data is marked.
"""

from __future__ import annotations

import hashlib
import math
from pathlib import Path

import pytest
import yaml

DATA = Path(__file__).resolve().parents[2] / "catalog" / "calculator_v0"
PROVENANCE = DATA / "provenance.yaml"


def _load(name: str) -> dict:
    return yaml.safe_load((DATA / name).read_text(encoding="utf-8"))


@pytest.fixture(scope="module")
def prices() -> dict:
    return _load("calculator_price_lists_v0_1.yaml")


def _ids(items: list[dict]) -> list[str]:
    return [item["id"] for item in items]


def test_every_file_matches_its_provenance_hash() -> None:
    provenance = yaml.safe_load(PROVENANCE.read_text(encoding="utf-8"))
    listed = {entry["file"]: entry["sha256"] for entry in provenance["files"]}
    present = {p.name for p in DATA.glob("*.yaml")} - {PROVENANCE.name}
    assert set(listed) == present
    for name, digest in listed.items():
        assert hashlib.sha256((DATA / name).read_bytes()).hexdigest() == digest, name


def test_ids_are_unique_and_follow_their_prefix(prices: dict) -> None:
    groups = {
        "MAT-": prices["materials"]["items"],
        "PRN-": prices["print"]["items"],
        "COT-": prices["coatings"]["items"],
        "OPS-": prices["operations"]["items"],
        "LEV-": prices["levers"],
    }
    for prefix, items in groups.items():
        ids = _ids(items)
        assert len(ids) == len(set(ids)), prefix
        assert all(i.startswith(prefix) for i in ids), prefix
    assert len(prices["materials"]["items"]) == 105


def test_the_synthetic_data_is_marked(prices: dict) -> None:
    for name in ("calculator_price_lists_v0_1.yaml", "calculator_offset_wide_prices_v0_1.yaml"):
        doc = _load(name)
        assert doc["status"] == "synthetic_v0"
        assert "СИНТЕТИКА" in doc["mark"]


def test_every_ready_variant_resolves(prices: dict) -> None:
    known = set(
        _ids(prices["materials"]["items"])
        + _ids(prices["print"]["items"])
        + _ids(prices["coatings"]["items"])
    )
    operations = set(_ids(prices["operations"]["items"]))
    variants = _load("calculator_ready_variants_business_cards_v0_1.yaml")["variants"]
    assert len(variants) == 10
    for variant in variants:
        assert variant["material"] in known, variant["id"]
        assert variant["print"] in known, variant["id"]
        assert variant["coating"] is None or variant["coating"] in known, variant["id"]
        unpriced = [op for op in variant["operations"] if op not in operations]
        if unpriced:
            assert variant["status"] == "hidden" and variant["hidden_reason"], variant["id"]
    simple = next(v for v in variants if v["id"] == "BCV-0001")
    assert simple["material"] == "MAT-0008"  # the simple card is 300 g (K243)


def test_the_levers_the_engine_needs_are_there(prices: dict) -> None:
    levers = {lever["id"]: lever for lever in prices["levers"]}
    assert levers["LEV-0001"]["value"] == 2.0
    assert levers["LEV-0002"]["visible"] is False and levers["LEV-0002"]["enabled_for"] == []
    assert levers["LEV-0005"]["value"] == 1.25
    points = [p["sheets"] for p in levers["LEV-0004"]["points"]]
    assert points == sorted(points)


def test_the_house_layout_examples_follow_its_rule() -> None:
    layout = _load("calculator_sheet_geometry_v0_1.yaml")["house_layouts"]["items"][0]
    assert layout["id"] == "LAY-0001" and layout["per_sheet"] == 24
    spare = layout["reserve_rule"]["min_spare_pieces"]
    for example in layout["examples"]:
        assert example["sheets"] == math.ceil((example["run"] + spare) / layout["per_sheet"])
        assert example["spare_pieces"] == example["sheets"] * layout["per_sheet"] - example["run"]


def test_the_compatibility_rules_point_at_known_labels_and_options(prices: dict) -> None:
    rules = _load("calculator_compatibility_rules_v0_1.yaml")
    labels = {label["id"] for label in rules["labels"]}
    operations = set(_ids(prices["operations"]["items"]))
    for rule in rules["rules"]:
        for condition in rule["when"]:
            name = condition.replace("not ", "")
            if name.startswith("LBL-"):
                assert name in labels, rule["id"]
        options = rule["option"] if isinstance(rule["option"], list) else [rule["option"]]
        for option in options:
            if isinstance(option, str) and option.startswith("OPS-"):
                assert option in operations, rule["id"]
