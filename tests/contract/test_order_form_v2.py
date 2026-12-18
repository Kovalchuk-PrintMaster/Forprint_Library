"""The order form revision 2 (K109; the GPT review of r1, the analyst's PASS-WITH-FIXES 18.12).

A closed schema with stages, a stable line id, a quote_ref that is the line's own, the payment terms
of the accounting line, the mapping to the three sources on pinned copies. All packages here are
synthetic - no person, no price.
"""

from __future__ import annotations

import copy
import hashlib
import importlib.util
import json
import re
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[2]
FORMS = ROOT / "catalog" / "forms"
spec = importlib.util.spec_from_file_location(
    "validate_order_package_v0_2", ROOT / "scripts/forms/validate_order_package_v0_2.py"
)
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)

CALC = "calc-0123456789abcdef"
DRAFT = {
    "form_id": "order_form",
    "form_revision": 2,
    "stage": "draft",
    "header": {"client_ref": "CL-SYN-0001", "source_channel": "telegram_bot"},
    "lines": [{"line_id": "L1", "product": "business_card"}],
}
SUBMIT = {
    "form_id": "order_form",
    "form_revision": 2,
    "stage": "submit",
    "header": {
        "client_ref": "CL-SYN-0001",
        "source_channel": "telegram_bot",
        "payment_form": "invoice",
        "payment_terms": {"kind": "deferral", "days": 5},
        "invoice_vat_wish": True,
    },
    "lines": [
        {
            "line_id": "L1",
            "product": "business_card",
            "variant_id": "BCV-0001",
            "run": 500,
            "quote_ref": {"calculation_id": CALC, "runs": [100, 500], "run": 500},
            "wanted_date": "nearest",
            "layout": "ready",
        },
        {
            "line_id": "L2",
            "product": "sticker",
            "variant_id": "SKV-0001",
            "run": 50,
            "quote_ref": {"calculation_id": "calc-fedcba9876543210", "runs": [50], "run": 50},
            "wanted_date": "2026-12-30",
            "layout": "later",
        },
    ],
}


def changed(base: dict, path: str, value: object) -> dict:
    """A copy with one value set (path like header.payment_terms.kind or lines.0.run); value DELETE
    removes the key."""
    out = copy.deepcopy(base)
    *head, last = path.split(".")
    node = out
    for key in head:
        node = node[int(key)] if key.isdigit() else node[key]
    if value == "DELETE":
        del node[int(last) if last.isdigit() else last]
    else:
        node[int(last) if last.isdigit() else last] = value
    return out


def test_the_schema_is_valid_and_closed() -> None:
    schema = json.loads((FORMS / "order_form_r2.schema.json").read_text(encoding="utf-8"))
    check.validator()  # check_schema inside

    def closed(node: object) -> list[str]:
        found = []
        if isinstance(node, dict):
            if (
                node.get("type") == "object"
                and "properties" in node
                and node.get("additionalProperties") is not False
            ):
                found.append(str(sorted(node["properties"]))[:60])
            for value in node.values():
                found += closed(value)
        elif isinstance(node, list):
            for value in node:
                found += closed(value)
        return found

    assert closed(schema) == []  # GPT blocker 4: no open object anywhere


def test_good_packages_pass_at_their_stage() -> None:
    assert check.reasons(DRAFT) == []
    assert check.reasons(SUBMIT) == []
    accepted = changed(
        changed(SUBMIT, "stage", "accepted"), "header.order_date", "2026-12-18T19:55:00+02:00"
    )
    assert check.reasons(accepted) == []


