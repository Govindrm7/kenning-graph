# 0004: Eval v2, testing big team conditions

Date: 2026-12-16   Status: accepted in direction by owner (option A of decision 0003); details below to confirm

## Problem

Phase 0 tested one small repo, one frozen snapshot, and read only questions. The owner's target scenario is different: many teams, many branches, code changing every hour, and an agent (or Copilot) that has to find the exact lines to change and then change them. Phase 0 measured none of these, which is part of why the baseline hit the ceiling.

## What makes this hard in practice

| Condition | Why it hurts an agent | How v2 tests it |
|---|---|---|
| Scale | Grep returns hundreds of hits; reading them costs context | Grafana: about 17,800 hand-written code files, 3.7M lines |
| Hidden links | Calls go through queues, flags, config, HTTP strings, not imports | OpenTelemetry Demo: gRPC, HTTP, Kafka, flagd feature flags across 8 languages |
| Many teams | A change crosses ownership lines; the agent must know who is affected | Grafana CODEOWNERS: 47 teams, 1,517 rules |
| Constant change | An index built yesterday points to lines that moved today | Grafana: 423 commits in one week; questions asked at a newer commit than the graph |
| Making changes | Finding every site to edit is harder than answering "where is X" | Change localization tasks graded by exact file sets |

## Targets

1. **OpenTelemetry Demo** (`open-telemetry/opentelemetry-demo`, pinned commit): polyglot services with hidden links. Graphify finds 0 network level cross-service edges here too (6 edges into a shared Python library, 217 through lock files and generated code).
2. **Grafana** (`grafana/grafana`, pinned commit): large multi-team monorepo with feature toggles (436 in `pkg/services/featuremgmt/registry.go`) and a Go API consumed by a TypeScript frontend.
3. Online Boutique stays as a small control.

## Question tiers in v2

Tiers 1 to 4 keep their meaning. New tiers:

- **Tier 5, ownership and coordination.** "Which teams must review a change to X, and which other teams' code consumes it?" Ground truth from CODEOWNERS plus verified call sites.
- **Tier 6, change localization.** "List every file that must change to do Y" (rename a feature toggle, add a field to an API response, change a Kafka message). Graded automatically as precision and recall of the file set against a verified list. This is the "go to the right line and change it" skill, measured without needing every language's build toolchain.
- **Tier 7, stale index.** The workspace is at commit B; the graph was built at an older commit A, chosen so the asked about code changed between A and B. Tests whether a stale graph misleads the agent, and later whether incremental updates fix it.

Executed edits checked by tests (SWE-bench style) are a later option, once localization shows a gap; they need Go, Node and other toolchains installed.

## Calibration before freezing

Draft about 60 candidates across the two targets. Run Arm 1 once on each. Keep questions where Arm 1 scores below about 0.7, plus about 20% easy controls so regressions still show. Freeze ground truth before any Arm 2 run.

## Metrics

Accuracy per tier, plus tokens, tool calls and seconds **per correct answer**, plus file set F1 for Tier 6. Rubric change from Phase 0: the right file and line inside the right function counts as naming the function.

## Harness changes needed

- Multiple targets: `eval/targets/<name>/questions.yaml`, each with its own pinned commit and graph.
- Tier 6 grading: `expected_files` per question, automatic precision, recall, F1.
- Tier 7: a question may set `graph_commit`, so the arm gets a graph built at that older commit while the workspace is at the pinned one. The preflight check becomes "graph commit equals the question's declared graph commit".
- Workspaces for Grafana are large (about 26,000 tracked files), so extraction time per run is measured and the per run timeout raised if needed.

## Evidence and kill criteria

- If calibrated hard questions on Grafana still leave Arm 1 above 0.85, frontier agents do not get lost at this scale, and the project pivots to efficiency (same answers, fewer tokens) or to smaller models.
- If Arm 1 drops below 0.7 and Arm 2 does not close the gap, Phase 2 (boundary extractors) has a measurable target.

## Verified vs assumed

- Verified: target sizes, Grafana team count and commit rate (GitHub API and clone), OpenTelemetry Demo hidden link types (source), Graphify's cross-service edge counts on the OpenTelemetry Demo (`kenning stats`, after fixing lock file detection).
- Assumed: that these tiers lower the baseline (calibration will show); Graphify build feasibility on Grafana (being measured).
