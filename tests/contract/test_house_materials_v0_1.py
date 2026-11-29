"""Our materials (K344, K345): paper and lamination films as canonical entities.

Ids unique, no prices invented, every sborka reference exists.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
HOUSE_FILE = ROOT / "catalog/house/materials_v0_1.yaml"
SBORKA_FILE = ROOT / "catalog/calculator_v0/calculator_price_lists_v0_1.yaml"
HOUSE = yaml.safe_load(HOUSE_FILE.read_text(encoding="utf-8"))
SBORKA = yaml.safe_load(SBORKA_FILE.read_text(encoding="utf-8"))
# the owner 30.11 00:44 (section 45): the same densities for coated and offset
DENSITIES = [100, 120, 130, 150, 170, 200, 250, 300, 350, 400, 450]


def test_ids_are_unique_and_follow_the_rule() -> None:
    ids = [x["id"] for x in HOUSE["paper"] + HOUSE["lamination_films"]]
    assert len(ids) == len(set(ids))
    assert all(i.startswith("PAP-") for i in (x["id"] for x in HOUSE["paper"]))
    assert all(i.startswith("FLM-") for i in (x["id"] for x in HOUSE["lamination_films"]))


def test_the_owners_palette_is_there() -> None:
    assert {x["finish"] for x in HOUSE["paper"]} == {"matt", "gloss", "uncoated"}
    assert all(x["densities_gsm"] == DENSITIES for x in HOUSE["paper"])
    films = HOUSE["lamination_films"]
    assert {x["finish"] for x in films} == {"gloss", "matt", "soft_touch"}
    assert all(x["widths_mm"]["main"] == 320 and x["thickness_um"] == [25, 27] for x in films)


def test_no_price_is_invented_and_every_reference_exists() -> None:
    text = HOUSE_FILE.read_text(encoding="utf-8")
    assert "base_uah" not in text and "price_uah" not in text
    mats = {x["id"] for x in SBORKA["materials"]["items"]}
    cots = {x["id"] for x in SBORKA["coatings"]["items"]}
    for paper in HOUSE["paper"]:
        assert set(paper["sborka_price_ref"].values()) <= mats
        assert set(paper["sborka_price_ref"]) <= set(paper["densities_gsm"])
    for film in HOUSE["lamination_films"]:
        assert set(film["sborka_price_ref"]) <= cots


def test_every_material_shows_its_1c_aliases_copied_from_accounting() -> None:
    # K350 with the analyst's remarks of 2026-11-30 01:40:
    # a list per density, accounting is the source of truth
    for item in HOUSE["paper"] + HOUSE["lamination_films"]:
        aliases = item["one_c_aliases"]
        assert aliases["source"] == "forprint_accounting_registry_service, materials_map.json"
        for alias in aliases["items"]:
            assert isinstance(alias["one_c_key"], str) and len(alias["stands_for"]) == 1
            if "density_gsm" in alias["stands_for"]:
                assert alias["stands_for"]["density_gsm"] in item.get("densities_gsm", [])
