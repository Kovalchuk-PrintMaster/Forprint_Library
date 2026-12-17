"""Our own impression cost (K549): Ricoh SRA3 colour 3, black 2; SRA4 half;
Konica half; two-sided = two impressions."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
DATA = ROOT / "catalog/house/click_costs_v0_1.yaml"
EQUIPMENT = ROOT / "catalog/calculator_v0/calculator_equipment_and_formats_v0_1.yaml"


def _costs() -> dict[tuple[str, str, str], float]:
    data = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    return {(c["engine"], c["colour"], c["format"]): c["uah"] for c in data["click_costs_uah"]}


def test_the_owner_numbers_for_the_ricoh() -> None:
    costs = _costs()
    assert costs[("EQP-0001", "colour", "SRA3")] == 3.0
    assert costs[("EQP-0001", "black", "SRA3")] == 2.0


def test_sra4_is_half_and_the_konica_is_half_of_the_ricoh() -> None:
    costs = _costs()
    for colour in ("colour", "black"):
        assert costs[("EQP-0001", colour, "SRA4")] == costs[("EQP-0001", colour, "SRA3")] / 2
        for fmt in ("SRA3", "SRA4"):
            assert costs[("EQP-0002", colour, fmt)] == costs[("EQP-0001", colour, fmt)] / 2


def test_the_engines_exist_in_the_equipment_data() -> None:
    equipment = EQUIPMENT.read_text(encoding="utf-8")
    for engine in {key[0] for key in _costs()}:
        assert f"id: {engine}" in equipment


def test_it_is_marked_as_a_cost_and_synthetic() -> None:
    data = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    assert "СИНТЕТИКА" in data["mark"]
    assert "not a selling price" in data["authority"]
    assert data["sides_rule"] == "a two-sided sheet is two impressions"


def test_every_price_is_marked_rough_and_says_where_it_comes_from() -> None:
    data = yaml.safe_load(DATA.read_text(encoding="utf-8"))
    for cost in data["click_costs_uah"]:
        assert cost["mark"] == "грубо, до бухгалтерських документів"
        assert cost["source"]
        if cost["engine"] == "EQP-0002":
            assert cost["source"].startswith("derived")
