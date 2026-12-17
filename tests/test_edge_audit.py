from __future__ import annotations

from pathlib import Path

import pytest
import yaml

from kenning.edge_audit import sample_edges, summarize_audit, write_audit_sheet


def _graph(n: int) -> dict[str, object]:
    nodes = [{"id": "t", "label": "convert", "source_file": "a.js", "source_location": "L1"}]
    nodes += [{"id": f"s{i}", "label": f"c{i}", "source_file": "b.go"} for i in range(n)]
    links = [
        {
            "source": f"s{i}",
            "target": "t",
            "relation": "calls",
            "confidence": "INFERRED",
            "source_file": "b.go",
            "source_location": "L2",
        }
        for i in range(n)
    ]
    links.append({"source": "s0", "target": "t", "relation": "calls", "confidence": "EXTRACTED"})
    return {"nodes": nodes, "links": links}


def test_sample_is_reproducible_and_reads_code(tmp_path: Path) -> None:
    (tmp_path / "a.js").write_text("function convert() {}\n")
    (tmp_path / "b.go").write_text("package b\nconvert()\n")
    first, population = sample_edges(
        _graph(30), confidence="INFERRED", size=5, seed=1, source_root=tmp_path
    )
    again, _ = sample_edges(_graph(30), confidence="INFERRED", size=5, seed=1, source_root=tmp_path)
    assert population == 30 and len(first) == 5
    assert [s.source for s in first] == [s.source for s in again]
    assert first[0].at_code == "convert()" and first[0].target_code == "function convert() {}"


def test_reader_refuses_paths_outside_root(tmp_path: Path) -> None:
    graph = _graph(1)
    links = graph["links"]
    assert isinstance(links, list)
    links[0]["source_file"] = "../../etc/passwd"
    sample, _ = sample_edges(graph, confidence="INFERRED", size=1, seed=1, source_root=tmp_path)
    assert sample[0].at_code == ""


def test_summary_precision(tmp_path: Path) -> None:
    sheet = tmp_path / "audit.yaml"
    sample, population = sample_edges(
        _graph(4), confidence="INFERRED", size=4, seed=1, source_root=tmp_path
    )
    write_audit_sheet(sheet, sample, population, seed=1)
    entries = yaml.safe_load(sheet.read_text())
    for entry, verdict in zip(entries, ["correct", "correct", "wrong", "unclear"], strict=True):
        entry["verdict"] = verdict
    sheet.write_text(yaml.safe_dump(entries))
    summary = summarize_audit(sheet)
    assert summary["precision"] == pytest.approx(2 / 3, abs=0.001)
    assert summary["judged"] == 4


def test_summary_rejects_unknown_verdict(tmp_path: Path) -> None:
    sheet = tmp_path / "audit.yaml"
    sheet.write_text(yaml.safe_dump([{"index": 1, "relation": "calls", "verdict": "maybe"}]))
    with pytest.raises(ValueError, match="unknown verdict"):
        summarize_audit(sheet)
