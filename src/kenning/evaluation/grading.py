"""Grade answers against ground truth: automatic where it is reliable, human where it is not.

Automatic: `must_mention` items made of code like tokens (paths, identifiers, env vars, routes).
Human: free text items ("only logs") and every `must_not_claim` item, because detecting a false
claim needs reading (an answer may mention a wrong idea only to reject it).

The review sheet is blind: it shows the opaque record key, never the arm, so the grader cannot
favor one arm. Final grades written by the human always win over suggestions.
"""

from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

from kenning.evaluation.questions import PATH_REF, Question

GRADES = ("correct", "partial", "wrong")
SCORE = {"correct": 1.0, "partial": 0.5, "wrong": 0.0}

_TOKEN_PATTERNS = (
    re.compile(r"`([^`]+)`"),  # anything in backticks
    re.compile(r"\b([A-Z][A-Z0-9]*_[A-Z0-9_]+)\b"),  # ENV_VARS
    re.compile(r"\b([a-z]+[A-Z]\w*|[A-Z][a-z0-9]+[A-Z]\w*)\b"),  # camelCase and PascalCase
    re.compile(r"\b([a-z][a-z0-9]*_[a-z0-9_]+)\b"),  # snake_case
    re.compile(r"\b(\w+)\(\)"),  # call()
    re.compile(r"(?<![\w.])(/[a-z][\w/{}-]*)"),  # /routes
)


@dataclass(frozen=True, slots=True)
class ItemCheck:
    item: str
    status: str  # "found", "missing", or "manual"


@dataclass(frozen=True, slots=True)
class FileScore:
    """Change localization: how well the answer's file list matches the expected file set."""

    expected: int
    cited: int
    hits: int

    @property
    def precision(self) -> float:
        return self.hits / self.cited if self.cited else 0.0

    @property
    def recall(self) -> float:
        return self.hits / self.expected if self.expected else 0.0

    @property
    def f1(self) -> float:
        p, r = self.precision, self.recall
        return 2 * p * r / (p + r) if p + r else 0.0


@dataclass(frozen=True, slots=True)
class AutoGrade:
    checks: tuple[ItemCheck, ...]
    must_not_claim: tuple[str, ...]
    suggested: str
    needs_review: bool
    files: FileScore | None = None

    @property
    def coverage(self) -> str:
        found = sum(c.status == "found" for c in self.checks)
        auto = sum(c.status != "manual" for c in self.checks)
        manual = len(self.checks) - auto
        return f"{found}/{auto} automatic found, {manual} manual"


def anchors(text: str) -> list[str]:
    """Code like tokens in one alternative of a must_mention item. Empty means not checkable."""
    found: list[str] = []
    for ref in PATH_REF.finditer(text):
        found.append(ref.group("path"))
        if ref.group("symbol"):
            found.append(ref.group("symbol").split(".")[-1])
    rest = PATH_REF.sub(" ", text)
    for pattern in _TOKEN_PATTERNS:
        found.extend(m.group(1) for m in pattern.finditer(rest))
    if not found and " " not in text.strip():
        found.append(text.strip())  # a bare word such as a service name
    return list(dict.fromkeys(found))  # dedupe, keep order


def _mentions(answer: str, token: str) -> bool:
    if "/" in token and "." in token.rsplit("/", 1)[-1]:
        # A path counts with or without its first folder (src/a/b.go or a/b.go).
        short = token.split("/", 1)[1] if token.count("/") > 1 else token
        return token in answer or short in answer
    return re.search(rf"(?<![\w]){re.escape(token)}(?![\w])", answer, re.IGNORECASE) is not None


def check_item(item: str, answer: str) -> ItemCheck:
    alternatives = [alt.strip() for alt in re.split(r"\s+or\s+", item) if alt.strip()]
    tokens = [anchors(alt) for alt in alternatives]
    if not any(tokens):
        return ItemCheck(item, "manual")
    hit = any(toks and all(_mentions(answer, t) for t in toks) for toks in tokens)
    return ItemCheck(item, "found" if hit else "missing")


def _mentions_root_file(answer: str, name: str) -> bool:
    """A file at the repo root (no folder), such as .env or compose.yaml, named in the answer."""
    return re.search(rf"(?<![\w./-]){re.escape(name)}(?![\w/-])", answer) is not None


def cited_files(
    answer: str,
    known_files: frozenset[str] | None = None,
    root_candidates: tuple[str, ...] = (),
) -> set[str]:
    """Repo paths cited in an answer; with known_files, only paths that really exist.

    PATH_REF needs at least one folder, so files at the repo root are matched by name: every
    root file in known_files, or root_candidates when the file list is unknown.
    """
    paths = {m.group("path").removeprefix("./") for m in PATH_REF.finditer(answer)}
    if known_files is not None:
        paths &= known_files
        roots = tuple(f for f in known_files if "/" not in f)
    else:
        roots = root_candidates
    paths |= {name for name in roots if _mentions_root_file(answer, name)}
    return paths


