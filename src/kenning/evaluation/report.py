"""Summarize one eval run by tier and arm, and call out every regression.

Uses a human final grade when one exists, otherwise the automatic suggestion, and says how many
grades are provisional so nobody mistakes a draft table for a result.
"""

from __future__ import annotations

from collections import defaultdict
from dataclasses import dataclass, field
from itertools import pairwise
from statistics import mean
from typing import Any

from kenning.evaluation.grading import SCORE, auto_grade
from kenning.evaluation.questions import TIER_NAMES, Question


@dataclass(slots=True)
class Cell:
    grades: list[str] = field(default_factory=list)
    provisional: int = 0
    errors: int = 0
    tokens: list[int] = field(default_factory=list)
    cost: list[float] = field(default_factory=list)
    tool_calls: list[int] = field(default_factory=list)
    wall: list[float] = field(default_factory=list)
    f1: list[float] = field(default_factory=list)


def _fmt_mean(values: list[float] | list[int], digits: int = 0) -> str:
    if not values:
        return "n/a"
    return f"{mean(values):.{digits}f}" if digits else f"{round(mean(values)):,}"


def build_report(
    records: list[dict[str, Any]],
    questions: dict[str, Question],
    final_grades: dict[str, str],
    meta: dict[str, Any] | None = None,
    known_files: frozenset[str] | None = None,
) -> str:
    cells: dict[tuple[str, int], Cell] = defaultdict(Cell)
    per_question: dict[tuple[str, str], list[float]] = defaultdict(list)
    arms = sorted({r["arm"] for r in records})

    for record in records:
        question = questions[record["question_id"]]
        grade = final_grades.get(record["key"])
        cell = cells[(record["arm"], question.tier)]
        auto = auto_grade(question, record.get("answer", ""), known_files)
        if auto.files is not None:
            cell.f1.append(auto.files.f1)
        if grade is None:
            grade = auto.suggested
            cell.provisional += 1
        cell.grades.append(grade)
        cell.errors += int(bool(record.get("is_error")))
        cell.tokens.append(
            int(record.get("input_tokens", 0))
            + int(record.get("output_tokens", 0))
            + int(record.get("cache_read_tokens", 0))
            + int(record.get("cache_write_tokens", 0))
        )
        if record.get("cost_usd") is not None:
            cell.cost.append(float(record["cost_usd"]))
        cell.tool_calls.append(int(record.get("tool_call_total", 0)))
        cell.wall.append(float(record.get("wall_seconds", 0.0)))
        per_question[(question.id, record["arm"])].append(SCORE[grade])

    lines = ["# Eval report", ""]
    if meta:
        lines += [
            f"Run `{meta.get('run_id')}`, model `{meta.get('model')}`, target commit "
            f"`{str(meta.get('target_commit', ''))[:8]}`, "
            f"Graphify `{meta.get('graphify_version')}`, "
            f"Claude Code `{meta.get('claude_version')}`, prompt `{meta.get('prompt_version')}`.",
            "",
        ]
    total_prov = sum(c.provisional for c in cells.values())
    if total_prov:
        lines += [
            f"**{total_prov} of {len(records)} grades are provisional** (automatic suggestions). "
            "Finish the review sheet before drawing conclusions.",
            "",
        ]

    lines += [
        "| Tier | Arm | Runs | Correct | Partial | Wrong | Score | Mean tokens | Mean cost $ "
        "| Mean tool calls | Mean seconds | File F1 | Errors |",
        "|---|---|---|---|---|---|---|---|---|---|---|---|---|",
    ]
    for tier in sorted(TIER_NAMES):
        for arm in arms:
            found = cells.get((arm, tier))
            if found is None or not found.grades:
                continue
            cell = found
            score = mean(SCORE[g] for g in cell.grades)
            lines.append(
                f"| {tier} {TIER_NAMES[tier]} | {arm} | {len(cell.grades)} "
                f"| {cell.grades.count('correct')} | {cell.grades.count('partial')} "
                f"| {cell.grades.count('wrong')} | {score:.2f} | {_fmt_mean(cell.tokens)} "
                f"| {_fmt_mean(cell.cost, 3)} | {_fmt_mean(cell.tool_calls, 1)} "
                f"| {_fmt_mean(cell.wall, 1)} | {_fmt_mean(cell.f1, 2) if cell.f1 else ''} "
                f"| {cell.errors} |"
            )

    violations = [
        f"- {r['question_id']} {r['arm']} r{r.get('repeat')}: {v}"
        for r in records
        for v in r.get("isolation_violations") or []
    ]
    lines += ["", "## Isolation check", ""]
    lines += violations or ["No violations seen in any session's init event."]

    lines += ["", "## Regressions", ""]
    regressions = []
    for qid in sorted({q for q, _ in per_question}):
        for earlier, later in pairwise(arms):
            a, b = per_question.get((qid, earlier)), per_question.get((qid, later))
            if a and b and mean(b) < mean(a):
                regressions.append(
                    f"- {qid}: {later} scored {mean(b):.2f} vs {earlier} {mean(a):.2f}"
                )
    lines += regressions or ["None found."]
    return "\n".join(lines) + "\n"
