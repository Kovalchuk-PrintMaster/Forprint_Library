#!/usr/bin/env python3
"""One order package against the order form r2 (K109): the closed schema plus what it cannot hold.

    python scripts/forms/validate_order_package_v0_2.py <package.json>
    -> ORDER_PACKAGE=OK / ORDER_PACKAGE=REFUSED and its reasons

The schema (catalog/forms/order_form_r2.schema.json) refuses unknown fields on every level and holds
the stages. On top of it: line_id is unique within the order; quote_ref.run equals the line's run
and is one of quote_ref.runs. Freshness of quote_ref (the calculator reproduces the same
calculation_id for {ready_variant, runs}) needs the calculator - a caller passes `recalculate` (the
register asks the calculator's socket, K20); without it the answer says "freshness not checked",
never "fresh". Read only; it changes nothing.

This is the library's reference check of its own form - the gateway (EXTEND of its validator, not a
second one) and the register call the same schema; this file is what their tests compare against.
Freshness (the order form r2, quote_ref_rule, WORKING): `recalculate(variant, [run])` returns the
calculator's {calculation_id, price_total} now; the same id - fresh (A); else the price the client
saw (`seen_prices[line_id]`, kept by the register) must equal the price now (C).
"""

from __future__ import annotations

import json
import sys
from collections.abc import Callable
from pathlib import Path
from typing import Any

from jsonschema import Draft202012Validator, FormatChecker

ROOT = Path(__file__).resolve().parents[2]
SCHEMA = ROOT / "catalog" / "forms" / "order_form_r2.schema.json"


def validator() -> Draft202012Validator:
    schema = json.loads(SCHEMA.read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(schema)
    return Draft202012Validator(schema, format_checker=FormatChecker())


def reasons(
    package: Any,
    recalculate: Callable[[str, list[int]], dict[str, Any]] | None = None,
    seen_prices: dict[str, float] | None = None,
) -> list[str]:
    """Every reason to refuse; empty when the package is acceptable at its stage."""
    found = [
        f"schema: {'/'.join(map(str, e.absolute_path)) or '-'}: {e.message}"
        for e in validator().iter_errors(package)
    ]
    if found or not isinstance(package, dict):
        return sorted(found)
    lines = package["lines"]
    ids = [line["line_id"] for line in lines]
    found += [f"line_id {i!r} repeats" for i in sorted({i for i in ids if ids.count(i) > 1})]
    prefixes = {"business_card": "BCV-", "sticker": "SKV-"}
    for line in lines:
        name = line["line_id"]
        variant = line.get("variant_id")
        if variant is not None and not variant.startswith(prefixes[line["product"]]):
            found.append(f"line {name}: variant {variant} is not a {line['product']} variant")
        ref = line.get("quote_ref")
        if ref is None:
            continue
        if ref["run"] != line.get("run"):
            found.append(f"line {name}: quote_ref.run {ref['run']} is not the line's run")
        if ref["run"] not in ref["runs"]:
            found.append(f"line {name}: quote_ref.run {ref['run']} is not among quote_ref.runs")
        if variant is None:
            found.append(f"line {name}: quote_ref without variant_id")
            continue
        if recalculate is not None:
            now = recalculate(variant, [ref["run"]])
            if now["calculation_id"] == ref["calculation_id"]:
                continue  # (A) the fast path
            seen = (seen_prices or {}).get(name)
            if seen is None or seen != now["price_total"]:
                found.append(
                    f"line {name}: stale - the price now is {now['price_total']}, seen {seen};"
                    " back to the client for confirmation"
                )
    return found


def main(argv: list[str]) -> int:
    if len(argv) != 1:
        print("usage: validate_order_package_v0_2.py <package.json>", file=sys.stderr)
        return 2
    package = json.loads(Path(argv[0]).read_text(encoding="utf-8"))
    found = reasons(package)
    if found:
        print("ORDER_PACKAGE=REFUSED")
        for reason in found:
            print(f"REASON={reason}")
        return 1
    print("ORDER_PACKAGE=OK freshness=not_checked")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
