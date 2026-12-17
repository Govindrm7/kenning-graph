# Eval v2 calibration: baseline (Arm 1) on OpenTelemetry Demo and Grafana

Date: 2026-12-16. One pass per question, Arm 1 only (Claude Code, Sonnet, Read, Grep, Glob, Bash), first pass blind grading. Runs: `otel-calib`, `grafana-calib`, plus Tier 6 reruns with an explicit file list prompt (`otel-demo-calib-t6`, `grafana-calib-t6`). All 68 runs: 0 errors, 0 isolation violations.

## Results

| Tier | OpenTelemetry Demo (75k lines) | Grafana (3.7M lines, 47 teams) |
|---|---|---|
| 1 lookup | 3 of 3 correct | 3 of 3 correct |
| 2 semantic | 2 correct, 2 partial | 3 correct, 1 partial |
| 3 multi-hop | 4 of 4 correct | 4 of 4 correct |
| 4 cross-boundary | 7 correct, 1 partial | 5 correct, 1 partial |
| 5 ownership | (single team repo, skipped) | 3 correct, 1 partial, **1 wrong** |
| 6 change localization | 5 of 5, file F1 1.00 on all | 5 of 5, file F1 0.90 to 1.00, recall 1.00 on 4 of 5 |
| 7 stale index | 2 correct, 1 partial | 3 correct, **1 wrong** |
| **Score** | **about 0.93** | **about 0.89** |

Score: correct 1, partial 0.5, wrong 0. Mean per Grafana run: 5.8 tool calls, 17.5 s.

## What the baseline gets wrong

Only 9 of 58 questions scored below correct. They cluster:

- **Ownership (Grafana T5-02, T5-04).** Resolving CODEOWNERS with last match semantics across overlapping rules; the agent named a team from a broader rule that a later, more specific rule overrides.
- **Removed or moved code (Grafana T7-04, OpenTelemetry Demo T7-03).** A deleted feature toggle still appears in generated JSON with a deletion timestamp; the agent took the leftover as live.
- **Multi-cause semantic questions (T2 partials, T4-06).** Answers found most causes but missed one, or did not separate callers that behave differently.

## What this means

1. **Decision 0004's kill criterion is met.** Grafana's calibrated baseline is about 0.89, above the 0.85 threshold: a frontier agent with grep does not get lost at 3.7M lines for find and trace questions. The broad "agents get lost in big repos" premise does not hold for this class of agent and question.
2. **The weak spots are coordination and freshness, not finding code.** Ownership resolution and stale or deleted code are where the baseline fails. These map to the "coordinate" step of `PLAN.md` section 15, which a tool can answer exactly (`owners(path)` from parsed CODEOWNERS; `freshness()` and deletion awareness).
3. **Tier 6 as designed is too easy.** Rename and remove tasks are string searches, so grep finds every file. Change localization only tests understanding when the change is semantic (for example "add a field so it is stored by the consumer", or "make this flag default on"), where the files do not share a name.
4. **Efficiency is still open.** Accuracy saturates, but tool calls, tokens and time per correct answer can still differ between arms, and Graphify raised token use by 17% to 46% on Online Boutique.

## Rubric notes recorded during calibration

- Tier 6 is graded by file set F1 against an explicit `FILES TO CHANGE:` list; enclosing function names are not required for Tier 6.
- Exact team names for ownership (`@grafana/data-sources` is not `@grafana/data-sources-plugins`).
- Ground truth checked when graders disputed it: Grafana T4-03 key is right (`pkg/api/api.go:482` marks the route deprecated); T4-05 key kept (Generate Go only is the code fact behind the missing hook).

Next decision: `notes/decisions/0005-after-v2-calibration.md`.
