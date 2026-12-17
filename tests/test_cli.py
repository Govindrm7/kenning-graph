from __future__ import annotations

from pathlib import Path

import pytest
import yaml
from conftest import question_data

from kenning import cli


def _write_questions(tmp_path: Path, commit: str) -> Path:
    path = tmp_path / "questions.yaml"
    path.write_text(yaml.safe_dump(question_data(commit)))
    return path


def test_validate_ok(tmp_path: Path, target_repo: tuple[Path, str]) -> None:
    repo, commit = target_repo
    questions = _write_questions(tmp_path, commit)
    assert cli.main(["--questions", str(questions), "--target", str(repo), "validate"]) == 0


def test_validate_refuses_wrong_commit(tmp_path: Path, target_repo: tuple[Path, str]) -> None:
    repo, _ = target_repo
    questions = _write_questions(tmp_path, "d" * 40)
    with pytest.raises(SystemExit, match="pinned to"):
        cli.main(["--questions", str(questions), "--target", str(repo), "validate"])


def test_run_refuses_to_spend_without_confirmation(
    tmp_path: Path, target_repo: tuple[Path, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    repo, commit = target_repo
    monkeypatch.setattr(cli, "RESULTS_DIR", tmp_path / "results")
    questions = _write_questions(tmp_path, commit)
    code = cli.main(["--questions", str(questions), "--target", str(repo), "run", "--arms", "arm1"])
    assert code == 2
    assert not (tmp_path / "results").exists()


def test_dry_run_builds_workspaces_and_cleans_up(
    tmp_path: Path,
    target_repo: tuple[Path, str],
    monkeypatch: pytest.MonkeyPatch,
    capsys: pytest.CaptureFixture[str],
) -> None:
    repo, commit = target_repo
    root = tmp_path / "workspaces"
    monkeypatch.setenv("KENNING_WORKSPACES", str(root))
    monkeypatch.setattr(cli, "RESULTS_DIR", tmp_path / "results")
    questions = _write_questions(tmp_path, commit)
    args = ["--questions", str(questions), "--target", str(repo), "run", "--arms", "arm1"]
    assert cli.main([*args, "--repeats", "2", "--dry-run", "--run-id", "t"]) == 0
    out = capsys.readouterr().out
    assert "4 runs to do" in out and "max spend $8.00" in out
    assert not (root / "t").exists()
    assert not (tmp_path / "results").exists()  # dry runs write nothing


def test_suites_lists_online_boutique(capsys: pytest.CaptureFixture[str]) -> None:
    assert cli.main(["suites"]) == 0
    assert "online-boutique: 20 questions" in capsys.readouterr().out


def test_missing_suite_is_a_clear_error() -> None:
    with pytest.raises(SystemExit, match="no questions for suite"):
        cli.main(["--suite", "nope", "validate"])
