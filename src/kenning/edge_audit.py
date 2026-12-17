"""Draw a reproducible random sample of graph edges for a hand precision check.

The sample is a simple random sample with a fixed seed, so the precision estimate is unbiased
and anyone can redraw the exact same edges. Each entry carries the code line at the call site
and at the target definition, so a reviewer can judge most edges without opening files.

Verdicts: correct (the relation really holds), wrong (it does not), unclear (needs more context).
"""

from __future__ import annotations

import random
import re
from collections import Counter
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml

VERDICTS = ("correct", "wrong", "unclear")
_LINE = re.compile(r"L(\d+)")


@dataclass(frozen=True, slots=True)
class SampledEdge:
    index: int
    relation: str
    confidence: str
    source: str
    target: str
    at: str
    at_code: str
    target_def: str
    target_code: str


def _line_number(location: object) -> int | None:
    match = _LINE.search(str(location or ""))
    return int(match.group(1)) if match else None


class _SourceReader:
    """Reads single lines from target files, refusing paths outside the root."""

    def __init__(self, root: Path) -> None:
        self.root = root.resolve()
        self._cache: dict[str, list[str]] = {}

    def line(self, rel: str | None, number: int | None) -> str:
        if not rel or number is None:
            return ""
        if rel not in self._cache:
            path = (self.root / rel).resolve()
            if not path.is_relative_to(self.root) or not path.is_file():
                self._cache[rel] = []
            else:
                self._cache[rel] = path.read_text(encoding="utf-8", errors="replace").splitlines()
        lines = self._cache[rel]
        return lines[number - 1].strip()[:200] if 0 < number <= len(lines) else ""


def sample_edges(
    graph: Mapping[str, Any],
    *,
    confidence: str,
    size: int,
    seed: int,
    source_root: Path,
) -> tuple[list[SampledEdge], int]:
    """Return (sample, population size). Edges are sorted before sampling for reproducibility."""
    nodes = {n["id"]: n for n in graph.get("nodes", [])}
    population = sorted(
        (e for e in graph.get("links", []) if e.get("confidence") == confidence),
        key=lambda e: (e.get("source", ""), e.get("target", ""), e.get("relation", "")),
    )
    rng = random.Random(seed)  # noqa: S311  (sampling, not security)
    chosen = rng.sample(population, min(size, len(population)))
    reader = _SourceReader(source_root)
    sample = []
    for index, edge in enumerate(chosen, start=1):
        src, dst = nodes.get(edge.get("source", ""), {}), nodes.get(edge.get("target", ""), {})
        at_line = _line_number(edge.get("source_location"))
        def_line = _line_number(dst.get("source_location"))
        sample.append(
            SampledEdge(
                index=index,
                relation=str(edge.get("relation", "")),
                confidence=confidence,
                source=f"{src.get('label', '?')} ({src.get('source_file', '?')})",
                target=f"{dst.get('label', '?')} ({dst.get('source_file', '?')})",
                at=f"{edge.get('source_file', '?')}:{at_line or '?'}",
                at_code=reader.line(edge.get("source_file"), at_line),
                target_def=f"{dst.get('source_file', '?')}:{def_line or '?'}",
                target_code=reader.line(dst.get("source_file"), def_line),
            )
        )
    return sample, len(population)


def write_audit_sheet(path: Path, sample: list[SampledEdge], population: int, seed: int) -> None:
    relations = Counter(s.relation for s in sample)
    header = (
        f"# Edge precision audit: {len(sample)} of {population} edges, seed {seed}.\n"
        f"# Relations in sample: {dict(sorted(relations.items()))}\n"
        "# Set verdict to correct, wrong, or unclear; add a reason for wrong and unclear.\n"
    )
    entries = [
        {
            "index": s.index,
            "relation": s.relation,
            "source": s.source,
            "target": s.target,
            "at": s.at,
            "at_code": s.at_code,
            "target_def": s.target_def,
            "target_code": s.target_code,
            "verdict": "",
            "reason": "",
        }
        for s in sample
    ]
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(header + yaml.safe_dump(entries, sort_keys=False, width=120), encoding="utf-8")


def summarize_audit(path: Path) -> dict[str, Any]:
    """Precision over judged edges (unclear excluded), overall and per relation."""
    entries = yaml.safe_load(path.read_text(encoding="utf-8")) or []
    by_relation: dict[str, Counter[str]] = {}
    overall: Counter[str] = Counter()
    for entry in entries:
        verdict = str(entry.get("verdict") or "").strip().lower()
        if not verdict:
            continue
        if verdict not in VERDICTS:
            raise ValueError(f"{path}: edge {entry.get('index')}: unknown verdict {verdict!r}")
        overall[verdict] += 1
        by_relation.setdefault(str(entry.get("relation")), Counter())[verdict] += 1

    def precision(c: Counter[str]) -> float | None:
        judged = c["correct"] + c["wrong"]
        return round(c["correct"] / judged, 3) if judged else None

    return {
        "judged": sum(overall.values()),
        "total": len(entries),
        "overall": dict(overall),
        "precision": precision(overall),
        "by_relation": {
            rel: {"counts": dict(c), "precision": precision(c)}
            for rel, c in sorted(by_relation.items())
        },
    }
