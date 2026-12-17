"""Summarize a Graphify graph.json: confidence mix, relations, and cross-service edges.

The cross-service section is the one that matters for Phase 2. It splits edges between
services into those that touch generated or manifest files (usually noise from duplicated
protobuf stubs and shared package nodes) and those between hand-written files (real links).

Usage:
    python src/kenning/graph_stats.py path/to/graph.json [--service-root src] [--json]
"""

from __future__ import annotations

import argparse
import json
import re
import sys
from collections import Counter
from collections.abc import Iterable, Mapping
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

# Files produced by protoc or package managers. Edges touching them are not evidence of a
# hand-written call between services.
GENERATED_PATTERN = re.compile(
    r"(genproto/|_pb2(_grpc)?\.py$|\.pb\.go$|_grpc\.pb\.go$|Grpc\.cs$|/protos?/)"
)
MANIFEST_PATTERN = re.compile(
    r"(package(-lock)?\.json$|packages\.lock\.json$|requirements(\.in|\.txt)$|go\.(mod|sum)$"
    r"|\.csproj$|\.gradle(\.kts)?$|pom\.xml$|Cargo\.(toml|lock)$|mix\.(exs|lock)$"
    r"|composer\.(json|lock)$|Gemfile(\.lock)?$|\.lock$|pyproject\.toml$)"
)


@dataclass(frozen=True, slots=True)
class CrossEdge:
    source_service: str
    target_service: str
    relation: str
    confidence: str
    source_label: str
    target_label: str
    location: str


@dataclass(slots=True)
class GraphStats:
    node_count: int = 0
    edge_count: int = 0
    generated_node_count: int = 0
    confidence: Counter[str] = field(default_factory=Counter)
    relations: Counter[str] = field(default_factory=Counter)
    cross_generated: list[CrossEdge] = field(default_factory=list)
    cross_handwritten: list[CrossEdge] = field(default_factory=list)


def service_of(path: str | None, service_root: str) -> str | None:
    """Return the service directory name for a path under service_root, else None."""
    if not path:
        return None
    prefix = service_root.rstrip("/") + "/"
    if not path.startswith(prefix):
        return None
    rest = path[len(prefix) :]
    head, sep, _ = rest.partition("/")
    return head if sep else None


def is_noise_file(path: str | None) -> bool:
    return bool(path) and bool(
        GENERATED_PATTERN.search(path or "") or MANIFEST_PATTERN.search(path or "")
    )


def compute_stats(graph: Mapping[str, Any], service_root: str = "src") -> GraphStats:
    """Pure function: graph dict in, statistics out. No file IO."""
    nodes: dict[str, Mapping[str, Any]] = {n["id"]: n for n in graph.get("nodes", [])}
    edges: Iterable[Mapping[str, Any]] = graph.get("links") or graph.get("edges") or []

    stats = GraphStats(node_count=len(nodes))
    stats.generated_node_count = sum(
        1 for n in nodes.values() if GENERATED_PATTERN.search(n.get("source_file") or "")
    )

    for edge in edges:
        stats.edge_count += 1
        confidence = str(edge.get("confidence", "UNKNOWN"))
        relation = str(edge.get("relation", "unknown"))
        stats.confidence[confidence] += 1
        stats.relations[relation] += 1

        src, dst = nodes.get(edge.get("source", "")), nodes.get(edge.get("target", ""))
        if src is None or dst is None:
            continue
        src_file, dst_file = src.get("source_file"), dst.get("source_file")
        src_svc, dst_svc = service_of(src_file, service_root), service_of(dst_file, service_root)
        if src_svc is None or dst_svc is None or src_svc == dst_svc:
            continue

        cross = CrossEdge(
            source_service=src_svc,
            target_service=dst_svc,
            relation=relation,
            confidence=confidence,
            source_label=str(src.get("label", "")),
            target_label=str(dst.get("label", "")),
            location=f"{edge.get('source_file', '')}:{edge.get('source_location', '')}",
        )
        if is_noise_file(src_file) or is_noise_file(dst_file):
            stats.cross_generated.append(cross)
        else:
            stats.cross_handwritten.append(cross)

    return stats


def to_report(stats: GraphStats) -> dict[str, Any]:
    """Deterministic, JSON friendly summary (sorted keys and lists)."""
    by_pair = Counter((e.source_service, e.target_service) for e in stats.cross_generated)
    inferred_noise = sum(1 for e in stats.cross_generated if e.confidence == "INFERRED")
    return {
        "nodes": stats.node_count,
        "edges": stats.edge_count,
        "generated_nodes": stats.generated_node_count,
        "confidence": dict(sorted(stats.confidence.items())),
        "relations": dict(sorted(stats.relations.items())),
        "cross_service_edges_touching_generated_or_manifest": len(stats.cross_generated),
        "of_which_inferred": inferred_noise,
        "cross_service_edges_between_handwritten_files": len(stats.cross_handwritten),
        "handwritten_examples": [
            vars_of(e)
            for e in sorted(stats.cross_handwritten, key=lambda e: (e.location, e.target_label))[
                :20
            ]
        ],
        "noise_by_service_pair": {f"{a} -> {b}": n for (a, b), n in sorted(by_pair.items())},
    }


def vars_of(edge: CrossEdge) -> dict[str, str]:
    return {
        "source_service": edge.source_service,
        "target_service": edge.target_service,
        "relation": edge.relation,
        "confidence": edge.confidence,
        "source_label": edge.source_label,
        "target_label": edge.target_label,
        "location": edge.location,
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0] if __doc__ else None)
    parser.add_argument("graph", type=Path, help="path to graphify-out/graph.json")
    parser.add_argument(
        "--service-root", default="src", help="directory holding one folder per service"
    )
    parser.add_argument("--json", action="store_true", help="print the full report as JSON")
    args = parser.parse_args(argv)

    try:
        graph = json.loads(args.graph.read_text(encoding="utf-8"))
    except (OSError, json.JSONDecodeError) as exc:
        print(f"error: cannot read {args.graph}: {exc}", file=sys.stderr)
        return 2

    report = to_report(compute_stats(graph, args.service_root))
    if args.json:
        print(json.dumps(report, indent=2, sort_keys=True))
        return 0

    total = report["edges"] or 1
    inferred = report["confidence"].get("INFERRED", 0)
    print(f"nodes: {report['nodes']}  (generated code: {report['generated_nodes']})")
    print(f"edges: {report['edges']}  (INFERRED: {inferred}, {100 * inferred / total:.1f}%)")
    print(
        "cross-service edges touching generated or manifest files: "
        f"{report['cross_service_edges_touching_generated_or_manifest']} "
        f"(INFERRED: {report['of_which_inferred']})"
    )
    print(
        "cross-service edges between hand-written files: "
        f"{report['cross_service_edges_between_handwritten_files']}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
