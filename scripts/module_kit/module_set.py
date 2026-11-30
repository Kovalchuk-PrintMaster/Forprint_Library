#!/usr/bin/env python3
"""The one module kit (gate item 5, K154, K158): derived step states, ready steps, the status, the
index, the graph, the checks - one script for every module (K75), kept in the library.

Shared copy (library, scripts/module_kit/module_set.py) - a module carries a byte-identical copy
at scripts/coordination/module_set.py with its sha256 in its toolbox list; everything
module-specific is in the module's coordination/module/module_set.yaml (module, roadmap, title_uk,
pack_purpose, boundaries; optional index_roots, risks). Born as the accounting module's script
(pilot 1 of 2, the analyst's working decision 2026-11-27 ~23:45) - its output there stays the same
byte for byte.

    python scripts/coordination/module_set.py build           # make module-set
    python scripts/coordination/module_set.py check           # make module-set-check (make check)
    python scripts/coordination/module_set.py handoff-check   # make assistant-handoff-check
    python scripts/coordination/module_set.py pack            # make assistant-pack

Sources (written by people and assistants):
    the roadmap named in module_set.yaml - can_at_the_end and the steps (no state, no
        ready: the fields of the Blueprint portfolio model id, title_uk, phase, basis, sources,
        depends_on, goal_refs, temperature 1.000-5.000);
    coordination/status/step_journal.jsonl - the moves of the steps, append only.
Generated (never by hand; `check` fails when they differ from a fresh build - it never fixes):
    coordination/status/current_status.yaml / .md, coordination/module/index.yaml,
    coordination/module/graph.yaml.
`pack` writes the MODULE_ONBOARD archive into the module's runtime folder, never into git.
"""

from __future__ import annotations

import hashlib
import json
import os
import re
import subprocess
import sys
import time
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

import yaml

REPOSITORY = Path(__file__).resolve().parents[2]
CONFIG = "coordination/module/module_set.yaml"
CONFIG_REQUIRED = ("module", "roadmap", "title_uk", "pack_purpose", "boundaries")
JOURNAL = "coordination/status/step_journal.jsonl"
STATUS_YAML = "coordination/status/current_status.yaml"
STATUS_MD = "coordination/status/current_status.md"
INDEX = "coordination/module/index.yaml"
GRAPH = "coordination/module/graph.yaml"
GENERATED = (STATUS_YAML, STATUS_MD, INDEX, GRAPH)
RISKS_DEFAULT = "coordination/status/temporary_decision_register_v0_1.yaml"
REQUIRED_FIXED = (
    "AGENTS.md",
    "README.md",
    "Makefile",
    "coordination/bootstrap/START_HERE.md",
    "coordination/module/manifest.yaml",
    "coordination/module/passport.yaml",
    "coordination/module/toolbox.yaml",
    "coordination/reports/index.yaml",
    "coordination/status/next_questions_for_blueprint.md",
    JOURNAL,
)
FORBIDDEN = ("forprint_module_manifest.yaml",)  # the manifest lives only in coordination/module/
STATES = ("done", "active", "planned", "proposed", "deferred", "stub")
TAKEABLE = ("planned", "proposed", "active")
PHASES = ("зроблено", "Ф0", "Ф1", "Ф2", "Ф3")
# rule 6 of section 11.1 of the new module protocol (K73, K87)
BASES = ("roadmap", "погоджено", "рішення", "СИНТЕТИКА", "ТИМЧАСОВО НЕ ЗАКРИТО")
STEP_REQUIRED = ("id", "title_uk", "phase", "basis", "goal_refs", "temperature")
STEP_FORBIDDEN = ("state", "ready", "status")
GOAL_REQUIRED = ("id", "result_uk", "basis", "source")
PLACEHOLDER = re.compile(r"\{(now|branch|commit)\}")
INDEX_ROOTS_DEFAULT = (
    "app/",
    "scripts/",
    "contracts/",
    "config/",
    "coordination/module/",
    "coordination/plans/",
    "coordination/proposals/",
    "coordination/roadmap/",
    "coordination/root_packages/",
)
PACK_FIXED = (
    "AGENTS.md",
    "README.md",
    "coordination/bootstrap/START_HERE.md",
    "coordination/module/manifest.yaml",
    "coordination/module/passport.yaml",
    "coordination/module/passport.md",
    "coordination/module/toolbox.yaml",
    JOURNAL,
    STATUS_YAML,
    STATUS_MD,
    INDEX,
    GRAPH,
    "coordination/reports/index.yaml",
    "coordination/status/next_questions_for_blueprint.md",
)
BLUEPRINT = Path("/srv/software_development/forprint-project/forprint_system_blueprint")
# The kit copy (the analyst 2026-11-30 17:55): the module's byte copy of this script, its sha256
# in the module's toolbox list under KIT_TOOL_ID, and - in handoff-check - the library's main
# from a fresh mirror.
KIT_COPY = "scripts/coordination/module_set.py"
KIT_LIBRARY_PATH = "scripts/module_kit/module_set.py"
KIT_TOOL_ID = "module_kit_script"
TOOLBOX = "coordination/module/toolbox.yaml"
# ASSUMPTION: the mirror clones of the module repositories from GitHub (planned, the analyst 17:55)
LIBRARY_MIRROR_DEFAULT = (
    "/srv/software_development/forprint-runtime/forprint_module_mirrors/forprint_library.git"
)
MIRROR_MAX_AGE_HOURS = 36
BLUEPRINT_ROUTES = (
    "AGENTS.md",
    "coordination/bootstrap/START_HERE.md",
    "coordination/standards/governance/new_module_bootstrap_protocol_v0_1.md",
)


