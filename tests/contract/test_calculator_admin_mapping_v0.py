"""The mapping table «calculator request -> ready variant» (the calculator data v0, K97).

Every target exists, hidden variants are never a priced target, a null target carries a
reason, the rows are keyed by library ids, and for EVERY combination of the listed key values
exactly one row of the first matching tier decides (the analyst's returns 2026-12-10 13:08, 18:15).
"""

from __future__ import annotations

import itertools
from pathlib import Path

import yaml

DATA = Path(__file__).resolve().parents[2] / "catalog" / "calculator_v0"
ADMIN_CODES = {"foil", "emboss", "business_card_standard", "sticker_sheet_standard"}


def _load(name: str) -> dict:
    return yaml.safe_load((DATA / name).read_text(encoding="utf-8"))


def _mapping() -> dict:
    return _load("calculator_admin_mapping_v0_1.yaml")


def _variants() -> dict[str, dict]:
    cards_file = _load("calculator_ready_variants_business_cards_v0_1.yaml")
    sticker_file = _load("calculator_rollout_order_v0_1.yaml")["sticker_variants"]
    cards = {v["id"]: v for v in cards_file["variants"]}
    stickers = {v["id"]: v for v in sticker_file["variants"]}
    return {**cards, **stickers}


def _tokens(value: object) -> set[str]:
    if isinstance(value, dict):
        return set().union(*(_tokens(v) for v in value.values())) if value else set()
    if isinstance(value, list):
        return set().union(*(_tokens(v) for v in value)) if value else set()
    return {str(value)}


def _matches(row: dict, request: dict) -> bool:
    for key, wanted in row["when"].items():
        if key == "options_include":
            if wanted not in request["options"]:
                return False
        elif key == "options_include_any":
            if not set(wanted) & set(request["options"]):
                return False
        elif key == "options":
            if sorted(wanted) != sorted(request["options"]):
                return False
        elif request.get(key) != wanted:
            return False
    return True


def _requests(product: str, keys: dict) -> list[dict]:
    names = [k for k in keys if k != "options"]
    values = [keys[k] + ["other"] for k in names]
    option_sets = [[]]
    for size in (1, 2):
        option_sets += [list(c) for c in itertools.combinations(keys["options"], size)]
    out = []
    for combo in itertools.product(*values):
        for options in option_sets:
            request = dict(zip(names, combo, strict=True))
            out.append({"product": product, "options": options, **request})
    return out


def test_row_ids_are_unique_and_each_row_has_a_target_or_a_reason() -> None:
    rows = _mapping()["rows"]
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids))
    for row in rows:
        assert "target" in row and row["tier"] in (0, 1, 2), row["id"]
        if row["target"] is None:
            assert row.get("reason"), row["id"]


def test_every_target_exists_and_a_hidden_variant_is_never_priced() -> None:
    variants = _variants()
    for row in _mapping()["rows"]:
        if row["target"] is None:
            assert row["tier"] in (0, 1), row["id"]
            continue
        assert row["tier"] == 2 and row["target"] in variants, row["id"]
        status = variants[row["target"]]["status"]
        assert status == "shown", f"{row['id']} points at a hidden variant"


def test_hidden_variants_are_answered_as_not_estimated() -> None:
    rows = _mapping()["rows"]
    reasons = " ".join(row.get("reason", "") for row in rows if row["target"] is None)
    for hidden in ("BCV-0008", "BCV-0009", "BCV-0010", "SKV-0007", "SKV-0008"):
        assert hidden in reasons, hidden


def test_the_rows_are_keyed_by_library_ids_not_admin_codes() -> None:
    mapping = _mapping()
    for row in mapping["rows"]:
        assert row["product"] in mapping["products"], row["id"]
        tokens = _tokens(row["when"])
        assert not tokens & ADMIN_CODES, (row["id"], tokens & ADMIN_CODES)
    prices = (DATA / "calculator_price_lists_v0_1.yaml").read_text(encoding="utf-8")
    for product, keys in mapping["keys"].items():
        if product == "note":
            continue
        for material in keys.get("material", []):
            if material.startswith("MAT-"):
                assert f"'{material}'" in prices, material
        for coating in keys.get("coating", []):
            if coating.startswith("COT-"):
                assert f"'{coating}'" in prices, coating


def test_every_combination_has_exactly_one_deciding_row() -> None:
    mapping = _mapping()
    for product, keys in mapping["keys"].items():
        if product == "note":
            continue
        rows = [row for row in mapping["rows"] if row["product"] == product]
        for request in _requests(product, keys):
            for tier in (0, 1, 2):
                hit = [row["id"] for row in rows if row["tier"] == tier and _matches(row, request)]
                if hit:
                    assert len(hit) == 1, (request, tier, hit)
                    break


def test_a_priced_row_needs_no_unpriced_option() -> None:
    mapping = _mapping()
    rows = [row for row in mapping["rows"] if row["tier"] == 2]
    request = {
        "product": "business_card_90x50",
        "material": "MAT-0009",
        "print": "PRN-0002",
        "coating": "COT-0008",
        "options": ["foil_stamping"],
    }
    assert not any(row["product"] == request["product"] and _matches(row, request) for row in rows)
