"""Shared fixtures: a tiny git repo standing in for the eval target, and a question set for it."""

from __future__ import annotations

import subprocess
from pathlib import Path

import pytest

from kenning.evaluation.questions import QuestionSet, parse_questions

SERVER_JS = "function convert (call, callback) {\n  return 1;\n}\n"
MAIN_GO = "func (cs *checkoutService) PlaceOrder() {}\nfunc chargeCard() {}\n"


def _git(repo: Path, *args: str) -> str:
    return subprocess.run(
        ["git", "-C", str(repo), *args], capture_output=True, text=True, check=True
    ).stdout.strip()


@pytest.fixture
def target_repo(tmp_path: Path) -> tuple[Path, str]:
    """A two file git repo shaped like Online Boutique. Returns (path, commit)."""
    repo = tmp_path / "target"
    (repo / "src" / "currencyservice").mkdir(parents=True)
    (repo / "src" / "checkoutservice").mkdir(parents=True)
    (repo / "src" / "currencyservice" / "server.js").write_text(SERVER_JS)
    (repo / "src" / "checkoutservice" / "main.go").write_text(MAIN_GO)
    _git(repo.parent, "init", "-q", str(repo))
    _git(repo, "-c", "user.email=t@example.com", "-c", "user.name=t", "add", ".")
    _git(repo, "-c", "user.email=t@example.com", "-c", "user.name=t", "commit", "-q", "-m", "x")
    return repo, _git(repo, "rev-parse", "HEAD")


def question_data(commit: str) -> dict[str, object]:
    return {
        "target": {"repo": "https://example.com/demo", "commit": commit},
        "questions": [
            {
                "id": "T1-01",
                "tier": 1,
                "question": "Where is currency conversion implemented?",
                "ground_truth": {
                    "summary": "convert in server.js",
                    "must_mention": ["src/currencyservice/server.js:convert"],
                    "must_not_claim": ["checkout implements it"],
                },
                "why_hard": "client vs server",
                "verified_by": "grep",
            },
            {
                "id": "T4-01",
                "tier": 4,
                "question": "Who calls Charge?",
                "ground_truth": {
                    "summary": "checkout chargeCard",
                    "must_mention": ["src/checkoutservice/main.go:chargeCard", "only checkout"],
                },
                "why_hard": "cross service",
                "verified_by": "grep",
            },
        ],
    }


@pytest.fixture
def question_set(target_repo: tuple[Path, str]) -> QuestionSet:
    return parse_questions(question_data(target_repo[1]))