# Every git call of the kit (the analyst 2026-12-01 00:50): it reads a module's or the library
# mirror's repository, so nothing of that repository or the system may steer it - no lazy fetch,
# no replace objects, no system config, no fsmonitor, no transport.
GIT_ENV = {"GIT_NO_LAZY_FETCH": "1", "GIT_NO_REPLACE_OBJECTS": "1", "GIT_CONFIG_NOSYSTEM": "1"}
GIT_FLAGS = ("-c", "core.fsmonitor=false", "-c", "protocol.allow=never")


def git_run(
    where: Path, *args: str, text: bool = True, check: bool = False
) -> subprocess.CompletedProcess:
    """git -C <where> <args> with the kit's flags and environment."""
    return subprocess.run(
        ["git", *GIT_FLAGS, "-C", str(where), *args],
        capture_output=True,
        text=text,
        check=check,
        env={**os.environ, **GIT_ENV},
    )


def _read(root: Path, path: str) -> str:
    return (root / path).read_text(encoding="utf-8")


def load_config(root: Path) -> dict[str, Any]:
    """The module's own settings of the kit; a missing or broken file is a check failure."""
    config = yaml.safe_load(_read(root, CONFIG))
    if not isinstance(config, dict):
        raise ValueError(f"{CONFIG}: not a mapping")
    missing = [k for k in CONFIG_REQUIRED if not config.get(k)]
    if missing:
        raise ValueError(f"{CONFIG}: no {', '.join(missing)}")
    if not isinstance(config["boundaries"], dict):
        raise ValueError(f"{CONFIG}: boundaries is not a mapping")
    roots = config.get("index_roots", list(INDEX_ROOTS_DEFAULT))
    if not isinstance(roots, list) or not all(isinstance(r, str) and r for r in roots):
        raise ValueError(f"{CONFIG}: index_roots is not a list of paths")
    return config


def roadmap_path(root: Path) -> str:
    return str(load_config(root)["roadmap"])


def risks_path(root: Path) -> str:
    return str(load_config(root).get("risks") or RISKS_DEFAULT)


def load_roadmap(root: Path) -> dict[str, Any]:
    return yaml.safe_load(_read(root, roadmap_path(root)))


def load_journal(root: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in _read(root, JOURNAL).splitlines() if line.strip()]


def derive_states(roadmap: dict[str, Any], journal: list[dict[str, Any]]) -> dict[str, str | None]:
    """The state of a step = the target of its last journal event (None: no event yet)."""
    states: dict[str, str | None] = {s["id"]: None for s in roadmap["steps"]}
    for event in journal:
        if event.get("step") in states:
            states[event["step"]] = event.get("to")
    return states


