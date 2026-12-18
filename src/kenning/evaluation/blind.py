"""Blind grading handoff: export arm free chunks for graders, import their grades back.

Why redaction: answers sometimes name the tools they used (`graphify ...`, `kenning-tools ...`),
which tells a grader the arm. Tool names and their output folders are replaced with neutral
tokens before grading.
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Any

import yaml

from kenning.evaluation.grading import GRADES

BLIND_FIELDS = (
    "key",
    "question_id",
    "question",
    "expected",
    "must_mention",
    "check_not_claimed",
    "file_score",
    "answer",
)
_REDACTIONS = (
    (re.compile(r"kenning-tools(?: (?:owners|usages))?"), "[tool]"),
    (
        re.compile(
            r"\b[Gg]raphify(?: (?:query|callers|callees|def|path|explain|affected|outline|chain"
            r"|importers|tests|section))?\b"
        ),
        "[tool]",
    ),
    (re.compile(r"GRAPH_REPORT\.md|graphify-out"), "[tool output]"),
)


def redact(text: str) -> str:
    for pattern, replacement in _REDACTIONS:
        text = pattern.sub(replacement, text)
    return text


def export_chunks(review_sheet: Path, out_dir: Path, chunks: int) -> list[Path]:
    entries: list[dict[str, Any]] = yaml.safe_load(review_sheet.read_text(encoding="utf-8")) or []
    out_dir.mkdir(parents=True, exist_ok=True)
    written = []
    for index in range(chunks):
        part = []
        for entry in entries[index::chunks]:
            blind = {field: entry.get(field) for field in BLIND_FIELDS}
            blind["answer"] = redact(str(blind.get("answer") or ""))
            part.append(blind)
        path = out_dir / f"chunk_{index + 1}.yaml"
        path.write_text(
            yaml.safe_dump(part, sort_keys=False, width=110, allow_unicode=True), encoding="utf-8"
        )
        written.append(path)
    return written


def import_grades(review_sheet: Path, grade_files: list[Path], label: str) -> int:
    """Merge grader output into the sheet. Refuses unknown grades and missing entries."""
    text = review_sheet.read_text(encoding="utf-8")
    header = "".join(line + "\n" for line in text.splitlines() if line.startswith("#"))
    entries: list[dict[str, Any]] = yaml.safe_load(text) or []
    grades: dict[str, dict[str, Any]] = {}
    for path in grade_files:
        for item in yaml.safe_load(path.read_text(encoding="utf-8")) or []:
            grade = str(item.get("final_grade", "")).strip().lower()
            if grade not in GRADES:
                raise ValueError(f"{path}: key {item.get('key')}: unknown grade {grade!r}")
            grades[str(item["key"])] = {"grade": grade, "notes": item.get("notes") or ""}
    missing = [e["key"] for e in entries if e["key"] not in grades]
    if missing:
        raise ValueError(f"{len(missing)} entries have no grade, for example {missing[:3]}")
    for entry in entries:
        found = grades[entry["key"]]
        entry["final_grade"] = found["grade"]
        entry["notes"] = f"[{label}] {found['notes']}".strip()
    header += f"# Grades imported from {len(grade_files)} file(s), label: {label}.\n"
    body = yaml.safe_dump(entries, sort_keys=False, allow_unicode=True, width=100)
    review_sheet.write_text(header + body, encoding="utf-8")
    return len(entries)
