from __future__ import annotations

import json
from pathlib import Path

import pytest

from kenning.evaluation import workspace as ws
from kenning.evaluation.workspace import ARMS, Workspace, WorkspaceError, build_workspace, preflight


def _graph_dir(tmp_path: Path, commit: str, root_line: str) -> Path:
    graph = tmp_path / "graphify-out"
    (graph / "cache").mkdir(parents=True)
    (graph / "graph.json").write_text(json.dumps({"built_at_commit": commit, "nodes": []}))
    (graph / ".graphify_root").write_text(root_line)
    (graph / "cache" / "big.bin").write_text("cache")
    return graph


def _fake_graphify_install(cmd: list[str], cwd: Path | None = None, timeout: int = 120) -> str:
    assert cmd == ["graphify", "install", "--project"]
    assert cwd is not None
    (cwd / ".claude" / "skills" / "graphify").mkdir(parents=True)
    (cwd / "CLAUDE.md").write_text("## graphify\n")
    return ""


def test_arm1_workspace_has_code_and_nothing_else(
    tmp_path: Path, target_repo: tuple[Path, str]
) -> None:
    repo, commit = target_repo
    built = build_workspace(arm=ARMS["arm1"], target_root=repo, commit=commit, dest=tmp_path / "w1")
    assert (built.path / "src" / "currencyservice" / "server.js").exists()
    assert not (built.path / ".git").exists()
    assert not (built.path / "graphify-out").exists()


def test_arm2_workspace_gets_graph_with_rewritten_root(
    tmp_path: Path, target_repo: tuple[Path, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, commit = target_repo
    monkeypatch.setattr(ws, "_run", _fake_graphify_install)
    graph = _graph_dir(tmp_path, commit, str(repo.resolve()))
    dest = tmp_path / "w2"
    built = build_workspace(
        arm=ARMS["arm2"], target_root=repo, commit=commit, dest=dest, graph_dir=graph
    )
    root_file = built.path / "graphify-out" / ".graphify_root"
    assert root_file.read_text() == str(dest.resolve())
    assert not (built.path / "graphify-out" / "cache").exists()


def test_arm2_refuses_graph_from_another_commit(
    tmp_path: Path, target_repo: tuple[Path, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, commit = target_repo
    monkeypatch.setattr(ws, "_run", _fake_graphify_install)
    graph = _graph_dir(tmp_path, "b" * 40, "x")
    dest = tmp_path / "w3"
    with pytest.raises(WorkspaceError, match="not the expected commit"):
        build_workspace(
            arm=ARMS["arm2"], target_root=repo, commit=commit, dest=dest, graph_dir=graph
        )
    assert not dest.exists()  # failed builds clean up after themselves


def test_preflight_rejects_ancestor_instruction_file(tmp_path: Path) -> None:
    (tmp_path / "CLAUDE.md").write_text("leak")
    inner = tmp_path / "runs" / "w"
    inner.mkdir(parents=True)
    with pytest.raises(WorkspaceError, match="would leak"):
        preflight(Workspace(path=inner, arm=ARMS["arm1"]))


def test_preflight_rejects_graphify_in_baseline(tmp_path: Path) -> None:
    w = tmp_path / "w"
    (w / "graphify-out").mkdir(parents=True)
    (w / "graphify-out" / "graph.json").write_text("{}")
    with pytest.raises(WorkspaceError, match="baseline"):
        preflight(Workspace(path=w, arm=ARMS["arm1"]))


def test_existing_destination_is_never_overwritten(
    tmp_path: Path, target_repo: tuple[Path, str]
) -> None:
    repo, commit = target_repo
    dest = tmp_path / "w"
    dest.mkdir()
    with pytest.raises(WorkspaceError, match="already exists"):
        build_workspace(arm=ARMS["arm1"], target_root=repo, commit=commit, dest=dest)


def test_arm3_workspace_gets_kenning_instructions_only(
    tmp_path: Path, target_repo: tuple[Path, str]
) -> None:
    from kenning.evaluation.workspace import KENNING_MARKER

    repo, commit = target_repo
    built = build_workspace(arm=ARMS["arm3"], target_root=repo, commit=commit, dest=tmp_path / "w")
    claude_md = (built.path / "CLAUDE.md").read_text()
    assert KENNING_MARKER in claude_md and "kenning-tools usages" in claude_md
    assert not (built.path / "graphify-out").exists()
    assert str(repo) not in claude_md  # no path from this machine leaks into instructions


def test_preflight_rejects_kenning_tools_in_baseline(tmp_path: Path) -> None:
    from kenning.evaluation.workspace import KENNING_MARKER

    w = tmp_path / "w"
    w.mkdir()
    (w / "CLAUDE.md").write_text(f"{KENNING_MARKER}\n")
    with pytest.raises(WorkspaceError, match="another arm"):
        preflight(Workspace(path=w, arm=ARMS["arm1"]))