def readiness(roadmap: dict[str, Any], states: dict[str, str | None]) -> dict[str, list[str]]:
    """step -> what it waits for ([] = ready). Only a takeable step can be ready; a dependency
    outside the roadmap (another module, a gate) is never taken as met."""
    waits: dict[str, list[str]] = {}
    for step in roadmap["steps"]:
        if states.get(step["id"]) not in TAKEABLE:
            continue
        missing = []
        for dep in step.get("depends_on") or []:
            if dep not in states:
                missing.append(f"{dep} (outside the module)")
            elif states[dep] != "done":
                missing.append(f"{dep} ({states[dep]})")
        waits[step["id"]] = missing
    return waits


def _open_high_risks(root: Path) -> list[str]:
    try:
        register = yaml.safe_load(_read(root, risks_path(root))) or {}
    except (OSError, yaml.YAMLError):
        return []
    entries = register.get("entries") or register.get("decisions") or []
    return sorted(
        e["id"]
        for e in entries
        if isinstance(e, dict)
        and str(e.get("status", "")).upper() == "OPEN"
        and e.get("risk") == "high"
    )


def build_status(root: Path) -> tuple[dict[str, Any], str]:
    config = load_config(root)
    roadmap, journal = load_roadmap(root), load_journal(root)
    states = derive_states(roadmap, journal)
    waits = readiness(roadmap, states)
    by_id = {s["id"]: s for s in roadmap["steps"]}
    ready = sorted(
        (s for s, w in waits.items() if not w), key=lambda s: (-by_id[s]["temperature"], s)
    )
    status = {
        "schema_version": "forprint_module_current_status_v0_2",
        "module_name": config["module"],
        "generated_by": "scripts/coordination/module_set.py build - never by hand",
        "as_of": journal[-1]["at"] if journal else None,
        "roadmap": config["roadmap"],
        "steps_by_state": dict(sorted(Counter(str(v) for v in states.values()).items())),
        "active_steps": sorted(s for s, v in states.items() if v == "active"),
        "ready_steps": [
            {"id": s, "temperature": by_id[s]["temperature"], "title_uk": by_id[s]["title_uk"]}
            for s in ready
        ],
        "hottest_ready_step": ready[0] if ready else None,
        "waiting_steps": [{"id": s, "waits_for": w} for s, w in sorted(waits.items()) if w],
        "open_high_risks": _open_high_risks(root),
        "boundaries": config["boundaries"],
    }
    lines = [
        f"# {config['title_uk']} (згенеровано, не правити руками)",
        "",
        f"Згенеровано `make module-set` з `{config['roadmap']}` і `{JOURNAL}`;"
        f" остання подія журналу: {status['as_of']}.",
        "",
        "Кроки за станом: "
        + ", ".join(f"{k} {v}" for k, v in status["steps_by_state"].items())
        + ".",
        "",
        "## Готові кроки (за температурою)",
        "",
    ]
    lines += [
        f"- `{r['id']}` {r['temperature']:.3f} — {r['title_uk']}" for r in status["ready_steps"]
    ] or ["- немає"]
    lines += ["", "## Чекають", ""]
    lines += [
        f"- `{w['id']}` — чекає {', '.join(w['waits_for'])}" for w in status["waiting_steps"]
    ] or ["- немає"]
    lines += ["", "## Відкриті ризики високого рівня", ""]
    lines += [f"- {r}" for r in status["open_high_risks"]] or ["- немає"]
    return status, "\n".join(lines) + "\n"


def _tracked(root: Path) -> list[str]:
    result = git_run(root, "ls-files", check=True)
    return sorted(result.stdout.splitlines())


def _purpose(root: Path, path: str) -> str | None:
    text = (root / path).read_text(encoding="utf-8", errors="replace")[:4000]
    if path.endswith(".py"):
        m = re.search(r'"""\s*\n?(.+?)\n', text)
        return m.group(1).strip() if m else None
    if path.endswith(".md"):
        m = re.search(r"^#\s+(.+)$", text, re.M)
        return m.group(1).strip() if m else None
    if path.endswith((".yaml", ".yml")):
        for key in ("title_uk", "title", "contract_id", "schema_version"):
            m = re.search(rf"^{key}:\s*(.+)$", text, re.M)
            if m:
                return m.group(1).strip().strip("'\"")
        m = re.search(r"^#\s*(.+)$", text, re.M)
        return m.group(1).strip() if m else None
    return None


