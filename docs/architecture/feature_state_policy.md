# Feature State Policy

## Status

Draft policy for review (the owner's decision K268, 2026-11-29). The machine standard is
`catalog/standards/feature_states_v0_1.yaml`.

## Purpose

Inside the organisation nothing is hidden: a function that is not working yet stays visible, grey and inactive, with
a small info mark whose hint tells its state. Outside, to clients, an inactive function is not shown. The reason is
the owner's: a hidden function is forgotten and built a second time.

## States

| State | Inside | Outside |
|---|---|---|
| `planned` — Заплановано | grey, inactive, info mark | not shown |
| `in_development` — У розробці | grey, inactive, info mark | not shown |
| `ready_blocked` — Готово, тимчасово заблоковано | grey, inactive, info mark | not shown |
| `pilot` — Пілот | active for the pilot circle, pilot mark | only to the pilot circle |
| `active` — Діє | normal | when meant for clients |

The hint carries the state, a reason in plain words and its basis (a K record or a roadmap step); optionally the step,
since when, who may change it, the pilot circle and its end.

## Rules

1. The state is data — a row of the module's feature registry — not code. A change of state is recorded with who and
   when.
2. An inactive function refuses its action even when called directly (protection against wrong actions, K269).
3. Every module keeps its own rows (K75). Until it does, the Blueprint caretaker keeps the first rows in one registry.
4. Records are not functions: a client hidden after 24 months keeps its own data status. A ready variant marked hidden
   reads by the same rule — grey inside, not shown outside.

## Common practice

Feature flags (release and permission toggles) keep a ready function switched off without deleting it, and a
disabled control stays visible and says why it is disabled. This policy joins the two.
