---
name: eval-questions
description: Author, review, run, and grade the Phase 0 eval questions for this project (eval/questions.yaml and eval/results). Use this whenever the user wants to add or fix an eval question, write ground truth, check whether a question is fair, grade an arm's answer, summarize results by tier, or compare arms, and whenever someone proposes a feature and you need to know which questions it should move.
---

# Eval questions

Questions live per target in `eval/targets/<suite>/questions.yaml` (suites: `uv run kenning suites`). The eval decides whether this project continues, so its credibility matters more than its size. A small set of questions with exact, verifiable ground truth beats a large set of vague ones.

## Question schema

Each entry in `eval/questions.yaml`:

```yaml
- id: T4-03                 # tier and number, never reused
  tier: 4                   # 1 lookup, 2 semantic, 3 multi-hop, 4 cross-service,
                            # 5 ownership, 6 change localization, 7 stale index
  question: "..."           # what a developer would actually type
  ground_truth:
    summary: "..."          # the answer in one or two sentences
    must_mention:           # items a correct answer has to contain
      - src/checkoutservice/main.go:PlaceOrder
    nice_to_mention: []     # earns nothing extra, but shows depth
    must_not_claim: []      # common wrong answers; claiming one makes it wrong
    expected_files: []      # tier 6: the exact set of files a correct change touches
  graph_commit: null        # tier 7: older commit the arm's graph is built at
  why_hard: "..."           # which agent failure this tests
  verified_by: "..."        # command or file read that confirmed the ground truth
  revised: []               # dated notes if ground truth ever changes
```

## Writing a good question

- **Real wording.** Write it the way a developer would ask in a terminal, not the way the answer is structured in code. "Where does the frontend talk to the AI assistant?" not "Find chatBotHandler."
- **Answerable from the repo alone** at the pinned commit. No questions about runtime behavior that the code does not determine.
- **Verify before you write it down.** Grep or read the files, and record how in `verified_by`. Ground truth from memory is how evals get poisoned.
- **Specific must_mention items.** A file path plus a symbol, or a service name. Avoid items that any answer would contain by chance.
- **Include traps on purpose.** Duplicate symbols across services (two `money` packages), generated code that looks like the implementation (`genproto/`), commented out code that looks live. Put the trap answer in `must_not_claim`.
- **Balance tiers.** Do not let Tier 4 grow faster than the others; we need the other tiers to detect regressions.

## Grading

Tier 6 answers are scored automatically by file set F1 against `expected_files` (only paths that exist in the target count): F1 at least 0.9 is correct, at least 0.5 partial. Rubric since decision 0004: the right file and line inside the right function counts as naming the function.

Grade each answer against ground truth only, never against another arm's answer.

| Grade | Rule |
|---|---|
| correct | Every `must_mention` item present, nothing from `must_not_claim` |
| partial | At least half of `must_mention`, nothing from `must_not_claim` |
| wrong | Less than half, or any `must_not_claim` item asserted as true |

Blind handoff to grader agents: `uv run kenning blind-export <run_id> --out <dir> --chunks 3` writes arm free chunks with tool names redacted (answers that say `graphify` or `kenning-tools` would reveal the arm); give each chunk to a separate grader; then `uv run kenning blind-import <run_id> <dir>/grades_*.yaml`, which refuses unknown grades and missing entries.

After a run: `uv run kenning review <run_id>` writes a blind sheet (`eval/results/<run_id>.review.yaml`) with automatic checks and suggestions; fill in `final_grade`, then `uv run kenning report <run_id>`. Regenerating the sheet keeps grades already filled in.

Record per question: grade, tokens in and out, wall clock seconds, tool call count, and a one line reason for any grade other than correct. Grade blind to the arm when possible (strip arm names before grading).

## Running arms

Commands (see AGENTS.md): `uv run kenning validate`, then `uv run kenning run --dry-run` to see the plan and the maximum spend, then, only with the owner's approval, `uv run kenning run --confirm-spend`. An interrupted run resumes with `--run-id <same id>`; finished runs are skipped and failed ones retried.

How isolation is enforced (`src/kenning/evaluation/workspace.py`): a fresh workspace per run, outside the repo, extracted from the pinned commit; preflight refuses ancestor CLAUDE.md files and any Graphify trace in Arm 1. The `claude` call uses `--setting-sources project`, `--strict-mcp-config`, `--disable-slash-commands`, a read only tool allowlist, and a per run budget.

- Arm 1: Claude Code with grep and LSP only. No Graphify skill, MCP server, or `graphify-out/` folder in the workspace.
- Arm 2: Arm 1 plus Graphify installed with `graphify install --project` in that workspace only (soft mode, not strict).
- Arm 3: Arm 2 plus our extractors and precision layer.
- Same model, same prompt, same target commit for every arm. Run each question at least 3 times per arm, because single runs are noisy; report the mean and the spread.
- Ask the owner before launching runs, because they use paid model time.

## Reporting

Summarize by tier, never only as one overall score, since gains on Tier 4 can hide losses on Tier 1. Use this table:

```markdown
| Tier | Arm 1 correct | Arm 2 correct | Arm 3 correct | Arm 2 vs 1 tokens | Notes |
```

Call out every question where a later arm did worse than an earlier one.