def build_index(root: Path) -> dict[str, Any]:
    config = load_config(root)
    roots = tuple(config.get("index_roots", INDEX_ROOTS_DEFAULT))
    items = []
    for path in _tracked(root):
        if path in GENERATED or not path.startswith(roots) or "/examples/" in path:
            continue
        if not path.endswith((".py", ".yaml", ".yml", ".md", ".sql", ".bsl", ".os", ".in", ".sh")):
            continue
        kind = path.split("/", 2)[1] if path.startswith("coordination/") else path.split("/", 1)[0]
        items.append({"path": path, "kind": kind, "purpose": _purpose(root, path)})
    return {
        "schema_version": "forprint_module_index_v0_1",
        "module": config["module"],
        "generated_by": "scripts/coordination/module_set.py build - never edited by hand",
        "counts": dict(sorted(Counter(i["kind"] for i in items).items())),
        "items": items,
    }


def build_graph(root: Path) -> dict[str, Any]:
    config = load_config(root)
    roadmap, journal = load_roadmap(root), load_journal(root)
    states = derive_states(roadmap, journal)
    nodes = [{"id": g["id"], "kind": "goal"} for g in roadmap.get("can_at_the_end", [])]
    edges = []
    external: set[str] = set()
    for step in roadmap["steps"]:
        nodes.append(
            {
                "id": step["id"],
                "kind": "step",
                "state": states[step["id"]],
                "phase": step["phase"],
                "temperature": step["temperature"],
            }
        )
        for dep in step.get("depends_on") or []:
            edges.append({"from": step["id"], "to": dep, "kind": "depends_on"})
            if dep not in states:
                external.add(dep)
        edges += [
            {"from": step["id"], "to": g, "kind": "goal_ref"} for g in step.get("goal_refs", [])
        ]
    for path in sorted(
        p for p in _tracked(root) if p.startswith("contracts/") and p.endswith(".yaml")
    ):
        contract = yaml.safe_load(_read(root, path)) or {}
        cid = contract.get("contract_id")
        if not cid:
            continue
        nodes.append({"id": cid, "kind": "contract", "status": contract.get("status")})
        consumers = contract.get("consumers") or contract.get("consumer") or []
        for consumer in consumers if isinstance(consumers, list) else [consumers]:
            name = str(consumer).split(" (")[0].split(" - ")[0]
            external.add(name)
            edges.append({"from": cid, "to": name, "kind": "consumed_by"})
    nodes += [{"id": e, "kind": "outside"} for e in sorted(external)]
    return {
        "schema_version": "forprint_module_graph_v0_1",
        "module": config["module"],
        "generated_by": "scripts/coordination/module_set.py build - never edited by hand",
        "nodes": nodes,
        "edges": edges,
    }


def _dump(data: Any) -> str:
    return yaml.safe_dump(data, allow_unicode=True, sort_keys=False, width=120)


def generated(root: Path) -> dict[str, str]:
    status, status_md = build_status(root)
    return {
        STATUS_YAML: _dump(status),
        STATUS_MD: status_md,
        INDEX: _dump(build_index(root)),
        GRAPH: _dump(build_graph(root)),
    }


def required(root: Path) -> tuple[str, ...]:
    return (*REQUIRED_FIXED, CONFIG, roadmap_path(root))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def kit_copy_problems(root: Path) -> list[str]:
    """The module's copy of the kit script must match the sha256 its toolbox list records."""
    copy = root / KIT_COPY
    if not copy.is_file():
        return [f"missing {KIT_COPY} (the byte copy of the library's kit script)"]
    try:
        toolbox = yaml.safe_load(_read(root, TOOLBOX)) or {}
    except (OSError, yaml.YAMLError) as error:
        return [f"{TOOLBOX}: not readable ({error.__class__.__name__})"]
    tools = toolbox.get("tools") if isinstance(toolbox, dict) else None
    entries = [t for t in tools or [] if isinstance(t, dict) and t.get("id") == KIT_TOOL_ID]
    if len(entries) != 1 or not entries[0].get("sha256"):
        return [f"{TOOLBOX}: needs one {KIT_TOOL_ID} entry with the copy's sha256"]
    actual = _sha256(copy)
    if entries[0]["sha256"] != actual:
        return [f"{KIT_COPY} sha256 {actual} differs from {TOOLBOX} ({entries[0]['sha256']})"]
    return []


