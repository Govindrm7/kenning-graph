# Medium article outline (draft, fill in as milestones finish)

Same structure as the LedgerMind article (`LedgerMind_Medium_Article_v2`): plain English first, technical depth after, honest failures, FAQ, cost, stack. Final deliverables like LedgerMind: `Kenning_Medium_Article.docx` and `.html` with figures.

## The story the data actually tells (updated 2026-12-17)

The original pitch was "agents get lost in big repos, so give them a code graph". The measurements say something more interesting:

1. A frontier agent with plain grep answered find, trace and impact questions correctly at 0.89 to 0.95, even on a 3.7 million line, 47 team repo.
2. Adding a popular code graph (Graphify) made it slightly worse overall and cost about a third more tokens per correct answer, across 348 runs on two repos.
3. A smaller, ten times cheaper model (Haiku) with grep was as accurate.
4. The one place a tool clearly helped: team ownership, where exact CODEOWNERS rules beat grep by about 0.2, at lower cost.
5. A tool can also hurt: when it gave agents a confident verdict, they stopped reading code and missed details (removed code questions dropped from 0.96 to 0.79).
6. Ten times, my own answer keys were wrong or asked for more than the question, and the agents under test were right; blind graders caught it (one more is pending a decision).

## Working titles

- I Gave AI Agents a Code Graph for a 3.7M Line Repo. Plain Grep Won.
- I Tested Whether Code Graphs Help AI Agents in Big Codebases. Plain Grep Kept Winning.
- What Actually Helps an AI Agent Find the Right Code in a Million Line Repo?
- Kenning Graph: Teaching AI Agents How Services Really Connect

## Sections and the facts already collected

1. **The short version.** Three or four sentences: the question, the surprise (baseline at the ceiling), what Kenning adds, the headline numbers.
2. **Why I built this.** AI agents get lost in big codebases with many teams, branches and services. How do big companies handle it? (`notes/industry_landscape.md`)
3. **A few terms, in plain English.** Code graph, edge, grep, LSP, gRPC, Kafka, feature flag, CODEOWNERS, localization, stale index.
4. **The idea.** Find, understand impact, coordinate, change, verify (`PLAN.md` section 15). Measure before building.
5. **Under the hood: an eval you can trust.** Isolated workspaces outside the repo, exactly four tools per agent, isolation checked in every session's init event, blind graders, ground truth verified against code, pinned commits. 120 run Phase 0 with 0 errors and 0 isolation leaks.
6. **The plot twist.** On Online Boutique the baseline scored 0.87 to 1.00 per tier. Graphify added 17% to 46% more tokens with no measurable accuracy gain.
7. **Putting it against Graphify.** 0 network level cross-service edges on two repos; 46% of inferred edges wrong on Online Boutique, all from one cause in `go_dispatch.py` (and the upstream issue draft).
8. **Trying to break it.** Harder suites: OpenTelemetry Demo (8 languages, Kafka, flags; baseline still about 0.93) and Grafana (3.7M lines, 47 teams; result pending).
9. **Where it still fails.** To fill after M2 and M3.
10. **Three times my results tried to flatter me** (strong section, already rich):
    - My own answer key was wrong (T2-02 frontend card check); blind graders caught it.
    - My stats tool counted .NET lock files as cross-service calls (80 edges became 6).
    - My scorer ignored files at the repo root, marking correct answers partial.
    - Graphify's saved graph quietly pointed agents back at my own repo (`.graphify_root` leak).
    - The `.gitignore` rule hid new question files from git.
11. **What was hard.** Isolation (CLAUDE.md in parent folders, host tools), writing ground truth that is complete for change localization, scale (438 MB graph, 2.3 s per lookup).
12. **Questions you might be asking.** Why not a vector database? Why build on Graphify? Why Claude Sonnet? Why not just use LSP? Is it reproducible? How much did it cost?
13. **What it cost.** Phase 0: about $5.80 estimated on a subscription; fill in totals.
14. **The tech stack.** Python 3.12, uv, ruff, mypy, pytest, Graphify, tree-sitter, SQLite, Claude Code headless, GitHub Actions.

## Figures to make

- Score by tier, Arm 1 vs Arm 2, per repo (bar chart)
- Tokens per correct answer (bar chart)
- The 354 wrong edges: diagram of vendored genproto copies linked by name
- The five step capability map (find, understand, coordinate, change, verify)
