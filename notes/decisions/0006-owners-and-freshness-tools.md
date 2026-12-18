# 0006: `owners` and `freshness` tools (step A of decision 0005)

Date: 2026-12-16   Status: accepted by owner; first version built (see Build status)

## Problem

Calibration failures cluster in two places (`notes/calibration_v2.md`):

- **Ownership.** The agent resolved CODEOWNERS by hand and picked a team from a broader rule that a later rule overrides (Grafana T5-04), or named a team that does not exist in CODEOWNERS (the trap in T5-02).
- **Freshness.** The agent took leftovers of deleted code as live: a removed toggle that survives only in generated JSON with a deletion timestamp (Grafana T7-04), and a value that changed between commits (OpenTelemetry Demo T7-03).

Both have exact answers that a tool can compute. Grep cannot.

## Tool 1: `owners(path | symbol)`

- Input: a repo path, a list of paths, or a symbol (resolved to its files through the graph).
- Output per path: owning teams, the deciding CODEOWNERS line, the earlier rules it overrides, and an ambiguity note when GitHub's documented reading and a plain gitignore reading disagree.
- Built on `src/kenning/ownership.py` (done, 16 tests). Checked against an independent resolver on all 26,090 tracked Grafana files: 26,070 agree; the 20 that differ all come from one trailing wildcard rule (`/devenv/docker/blocks/elastic*`) and are flagged as ambiguous.
- Grouping mode for change planning: `owners(change_scope)` returns files grouped by team, the Rosie pattern from `notes/industry_landscape.md`.

## Tool 2: `freshness(since=<commit or date>, about=<path | symbol | name>)`

- Reports which commit the index reflects, what changed since (added, deleted, renamed, moved), and for a name: whether it is still **live** (defined and referenced in hand-written code) or only **residual** (it appears only in generated files, changelogs, CSV histories, or deletion markers such as `deletionTimestamp`).
- Inputs: `git diff --name-status` between the graph commit and HEAD; Graphify's graph at the graph commit; a small classifier for residual locations (generated file markers, known history files).
- This directly answers the stale index questions and protects the agent from a stale graph, which is the main risk of any index.

## Measurement plan

1. Write about 20 new questions: ownership with overlapping rules and nonexistent teams, removed or renamed names with residual traces, and semantic change localization where files share no name.
2. Calibrate on Arm 1, keep those below about 0.7 plus controls, freeze.
3. Arm 3 = Arm 1 plus `owners` and `freshness` exposed as read only commands (MCP later). Compare with Arm 1 and Arm 2.

Kill criterion: Arm 3 must beat Arm 1 by at least 0.2 on the new questions with no tier worse, at similar or lower token cost.

## Risks

- GitHub's exact matching for trailing wildcards is documented only by example; the tool reports ambiguity instead of guessing.
- Residual classification can misfire on unusual generated file layouts; start with explicit markers and report "unknown" otherwise.
- The tools could add tokens without helping; the efficiency numbers from the v2 comparison set the bar.

## Build status (2026-12-16)

- `kenning-tools owners` and `kenning-tools usages` built (`src/kenning/agent_tools.py`, console script). `usages` scans the 26,090 file Grafana checkout in about 1.3 s with ripgrep (Python fallback when ripgrep is missing) and returns a LIVE, NOT IN CODE, or RESIDUAL verdict with deletion markers found on the same or nearby lines.
- Arm 3 = Arm 1 plus `kenning-tools`, delivered like Graphify's Arm 2 (a section appended to the workspace CLAUDE.md, the command allowlisted). Preflight checks that only Arm 3 has the section and that the command is on PATH.
- The `freshness(since=commit)` diff view is not built yet: workspaces carry no git history, so it needs a precomputed change list per graph commit. `usages` covers the residual code case first.

**Contamination caveat.** The tools were designed after seeing v2 calibration failures (for example Grafana T7-04, whose removed toggle is exactly what `usages` flags as RESIDUAL). Arm 3 results on the frozen v2 suites will be reported, but labeled as designed with knowledge of those failures. The fair test is the new `grafana-coord` and `otel-coord` suites, written by separate agents who were told only the failure categories, not how the tools work.