def library_comparison(root: Path) -> tuple[list[str], str]:
    """(problems, note): a stale copy is a problem; no fresh mirror is NOT CHECKED, never a pass."""
    mirror = Path(os.environ.get("FORPRINT_LIBRARY_MIRROR", LIBRARY_MIRROR_DEFAULT))
    stamp = mirror / "FETCH_HEAD"
    if not stamp.is_file():
        return [], f"KIT_COPY_VS_LIBRARY=NOT_CHECKED no library mirror at {mirror}"
    age = (time.time() - stamp.stat().st_mtime) / 3600
    if age > MIRROR_MAX_AGE_HOURS:
        return [], f"KIT_COPY_VS_LIBRARY=NOT_CHECKED the library mirror is {age:.0f} h old"
    shown = git_run(mirror, "show", f"refs/heads/main:{KIT_LIBRARY_PATH}", text=False)
    if shown.returncode:
        return [], f"KIT_COPY_VS_LIBRARY=NOT_CHECKED no {KIT_LIBRARY_PATH} on the library main"
    copy = root / KIT_COPY
    if not copy.is_file():
        return [], "KIT_COPY_VS_LIBRARY=NOT_CHECKED no module copy"
    library_sha = hashlib.sha256(shown.stdout).hexdigest()
    if library_sha != _sha256(copy):
        return [f"{KIT_COPY} is stale: the library main has sha256 {library_sha}"], ""
    return [], "KIT_COPY_VS_LIBRARY=PASS"


def problems(root: Path) -> list[str]:
    found: list[str] = []
    if not (root / CONFIG).is_file():
        return [f"missing {CONFIG}"]
    try:
        load_config(root)
    except (ValueError, yaml.YAMLError) as error:
        return [str(error)]
    found += [f"missing {p}" for p in required(root) if not (root / p).is_file()]
    found += kit_copy_problems(root)
    found += [
        f"{p} must not exist (the manifest lives in coordination/module/)"
        for p in FORBIDDEN
        if (root / p).exists()
    ]
    if found:
        return found
    roadmap = load_roadmap(root)
    goals = {g.get("id") for g in roadmap.get("can_at_the_end", [])}
    for g in roadmap.get("can_at_the_end", []):
        found += [f"can_at_the_end {g.get('id')}: no {k}" for k in GOAL_REQUIRED if not g.get(k)]
    ids = [s.get("id") for s in roadmap.get("steps", [])]
    found += [f"step id twice: {i}" for i, n in Counter(ids).items() if n > 1]
    for s in roadmap.get("steps", []):
        found += [f"step {s.get('id')}: no {k}" for k in STEP_REQUIRED if k not in s]
        found += [
            f"step {s.get('id')}: {k} is derived, never written" for k in STEP_FORBIDDEN if k in s
        ]
        t = s.get("temperature")
        if not isinstance(t, int | float) or not 1.0 <= t <= 5.0 or round(t, 3) != t:
            found.append(f"step {s.get('id')}: temperature {t!r} is not 1.000-5.000")
        if s.get("phase") not in PHASES:
            found.append(f"step {s.get('id')}: phase {s.get('phase')!r}")
        if s.get("basis") not in BASES:
            found.append(f"step {s.get('id')}: basis {s.get('basis')!r}")
        found += [
            f"step {s.get('id')}: unknown goal {g}"
            for g in s.get("goal_refs", [])
            if g not in goals
        ]
    try:
        journal = load_journal(root)
    except json.JSONDecodeError as error:
        return found + [f"{JOURNAL}: not JSON lines ({error})"]
    for n, e in enumerate(journal, 1):
        if not all(e.get(k) for k in ("at", "step", "to")):
            found.append(f"{JOURNAL} line {n}: needs at, step, to")
        elif e["step"] not in ids:
            found.append(f"{JOURNAL} line {n}: unknown step {e['step']}")
        elif e["to"] not in STATES:
            found.append(f"{JOURNAL} line {n}: unknown state {e['to']}")
    states = derive_states(roadmap, journal)
    found += [f"step {s} has no journal event" for s, v in states.items() if v is None]
    head = git_run(root, "show", f"HEAD:{JOURNAL}")
    if head.returncode == 0 and not _read(root, JOURNAL).startswith(head.stdout):
        found.append(f"{JOURNAL} is append only - a line of HEAD changed or went away")
    for path, text in generated(root).items():
        current = (root / path).read_text(encoding="utf-8") if (root / path).is_file() else None
        if current != text:
            found.append(f"{path} is not the fresh build - run make module-set")
        elif PLACEHOLDER.search(text):
            found.append(f"{path} holds a placeholder")
    return found


