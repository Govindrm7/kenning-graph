from __future__ import annotations

import copy
from pathlib import Path

import pytest
from conftest import question_data

from kenning.evaluation.questions import (
    QuestionError,
    QuestionSet,
    load_questions,
    parse_questions,
    target_commit,
    verify_against_target,
)
from kenning.paths import DEFAULT_TARGET, QUESTIONS_FILE

COMMIT = "a" * 40


def test_parse_valid() -> None:
    qs = parse_questions(question_data(COMMIT))
    assert [q.id for q in qs.questions] == ["T1-01", "T4-01"]
    assert qs.tier_counts() == {1: 1, 2: 0, 3: 0, 4: 1}


def test_parse_reports_every_problem_at_once() -> None:
    data = copy.deepcopy(question_data("short"))
    questions = data["questions"]
    assert isinstance(questions, list)
    questions[0]["tier"] = 2  # id says tier 1
    questions[1]["id"] = "T1-01"  # duplicate and tier mismatch
    questions[1]["ground_truth"]["must_mention"] = []
    with pytest.raises(QuestionError) as err:
        parse_questions(data)
    message = str(err.value)
    for expected in ("40 character", "id says tier 1", "duplicate id", "at least one item"):
        assert expected in message


def test_parse_rejects_non_mapping() -> None:
    with pytest.raises(QuestionError):
        parse_questions(["not", "a", "mapping"])


def test_verify_against_target_clean(
    target_repo: tuple[Path, str], question_set: QuestionSet
) -> None:
    repo, commit = target_repo
    assert verify_against_target(question_set, repo) == []
    assert target_commit(repo) == commit


def test_verify_catches_missing_path_and_symbol(target_repo: tuple[Path, str]) -> None:
    repo, commit = target_repo
    data = question_data(commit)
    questions = data["questions"]
    assert isinstance(questions, list)
    questions[0]["ground_truth"]["must_mention"] = [
        "src/currencyservice/server.js:convertt",
        "src/nope/missing.go",
        "src/../../../etc/hosts.txt",
    ]
    messages = [str(f) for f in verify_against_target(parse_questions(data), repo)]
    assert "T1-01: symbol 'convertt' not found in src/currencyservice/server.js" in messages
    assert "T1-01: path not found in target: src/nope/missing.go" in messages
    assert any("etc/hosts.txt" in m for m in messages)  # traversal outside root is refused


def test_target_commit_of_non_repo(tmp_path: Path) -> None:
    assert target_commit(tmp_path) is None


@pytest.mark.skipif(not (DEFAULT_TARGET / ".git").exists(), reason="eval target not fetched")
def test_real_questions_match_pinned_target() -> None:
    """The real ground truth must hold at the pinned commit. Runs in CI after setup_target.sh."""
    qs = load_questions(QUESTIONS_FILE)
    assert target_commit(DEFAULT_TARGET) == qs.commit
    assert verify_against_target(qs, DEFAULT_TARGET) == []
    assert set(qs.tier_counts().values()) == {5}
