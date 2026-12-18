"""Load, validate, and verify eval questions for one target ("suite").

Two levels of checking:

1. Structure (`parse_questions`): every field present and well typed, ids unique and matching
   their tier. Fails with every problem listed at once, so one run fixes them all.
2. Ground truth against the target (`verify_against_target`): every file path cited in
   `must_mention`, `nice_to_mention` or `expected_files` exists at the pinned commit, every
   `path:Symbol` names a symbol that appears in that file, and every `graph_commit` exists.
"""

from __future__ import annotations

import re
import subprocess
from collections import Counter
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

ID_PATTERN = re.compile(r"^T([1-7])-(\d{2})$")
# A repo relative path with at least one folder and a file extension, optionally followed by
# ":Symbol" (dots allowed, as in Class.method). The lookbehind keeps URLs and partial paths out.
# Folder names may contain brackets (Next.js routes such as `[productId]`). The file name needs an
# extension, or must be a well known extensionless file such as Dockerfile or Makefile.
_SEGMENT = r"[A-Za-z0-9_@.\[\]-]+"
_EXTENSIONLESS = r"(?:Dockerfile|Makefile|Procfile|Jenkinsfile|Gemfile|Rakefile|LICENSE|CODEOWNERS)"
PATH_REF = re.compile(
    rf"(?<![\w/:.@\[-])(?P<path>(?:{_SEGMENT}/)+"
    rf"(?:{_EXTENSIONLESS}(?![\w.])|{_SEGMENT}\.[A-Za-z0-9]+))"
    r"(?::(?P<symbol>[A-Za-z_][\w.]*))?"
)
TIER_NAMES = {
    1: "lookup",
    2: "semantic",
    3: "multi-hop",
    4: "cross-service",
    5: "ownership",
    6: "change-localization",
    7: "stale-index",
}
COMMIT_PATTERN = re.compile(r"[0-9a-f]{40}")


class QuestionError(ValueError):
    """Raised when a questions file is structurally invalid. Lists every problem found."""


@dataclass(frozen=True, slots=True)
class GroundTruth:
    summary: str
    must_mention: tuple[str, ...]
    nice_to_mention: tuple[str, ...]
    must_not_claim: tuple[str, ...]
    expected_files: tuple[str, ...] = ()
    # Reasonable to touch but not required: neither rewarded nor counted against precision.
    optional_files: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class Question:
    id: str
    tier: int
    question: str
    ground_truth: GroundTruth
    why_hard: str
    verified_by: str
    revised: tuple[str, ...]
    graph_commit: str | None = None  # Tier 7: graph built at this older commit


@dataclass(frozen=True, slots=True)
class QuestionSet:
    repo: str
    commit: str
    questions: tuple[Question, ...]
    local_dir: str = ""  # target checkout, relative to the repo root

    def by_id(self) -> dict[str, Question]:
        return {q.id: q for q in self.questions}

    def tier_counts(self) -> dict[int, int]:
        counts = Counter(q.tier for q in self.questions)
        return {tier: counts[tier] for tier in sorted(counts)}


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


