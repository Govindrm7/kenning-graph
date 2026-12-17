# 0005: Direction after eval v2 calibration

Date: 2026-12-16   Status: proposed (owner to decide)

## Problem

Calibration (`notes/calibration_v2.md`) shows a frontier agent with grep scoring about 0.93 on OpenTelemetry Demo and about 0.89 on Grafana (3.7M lines, 47 teams). That meets decision 0004's kill criterion: the agent does not get lost at this scale for find and trace questions. Building cross-service extractors to raise accuracy on questions the baseline already answers would not show a gain.

## What the data does show

- Failures cluster in **ownership** (CODEOWNERS last match resolution) and **freshness** (deleted or moved code that leaves traces).
- **Change localization** was easy only because the tasks were renames; semantic changes are untested.
- **Efficiency** (tokens, tool calls, time per correct answer) is unmeasured at scale and is where Graphify looked worse on Online Boutique.
- Smaller models are untested; tools may matter much more for them.

## Options

| | A: Coordination and freshness (recommended) | B: Efficiency at scale | C: Smaller models | D: Continue the original Phase 2 (extractors) |
|---|---|---|---|---|
| Targets a measured weakness | Yes (the 9 failures cluster here) | Partly | Unknown until measured | No (baseline already high on Tier 4) |
| Matches the big picture (section 15) | "Coordinate" and freshness steps | Supports every step | Broadens the audience | "Understand impact" step |
| Build cost | 3 to 5 days: `owners()` and `freshness()` tools, 20 harder questions | 1 day: run Arm 1 vs Arm 2 at 3 repeats on v2 | Half a day: Haiku or local Qwen runs | 4 to 6 days |
| Story for the article | "Big repos are not where agents fail; coordination is" | "Graphs cost tokens; do they ever pay back?" | "Tools matter for small models" | Weak without a gap |

## Recommendation

Do **A**, with **B** and **C** as cheap measurements that frame it:

1. **B first (1 day, uses the subscription).** Freeze v2 as is and run Arm 1 vs Arm 2 (Graphify) at 3 repeats on both suites. It gives the Graphify at scale result and per arm efficiency numbers, both strong article material.
2. **C in parallel (half a day).** The same v2 questions on Haiku, Arm 1 vs Arm 2. If the baseline drops well below 0.7 for a small model and the graph closes the gap, that is the clearest value story for tools.
3. **A next (3 to 5 days).** Build Kenning's `owners(path)` (exact CODEOWNERS resolution with the deciding rule) and `freshness()` (what changed or was deleted since a commit, including leftovers in generated files) as MCP tools. Write about 20 harder questions in ownership, freshness and semantic change localization, calibrate them, and test Arm 3.
4. The gRPC and Kafka extractors (original Phase 2) wait until a measured question needs them.

## Evidence and kill criteria

- A succeeds if Arm 3 beats Arm 1 by at least 0.2 on the new ownership, freshness and semantic change questions, with no tier worse.
- If B shows Graphify costing more tokens at equal accuracy on both suites, that is a publishable negative result and a design constraint for Kenning: every tool must earn its tokens.
- If C shows small models also near the ceiling, the "tools help agents" premise is weak across the board, and the project becomes an evaluation study rather than a tool.

## Verified vs assumed

- Verified: calibration scores and failure clusters (`notes/calibration_v2.md`), Tier 6 F1 values, run health.
- Assumed: that ownership and freshness questions stay hard for the baseline when there are more of them (only 4 such failures so far); that Haiku scores lower than Sonnet on v2.
