# AGENTS.md

Instructions for any coding agent working in this repo (Claude Code, GitHub Copilot, Codex, Cursor). Humans should read it too: it is the short version of how we work. `CLAUDE.md` imports this file, so there is one source of truth.

## What this project is

A research project that asks one question: does a code graph with **cross-service edges** and **verified edge precision** help coding agents answer questions about large, multi-service codebases better than the free baseline (grep plus LSP)?

We build on [Graphify](https://github.com/Graphify-Labs/graphify). We read and extend its `graph.json`; we do not fork or rebuild it. Our work is the layer Graphify lacks: boundary extractors (gRPC, HTTP routes, env vars, flags), a precision layer (LSP/SCIP confirmed edges), and an eval that proves or disproves the value of each.

**North star** (`PLAN.md` section 15): help an agent in a big, multi-team, multi-branch codebase find the right code, understand what a change affects across services and teams, and make and verify the change. Today's eval measures the first two on a frozen snapshot; branches, churn and executed edits come next.

`PLAN.md` is the full plan. Read sections 6, 7 and 10 before proposing any new work.

## Current phase: Phase 0 done, rethink point (see decision 0003)

Phase 0 results exist (`notes/phase0_results.md`): the baseline is at the ceiling on Online Boutique, so the eval needs a harder target before Phase 2 can be measured. Do not build Phase 2 code until the owner decides on `notes/decisions/0003-phase0-pivot.md`. The kill rules in `PLAN.md` section 10 only work if the baseline is measured first, and code written before the baseline tends to bias the eval toward itself.

## How to think before you build

We want the perspective of a senior engineer who has to defend the decision later, not a generic checklist. Before writing code or a design, work through these in order:

1. **Tie it to a question.** Which tier and question in `eval/questions.yaml` does this change help? If none, say so plainly; it may still be worth doing, but the owner should decide.
2. **Beat the strongest alternative, not a strawman.** Name what already solves this (grep, LSP, Graphify's own `affected` / `callers` / `query`, Glean, SCIP) and show, with a file path or a number, why it is not enough.
3. **Name the failure mode you are fixing.** Wrong edge, missing edge, stale edge, context flood, cost, or latency. A change that fixes none of these is probably not on our critical path.
4. **Prefer the smallest change that produces a measurement.** A 50 line script that answers "is this worth it?" beats a 500 line framework that assumes it is.
5. **Make it falsifiable.** Every proposal states the result that would prove it wrong.
6. **Precision beats recall for edges.** A wrong edge costs more than a missing one: an agent that trusts the graph stops grepping, so a false edge sends it confidently in the wrong direction. Every edge we add carries provenance and a confidence tag.
7. **Separate verified from assumed.** When you report, mark what you ran or read versus what you believe. "I checked `src/checkoutservice/main.go:230`" is worth more than "checkout probably does X."

For larger decisions use the `design-review` skill; it walks this process and produces a written review.

## Commands

| Task | Command |
|---|---|
| Install everything | `uv sync` |
| Tests | `uv run pytest` |
| Lint and format | `uv run ruff check . && uv run ruff format --check .` |
| Type check | `uv run mypy src tests` |
| List eval suites (targets) | `uv run kenning suites` |
| Fetch a suite's target at its pinned commit | `uv run kenning --suite <suite> fetch` |
| Build its Graphify graph (offline, code only) | `uv run kenning --suite <suite> build-graph` (add `--commit <sha>` for a Tier 7 stale graph) |
| Validate questions against the target | `uv run kenning --suite <suite> validate` |
| Graph statistics | `uv run kenning stats <target>/graphify-out/graph.json` |
| Plan an eval run (free) | `uv run kenning --suite <suite> run --dry-run` |
| Run the eval (uses the owner's subscription; owner approval) | `uv run kenning --suite <suite> run --confirm-spend` |
| Blind review sheet, then report | `uv run kenning review <run_id>` then `uv run kenning report <run_id>` |
| Agent tools (run inside a repo checkout) | `kenning-tools owners <path>...`, `kenning-tools usages <name>`, `kenning-tools rpc <query>` |
| Run on a local model (Ollama) | `uv run kenning --suite <suite> run --backend ollama --model qwen3:8b --confirm-spend` |

Suites live in `eval/targets/<suite>/questions.yaml`; `--suite` defaults to `online-boutique`.

Run tests, lint and type check before saying a change is done. If you could not run them, say which ones and why. Never pass `--confirm-spend` without the owner's approval in the conversation.

## Repo map

```
AGENTS.md              this file
CLAUDE.md              imports AGENTS.md for Claude Code
PLAN.md                the plan, phases, kill rules, progress log
.claude/skills/        reusable skills (see below)
.github/workflows/     CI: lint, types, ground truth validation, tests
src/kenning/
  cli.py               the `kenning` command
  graph_stats.py       Graphify graph summary
  ownership.py         CODEOWNERS resolution with explanations and ambiguity flags
  agent_tools.py       `kenning-tools` (owners, usages): what Arm 3 agents can call
  paths.py             repo locations; eval workspaces live OUTSIDE the repo
  targets.py           fetch targets, build Graphify graphs (also at older commits)
  evaluation/          questions, workspaces, runner, grading, report
  extractors/grpc.py   gRPC boundary extractor (proto services, servers, call sites)
  precision/           Phase 3 SCIP/LSP resolver (empty until Phase 2 is done)
tests/                 pytest suite; a fake `claude` lets runs be tested for free
eval/
  targets/<suite>/     questions.yaml per target, ground truth written before any run
  results/             per run: .jsonl records, .meta.json, .review.yaml, .report.md
scripts/               setup_target.sh (wraps kenning fetch)
notes/                 findings and decisions, with dates and commands
targets/               third party eval targets (git ignored, read only)
```

## Code standards

Python 3.11 or newer, type hints on every function, `ruff` and `mypy` clean. The `production-code` skill has the full checklist; the rules below are the ones that matter most for this project.

### Reliable

- **Deterministic output.** Sort nodes, edges and keys before writing, so two runs on the same commit produce byte identical files and diffs stay reviewable.
- **Idempotent extractors.** Running an extractor twice must not duplicate edges.
- **Pure core, IO at the edges.** Extraction logic takes text and returns facts; reading files and writing JSON happen in a thin outer layer. This keeps tests fast and fixtures small.
- **Fail loudly with location.** Malformed input raises an error that names the file and line. Never drop input silently; if you skip something on purpose, count it and report the count.
- **Tests use real snippets.** Fixtures are small excerpts copied from the target repo with a comment naming the source file and commit.

### Secure

We parse untrusted repositories. Treat every target file as hostile input.

- Never execute, import, or build code from `targets/`. Parse it as text or with tree-sitter only.
- No `eval`, `exec`, `pickle` on untrusted data, or `shell=True`. Use `subprocess.run([...], timeout=..., check=True)` with an argument list.
- Load YAML with `yaml.safe_load` only.
- Resolve every path and confirm it stays inside the repo root before reading it (symlinks in a target can point anywhere).
- Extractors make no network calls.
- **Record env var and secret names, never values.** The env var extractor stores `PAYMENT_SERVICE_ADDR`, not what it is set to. Never log the contents of `.env` files or Kubernetes secrets.
- MCP tools we expose are read only by default, validate every argument, and cap output size.

### Scalable

Online Boutique has about 200 code files. Design as if the target has 100,000.

- Stream files; do not hold the whole repo in memory.
- Key per-file facts by content hash, so incremental updates touch only changed files (the same idea as Graphify's `--update`).
- No algorithm that is quadratic in the number of nodes. Build an index (by name, by file) and look up.
- Traversals take explicit depth and token budgets, with defaults, and report when they hit the cap rather than truncating silently.

### Graph schema contract

- Everything we write must load as a valid Graphify `graph.json`. Add fields; never rename or remove Graphify's.
- Confidence tags: `EXTRACTED` (read directly from source, Graphify), `INFERRED` (name matching, Graphify), `RESOLVED` (confirmed by LSP/SCIP, ours), `OBSERVED` (seen in a runtime trace, ours).
- Every edge we add has `_origin: "kenning:<extractor_name>"`, `source_file`, and `source_location`, so any edge can be traced to the line that produced it.

## Eval discipline

The eval is the product until Phase 0 is done. Protect it.

- Ground truth is written **before** any arm runs. If ground truth turns out wrong after a run, fix it in a new commit with a `revised` note on that question; never quietly edit it to match an arm's answer.
- **Arm isolation.** Arm 1 (baseline) must not see Graphify: no global `graphify install`, no Graphify MCP server, no `graphify-out/` in the workspace. Install Graphify for Arm 2 with `graphify install --project` inside the Arm 2 workspace only.
- Every result file records: model ID, target repo commit, Graphify version, date, arm, and the exact prompt.
- Report regressions as prominently as gains. A tier that got worse is a finding, not a footnote.

## Boundaries

- **Git:** the owner runs every git command. Do not commit, push, merge, tag, or open pull requests, even when it seems convenient. The owner's GitHub account was once flagged and blocked for days after many commits landed within a minute, so the owner decides when commits happen, usually at the end of a step or phase. Read only commands (`git status`, `git diff`, `git log`) are fine. When work is ready, list the files changed and suggest one commit message. Never add AI attribution (no `Co-Authored-By`, no "Generated with") to commits, PRs, or files.
- Do not modify anything under `targets/`. It is third party code at a pinned commit.
- Do not install global tools, change `~/.claude`, or run `graphify install` without the `--project` flag unless the owner asks.
- Do not open issues or PRs on Graphify or any upstream repo. Draft the text in `notes/` for the owner to send.
- Ask before running anything that costs money (paid API calls, many headless agent runs).

## Writing style

Applies to docs, comments, commit messages, and notes.

- Do not use em dashes or dashes as punctuation. Use commas, colons, periods, or parentheses. (Hyphens inside words, CLI flags and file names are fine.)
- Prefer numbers to adjectives: "354 of 769 INFERRED edges" rather than "many edges."
- Short sentences, plain words, no marketing tone.
- Findings in `notes/` include the date and the command that produced them, so they can be reproduced.

## Skills in this repo

Skills live in `.claude/skills/<name>/SKILL.md` and load when their description matches the task.

| Skill | Use it when |
|---|---|
| `design-review` | Planning a phase, choosing between approaches, evaluating an idea, writing an ADR |
| `production-code` | Writing or reviewing any Python module, extractor, script, or the MCP server |
| `agent-instructions` | Writing or editing AGENTS.md, a SKILL.md, a custom agent, an MCP tool description, or any prompt |
| `eval-questions` | Adding, reviewing, or grading eval questions and results |