def _parse_question(raw: Any, index: int, problems: list[str]) -> Question | None:
    where = f"questions[{index}]"
    if not isinstance(raw, dict):
        problems.append(f"{where}: must be a mapping")
        return None
    qid = _req_str(raw, "id", where, problems)
    where = qid or where
    tier = raw.get("tier")
    match = ID_PATTERN.match(qid)
    if not match:
        problems.append(f"{where}: id must look like T<tier>-<two digits>")
    elif tier != int(match.group(1)):
        problems.append(f"{where}: id says tier {match.group(1)} but tier is {tier!r}")
    if tier not in TIER_NAMES:
        problems.append(f"{where}.tier: must be one of {sorted(TIER_NAMES)}")

    gt_raw = raw.get("ground_truth")
    if not isinstance(gt_raw, dict):
        problems.append(f"{where}.ground_truth: required mapping")
        gt_raw = {}
    must = _str_list(gt_raw.get("must_mention"), f"{where}.must_mention", problems)
    expected_files = _str_list(gt_raw.get("expected_files"), f"{where}.expected_files", problems)
    if not must and not expected_files:
        problems.append(f"{where}: needs must_mention items or expected_files")
    if tier == 6 and not expected_files:
        problems.append(f"{where}: tier 6 questions need expected_files")

    graph_commit = raw.get("graph_commit")
    if tier == 7 and not graph_commit:
        problems.append(f"{where}: tier 7 questions need graph_commit")
    if graph_commit is not None and not COMMIT_PATTERN.fullmatch(str(graph_commit)):
        problems.append(f"{where}.graph_commit: must be a full 40 character commit hash")

    return Question(
        id=qid,
        tier=tier if isinstance(tier, int) else 0,
        question=_req_str(raw, "question", where, problems),
        ground_truth=GroundTruth(
            summary=_req_str(gt_raw, "summary", f"{where}.ground_truth", problems),
            must_mention=must,
            nice_to_mention=_str_list(
                gt_raw.get("nice_to_mention"), f"{where}.nice_to_mention", problems
            ),
            must_not_claim=_str_list(
                gt_raw.get("must_not_claim"), f"{where}.must_not_claim", problems
            ),
            expected_files=expected_files,
            optional_files=_str_list(
                gt_raw.get("optional_files"), f"{where}.optional_files", problems
            ),
        ),
        why_hard=_req_str(raw, "why_hard", where, problems),
        verified_by=_req_str(raw, "verified_by", where, problems),
        revised=_str_list(raw.get("revised"), f"{where}.revised", problems),
        graph_commit=str(graph_commit) if graph_commit else None,
    )


def parse_questions(data: Any) -> QuestionSet:
    """Pure: parsed YAML in, QuestionSet out. Raises QuestionError listing all problems."""
    problems: list[str] = []
    if not isinstance(data, dict):
        raise QuestionError("top level must be a mapping")

    target_raw = data.get("target")
    target: dict[str, Any] = target_raw if isinstance(target_raw, dict) else {}
    commit = str(target.get("commit", ""))
    if not COMMIT_PATTERN.fullmatch(commit):
        problems.append("target.commit: must be a full 40 character commit hash")

    raw_questions = data.get("questions")
    if not isinstance(raw_questions, list) or not raw_questions:
        raise QuestionError("questions: must be a non empty list")

    seen: set[str] = set()
    questions: list[Question] = []
    for index, raw in enumerate(raw_questions):
        question = _parse_question(raw, index, problems)
        if question is None:
            continue
        if question.id in seen:
            problems.append(f"{question.id}: duplicate id")
        seen.add(question.id)
        questions.append(question)

    if problems:
        raise QuestionError("invalid questions file:\n  " + "\n  ".join(problems))
    return QuestionSet(
        repo=str(target.get("repo", "")),
        commit=commit,
        questions=tuple(questions),
        local_dir=str(target.get("local_dir", "")),
    )


def load_questions(path: Path) -> QuestionSet:
    with path.open(encoding="utf-8") as handle:
        return parse_questions(yaml.safe_load(handle))


def _safe_file(root: Path, rel: str) -> Path | None:
    """Resolve rel under root; None if it escapes root (symlink or ..) or is not a file."""
    candidate = (root / rel).resolve()
    if not candidate.is_relative_to(root) or not candidate.is_file():
        return None
    return candidate


def commit_exists(target_root: Path, commit: str) -> bool:
    try:
        subprocess.run(
            ["git", "-C", str(target_root), "cat-file", "-e", f"{commit}^{{commit}}"],  # noqa: S607
            capture_output=True,
            timeout=10,
            check=True,
        )
    except (OSError, subprocess.SubprocessError):
        return False
    return True


def verify_against_target(qs: QuestionSet, target_root: Path) -> list[Finding]:
    """Check cited paths, path:Symbol pairs, expected files and graph commits. Empty means clean."""
    root = target_root.resolve()
    findings: list[Finding] = []
    text_cache: dict[Path, str] = {}
    for question in qs.questions:
        gt = question.ground_truth
        refs = [m for item in gt.must_mention + gt.nice_to_mention for m in PATH_REF.finditer(item)]
        for ref in refs:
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
                    findings.append(Finding(question.id, f"symbol {symbol!r} not found in {rel}"))
        for rel in gt.expected_files + gt.optional_files:
            if _safe_file(root, rel) is None:
                findings.append(Finding(question.id, f"expected file not found in target: {rel}"))
        if question.graph_commit and not commit_exists(root, question.graph_commit):
            findings.append(
                Finding(question.id, f"graph_commit {question.graph_commit} not in target history")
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