@pytest.mark.parametrize(
    "path, value",
    [
        ("lines.0.run", 0),
        ("lines.0.run", -1),
        ("lines.0.run", 2.5),
        ("lines.0.run", None),
        ("lines.0.run", 1_000_001),
        ("lines.0.variant_id", "BCV-1"),
        ("lines.0.variant_id", "LFV-0001"),  # ready variants of the first slice only (K123)
        ("lines.0.wanted_date", "soon"),
        ("lines.0.layout", "maybe"),
        ("lines.0.quote_ref", "DELETE"),  # submit needs the quote
        ("lines.0.quote_ref.calculation_id", "calc-XYZ"),
        ("lines.0.price", 300),  # no price in the form (K482)
        ("lines.0.quote_ref.price_total", 300),
        ("header.phone", "x"),  # no person in the form (K117, K360) - and no unknown field at all
        ("header.payment_form", "crypto"),
        (
            "header.payment_terms.kind",
            "prepay",
        ),  # the accounting dictionary is prepaid / on_receipt / deferral
        ("header.payment_terms", {"kind": "deferral"}),  # deferral needs days
        ("header.payment_terms", {"kind": "prepaid", "days": 3}),  # days only for deferral
        ("header.payment_terms.days", 0),
        ("header.payment_terms", "DELETE"),
        ("header.payment_form", "DELETE"),
        ("header.order_date", "2026-12-18T19:55:00+02:00"),  # the register sets it, not the client
        ("header.source_channel", "viber"),
        ("form_revision", 1),
        ("form_id", "business_card"),  # EXR-001 sends this today - refused, the form is order_form
        ("stage", "sent"),
        ("extra", True),
    ],
)
def test_bad_submit_packages_are_refused(path: str, value: object) -> None:
    assert check.reasons(changed(SUBMIT, path, value)), (path, value)


def test_the_vat_wish_needs_an_invoice() -> None:
    assert check.reasons(changed(SUBMIT, "header.payment_form", "cash"))
    assert (
        check.reasons(
            changed(
                changed(SUBMIT, "header.payment_form", "cash"), "header.invoice_vat_wish", "DELETE"
            )
        )
        == []
    )


def test_line_ids_are_unique_and_bounded() -> None:
    assert any("repeats" in r for r in check.reasons(changed(SUBMIT, "lines.1.line_id", "L1")))
    many = changed(
        DRAFT, "lines", [{"line_id": f"L{i}", "product": "business_card"} for i in range(51)]
    )
    assert check.reasons(many)
    assert check.reasons(changed(DRAFT, "lines", []))


def test_quote_ref_must_be_the_lines_own() -> None:
    """GPT blocker 1: two lines - two calculations; one calculation with two runs - 500 chosen; a
    foreign run refused."""
    assert check.reasons(SUBMIT) == []
    assert check.reasons(changed(SUBMIT, "lines.0.quote_ref.run", 100))  # not the line's run
    assert check.reasons(
        changed(changed(SUBMIT, "lines.0.quote_ref.run", 1000), "lines.0.run", 1000)
    )  # not in runs


def test_freshness_is_the_id_or_the_seen_price() -> None:
    """The analyst 20:12 - (C) with (A) as the fast path: the same id - fresh; otherwise the price
    the client saw (kept by the register) against the price now; equal - fresh, different or
    unknown - stale."""
    asked = []

    def same(variant: str, runs: list[int]) -> dict:
        asked.append((variant, runs))
        ids = {"BCV-0001": CALC, "SKV-0001": "calc-fedcba9876543210"}
        return {"calculation_id": ids[variant], "price_total": 900.0}

    assert check.reasons(SUBMIT, recalculate=same) == []
    assert asked == [("BCV-0001", [500]), ("SKV-0001", [50])]  # the fixed shape: [the line's run]

    def new_engine(variant: str, runs: list[int]) -> dict:
        return {"calculation_id": "calc-1111111111111111", "price_total": 900.0}

    seen = {"L1": 900.0, "L2": 900.0}
    assert check.reasons(SUBMIT, recalculate=new_engine, seen_prices=seen) == []  # same price
    stale = check.reasons(SUBMIT, recalculate=new_engine, seen_prices={"L1": 850.0, "L2": 900.0})
    assert len(stale) == 1 and "L1" in stale[0] and "stale" in stale[0]
    unknown = check.reasons(SUBMIT, recalculate=new_engine)
    assert len(unknown) == 2  # no seen price - stale, never guessed fresh


