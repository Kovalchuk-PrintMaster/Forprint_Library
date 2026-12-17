"""The order form revision 1 (K109): the common set of the register draft, the bot blank
and the calculator request."""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
FORM = ROOT / "catalog/forms/order_form.yaml"
SNAPSHOT = ROOT / "catalog/forms/order_form_sources_snapshot.yaml"


def _load(path: Path) -> dict:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def test_the_form_has_an_id_a_revision_and_its_basis() -> None:
    form = _load(FORM)
    assert form["form_id"] == "order_form"
    assert form["form_revision"] == 1
    assert form["status"] in {"draft", "accepted"}
    assert any(item.startswith("K109") for item in form["basis"])


# one payer per order: in the header, not in a line (the analyst 2026-12-17)
ORDER_LEVEL = {"payment_form"}


def test_the_register_draft_fields_are_the_line_plus_the_order_level_fields() -> None:
    form, snapshot = _load(FORM), _load(SNAPSHOT)
    line = [field["id"] for field in form["line"]]
    header = {field["id"] for field in form["header"]}
    draft = snapshot["sources"]["operations_register_draft"]["fields"]
    assert line == [name for name in draft if name not in ORDER_LEVEL]
    assert ORDER_LEVEL <= header


def test_every_bot_blank_field_is_a_form_field() -> None:
    form, snapshot = _load(FORM), _load(SNAPSHOT)
    ids = {field["id"] for field in form["line"] + form["header"]}
    assert set(snapshot["sources"]["telegram_bot_blank"]["fields"]) <= ids


def test_the_coded_values_match_the_modules() -> None:
    form, snapshot = _load(FORM), _load(SNAPSHOT)
    fields = {field["id"]: field for field in form["line"] + form["header"]}
    sources = snapshot["sources"]
    assert fields["payment_form"]["values"] == sources["operations_register_draft"]["payment_forms"]
    assert fields["layout"]["values"] == sources["telegram_bot_blank"]["layout_values"]


def test_the_form_carries_no_price_and_no_person() -> None:
    form = _load(FORM)
    ids = {field["id"] for field in form["line"] + form["header"]}
    assert not ids & {"price", "amount", "phone", "email", "name", "contact"}
    assert {"client_ref", "quote_ref"} <= ids


def test_the_vat_wish_is_order_level_and_only_for_an_invoice() -> None:
    form = _load(FORM)
    header = {field["id"]: field for field in form["header"]}
    assert header["invoice_vat_wish"]["applies_when"] == {"payment_form": "invoice"}
    assert "invoice_vat_wish" not in {field["id"] for field in form["line"]}
