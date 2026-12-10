"""The mapping table «admin request -> ready variant» (the calculator data v0, K97).

Every target exists, every key is unique, hidden variants are never a priced target, a null
target carries a reason (the analyst's return 2026-12-10 13:08, point 9).
"""

from __future__ import annotations

import json
from pathlib import Path

import yaml

DATA = Path(__file__).resolve().parents[2] / "catalog" / "calculator_v0"


def _load(name: str) -> dict:
    return yaml.safe_load((DATA / name).read_text(encoding="utf-8"))


def _rows() -> list[dict]:
    return _load("calculator_admin_mapping_v0_1.yaml")["rows"]


def _variants() -> dict[str, dict]:
    cards_file = _load("calculator_ready_variants_business_cards_v0_1.yaml")
    sticker_file = _load("calculator_rollout_order_v0_1.yaml")["sticker_variants"]
    cards = {v["id"]: v for v in cards_file["variants"]}
    stickers = {v["id"]: v for v in sticker_file["variants"]}
    return {**cards, **stickers}


def test_row_ids_are_unique_and_each_row_has_a_target_or_a_reason() -> None:
    rows = _rows()
    ids = [row["id"] for row in rows]
    assert len(ids) == len(set(ids))
    for row in rows:
        assert "target" in row, row["id"]
        if row["target"] is None:
            assert row.get("reason"), row["id"]


def test_every_request_key_matches_exactly_one_row() -> None:
    keys = [(row["template"], json.dumps(row["when"], sort_keys=True)) for row in _rows()]
    assert len(keys) == len(set(keys))


def test_every_target_exists_and_a_hidden_variant_is_never_priced() -> None:
    variants = _variants()
    for row in _rows():
        if row["target"] is None:
            continue
        assert row["target"] in variants, row["id"]
        status = variants[row["target"]]["status"]
        assert status == "shown", f"{row['id']} points at a hidden variant"


def test_hidden_variants_are_answered_as_not_estimated() -> None:
    reasons = " ".join(row.get("reason", "") for row in _rows() if row["target"] is None)
    for hidden in ("BCV-0008", "BCV-0009", "BCV-0010", "SKV-0007", "SKV-0008"):
        assert hidden in reasons, hidden


def test_the_library_ids_used_in_the_table_exist() -> None:
    prices = (DATA / "calculator_price_lists_v0_1.yaml").read_text(encoding="utf-8")
    mapping = _load("calculator_admin_mapping_v0_1.yaml")
    used = set()
    for row in mapping["rows"]:
        when = row["when"]
        if isinstance(when.get("material"), str):
            used.add(when["material"])
        used.update(op for op in when.get("operations", []))
    for kind in mapping["lamination_values"].values():
        if isinstance(kind, dict):
            used.update(kind.values())
    used.update(mapping["print_mode_values"].values())
    for ident in sorted(used):
        assert f"'{ident}'" in prices or f"id: {ident}" in prices, ident
