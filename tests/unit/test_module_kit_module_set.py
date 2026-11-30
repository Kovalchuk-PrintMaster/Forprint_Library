"""The shared one module kit script on a SYNTHETIC module: the module's own settings, derived
states, ready steps, the checks, the pack (the accounting module's tests, made module-neutral)."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import zipfile
from pathlib import Path

import pytest
import yaml

KIT = Path(__file__).resolve().parents[2] / "scripts" / "module_kit" / "module_set.py"
sys.path.insert(0, str(KIT.parent))
import module_set as ms  # noqa: E402

ROADMAP_PATH = "coordination/roadmap/synthetic_roadmap_v0_1.yaml"
CONFIG = {
    "module": "synthetic_module",
    "roadmap": ROADMAP_PATH,
    "title_uk": "Стан синтетичного модуля",
    "pack_purpose": "onboarding an assistant to the synthetic module",
    "boundaries": {"synthetic_only": True},
}
ROADMAP = {
    "can_at_the_end": [{"id": "G1", "result_uk": "мета", "basis": "погоджено", "source": "K1"}],
    "steps": [
        {
            "id": "A",
            "title_uk": "а",
            "phase": "Ф0",
            "basis": "roadmap",
            "goal_refs": ["G1"],
            "temperature": 4.5,
        },
        {
            "id": "B",
            "title_uk": "б",
            "phase": "Ф1",
            "basis": "рішення",
            "goal_refs": ["G1"],
            "temperature": 4.2,
            "depends_on": ["A"],
        },
        {
            "id": "C",
            "title_uk": "в",
            "phase": "Ф2",
            "basis": "СИНТЕТИКА",
            "goal_refs": ["G1"],
            "temperature": 2.0,
            "depends_on": ["GATE-OUTSIDE"],
        },
    ],
}


def event(step: str, to: str) -> str:
    return json.dumps({"at": "2026-11-27T10:00:00+02:00", "step": step, "to": to}) + "\n"


def _git(root: Path, *args: str) -> None:
    subprocess.run(
        ["git", "-C", str(root), "-c", "user.name=t", "-c", "user.email=t@t", *args], check=True
    )


def repo(tmp_path: Path, config: dict[str, object] | None = None) -> Path:
    root = tmp_path / "module"
    (root / ms.CONFIG).parent.mkdir(parents=True, exist_ok=True)
    (root / ms.CONFIG).write_text(
        yaml.safe_dump(config or CONFIG, allow_unicode=True), encoding="utf-8"
    )
    for path in ms.REQUIRED_FIXED:
        (root / path).parent.mkdir(parents=True, exist_ok=True)
        (root / path).write_text("x\n", encoding="utf-8")
    (root / ROADMAP_PATH).parent.mkdir(parents=True, exist_ok=True)
    (root / ROADMAP_PATH).write_text(yaml.safe_dump(ROADMAP, allow_unicode=True), encoding="utf-8")
    (root / ms.JOURNAL).write_text(
        event("A", "active") + event("B", "planned") + event("C", "planned")
    )
    (root / ms.RISKS_DEFAULT).write_text(
        "entries: [{id: ATD-1, status: OPEN, risk: high}]\n", encoding="utf-8"
    )
    (root / ms.KIT_COPY).parent.mkdir(parents=True, exist_ok=True)
    (root / ms.KIT_COPY).write_bytes(KIT.read_bytes())
    toolbox = {
        "tools": [{"id": ms.KIT_TOOL_ID, "sha256": hashlib.sha256(KIT.read_bytes()).hexdigest()}]
    }
    (root / ms.TOOLBOX).write_text(yaml.safe_dump(toolbox), encoding="utf-8")
    subprocess.run(["git", "init", "-q", str(root)], check=True)
    _git(root, "add", "-A")
    for path, text in ms.generated(root).items():
        (root / path).write_text(text, encoding="utf-8")
    _git(root, "add", "-A")
    _git(root, "commit", "-qm", "s")
    return root


def test_states_ready_and_the_status_come_from_the_module_settings(tmp_path: Path) -> None:
    root = repo(tmp_path)
    states = ms.derive_states(ROADMAP, ms.load_journal(root))
    assert states == {"A": "active", "B": "planned", "C": "planned"}
    waits = ms.readiness(ROADMAP, states)
    assert waits == {"A": [], "B": ["A (active)"], "C": ["GATE-OUTSIDE (outside the module)"]}
    status, text = ms.build_status(root)
    assert status["module_name"] == "synthetic_module"
    assert status["roadmap"] == ROADMAP_PATH
    assert status["boundaries"] == {"synthetic_only": True}
    assert status["hottest_ready_step"] == "A" and status["open_high_risks"] == ["ATD-1"]
    assert text.startswith("# Стан синтетичного модуля (згенеровано, не правити руками)")
    assert ms.build_index(root)["module"] == ms.build_graph(root)["module"] == "synthetic_module"
    assert ms.problems(root) == []
    with (root / ms.JOURNAL).open("a") as h:
        h.write(event("A", "done"))
    assert ms.readiness(ROADMAP, ms.derive_states(ROADMAP, ms.load_journal(root)))["B"] == []
    assert any("not the fresh build" in p for p in ms.problems(root))  # the status must be rebuilt


def test_the_checks_catch_written_state_bad_temperature_and_a_rewritten_journal(
    tmp_path: Path,
) -> None:
    root = repo(tmp_path)
    bad = yaml.safe_load(yaml.safe_dump(ROADMAP))
    bad["steps"][0]["state"] = "done"
    bad["steps"][1]["temperature"] = 6
    bad["steps"][2]["goal_refs"] = ["G9"]
    (root / ROADMAP_PATH).write_text(yaml.safe_dump(bad, allow_unicode=True), encoding="utf-8")
    found = ms.problems(root)
    assert any("state is derived" in p for p in found)
    assert any("temperature 6" in p for p in found)
    assert any("unknown goal G9" in p for p in found)
    root2 = repo(tmp_path / "second")
    (root2 / ms.JOURNAL).write_text(
        event("A", "done") + event("B", "planned") + event("C", "planned")
    )
    assert any("append only" in p for p in ms.problems(root2))
    (root2 / "forprint_module_manifest.yaml").write_text("x\n")
    assert any("must not exist" in p for p in ms.problems(root2))


def test_missing_or_broken_settings_fail_closed(tmp_path: Path) -> None:
    root = repo(tmp_path)
    (root / ms.CONFIG).unlink()
    assert ms.problems(root) == [f"missing {ms.CONFIG}"]
    for broken, expected in (
        ("- a list\n", "not a mapping"),
        (yaml.safe_dump({**CONFIG, "title_uk": ""}), "no title_uk"),
        (yaml.safe_dump({**CONFIG, "boundaries": ["x"]}), "boundaries is not a mapping"),
        (yaml.safe_dump({**CONFIG, "index_roots": "app/"}), "index_roots is not a list"),
    ):
        (root / ms.CONFIG).write_text(broken, encoding="utf-8")
        found = ms.problems(root)
        assert len(found) == 1 and expected in found[0], found
    (root / ms.CONFIG).write_text(
        yaml.safe_dump({**CONFIG, "roadmap": "coordination/roadmap/none.yaml"}), encoding="utf-8"
    )
    assert "missing coordination/roadmap/none.yaml" in ms.problems(root)


def test_index_roots_and_risks_are_the_module_s_own(tmp_path: Path) -> None:
    config = {**CONFIG, "index_roots": ["docs/"], "risks": "coordination/status/risks.yaml"}
    root = repo(tmp_path, config)
    (root / "docs").mkdir()
    (root / "docs/note.md").write_text("# Нотатка\n", encoding="utf-8")
    (root / "coordination/status/risks.yaml").write_text(
        "entries: [{id: ATD-9, status: OPEN, risk: high}]\n", encoding="utf-8"
    )
    _git(root, "add", "-A")
    items = ms.build_index(root)["items"]
    assert items == [{"path": "docs/note.md", "kind": "docs", "purpose": "Нотатка"}]
    assert ms.build_status(root)[0]["open_high_risks"] == ["ATD-9"]


def test_the_pack_is_deterministic_and_carries_the_settings(tmp_path: Path) -> None:
    root = repo(tmp_path)
    first = ms.pack(root, tmp_path / "out1")
    second = ms.pack(root, tmp_path / "out2")
    assert first.read_bytes() == second.read_bytes()
    assert first.name.startswith("synthetic_module_MODULE_ONBOARD_")
    with zipfile.ZipFile(first) as archive:
        manifest = json.loads(archive.read("PACKAGE_MANIFEST.json"))
        names = set(archive.namelist())
    assert manifest["purpose"] == CONFIG["pack_purpose"]
    assert {ms.CONFIG, ROADMAP_PATH, ms.RISKS_DEFAULT} <= names


@pytest.mark.parametrize("command", ["build", "check"])
def test_the_command_line_takes_a_module_root(tmp_path: Path, command: str) -> None:
    root = repo(tmp_path)
    assert ms.main([command, "--root", str(root)]) == 0
    assert ms.main([command, "--root"]) == 2


def test_the_kit_copy_must_match_its_toolbox_sha256(tmp_path: Path) -> None:
    root = repo(tmp_path)
    assert ms.kit_copy_problems(root) == []
    (root / ms.KIT_COPY).write_bytes(KIT.read_bytes() + b"# edited\n")
    assert any("differs from" in p for p in ms.problems(root))
    (root / ms.TOOLBOX).write_text("tools: []\n", encoding="utf-8")
    assert any(f"one {ms.KIT_TOOL_ID} entry" in p for p in ms.problems(root))
    (root / ms.KIT_COPY).unlink()
    assert any("byte copy of the library" in p for p in ms.problems(root))


def mirror(tmp_path: Path, content: bytes) -> Path:
    work = tmp_path / "library_work"
    (work / ms.KIT_LIBRARY_PATH).parent.mkdir(parents=True)
    (work / ms.KIT_LIBRARY_PATH).write_bytes(content)
    subprocess.run(["git", "init", "-q", "-b", "main", str(work)], check=True)
    _git(work, "add", "-A")
    _git(work, "commit", "-qm", "library")
    bare = tmp_path / "forprint_library.git"
    subprocess.run(["git", "clone", "-q", "--mirror", str(work), str(bare)], check=True)
    (bare / "FETCH_HEAD").write_text("fetched\n")
    return bare


def test_the_copy_against_the_library_main(tmp_path: Path, monkeypatch: pytest.MonkeyPatch) -> None:
    root = repo(tmp_path)
    monkeypatch.setenv("FORPRINT_LIBRARY_MIRROR", str(tmp_path / "none.git"))
    assert ms.library_comparison(root)[1].startswith("KIT_COPY_VS_LIBRARY=NOT_CHECKED no library")
    same = mirror(tmp_path / "same", KIT.read_bytes())
    monkeypatch.setenv("FORPRINT_LIBRARY_MIRROR", str(same))
    assert ms.library_comparison(root) == ([], "KIT_COPY_VS_LIBRARY=PASS")
    old = ms.time.time() - (ms.MIRROR_MAX_AGE_HOURS + 1) * 3600
    os.utime(same / "FETCH_HEAD", (old, old))
    assert "NOT_CHECKED the library mirror is" in ms.library_comparison(root)[1]
    newer = mirror(tmp_path / "newer", KIT.read_bytes() + b"# a newer kit\n")
    monkeypatch.setenv("FORPRINT_LIBRARY_MIRROR", str(newer))
    found, note = ms.library_comparison(root)
    assert note == "" and "is stale" in found[0]


def test_the_third_basis_word_passes_and_an_unknown_one_fails(tmp_path: Path) -> None:
    """Rule 6 of section 11.1 (the analyst 2026-12-01 00:50): ТИМЧАСОВО НЕ ЗАКРИТО (K87) is a
    basis word."""
    root = repo(tmp_path)
    roadmap = yaml.safe_load((root / ROADMAP_PATH).read_text(encoding="utf-8"))
    roadmap["steps"][2]["basis"] = "ТИМЧАСОВО НЕ ЗАКРИТО"
    (root / ROADMAP_PATH).write_text(yaml.safe_dump(roadmap, allow_unicode=True), encoding="utf-8")
    for path, text in ms.generated(root).items():
        (root / path).write_text(text, encoding="utf-8")
    assert not [p for p in ms.problems(root) if "basis" in p]
    roadmap["steps"][2]["basis"] = "можливо"
    (root / ROADMAP_PATH).write_text(yaml.safe_dump(roadmap, allow_unicode=True), encoding="utf-8")
    assert "step C: basis 'можливо'" in ms.problems(root)


def test_every_git_call_carries_the_kit_flags(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    """The analyst 2026-12-01 00:50: no lazy fetch, no replace objects, no system config, no
    fsmonitor, no transport - in every git call of the kit (a module, the library mirror,
    Blueprint)."""
    root = repo(tmp_path)
    calls: list[tuple[list[str], dict[str, str]]] = []
    real = subprocess.run

    def spy(argv, *args, **kwargs):  # type: ignore[no-untyped-def]
        if argv and argv[0] == "git":
            calls.append((list(argv), dict(kwargs.get("env") or {})))
        return real(argv, *args, **kwargs)

    monkeypatch.setattr(ms.subprocess, "run", spy)
    ms.problems(root)
    ms.handoff_check(root)
    assert calls
    for argv, env in calls:
        assert argv[1:5] == ["-c", "core.fsmonitor=false", "-c", "protocol.allow=never"], argv
        for key in ("GIT_NO_LAZY_FETCH", "GIT_NO_REPLACE_OBJECTS", "GIT_CONFIG_NOSYSTEM"):
            assert env.get(key) == "1", (argv, key)
