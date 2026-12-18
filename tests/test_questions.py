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
from kenning.paths import REPO_ROOT, suite_questions

OB_QUESTIONS = suite_questions("online-boutique")
OB_TARGET = REPO_ROOT / "targets" / "microservices-demo"

COMMIT = "a" * 40


def test_parse_valid() -> None:
    qs = parse_questions(question_data(COMMIT))
    assert [q.id for q in qs.questions] == ["T1-01", "T4-01"]
    assert qs.tier_counts() == {1: 1, 4: 1}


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
    for expected in ("40 character", "id says tier 1", "duplicate id", "needs must_mention"):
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


@pytest.mark.skipif(not (OB_TARGET / ".git").exists(), reason="eval target not fetched")
def test_real_questions_match_pinned_target() -> None:
    """The real ground truth must hold at the pinned commit. Runs in CI after setup_target.sh."""
    qs = load_questions(OB_QUESTIONS)
    assert qs.local_dir == "targets/microservices-demo"
    assert target_commit(OB_TARGET) == qs.commit
    assert verify_against_target(qs, OB_TARGET) == []
    assert set(qs.tier_counts().values()) == {5}


def _with_question(commit: str, extra: dict[str, object]) -> dict[str, object]:
    data = copy.deepcopy(question_data(commit))
    questions = data["questions"]
    assert isinstance(questions, list)
    questions.append(extra)
    return data


def _tier_question(qid: str, tier: int, **fields: object) -> dict[str, object]:
    base: dict[str, object] = {
        "id": qid,
        "tier": tier,
        "question": "q",
        "ground_truth": {"summary": "s", "must_mention": ["x"]},
        "why_hard": "w",
        "verified_by": "v",
    }
    base.update(fields)
    return base


def test_tier6_requires_expected_files() -> None:
    with pytest.raises(QuestionError, match="tier 6 questions need expected_files"):
        parse_questions(_with_question(COMMIT, _tier_question("T6-01", 6)))


def test_tier7_requires_graph_commit() -> None:
    with pytest.raises(QuestionError, match="tier 7 questions need graph_commit"):
        parse_questions(_with_question(COMMIT, _tier_question("T7-01", 7)))


def test_tier7_graph_commit_must_exist(target_repo: tuple[Path, str]) -> None:
    repo, commit = target_repo
    question = _tier_question("T7-01", 7, graph_commit="e" * 40)
    qs = parse_questions(_with_question(commit, question))
    messages = [str(f) for f in verify_against_target(qs, repo)]
    assert any("not in target history" in m for m in messages)


def test_expected_files_are_verified(target_repo: tuple[Path, str]) -> None:
    repo, commit = target_repo
    question = _tier_question(
        "T6-01",
        6,
        ground_truth={
            "summary": "s",
            "expected_files": ["src/currencyservice/server.js", "pkg/missing/file.go"],
        },
    )
    qs = parse_questions(_with_question(commit, question))
    messages = [str(f) for f in verify_against_target(qs, repo)]
    assert messages == ["T6-01: expected file not found in target: pkg/missing/file.go"]


@pytest.mark.parametrize(
    ("text", "paths"),
    [
        ("see pkg/services/featuremgmt/registry.go:Name", ["pkg/services/featuremgmt/registry.go"]),
        ("public/app/core/utils.ts and apps/x/y.cue", ["public/app/core/utils.ts", "apps/x/y.cue"]),
        ("visit https://example.com/a/b.js now", []),
        ("item.item.quantity and /cart/checkout", []),
        ("edit src/checkout/Dockerfile and go", ["src/checkout/Dockerfile"]),
        (
            "src/frontend/pages/product/[productId]/index.tsx",
            ["src/frontend/pages/product/[productId]/index.tsx"],
        ),
        ("src/a/Dockerfile.dev is not the same file", ["src/a/Dockerfile.dev"]),
    ],
)
def test_path_ref_is_layout_agnostic(text: str, paths: list[str]) -> None:
    from kenning.evaluation.questions import PATH_REF

    assert [m.group("path") for m in PATH_REF.finditer(text)] == paths
