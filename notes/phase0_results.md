# Phase 0 results: Online Boutique, Arm 1 vs Arm 2

Date: 2026-12-16. Run `phase0`: 20 questions x 2 arms x 3 repeats = 120 runs, model `claude-sonnet-5-5`, Claude Code 2.1.295, Graphify 0.9.130, target `bf5eb823`. Raw records: `eval/results/phase0.jsonl`; grades: `eval/results/phase0.review.yaml`; table: `eval/results/phase0.report.md`.

Reproduce: `uv run kenning run --repeats 3 --budget 2 --run-id phase0 --confirm-spend`, then `kenning review phase0`, fill grades, `kenning report phase0`.

## Run health

- 120 of 120 runs finished, 0 errors, 0 isolation violations (every session saw exactly Read, Grep, Glob, Bash; no MCP servers; no Graphify in Arm 1).
- About 23 minutes of agent time, about $5.80 estimated (covered by the subscription).
- All 60 Arm 2 runs used Graphify commands.

## Grading

First pass by four blind grader agents (30 entries each, no arm information), owner spot check pending. One ground truth error was found and fixed openly: T2-02 wrongly said the frontend does not validate card numbers (`src/frontend/validator/validator.go:49` does). All 6 T2-02 answers, both arms, had it right, and all 6 were regraded. The revision is recorded in `eval/questions.yaml`.

## Results

| Tier | Arm 1 score | Arm 2 score | Arm 1 tokens | Arm 2 tokens | Token change |
|---|---|---|---|---|---|
| 1 lookup | 1.00 | 1.00 | 24,200 | 28,308 | +17% |
| 2 semantic | 0.87 | 0.93 | 31,824 | 41,617 | +31% |
| 3 multi-hop | 1.00 | 1.00 | 31,667 | 40,744 | +29% |
| 4 cross-service | 0.90 | 0.93 | 36,777 | 53,602 | +46% |

Score: correct 1, partial 0.5, wrong 0; 15 runs per cell.

Of the 8 answers not graded correct, 7 gave the right file and line but did not name the function, which the strict symbol rule counts as missing (T2-01 `getAd`, T4-02 `chargeCard`; 5 in Arm 1, 2 in Arm 2). One was a real slip: an Arm 2 answer to T4-01 claimed the loadgenerator breaks, then contradicted itself.

## What this means

1. **The baseline is at the ceiling on this repo.** Claude Code with grep answered essentially every question correctly, including all cross-service questions, in 2 to 4 tool calls and about 10 to 15 seconds. Online Boutique (about 200 code files) is too small and too regular to show agents getting lost.
2. **Graphify did not help here, and it cost more.** Score differences are at most one answer in 15 per tier, which is noise. Arm 2 used 17% to 46% more tokens, the most on cross-service questions, where its graph has no real cross-service edges and many false ones.
3. **The eval, not the idea, is the bottleneck.** With the baseline near 1.0, no Phase 2 extractor can show the 0.2 Tier 4 gain the kill rule asks for. This is the "stop and rethink" point in `PLAN.md` section 10.
4. **Efficiency is now a first class metric.** When accuracy saturates, the useful question becomes cost: can a graph give the same answers with fewer tokens and tool calls? Graphify currently moves that the wrong way.

## Caveats

- One repo, one model, 3 repeats. Differences of one answer per tier are not significant.
- Grades are a first pass; the owner spot check may move a few entries.
- Arm 1 had no LSP (deferred), which would only make the baseline stronger.

Proposed next steps are in `notes/decisions/0003-phase0-pivot.md`.
