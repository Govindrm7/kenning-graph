# 0001: Tech stack and storage

Date: 2026-12-16   Status: accepted

## Problem

Kenning Graph needs a stack that lets two people build cross-service edges and an edge precision layer on top of Graphify, prove the value with an eval, and later serve a team without a rewrite.

## Baseline today

Graphify already builds a deterministic code graph (tree-sitter, about 40 languages, 4 s for Online Boutique) and writes `graph.json`. It keeps one graph per folder, has no cross-service edges between hand-written files, and labels edges only `EXTRACTED` or `INFERRED` (see `notes/graphify_findings.md`).

## Options considered

| | A: Graphify + SQLite facts store (Postgres later) | B: Neo4j graph database | C: Vector database first |
|---|---|---|---|
| Fixes | Missing and wrong edges, provenance, branches | Storage only | Similarity search only |
| Correctness risk | Low: every edge points to a line | Same edges, same errors | Cannot answer "who calls X" |
| Security | Local file, no server | Extra server, extra auth | Embedding API may send code out |
| Build cost | Low | Medium | Medium |
| Run cost | None locally | Server to operate | Re-embedding on every change |
| Scales to 100k files | Yes, with content hash dedup and recursive CTEs | Yes | Yes |
| How we would know it failed | Eval Tier 3 and 4 do not improve | n/a | n/a |

## Decision

| Layer | Choice |
|---|---|
| Language and tooling | Python 3.11+, uv, ruff, mypy (strict), pytest |
| Base graph | Graphify, read through `graph.json` (no fork) |
| Boundary extractors | tree-sitter queries |
| Precision layer | SCIP indexers first, language servers as fallback |
| Storage | SQLite now behind a small `Store` interface with portable SQL; Postgres implementation in Phase 4 or 5 when a multi-user case exists |
| Vectors | Not now. If Tier 2 fails, add `sqlite-vec` locally and `pgvector` in production, inside the same database |
| Interchange | Export Graphify compatible `graph.json` so Graphify's tools keep working |
| Agent interface | MCP server (official Python SDK), read only tools |
| Eval runner | Claude Code headless (`claude -p --output-format stream-json`) |
| Runtime edges (Phase 5) | OpenTelemetry traces (Online Boutique is already instrumented) |
| CI | GitHub Actions: lint, types, tests, ground truth validation |

Design commitments that follow from the decision:

- **Content addressed facts.** Per-file facts are keyed by content hash. A branch or commit is a manifest of path to hash. Identical files across branches are stored once, so many branches cost little extra memory, and only changed files are re-extracted.
- **Provenance trail.** Every edge records extractor name and version, commit, file, line, and confidence. Any edge can be explained by pointing to the code that produced it.
- **Confidence ladder.** `OBSERVED` (runtime trace) > `RESOLVED` (SCIP or LSP) > `EXTRACTED` (read from source) > `INFERRED` (name match). Tools report the label so agents know when to verify with a file read.

## Risks of the decision

- Graphify's `graph.json` schema may change between versions. Mitigation: pin the Graphify version per eval run and test our reader against a fixture.
- SCIP indexers need a working build per language. Mitigation: start with one language (Go, since 4 of the 11 services are Go) and fall back to language servers.
- Portable SQL can hide Postgres specific wins. Acceptable until a real multi-user workload exists.

## Evidence and kill criteria

Covered by `PLAN.md` section 10. A component that does not improve at least one eval tier without hurting another is removed.

## Verified vs assumed

- Verified: Graphify build time, edge counts, and missing cross-service edges (commands in `notes/graphify_findings.md`); Claude CLI flags `--setting-sources`, `--strict-mcp-config`, `--max-budget-usd`, `--output-format stream-json` (from `claude --help`, version 2.1.295).
- Assumed: SQLite recursive CTE performance is enough at 100k files (to benchmark in Phase 2); SCIP indexers work on Online Boutique services (to test in Phase 3).