def test_the_payment_terms_dictionary_is_the_accounting_lines() -> None:
    form = yaml.safe_load((FORMS / "order_form_r2.yaml").read_text(encoding="utf-8"))
    assert form["header"]["payment_terms"]["fields"]["kind"]["values"] == [
        "prepaid",
        "on_receipt",
        "deferral",
    ]
    assert "facts of payments" not in str(
        form["header"]
    )  # the facts are records of the register (K574)
    assert form["lines"]["limit"] == {"min": 1, "max": 50}


def test_the_revisions_registry_holds_both_and_accepts_none_yet() -> None:
    revisions = yaml.safe_load((FORMS / "order_form_revisions.yaml").read_text(encoding="utf-8"))[
        "revisions"
    ]
    assert [r["form_revision"] for r in revisions] == [1, 2]
    assert all(r["status"] == "draft" and r["accepts_new_packages"] is False for r in revisions)
    for r in revisions:
        assert (ROOT / r["file"]).is_file()


def test_the_sources_snapshot_is_pinned_and_the_mapping_holds() -> None:
    """GPT blocker 8: exact commits and digests; the mapping is checked on the pinned copies, never
    live."""
    snap = yaml.safe_load(
        (FORMS / "order_form_r2_sources_snapshot.yaml").read_text(encoding="utf-8")
    )
    texts = {}
    for name, src in snap["sources"].items():
        assert re.fullmatch(r"[0-9a-f]{40}", src["commit"]) and re.fullmatch(
            r"[0-9a-f]{64}", src["file_sha256"]
        )
        data = (ROOT / src["copy"]).read_bytes()
        assert hashlib.sha256(data).hexdigest() == src["copy_sha256"], name
        texts[name] = data.decode("utf-8")
    columns = {
        "register": "operations_register_draft",
        "bot": "telegram_bot_blank",
        "calculator": "calculator_request",
    }
    for row in snap["mapping"]:
        for column, source in columns.items():
            field = row[column]
            if field is not None:
                assert re.search(rf"\b{re.escape(field)}\b", texts[source]), (
                    row["form"],
                    column,
                    field,
                )
    register_fields = re.findall(r'"([a-z_]+)"', texts["operations_register_draft"])
    mapped = {row["register"] for row in snap["mapping"]} | set(snap["not_mapped"])
    assert (
        set(register_fields) <= mapped
    )  # every field of the register's draft is mapped or explained


def test_r1_is_unchanged() -> None:
    """r1 is never edited after the fact (K97, K340): its file still says revision 1, draft."""
    r1 = yaml.safe_load((FORMS / "order_form.yaml").read_text(encoding="utf-8"))
    assert r1["form_revision"] == 1 and r1["status"] == "draft"


def test_reviewer_cases_of_the_validator() -> None:
    """The review 2026-12-18: a business card line with a sticker variant is refused; a draft line
    with a quote but no variant is refused, never a crash; freshness is asked for every line."""
    assert check.reasons(changed(SUBMIT, "lines.0.variant_id", "SKV-0001"))
    draft = changed(DRAFT, "lines.0.quote_ref", {"calculation_id": CALC, "runs": [100], "run": 100})
    draft = changed(draft, "lines.0.run", 100)

    def fresh(variant: str, runs: list[int]) -> dict:
        return {"calculation_id": CALC, "price_total": 1.0}

    assert any("without variant_id" in r for r in check.reasons(draft, recalculate=fresh))
    bad_first = changed(SUBMIT, "lines.0.quote_ref.run", 100)
    asked = []
    check.reasons(bad_first, recalculate=lambda v, r: asked.append(v) or fresh(v, r))
    assert "SKV-0001" in asked  # a reason on line 1 does not skip the freshness of line 2
