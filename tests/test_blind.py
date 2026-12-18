from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from kenning.evaluation.blind import export_chunks, import_grades, redact


def test_redact_hides_tool_names() -> None:
    text = "I ran graphify callers Foo, read GRAPH_REPORT.md, then kenning-tools usages bar."
    assert redact(text) == "I ran [tool] Foo, read [tool output], then [tool] bar."


def _sheet(tmp_path: Path) -> Path:
    sheet = tmp_path / "r.review.yaml"
    entries = [
        {
            "key": f"k{i}",
            "question_id": "T1-01",
            "arm": "arm1",
            "answer": "graphify path A B",
            "final_grade": "",
            "notes": "",
        }
        for i in range(5)
    ]
    sheet.write_text("# header\n" + yaml.safe_dump(entries))
    return sheet


def test_export_has_no_arm_and_import_round_trips(tmp_path: Path) -> None:
    sheet = _sheet(tmp_path)
    chunks = export_chunks(sheet, tmp_path / "out", 2)
    exported = [e for c in chunks for e in yaml.safe_load(c.read_text())]
    assert len(exported) == 5 and all("arm" not in e for e in exported)
    assert all("graphify" not in e["answer"] for e in exported)
    grades = tmp_path / "g.yaml"
    grades.write_text(
        yaml.safe_dump([{"key": e["key"], "final_grade": "Correct", "notes": ""} for e in exported])
    )
    assert import_grades(sheet, [grades], "test") == 5
    merged = yaml.safe_load(sheet.read_text())
    assert {e["final_grade"] for e in merged} == {"correct"}
    assert sheet.read_text().startswith("# header")


def test_import_refuses_missing_entries(tmp_path: Path) -> None:
    sheet = _sheet(tmp_path)
    grades = tmp_path / "g.yaml"
    grades.write_text(yaml.safe_dump([{"key": "k0", "final_grade": "wrong"}]))
    with pytest.raises(ValueError, match="have no grade"):
        import_grades(sheet, [grades], "test")