def _git(root: Path, *args: str) -> str:
    result = git_run(root, *args)
    return result.stdout.strip() if result.returncode == 0 else ""


def handoff_check(root: Path, notes: list[str] | None = None) -> list[str]:
    found = [
        f"module git: {what}" for what, ok in (("HEAD", _git(root, "rev-parse", "HEAD")),) if not ok
    ]
    found += [
        p for p in problems(root) if p.startswith(("missing", "coordination/status/current_status"))
    ]
    if not _git(BLUEPRINT, "rev-parse", "origin/main"):
        found.append(f"the Blueprint root {BLUEPRINT} is not readable")
    else:
        for route in BLUEPRINT_ROUTES:
            if git_run(BLUEPRINT, "cat-file", "-e", f"origin/main:{route}").returncode:
                found.append(f"the Blueprint route {route} is missing on origin/main")
    stale, note = library_comparison(root)
    found += stale
    if note and notes is not None:
        notes.append(note)
    return found


def pack(root: Path, out_dir: Path) -> Path:
    config = load_config(root)
    head = _git(root, "rev-parse", "HEAD")
    pack_files = (*PACK_FIXED, CONFIG, config["roadmap"], risks_path(root))
    files = [p for p in pack_files if (root / p).is_file()]
    manifest = {
        "package_type": "MODULE_ONBOARD",
        "target_module_or_portfolio_scope": config["module"],
        "purpose": config["pack_purpose"],
        "intended_use": "read first, then AGENTS.md and START_HERE.md; not project-wide authority",
        "module_branch": _git(root, "rev-parse", "--abbrev-ref", "HEAD"),
        "module_head": head,
        "blueprint_head_observed": _git(BLUEPRINT, "rev-parse", "origin/main") or None,
        "files": [
            {"path": p, "sha256": hashlib.sha256((root / p).read_bytes()).hexdigest()}
            for p in files
        ],
        "limits": "coordination files only; no code, no data, no state, no secrets",
        "authority_boundary": (
            "a bounded snapshot of module evidence - no execution, release or write authority"
        ),
    }
    out_dir.mkdir(parents=True, exist_ok=True, mode=0o700)
    target = out_dir / f"{config['module']}_MODULE_ONBOARD_{head[:12]}.zip"
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, data in [
            ("PACKAGE_MANIFEST.json", json.dumps(manifest, ensure_ascii=False, indent=1).encode()),
            *((p, (root / p).read_bytes()) for p in files),
        ]:
            info = zipfile.ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            archive.writestr(info, data)
    return target


def main(argv: list[str] | None = None) -> int:
    args = list(argv if argv is not None else sys.argv[1:]) or ["check"]
    root = REPOSITORY
    if len(args) == 3 and args[1] == "--root":
        root = Path(args[2]).resolve()
    elif len(args) != 1:
        print("usage: module_set.py build | check | handoff-check | pack [--root <module>]")
        return 2
    command = args[0]
    if command == "build":
        for path, text in generated(root).items():
            (root / path).parent.mkdir(parents=True, exist_ok=True)
            (root / path).write_text(text, encoding="utf-8")
        print("MODULE_SET=BUILT " + " ".join(GENERATED))
        return 0
    if command in ("check", "handoff-check"):
        notes: list[str] = []
        found = problems(root) if command == "check" else handoff_check(root, notes)
        for note in notes:
            print(note)
        for p in found:
            print("FAIL " + p)
        label = "MODULE_SET_CHECK" if command == "check" else "ASSISTANT_HANDOFF_CHECK"
        print(f"{label}={'PASS' if not found else 'FAIL'} problems={len(found)}")
        return 0 if not found else 1
    if command == "pack":
        runtime = Path(
            os.environ.get("FORPRINT_RUNTIME_ROOT", "/srv/software_development/forprint-runtime")
        )
        module = load_config(root)["module"]
        print(f"ASSISTANT_PACK={pack(root, runtime / module / 'tmp' / 'assistant_pack')}")
        return 0
    print("usage: module_set.py build | check | handoff-check | pack [--root <module>]")
    return 2


if __name__ == "__main__":
    sys.exit(main())