FILES_MARKER = "FILES TO CHANGE:"


def files_section(answer: str) -> str:
    """The text after the last FILES TO CHANGE: marker, or the whole answer if there is none."""
    index = answer.upper().rfind(FILES_MARKER)
    return answer[index + len(FILES_MARKER) :] if index >= 0 else answer


def score_files(
    expected: tuple[str, ...],
    answer: str,
    known_files: frozenset[str] | None = None,
    optional: tuple[str, ...] = (),
) -> FileScore:
    root_expected = tuple(f for f in expected + optional if "/" not in f)
    cited = cited_files(files_section(answer), known_files, root_expected) - set(optional)
    return FileScore(expected=len(set(expected)), cited=len(cited), hits=len(cited & set(expected)))


def _grade_from_f1(f1: float) -> str:
    return "correct" if f1 >= 0.9 else "partial" if f1 >= 0.5 else "wrong"


def _worse(a: str, b: str) -> str:
    return a if SCORE[a] <= SCORE[b] else b


def auto_grade(
    question: Question, answer: str, known_files: frozenset[str] | None = None
) -> AutoGrade:
    gt = question.ground_truth
    checks = tuple(check_item(item, answer) for item in gt.must_mention)
    auto = [c for c in checks if c.status != "manual"]
    found = sum(c.status == "found" for c in auto)
    manual = len(checks) - len(auto)
    if not answer.strip():
        suggested = "wrong"
    elif not checks:
        suggested = "correct"  # file set only; decided below
    elif auto and found == len(auto):
        suggested = "correct" if manual == 0 else "partial"
    elif found * 2 >= len(checks):
        suggested = "partial"
    else:
        suggested = "wrong"
    files = None
    if gt.expected_files:
        files = score_files(gt.expected_files, answer, known_files, gt.optional_files)
        suggested = _worse(suggested, _grade_from_f1(files.f1)) if answer.strip() else "wrong"
    needs_review = manual > 0 or bool(gt.must_not_claim)
    return AutoGrade(checks, gt.must_not_claim, suggested, needs_review, files)


def build_review_entries(
    records: list[dict[str, Any]],
    questions: dict[str, Question],
    known_files: frozenset[str] | None = None,
) -> list[dict[str, Any]]:
    """Blind review entries, ordered by opaque key so arms interleave."""
    entries = []
    for record in sorted(records, key=lambda r: r["key"]):
        question = questions[record["question_id"]]
        grade = auto_grade(question, record.get("answer", ""), known_files)
        file_note = (
            f"file F1 {grade.files.f1:.2f} (precision {grade.files.precision:.2f}, "
            f"recall {grade.files.recall:.2f})"
            if grade.files
            else None
        )
        entries.append(
            {
                "key": record["key"],
                "question_id": question.id,
                "question": question.question,
                "expected": question.ground_truth.summary,
                "must_mention": {c.item: c.status for c in grade.checks},
                "check_not_claimed": list(grade.must_not_claim),
                "run_error": record.get("error") or None,
                "answer": record.get("answer", ""),
                "suggested": grade.suggested,
                "coverage": grade.coverage,
                "file_score": file_note,
                "final_grade": "",
                "notes": "",
            }
        )
    return entries


def write_review_sheet(path: Path, entries: list[dict[str, Any]]) -> int:
    """Write the sheet, keeping any final grades and notes already filled in. Returns kept count."""
    kept = 0
    if path.exists():
        previous = {e["key"]: e for e in (yaml.safe_load(path.read_text(encoding="utf-8")) or [])}
        for entry in entries:
            old = previous.get(entry["key"])
            if old and old.get("final_grade"):
                entry["final_grade"], entry["notes"] = old["final_grade"], old.get("notes", "")
                kept += 1
    header = (
        "# Blind review sheet. For each entry set final_grade to correct, partial, or wrong.\n"
        "# Rules: correct = every must_mention item present and nothing in check_not_claimed\n"
        "# asserted as true; partial = at least half, nothing claimed; otherwise wrong.\n"
        "# 'manual' items need your judgment. Arms are hidden on purpose.\n"
    )
    body = yaml.safe_dump(entries, sort_keys=False, allow_unicode=True, width=100)
    path.write_text(header + body, encoding="utf-8")
    return kept


def load_final_grades(path: Path) -> dict[str, str]:
    """key to final grade, only for entries a human graded. Rejects unknown grade words."""
    if not path.exists():
        return {}
    grades: dict[str, str] = {}
    for entry in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
        value = str(entry.get("final_grade") or "").strip().lower()
        if not value:
            continue
        if value not in GRADES:
            raise ValueError(f"{path}: key {entry.get('key')}: unknown grade {value!r}")
        grades[str(entry["key"])] = value
    return grades
