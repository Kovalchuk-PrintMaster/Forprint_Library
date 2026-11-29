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
DENSITIES = [100, 130, 150, 170, 200, 250, 300, 350, 400]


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


def test_every_material_has_its_1c_alias_filled_by_accounting() -> None:
    # K350: the field lives in the library, accounting fills the key (the boundary K340)
    for item in HOUSE["paper"] + HOUSE["lamination_films"]:
        alias = item["one_c_alias"]
        assert alias["filled_by"] == "forprint_accounting_registry_service"
        assert alias["key"] is None or isinstance(alias["key"], str)
