"""The feature states standard (K268).

Five states; every inactive state is grey inside and never shown outside.
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[2]
STANDARD = ROOT / "catalog" / "standards" / "feature_states_v0_1.yaml"
POLICY = ROOT / "docs" / "architecture" / "feature_state_policy.md"
INACTIVE = ("planned", "in_development", "ready_blocked")


def _standard() -> dict:
    return yaml.safe_load(STANDARD.read_text(encoding="utf-8"))


def test_the_five_states_in_order() -> None:
    ids = [state["id"] for state in _standard()["states"]]
    assert ids == ["planned", "in_development", "ready_blocked", "pilot", "active"]


def test_inactive_states_are_grey_inside_and_never_shown_outside() -> None:
    states = {state["id"]: state for state in _standard()["states"]}
    for state_id in INACTIVE:
        state = states[state_id]
        grey = {"shown": True, "active": False, "look": "grey", "mark": "info"}
        assert state["inside"] == grey, state_id
        assert state["outside"] == {"shown": False}, state_id
        assert state["hint_uk"], state_id


def test_every_state_is_shown_inside() -> None:
    assert all(state["inside"]["shown"] is True for state in _standard()["states"])


def test_hint_and_row_fields_name_the_reason_and_basis() -> None:
    standard = _standard()
    assert {"state", "reason_uk", "basis"} <= set(standard["hint_fields"]["required"])
    row = set(standard["row_fields"]["required"])
    assert {"id", "module", "state", "reason_uk", "basis"} <= row


def test_the_policy_doc_names_every_state() -> None:
    text = POLICY.read_text(encoding="utf-8")
    for state in _standard()["states"]:
        assert f"`{state['id']}`" in text, state["id"]
