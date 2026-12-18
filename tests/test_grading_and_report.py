from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from kenning.evaluation.grading import (
    anchors,
    auto_grade,
    build_review_entries,
    check_item,
    load_final_grades,
    write_review_sheet,
)
from kenning.evaluation.questions import QuestionSet
from kenning.evaluation.report import build_report


@pytest.mark.parametrize(
    ("item", "expected"),
    [
        ("src/checkoutservice/main.go:PlaceOrder", ["src/checkoutservice/main.go", "PlaceOrder"]),
        ("EXTRA_LATENCY in src/a/server.go", ["src/a/server.go", "EXTRA_LATENCY"]),
        ("start(dummy_mode = True) in x", ["dummy_mode"]),
        ("frontend", ["frontend"]),
        ("/cart/checkout", ["/cart/checkout"]),
        ("only logs", []),
    ],
)
def test_anchors(item: str, expected: list[str]) -> None:
    assert anchors(item) == expected


def test_check_item_paths_alternatives_and_manual() -> None:
    answer = "See checkoutservice/main.go where PlaceOrder calls convertCurrency."
    assert check_item("src/checkoutservice/main.go:PlaceOrder", answer).status == "found"
    assert check_item("src/frontend/rpc.go:getCurrencies or convertCurrency", answer).status == (
        "found"
    )
    assert check_item("src/paymentservice/charge.js", answer).status == "missing"
    assert check_item("home page", answer).status == "manual"
    # Word boundaries: 'frontend' must not match inside 'frontendServer'.
    assert check_item("frontend", "the frontendServer type").status == "missing"


def test_auto_grade(question_set: QuestionSet) -> None:
    q1, q4 = question_set.questions
    good = auto_grade(q1, "convert in src/currencyservice/server.js")
    assert good.suggested == "correct" and good.needs_review  # must_not_claim needs a human
    assert auto_grade(q1, "").suggested == "wrong"
    # One automatic item found, one manual: never "correct" without a human.
    mixed = auto_grade(q4, "chargeCard in src/checkoutservice/main.go")
    assert mixed.suggested == "partial" and mixed.coverage == "1/1 automatic found, 1 manual"


def _records() -> list[dict[str, object]]:
    base = {"tool_call_total": 2, "wall_seconds": 3.0, "input_tokens": 10, "output_tokens": 5}
    return [
        {
            **base,
            "key": "k1",
            "question_id": "T1-01",
            "arm": "arm1",
            "answer": "convert in src/currencyservice/server.js",
        },
        {**base, "key": "k2", "question_id": "T1-01", "arm": "arm2", "answer": "no idea"},
    ]


def test_review_sheet_is_blind_and_keeps_human_grades(
    tmp_path: Path, question_set: QuestionSet
) -> None:
    sheet = tmp_path / "review.yaml"
    entries = build_review_entries(_records(), question_set.by_id())
    assert all("arm" not in e for e in entries)
    write_review_sheet(sheet, entries)

    data = yaml.safe_load(sheet.read_text())
    data[0]["final_grade"] = "Partial"
    sheet.write_text(yaml.safe_dump(data))
    kept = write_review_sheet(sheet, build_review_entries(_records(), question_set.by_id()))
    assert kept == 1
    assert load_final_grades(sheet) == {data[0]["key"]: "partial"}


def test_unknown_grade_word_is_rejected(tmp_path: Path) -> None:
    sheet = tmp_path / "review.yaml"
    sheet.write_text(yaml.safe_dump([{"key": "k1", "final_grade": "mostly right"}]))
    with pytest.raises(ValueError, match="unknown grade"):
        load_final_grades(sheet)


def test_report_flags_regressions_and_provisional(question_set: QuestionSet) -> None:
    text = build_report(_records(), question_set.by_id(), final_grades={"k1": "correct"})
    assert "1 of 2 grades are provisional" in text
    assert "T1-01: arm2 scored 0.00 vs arm1 1.00" in text
    assert "| 1 lookup | arm1 | 1 | 1 | 0 | 0 | 1.00 |" in text


def test_file_scoring_counts_only_real_files() -> None:
    from kenning.evaluation.grading import score_files

    answer = "Edit pkg/a/x.go, pkg/b/y.go and also docs/notes.md, plus config/fake.yaml."
    known = frozenset({"pkg/a/x.go", "pkg/b/y.go", "pkg/c/z.go", "docs/notes.md"})
    score = score_files(("pkg/a/x.go", "pkg/b/y.go", "pkg/c/z.go"), answer, known)
    assert (score.expected, score.cited, score.hits) == (3, 3, 2)
    assert score.recall == pytest.approx(2 / 3)
    assert score.precision == pytest.approx(2 / 3)
    assert score.f1 == pytest.approx(2 / 3)


def test_tier6_auto_grade_uses_f1() -> None:
    from kenning.evaluation.questions import parse_questions

    commit = "a" * 40
    data = {
        "target": {"commit": commit},
        "questions": [
            {
                "id": "T6-01",
                "tier": 6,
                "question": "Which files change?",
                "ground_truth": {"summary": "s", "expected_files": ["a/x.go", "a/y.go"]},
                "why_hard": "w",
                "verified_by": "v",
            }
        ],
    }
    question = parse_questions(data).questions[0]
    assert auto_grade(question, "a/x.go and a/y.go").suggested == "correct"
    assert auto_grade(question, "only a/x.go").suggested == "partial"
    assert auto_grade(question, "no idea").suggested == "wrong"


def test_root_level_files_are_counted() -> None:
    from kenning.evaluation.grading import score_files

    # Regression: .env and compose.yaml have no folder, so the path matcher alone missed them.
    answer = "`.env:140` sets it, `compose.yaml:144` passes it, and src/checkout/main.go reads it."
    expected = (".env", "compose.yaml", "src/checkout/main.go")
    known = frozenset({*expected, ".envrc", "compose.full.yaml", "Makefile"})
    assert score_files(expected, answer, known).f1 == pytest.approx(1.0)
    assert score_files(expected, answer, None).f1 == pytest.approx(1.0)
    # Look alike names do not count: .envrc is not .env, compose.full.yaml is not compose.yaml.
    tricky = "see .envrc and compose.full.yaml"
    assert score_files((".env", "compose.yaml"), tricky, known).hits == 0


def test_file_list_section_is_scored_when_present() -> None:
    from kenning.evaluation.grading import score_files

    answer = (
        "I read pkg/a/context.go to understand it.\n\nFILES TO CHANGE:\npkg/a/x.go\npkg/b/y.go\n"
    )
    known = frozenset({"pkg/a/context.go", "pkg/a/x.go", "pkg/b/y.go"})
    score = score_files(("pkg/a/x.go", "pkg/b/y.go"), answer, known)
    assert (score.cited, score.hits, score.f1) == (2, 2, 1.0)  # context.go is not counted


def test_optional_files_are_neither_rewarded_nor_penalized() -> None:
    from kenning.evaluation.grading import score_files

    answer = "FILES TO CHANGE:\npkg/a.go\napp/protos/demo.ts\n"
    known = frozenset({"pkg/a.go", "app/protos/demo.ts"})
    assert score_files(("pkg/a.go",), answer, known).precision == pytest.approx(0.5)
    with_optional = score_files(("pkg/a.go",), answer, known, ("app/protos/demo.ts",))
    assert (with_optional.cited, with_optional.f1) == (1, 1.0)
