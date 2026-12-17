"""Load, validate, and verify eval questions.

Two levels of checking:

1. Structure (`load_questions`): every field present and well typed, ids unique and matching
   their tier. Fails with every problem listed at once, so one run fixes them all.
2. Ground truth against the target (`verify_against_target`): every file path cited in
   `must_mention` or `nice_to_mention` exists at the pinned commit, and every `path:Symbol`
   names a symbol that actually appears in that file. This is what keeps ground truth honest.
"""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ID_PATTERN = re.compile(r"^T([1-4])-(\d{2})$")
# A repo relative path, optionally followed by ":Symbol" (dots allowed, as in Class.method).
PATH_REF = re.compile(
    r"(?P<path>(?:src|protos|kustomize|helm-chart|terraform)/[\w./-]+\.\w+)"
    r"(?::(?P<symbol>[A-Za-z_][\w.]*))?"
)
TIER_NAMES = {1: "lookup", 2: "semantic", 3: "multi-hop", 4: "cross-service"}


class QuestionError(ValueError):
    """Raised when questions.yaml is structurally invalid. Lists every problem found."""


@dataclass(frozen=True, slots=True)
class GroundTruth:
    summary: str
    must_mention: tuple[str, ...]
    nice_to_mention: tuple[str, ...]
    must_not_claim: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class Question:
    id: str
    tier: int
    question: str
    ground_truth: GroundTruth
    why_hard: str
    verified_by: str
    revised: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class QuestionSet:
    repo: str
    commit: str
    questions: tuple[Question, ...]

    def by_id(self) -> dict[str, Question]:
        return {q.id: q for q in self.questions}

    def tier_counts(self) -> dict[int, int]:
        counts = Counter(q.tier for q in self.questions)
        return {tier: counts.get(tier, 0) for tier in sorted(TIER_NAMES)}


@dataclass(frozen=True, slots=True)
class Finding:
    question_id: str
    message: str

    def __str__(self) -> str:
        return f"{self.question_id}: {self.message}"


def _str_list(value: Any, where: str, problems: list[str]) -> tuple[str, ...]:
    if value is None:
        return ()
    if not isinstance(value, list) or not all(isinstance(v, str) and v.strip() for v in value):
        problems.append(f"{where}: expected a list of non empty strings")
        return ()
    return tuple(value)


def _req_str(raw: dict[str, Any], key: str, where: str, problems: list[str]) -> str:
    value = raw.get(key)
    if not isinstance(value, str) or not value.strip():
        problems.append(f"{where}.{key}: required non empty string")
        return ""
    return value


def parse_questions(data: Any) -> QuestionSet:
    """Pure: parsed YAML in, QuestionSet out. Raises QuestionError listing all problems."""
    problems: list[str] = []
    if not isinstance(data, dict):
        raise QuestionError("top level must be a mapping")

    target = data.get("target") or {}
    repo = target.get("repo", "") if isinstance(target, dict) else ""
    commit = target.get("commit", "") if isinstance(target, dict) else ""
    if not re.fullmatch(r"[0-9a-f]{40}", str(commit)):
        problems.append("target.commit: must be a full 40 character commit hash")

    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list) or not raw_questions:
        raise QuestionError("questions: must be a non empty list")

    seen: set[str] = set()
    questions: list[Question] = []
    for index, raw in enumerate(raw_questions):
        where = f"questions[{index}]"
        if not isinstance(raw, dict):
            problems.append(f"{where}: must be a mapping")
            continue
        qid = _req_str(raw, "id", where, problems)
        where = f"{qid or where}"
        tier = raw.get("tier")
        match = ID_PATTERN.match(qid)
        if not match:
            problems.append(f"{where}: id must look like T<tier>-<two digits>")
        elif tier != int(match.group(1)):
            problems.append(f"{where}: id says tier {match.group(1)} but tier is {tier!r}")
        if tier not in TIER_NAMES:
            problems.append(f"{where}.tier: must be 1, 2, 3 or 4")
        if qid in seen:
            problems.append(f"{where}: duplicate id")
        seen.add(qid)

        gt_raw = raw.get("ground_truth")
        if not isinstance(gt_raw, dict):
            problems.append(f"{where}.ground_truth: required mapping")
            gt_raw = {}
        must = _str_list(gt_raw.get("must_mention"), f"{where}.must_mention", problems)
        if not must:
            problems.append(f"{where}.must_mention: at least one item required")
        ground_truth = GroundTruth(
            summary=_req_str(gt_raw, "summary", f"{where}.ground_truth", problems),
            must_mention=must,
            nice_to_mention=_str_list(
                gt_raw.get("nice_to_mention"), f"{where}.nice_to_mention", problems
            ),
            must_not_claim=_str_list(
                gt_raw.get("must_not_claim"), f"{where}.must_not_claim", problems
            ),
        )
        questions.append(
            Question(
                id=qid,
                tier=tier if isinstance(tier, int) else 0,
                question=_req_str(raw, "question", where, problems),
                ground_truth=ground_truth,
                why_hard=_req_str(raw, "why_hard", where, problems),
                verified_by=_req_str(raw, "verified_by", where, problems),
                revised=_str_list(raw.get("revised"), f"{where}.revised", problems),
            )
        )

    if problems:
        raise QuestionError("invalid questions file:\n  " + "\n  ".join(problems))
    return QuestionSet(repo=str(repo), commit=str(commit), questions=tuple(questions))


def load_questions(path: Path) -> QuestionSet:
    with path.open(encoding="utf-8") as handle:
        return parse_questions(yaml.safe_load(handle))


def _safe_file(root: Path, rel: str) -> Path | None:
    """Resolve rel under root; None if it escapes root (symlink or ..) or is not a file."""
    candidate = (root / rel).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        return None
    return candidate


def verify_against_target(qs: QuestionSet, target_root: Path) -> list[Finding]:
    """Check every cited path and path:Symbol exists in the target. Empty list means clean."""
    root = target_root.resolve()
    findings: list[Finding] = []
    text_cache: dict[Path, str] = {}
    for question in qs.questions:
        items = question.ground_truth.must_mention + question.ground_truth.nice_to_mention
        for item in items:
            for ref in PATH_REF.finditer(item):
                rel, symbol = ref.group("path"), ref.group("symbol")
                file = _safe_file(root, rel)
                if file is None:
                    findings.append(Finding(question.id, f"path not found in target: {rel}"))
                    continue
                if symbol:
                    if file not in text_cache:
                        text_cache[file] = file.read_text(encoding="utf-8", errors="replace")
                    # Class.method: the last part is what appears at the definition site.
                    name = symbol.split(".")[-1]
                    if not re.search(rf"\b{re.escape(name)}\b", text_cache[file]):
                        findings.append(
                            Finding(question.id, f"symbol {symbol!r} not found in {rel}")
                        )
    return findings


def target_commit(target_root: Path) -> str | None:
    """HEAD commit of the target checkout, or None if it is not a git checkout."""
    try:
        result = subprocess.run(
            ["git", "-C", str(target_root), "rev-parse", "HEAD"],  # noqa: S607
            capture_output=True,
            text=True,
            timeout=10,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return None
    return result.stdout.strip() or None
