"""Tests for scripts/graph_stats.py using a tiny graph shaped like Graphify output.

The fixture mirrors a real pattern seen on Online Boutique at commit bf5eb823: each Go
service vendors its own copy of demo_grpc.pb.go, and Graphify links the copies by name.
"""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from kenning.graph_stats import compute_stats, is_noise_file, main, service_of, to_report

GRAPH = {
    "nodes": [
        {"id": "a", "label": ".AddItem()", "source_file": "src/frontend/genproto/demo_grpc.pb.go"},
        {
            "id": "b",
            "label": ".AddItem()",
            "source_file": "src/shippingservice/genproto/demo_grpc.pb.go",
        },
        {"id": "c", "label": "chargeCard()", "source_file": "src/checkoutservice/main.go"},
        {"id": "d", "label": "charge()", "source_file": "src/paymentservice/charge.js"},
        {"id": "e", "label": "Must()", "source_file": "src/checkoutservice/money/money.go"},
        {"id": "f", "label": "README", "source_file": "docs/README.md"},
    ],
    "links": [
        {"source": "a", "target": "b", "relation": "dispatches_to", "confidence": "INFERRED"},
        {"source": "c", "target": "d", "relation": "calls", "confidence": "EXTRACTED"},
        {"source": "c", "target": "e", "relation": "calls", "confidence": "EXTRACTED"},
        {"source": "c", "target": "f", "relation": "references", "confidence": "EXTRACTED"},
        {"source": "c", "target": "missing", "relation": "calls", "confidence": "EXTRACTED"},
    ],
}


def test_service_of() -> None:
    assert service_of("src/frontend/main.go", "src") == "frontend"
    assert service_of("src/frontend", "src") is None
    assert service_of("docs/README.md", "src") is None
    assert service_of(None, "src") is None


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("src/frontend/genproto/demo.pb.go", True),
        ("src/emailservice/demo_pb2_grpc.py", True),
        ("src/currencyservice/package.json", True),
        ("src/accounting/packages.lock.json", True),
        ("src/shipping/Cargo.toml", True),
        ("src/flagd-ui/mix.exs", True),
        ("src/checkoutservice/main.go", False),
        (None, False),
    ],
)
def test_is_noise_file(path: str | None, expected: bool) -> None:
    assert is_noise_file(path) is expected


def test_compute_stats_splits_cross_service_edges() -> None:
    stats = compute_stats(GRAPH)
    assert stats.node_count == 6
    assert stats.edge_count == 5
    assert stats.generated_node_count == 2
    assert stats.confidence["INFERRED"] == 1
    assert [(e.source_service, e.target_service) for e in stats.cross_generated] == [
        ("frontend", "shippingservice")
    ]
    assert [(e.source_label, e.target_label) for e in stats.cross_handwritten] == [
        ("chargeCard()", "charge()")
    ]


def test_report_is_deterministic() -> None:
    first = json.dumps(to_report(compute_stats(GRAPH)), sort_keys=True)
    second = json.dumps(to_report(compute_stats(GRAPH)), sort_keys=True)
    assert first == second


def test_main_reports_unreadable_file(tmp_path: Path, capsys: pytest.CaptureFixture[str]) -> None:
    bad = tmp_path / "graph.json"
    bad.write_text("{not json", encoding="utf-8")
    assert main([str(bad)]) == 2
    assert "cannot read" in capsys.readouterr().err


def test_main_handles_empty_graph(tmp_path: Path) -> None:
    empty = tmp_path / "graph.json"
    empty.write_text("{}", encoding="utf-8")
    assert main([str(empty), "--json"]) == 0
