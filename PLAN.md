# Kenning Graph: Project Plan

Name: **Kenning Graph** (a kenning names a thing by its connections; this project describes code by its edges)
Team: Govind
Status: M2 (cross-service extractors) and a local model round in progress
Last updated: December 2026

---

## 1. Where this started (our original thought process)

**The question:** How do people in big tech help AI understand huge codebases? AI coding agents get lost in large repos.

**Our first idea:** Convert the codebase into a knowledge base, then into a graph. Each part of the code becomes a node with a name and a description. Agents query the graph instead of reading raw files.

**First research step:** We used Gemini to research the problem. Its findings are summarized in section 2.

---

## 2. What the Gemini research said (we keep all of this)

### Gaps in a basic "AST + graph DB + vectors + LLM summaries" design

- **Gap A, syntax is not semantics.** Tree-sitter sees `user.save()` but cannot tell which class `user` is when it comes through an interface, inheritance, or dependency injection. The result is wrong or missing edges.
- **Gap B, stale graph.** Full rebuilds and LLM summaries on every push are too slow and expensive. Without incremental indexing, the graph drifts from the code within a day.
- **Gap C, traversal bomb.** Pulling 2-hop neighborhoods floods the LLM context with irrelevant dependencies.
- **Gap D, service boundaries.** A Python AST parser stops at the API boundary. It cannot connect a React fetch call to a Go handler.

### How big tech does it

- Compiler-backed indexing (SCIP / LSIF) for precise definitions and references.
- Hierarchical summaries: no LLM for leaf functions, LLM summaries only for modules and services.
- Two-stage retrieval: find entry nodes, then traverse a bounded path, then send only that path to the LLM.

### Operational problems at scale

- Stale graph: use git-diff-triggered incremental indexing.
- Access control (RBAC): traversal must drop nodes the user cannot see.
- Dynamic languages (Python, JS, Ruby): combine static parsing with type checkers and runtime traces.
- Cost and latency: use a query router (grep for lookups, vectors for similarity, graph for multi-hop questions).
- Non-code dependencies: feature flags, env vars, DB schemas, Terraform, CI configs belong in the graph.

### The four open problems Gemini named

1. Sub-second incremental git-diff graph indexer
2. Runtime-injected semantic graphs for dynamic languages
3. Graph-backed agentic path planning
4. Cross-repository and infrastructure ontology mapping

---

## 3. What Claude's independent review added

### Corrections to the Gemini research

- **The real debate is "index vs no index", not "vector vs graph".** Claude Code dropped vector RAG for agentic search (grep, glob, read) because it worked better. Cursor still uses semantic search and reports about 12.5% better answer accuracy with it. Neither leader bets on a graph yet.
- **Incremental indexing is largely solved.** Meta's Glean (open source) uses stacked immutable databases. Cursor uses a Merkle tree to detect changed files. Two people will not beat these teams at that.
- **Graph-backed agent navigation already exists in research.** RepoGraph and LocAgent both do it. Gains are real but modest, and graph traversal depends on a good lexical (grep/BM25) entry point. Graph helps grep; it does not replace it.
- **Precise navigation is getting free.** Claude Code has official LSP plugins for go-to-definition and find-references.
- **SCIP is not "100% precise".** It needs a working build, and dynamic languages stay lossy.

### Where our idea is strong

- Dropping LLM summaries for every node is correct.
- Mapping non-code dependencies (routes, env vars, flags, tables) and cross-service calls is the most valuable and least served part.

### Where we were lagging

- No defined target question or user.
- No evaluation. We cannot know if the graph helps without a baseline.
- Scope too big. Four open problems is a large company's roadmap.
- The free baseline (Claude Code + grep + LSP) is strong and always fresh. We must beat it.

### What an agent actually struggles with in large codebases

- Implicit links: runtime-built route strings, DI config, queue topics
- "Who calls this endpoint from another service?"
- Blast radius of a change
- Env vars and feature flags that change behavior
- Re-discovering the same structure every session

---

## 4. The combined plan (Gemini + Claude)

**Rule:** every Gemini idea gets in, but only at the phase where the eval shows it is needed.

**Order:** facts first, then graph, then vectors.

| Phase | What | Source of idea |
|---|---|---|
| 0 | Eval harness and baseline | Claude |
| 1 | Per-file facts store, incremental re-index on commit | Gemini (incremental indexer), Claude (facts store) |
| 2 | Cross-boundary stitching: routes, gRPC, env vars, tables, flags; `blast_radius` | Gemini #4, Claude wedge |
| 3 | Precision layer: LSP/SCIP edges, confidence label on every edge | Gemini Gap A, Claude labels |
| 4 | Query router, bounded traversal, optional vectors, module-level summaries only | Gemini router and two-stage retrieval |
| 5 | Runtime edges from traces, access control tags | Gemini #2 and RBAC |

Design principle: one store of small per-file facts. Grep, graph, vectors, and summaries are views on top. Agents use it through an MCP server. We do not build our own agent.

---

## 5. New input: Graphify

Repo: https://github.com/Graphify-Labs/graphify (about 159k stars, YC S26 company, Apache-2.0 / MIT)

### What Graphify already does (overlaps with our plan)

- Tree-sitter AST parsing for about 40 languages, local, no LLM for code (our Phase 1)
- `--update` re-extracts only changed files; git hook rebuilds on commit (our Phase 1)
- Every edge tagged `EXTRACTED` or `INFERRED`; path confidence = weakest hop (our Phase 3 label idea)
- MCP server with `affected` (reverse traversal / blast radius), `shortest_path`, `query_graph`, PR impact tools (our Phase 2 tool idea)
- SQL schemas, Terraform, docs, PDFs in the same graph (part of our Phase 2)
- No vector store by design
- **Cross-repo and monorepo graph is in their paid product**, not the open-source CLI

### Where Graphify is weak (our opportunities)

1. **Edge precision.** Cross-file edges are resolved through tree-sitter name matching. No LSP/SCIP confirmation. Gemini's Gap A is still open.
2. **Weak evidence for coding agents.** Most benchmarks are conversation-memory tests (LOCOMO, LongMemEval). The one code benchmark has only 6 questions.
3. **Fights grep.** Strict mode denies Read/Grep until the agent queries the graph. This goes against the agentic-search evidence. Our view: graph plus grep.
4. **No runtime edges** found in the README.
5. **Cross-service stitching** (route to client call, proto, env var, flag edges) appears to be paid-only or missing in open source. **Verify in their code before building.** (First measurement in `notes/graphify_findings.md`: zero edges between hand-written files of different services on Online Boutique.)

---

## 6. Adapted plan (current)

**We keep our plan. Graphify becomes our Phase 1 foundation, so we do not rebuild it. Our work moves to the layers it lacks.**

| Phase | Original plan | Adapted plan |
|---|---|---|
| 0 | Eval harness | Same, now with 3 test arms (see section 7) |
| 1 | Build facts store | **Use Graphify.** Read its `graph.json` and `ARCHITECTURE.md`. Do not rebuild. |
| 2 | Cross-boundary stitching | Build boundary extractors (HTTP routes, client calls, gRPC/proto, env vars, feature flags) as Graphify-compatible output. Ask maintainers first whether they accept this in open source, since it overlaps their paid product. |
| 3 | Precision layer | Use LSP/SCIP to upgrade `INFERRED` edges to a new `RESOLVED` tag. Measure how many inferred edges are wrong. |
| 4 | Router, vectors, summaries | Only if the eval shows Graphify plus grep fails on semantic questions. |
| 5 | Runtime edges, RBAC | Add an `OBSERVED` tag for edges from pytest runs or OpenTelemetry traces. RBAC later, when there are multi-team users. |

### Decision point after Phase 0

- If Graphify already beats the baseline and gaps are small: **contribute PRs to Graphify.** Merged PRs in a large repo are a strong resume and portfolio signal.
- If there is a large gap on cross-service or precision questions: **build our own layer that reads and writes `graph.json`.** That gap, with data behind it, is our "different-level problem."

---

## 7. Phase 0: eval design

**Test repo:** Google's Online Boutique (https://github.com/GoogleCloudPlatform/microservices-demo). About 11 services in Go, Python, Java, Node, and C#, connected through gRPC.

**Question tiers (start with 20, grow to 60):**

| Tier | Example | Count (start) |
|---|---|---|
| 1. Lookup | "Where is the currency conversion function defined?" | 5 |
| 2. Semantic | "Where is retry or timeout logic?" | 5 |
| 3. Multi-hop, one service | "What happens after checkout is called, step by step?" | 5 |
| 4. Cross-service | "Which services break if I rename a field in the cart proto?" | 5 |

Each question needs a written ground-truth answer (file paths, symbols, services) before any test runs.

**Test arms:**

1. Claude Code with grep + LSP (baseline)
2. Arm 1 + Graphify (soft mode, not strict)
3. Arm 2 + our additions (after Phases 2 and 3)

**Metrics per question:** correct / partly correct / wrong, tokens used, wall-clock time, number of tool calls.

**Rule:** a phase stays only if it improves results on at least one tier without making another tier worse.

**How the arms are built (decided 2026-12-16, see section 14):**

- Every run gets a fresh workspace outside the repo, extracted from the pinned commit. No run can see another run's memory, and no run can see this repo's AGENTS.md.
- Arm 1: built in Read, Grep, Glob and read only shell commands. **LSP is not in Arm 1 yet**: no language servers are installed on this machine (no Go toolchain, gopls, or pyright). Arm 1 with LSP becomes a separate arm (`arm1-lsp`) once they are installed.
- Arm 2: Arm 1 plus a prebuilt Graphify graph and Graphify's official `graphify install --project` (CLAUDE.md rules and advisory hooks, soft mode).
- Same model, prompt, tools and budget for every arm; arms interleave question by question; 3 repeats.
- Grading is automatic for code like items and human, blind to the arm, for the rest.

---

## 8. Week-by-week tasks

### Week 1
- [x] Create project folder and add this file as `PLAN.md` (git init and first commit: Govind runs these)
- [x] Clone Online Boutique (pinned commit in `eval/questions.yaml`)
- [x] Install Graphify CLI: `uv tool install graphifyy` (skipped the global `graphify install`; see `notes/graphify_findings.md`)
- [x] Run Graphify on Online Boutique (code only, offline); `GRAPH_REPORT.md` and `graph.html` generated
- [x] Draft 20 questions with ground truth (`eval/questions.yaml`); needs a human review pass
- [x] Build the eval harness (`kenning run / review / report`, see section 14)
- [x] Run Arm 1 and Arm 2; record results in `eval/results/` (run `phase0`, 120 runs)

### Week 2
- [x] Analyze results by tier: baseline at ceiling, Graphify adds tokens without accuracy gain (`notes/phase0_results.md`)
- [x] Read Graphify extractor code (ARCHITECTURE.md is not in the package; source reviewed instead)
- [x] Confirm what open-source Graphify does for cross-service edges: nothing protocol aware (`notes/graphify_findings.md`)
- [x] Sample 50 `INFERRED` edges and check them (64% precision; verdicts accepted by owner)
- [ ] Decide: contribute to Graphify or build our own layer (preliminary recommendation: both, see section 14; final call after Phase 0 results)

### Weeks 3 to 4
- [ ] Build the first boundary extractor (gRPC/proto, since Online Boutique uses it)
- [ ] Rerun eval; compare Arm 2 vs Arm 3 on Tier 4

### Weeks 5 to 6
- [ ] Precision layer prototype (LSP for one language first, likely Python or Go)
- [ ] Rerun eval; write up results (blog post or README)

---

## 9. Repo layout (current)

```
kenning-graph/
  PLAN.md  AGENTS.md  CLAUDE.md  README.md  pyproject.toml
  .claude/skills/          design-review, production-code, agent-instructions, eval-questions
  .github/workflows/ci.yml
  src/kenning/
    cli.py                 kenning validate | stats | run | review | report
    graph_stats.py
    evaluation/            questions.py, workspace.py, runner.py, grading.py, report.py
    extractors/            Phase 2 (grpc_proto, http_routes, env_vars)
    precision/             Phase 3 (scip_resolver)
  tests/
  eval/questions.yaml  eval/results/
  scripts/setup_target.sh
  notes/graphify_findings.md  notes/decisions/
```

The original layout put scripts at `eval/run_eval.py` and top level `extractors/`. They moved into one installable package so the eval, extractors and MCP server share code and tests.

---

## 10. Kill and pivot rules

- If Phase 2 does not clearly beat the baseline on Tier 4 (cross-service) questions, stop and rethink before going further.
- If the hand-checked `INFERRED` edge precision is already high (for example above 90%), skip Phase 3.
- If Graphify maintainers ship cross-service edges in open source, switch to contributing precision and runtime edges instead.

---

## 11. Open questions

- ~~Final project name~~ Decided 2026-12-16: Kenning Graph
- Main programming language of our own codebase (decides which extractors and LSP come first)
- Contribute to Graphify, or build a separate layer? (decide after Week 2)
- Who owns what between Govind and friend?

---

## 12. References

- Graphify: https://github.com/Graphify-Labs/graphify
- Online Boutique: https://github.com/GoogleCloudPlatform/microservices-demo
- SCIP: https://sourcegraph.com/blog/announcing-scip
- Meta Glean: https://engineering.fb.com/2024/12/19/developer-tools/glean-open-source-code-indexing/
- Cursor indexing: https://cursor.com/blog/secure-codebase-indexing
- Claude Code LSP plugins: https://code.claude.com/docs/en/plugins/code-intelligence.md
- RepoGraph paper: https://arxiv.org/abs/2410.14684
- LocAgent paper: https://arxiv.org/abs/2503.09089
- AGENTS.md convention: https://agents.md/
- Awesome Copilot (agents, instructions, skills): https://awesome-copilot.github.com/

---

## 13. Tech stack (decided 2026-12-16)

Full reasoning: `notes/decisions/0001-tech-stack.md`.

| Layer | Choice |
|---|---|
| Language | Python 3.11+, uv, ruff, mypy strict, pytest |
| Base graph | Graphify `graph.json` (no fork) |
| Boundary extractors | tree-sitter queries |
| Precision | SCIP indexers first, language servers as fallback |
| Storage | SQLite now behind a `Store` interface; Postgres in Phase 4 or 5 |
| Vectors | Only if Tier 2 fails: `sqlite-vec` locally, `pgvector` in production |
| Agent interface | MCP server, read only |
| Eval runner | Claude Code headless, stream-json output |
| Runtime edges | OpenTelemetry traces (Phase 5) |
| CI | GitHub Actions |

Design commitments: content addressed per-file facts (branches share storage), a provenance trail on every edge, and the confidence ladder `OBSERVED` > `RESOLVED` > `EXTRACTED` > `INFERRED`.

---

## 15. Big picture: from finding code to changing it, at big team scale

Added 2026-12-16 at the owner's request. Background: `notes/industry_landscape.md`.

### The real problem

In a big company, many teams work on many branches of a codebase that changes every hour. An agent (or Copilot) asked to make a change has to:

1. **Find** the exact lines to change, among millions.
2. **Understand the impact**: what else breaks, including across services (RPC, queues, flags, config), not just in the same file.
3. **Coordinate**: know which teams own the affected code and which branch or version it is looking at.
4. **Change** every right place, and nothing else.
5. **Verify** that the change builds, passes tests and gets the right reviewers.

Big tech covers these with separate internal systems (code search, Kythe or Glean, Bazel or Buck, OWNERS files, Rosie style change splitting). Open tools give agents only the first one or two. **Kenning's goal is to give an agent all five, as one set of tools, with every link explained.**

### Snapshot today, moving target next

Phase 0 and eval v2 answer the first question: on one frozen snapshot, can an agent find the right code and understand what a change affects? That is necessary, but big teams also face a moving target: branches, constant churn, and indexes that go stale. Tier 7 (stale index) starts measuring that; a later branch suite asks the same question on a feature branch and on main.

### Capability map

| Capability | Question the agent faces | Eval tier | Kenning piece | Phase |
|---|---|---|---|---|
| Find | Where is the code for X? | 1, 2, 3, 6 | Graph plus grep entry points, precise references | 0 to 3 |
| Understand impact | What breaks across services if X changes? | 4 | Boundary extractors: gRPC, HTTP, Kafka topics, feature flags, env vars | 2 |
| Coordinate | Which teams must approve? Which branch is this? | 5, 7 | Ownership facts from CODEOWNERS; branch aware, content addressed fact store | 2 to 4 |
| Change | Which exact files and lines must change? | 6 now; 8 later (executed edits) | `change_scope` tool: files grouped by owning team (the Rosie pattern) | 4 |
| Verify | Does it build, pass tests, reach the right reviewers? | 8 | Run tests in the workspace; runtime traces as `OBSERVED` edges | 5 |

### Agent tools to ship (MCP, read only)

- `find_symbol(name)`: precise definition and references
- `who_calls(rpc | route | topic | flag)`: callers across services and languages
- `blast_radius(change)`: affected code grouped by service and owning team, with confidence labels
- `owners(path)`: owning teams and the CODEOWNERS rule that decided it
- `change_scope(task)`: the file set a change must touch, grouped by owner
- `freshness()`: which commit or branch the graph reflects, and what changed since

### Milestones

| Milestone | Content | Proof |
|---|---|---|
| M1 (now) | Eval v2 on OpenTelemetry Demo and Grafana, calibrated against the baseline | Baseline below about 0.7 on the hard tiers, or a documented ceiling |
| M2 | Boundary extractors plus ownership facts, as Arm 3 | Arm 3 beats Arm 2 by at least 0.2 on Tiers 4 to 6, no tier worse |
| M3 | Precision layer (SCIP for Go and TypeScript first) plus per commit, per branch store | Inferred edge precision above 95%; Tier 7 gap closed |
| M4 | `change_scope` planning plus executed edit tasks with tests (Tier 8) | Higher test pass rate on multi-file changes than baseline |
| M5 | Runtime `OBSERVED` edges from OpenTelemetry traces (the OpenTelemetry Demo is built for this), write-up, upstream PRs | Public results with numbers |

Every milestone follows the same rule: measure first, keep only what moves a tier, and report regressions as clearly as gains.

---

## 14. Progress log

Newest first. Each entry: date, task, result, files.

- 2026-12-17: **Local model round (decision 12 option c) done.** `ob-local-qwen3`, qwen3:8b via Ollama, Online Boutique, 60 runs, blind graded: baseline 0.125, Graphify 0.125, Kenning v0.4 0.325, but Arm 3 used kenning-tools in only 1 of 20 runs, so the gap is not from the tools (instruction text or noise at 1 repeat). The weak model rarely calls tools; tools do not rescue it. The 11 GB model froze the 16 GB Mac (6% memory free); one stalled run stopped by hand. Model unloaded afterwards. Details: `notes/results_v2.md` section 2d.

- 2026-12-17: **M2 clean test: gRPC stitching does not help (kill rule met).** otel-xsvc, 90 runs, blind graded, Arm 3 used the tools in 30 of 30 runs: baseline 0.833, Graphify 0.850, Kenning v0.4 0.800. gRPC questions were already easy (baseline 1.00 on five of six); the hard links were JSON over HTTP to a Rust service, HTTP route callers and Kafka consumers, which a gRPC tool does not cover. The `rpc` output again became the edge of the agent's search (T4-01). Per section 10, stop and rethink before more extractors. Key checks: T4-07 key confirmed against checkout's `quoteShipping` (`json.Marshal` of `pb.Address`, tag `zip_code`); T4-09 test helper kept as in scope ("every piece of code").

- 2026-12-17: **otel-xsvc frozen; clean M2 test running.** 10 fresh cross-service questions written without access to the tools (6 gRPC including multi-hop chains and cross-language rename impact, 2 where the link only looks like gRPC, 1 HTTP, 1 Kafka); spot checks hold (SearchProducts has no callers; the mobile app has no gRPC; Rust shipping uses a hand-written Address). Arms 1, 2, 3 (tools v0.4 with `rpc`) at 3 repeats on Sonnet (`otel-xsvc-v1`, 90 runs). Local round on qwen3 still running.

- 2026-12-17: **Owner chose (b) M2 and (c) a weaker or local model round; article later.** (b) Built the gRPC boundary extractor (`src/kenning/extractors/grpc.py`): parses .proto services, finds servers and client call sites in Go, Python, JS and TS, Java, C# and C++ (servers), with enclosing functions, package wide Go handlers, Java injected stubs with chained deadlines, and clients that are constructed but never called. Delivered to agents as `kenning-tools rpc <Service | Service.Method | Method | --list>` (tool v0.4; Arm 3 instructions updated). On the real repos it links every hand-written Go client call in Online Boutique (coverage test) and flags the OpenTelemetry Demo traps (ShippingService and EmailService declared but served by nothing over gRPC; checkout's unused shipping and email clients). 11 extractor tests from real snippets, 127 total. A fresh, tool blind cross-service suite (`otel-xsvc`) is being written for the clean M2 test. (c) Added `--backend ollama` to the runner (maps every Claude Code model role to the local model) and pulled `qwen3:8b`; confirmed 40,960 token context on GPU; a smoke run works end to end at about 3 minutes per question. Local round started: Online Boutique, 20 questions, Arms 1, 2, 3, 1 repeat (`ob-local-qwen3`).

- 2026-12-17: **Article draft 1 written** (`notes/article_draft.md`, LedgerMind structure): grep beat the code graph across 984 runs; a ten times cheaper model matched; Kenning tools won once and did not replicate on fresh questions; ten answer key errors caught. Corrected an earlier overcount ("12 answer key problems" is 10 fixed plus 1 pending, plus 3 scoring tool bugs). Waiting on owner decision 12 (publish, continue M2, or a weaker model round).

- 2026-12-17: **Clean test of kenning-tools v0.3: no measurable benefit.** grafana-fresh (10 questions written blind to the tools), 60 runs, blind graded: baseline 0.917, Kenning 0.883; ownership 0.83 vs 0.75 (one question, T5-04, which both arms mostly failed by treating every listed owner as required); no over trust regression (both arms perfect on alias read flags). The earlier ownership gain did not replicate. `owners` output now states GitHub's approval rule (one approval from any listed owner), not re-run on these questions. 115 tests. This closes milestone M1 and the first test of M2's direction: the evidence supports publishing the evaluation and its negative results as the main contribution.

- 2026-12-17: **Fresh clean suite `grafana-fresh` frozen; clean test running.** 10 questions (4 ownership, 2 change localization, 4 live or removed: 2 flags that look unused but are read through generated aliases, 2 residual names), written by an agent with no access to `src/` or the tools. Spot checks hold (hook and constant readers found, residual names only in generated types and a test, no ownership answer depends on an ambiguous rule). Arm 1 vs Arm 3 (kenning-tools v0.3) at 3 repeats running (`grafana-fresh-v1`, 60 runs).

- 2026-12-17 (night): **Plan usage limit reached** (resets 4:20 am Eastern). The fresh question writer stopped partway; all other runs are complete and graded. Resume: finish `grafana-fresh`, validate, freeze, run Arm 1 vs Arm 3 (tools v0.3).

- 2026-12-17 (night): **kenning-tools v0.3 and a fresh clean question set.** v0.3 instructions tell agents to open the code a question names and cite it, since a tool verdict alone is not an answer; `usages` prints the same next step when nothing in hand-written code matches (1 test, 115 total). A new agent, barred from reading `src/` and from running the tools, is writing `grafana-fresh` (4 ownership, 4 live or removed including names that only look removed, 2 semantic change localization) for a clean Arm 1 vs Arm 3 test.

- 2026-12-17 (night): **Smaller model check done.** Haiku (116 runs, 1 repeat): baseline 0.981 OTel and 0.919 Grafana, at or above Sonnet, at about a tenth of the cost per run; Graphify equal or worse again. "Graphs help weaker agents" does not hold here. All overnight runs graded; results in `notes/results_v2.md`.

- 2026-12-17 (night): **Graphify at scale, both repos: overall worse than plain grep.** grafana-v2 186 runs: baseline 0.887, Graphify 0.849, +31% tokens per correct answer (OTel: 0.951 vs 0.914, +35%). Graphify helps only on Grafana cross-service and change localization, hurts on semantic and ownership. Consolidated in `notes/results_v2.md`, including the Kenning tools results (ownership win, removed code regression) and the answer key problems graders caught (10 fixed, 1 pending at that point).

- 2026-12-17 (night): **kenning-tools v0.2 rerun (not clean: same questions).** Ownership win holds (0.90 vs baseline 0.73); removed code regression remains (0.75 vs 0.96), mostly T7-04, where agents trust a correct verdict and skip the files the key requires; a smaller slip on T7-03. A possible T7-04 scope revision is parked for the owner (decision 11) instead of applied, because it would favor our own tool. Next for the tool: the instructions should push agents to open the specific code a question names before concluding (the tool cannot list former readers, since workspaces have no history); then test on fresh questions.

- 2026-12-17 (night): **Kenning tools v0.1 tested on the Grafana hard set: first real win, and a regression.** 126 runs, 0 errors, five blind graders. Ownership (Tier 5): baseline 0.73, Graphify 0.87, Kenning 0.93 (+0.20, lower cost and time than baseline). Change localization: no gain. Removed code (Tier 7): Kenning 0.79 vs baseline 0.96, caused by an alias bug in `usages` (readers through generated constants and hooks were missed) and by agents over trusting a correct RESIDUAL verdict. Tool v0.2 follows generated aliases and frames verdicts as leads to confirm; Arm 3 rerun on the same questions is running (labeled not clean). This is the AGENTS.md rule in practice: a wrong signal costs more than no signal. Files: `src/kenning/agent_tools.py`, `src/kenning/evaluation/workspace.py`, `tests/test_agent_tools.py`, `eval/results/grafana-coord-v1.*`.

- 2026-12-16 (11:30 pm local): **Owner decisions 1 to 9 recorded** (`notes/MORNING_REVIEW.md`): first pass blind grades used and labeled; hard suites accepted, no filtering; Arm 3 is kenning-tools alone for now (combination with Graphify later); nothing is sent upstream; path matcher fix and all post run key revisions accepted; grafana-coord kept with its caveat. Commits deferred to the morning.

- 2026-12-16 (night): **Graphify at scale, first repo: negative result.** otel-v2, 162 runs (27 questions, 2 arms, 3 repeats, Sonnet), 0 errors, 0 isolation violations, six blind graders. Graphify never beats the baseline; it is worse on semantic (0.75 vs 0.92) and cross-service (0.83 vs 0.88) questions and uses 6% to 86% more tokens. Three answer key issues fixed with dated notes, applied blind to arm (one code fact, two out of scope items). Files: `eval/results/otel-v2.*`, `eval/targets/otel-demo/questions.yaml`.

- 2026-12-16 (night): **First Arm 3 result (otel-coord).** 72 runs, 0 errors, 0 isolation violations; blind graded with tool names redacted (new `kenning blind-export` and `blind-import`). Scores: baseline 0.94, Graphify 0.96, Kenning tools 0.96, noise level; Graphify used 29% to 33% more tokens, Kenning tools 8% to 27% more. Three answer key fixes after the run, dated and applied blind to arm (new `optional_files` field). The runner now records which program each Bash call runs, so tool usage is measured directly from the Grafana hard set on. 113 tests.

- 2026-12-16 (night): **otel-coord suite frozen and running; path matcher widened.** 8 independent hard questions (semantic change localization, removed or rewritten code), validated and spot checked; frozen without filtering, so no selection bias; Arms 1, 2, 3 at 3 repeats started (`otel-coord-v1`). The path matcher now handles extensionless files (Dockerfile, Makefile) and bracket folders (`[productId]`), found by the question agent; 3 tests, 108 total. Owner asleep: decisions parked in `notes/MORNING_REVIEW.md`.

- 2026-12-16: **Step A started (owner approved all three steps of decision 0005).** Built `kenning-tools` with `owners` (CODEOWNERS with deciding rule, overrides, ambiguity) and `usages` (every mention of an exact name grouped as code, tests, generated, config, docs, history, with a LIVE, NOT IN CODE, or RESIDUAL verdict and deletion markers); about 1.3 s on Grafana. Added Arm 3 (Arm 1 plus `kenning-tools`, delivered through CLAUDE.md like Graphify) with preflight checks; dry runs pass on both repos. 105 tests. Two agents are writing independent hard suites (`grafana-coord`, `otel-coord`) from failure categories only, so the tools are tested fairly; Arm 3 on frozen v2 will be labeled as designed after seeing those failures. Progress lines now flush immediately. Files: `src/kenning/agent_tools.py`, `src/kenning/evaluation/workspace.py`, `pyproject.toml`, `tests/test_agent_tools.py`, `tests/test_workspace.py`, decision 0006, `AGENTS.md`.

- 2026-12-16: **CODEOWNERS resolver built (groundwork for step A).** `src/kenning/ownership.py`: GitHub semantics (last match wins, folder matches cover contents except trailing `*` patterns, as GitHub documents for `docs/*`, no negation), explains the deciding and overridden rules, and flags ambiguity when the gitignore reading disagrees. 16 tests, 83 total. Cross check against an independent resolver on all 26,090 Grafana files: 26,070 agree; the 20 that differ come from one rule (`/devenv/docker/blocks/elastic*`) and are flagged; no frozen question is affected. Side finding: Grafana ships its own AGENTS.md and CLAUDE.md, seen equally by both arms. Design for `owners` and `freshness` tools: decision 0006 (proposed). Files: `src/kenning/ownership.py`, `tests/test_ownership.py`, `notes/decisions/0006-owners-and-freshness-tools.md`.

- 2026-12-16: **v2 frozen; full comparison started (owner approved steps 1 and 2 of decision 0005).** Both suites marked `frozen v2.0`. Dry run of Grafana Tier 7 Arm 2 workspaces with older graphs: 4 of 4 built. Background job: Sonnet Arm 1 vs Arm 2 at 3 repeats on OpenTelemetry Demo (`otel-v2`, 162 runs) and Grafana (`grafana-v2`, 186 runs), then Haiku Arm 1 vs Arm 2 at 1 repeat on both (`*-v2-haiku`, 116 runs). Meanwhile, free groundwork for step 3: CODEOWNERS resolver.

- 2026-12-16: **Eval v2 calibration complete: decision point.** Arm 1 baseline, one pass, blind graded: OpenTelemetry Demo about 0.93, Grafana about 0.89 (3.7M lines, 47 teams). 68 runs, 0 errors, 0 isolation violations. Only 9 of 58 questions below correct, clustered in ownership (CODEOWNERS last match) and freshness (deleted or moved code leaving traces). Tier 6 rename tasks were too easy (file F1 0.90 to 1.00); added an explicit `FILES TO CHANGE:` list to Tier 6 prompts and scoring (2 tests). Decision 0004's kill criterion is met: at this scale a frontier agent with grep does not get lost for find and trace questions. Proposed decision 0005: measure Graphify at scale and efficiency (B), check smaller models (C), then build ownership and freshness tools with harder questions (A). Files: `notes/calibration_v2.md`, `notes/decisions/0005-after-v2-calibration.md`, `src/kenning/evaluation/{runner,grading}.py`, `tests/`, `eval/results/*calib*`.

- 2026-12-16: **OpenTelemetry Demo calibration graded: baseline still strong.** Arm 1 only, 27 questions, one pass: 23 correct, 4 partial (T2-02, T2-03, T4-06, T7-03), 0 wrong, score about 0.93. Grep alone handled hidden links across 8 languages, Kafka, feature flags, change localization (all five Tier 6 answers F1 1.00) and most stale index questions. Blind grader found two issues, both fixed: (1) a scorer bug, files at the repo root such as `.env` and `compose.yaml` were never counted (new regression test; two Tier 6 grades corrected); (2) the T2-02 key required 3 of the 4 memory flags it described (tightened before freeze, recorded in `revised`). Takeaway so far: a 75k line polyglot repo does not push a frontier agent below 0.7; Grafana (about 50 times larger) tests whether scale does. Files: `src/kenning/evaluation/grading.py`, `tests/test_grading_and_report.py`, `eval/targets/otel-demo/questions.yaml`, `eval/results/otel-calib.review.yaml`.

- 2026-12-16: **Grafana suite drafted and OpenTelemetry Demo calibration run.** Grafana: 31 questions (tiers 1 to 7, including 5 ownership questions resolved with CODEOWNERS last match semantics), validated; spot checks hold (T6-02 file set matches `git grep`, with `toggles-gitlog.csv` excluded on evidence from past removal commits; T7-03 handler move; T5-02 trap: the feature's listed owner `@grafana/data-sources` has 0 CODEOWNERS entries). OpenTelemetry Demo calibration (Arm 1 only, 27 questions): 27 of 27 runs, 0 errors, 0 isolation violations, 8 to 28 s per run; blind grading in progress. Grafana calibration and Tier 7 graphs at 4 older commits running. Files: `eval/targets/grafana/questions.yaml`, `eval/targets/otel-demo/questions.yaml`, `eval/results/otel-calib.*`.

- 2026-12-16: **Big picture and industry note.** Added section 15 (find, understand impact, coordinate, change, verify; capability map, agent tools, milestones M1 to M5) and `notes/industry_landscape.md` (how Google, Meta, GitHub, Sourcegraph, Cursor, Anthropic, Amazon and Airbnb index code and use AI on it). Fixed `.gitignore`: the rule `targets/` also ignored `eval/targets/`, hiding new question files from git; now `/targets/`. OpenTelemetry Demo suite drafted (27 questions, validated, 3 claims spot checked) with Tier 7 graphs built at 3 older commits; Arm 1 calibration run started; Grafana suite being drafted.

- 2026-12-16: **Eval harness v2 built.** Suites (`eval/targets/<suite>/questions.yaml`, `kenning --suite`), `kenning fetch` and `kenning build-graph` (including graphs at older commits in detached worktrees, for Tier 7), tiers 5 to 7 in the schema, Tier 6 file set F1 grading against files that really exist, a layout agnostic path matcher (it caught one shortened path in the Online Boutique ground truth, now fixed), suite name recorded in run metadata, CI fetches through `kenning fetch`. 64 tests pass. Grafana graph built at `7b66d77d`: 21,764 code files, 177,354 nodes, 1,093,017 edges, 438 MB `graph.json`, 3 min 49 s extract plus 33 s clustering; Graphify lookups take about 2.3 s each at this size. Note: one `git mv` was used to move the questions file, which staged that rename; plain moves from now on. Files: `src/kenning/{cli,paths,targets}.py`, `src/kenning/evaluation/{questions,workspace,grading,report,runner}.py`, `tests/`, `eval/targets/online-boutique/questions.yaml`, `scripts/setup_target.sh`, `.github/workflows/ci.yml`, `AGENTS.md`, eval skill.

- 2026-12-16: **Owner chose option A, and asked that the eval cover big team conditions** (many teams, many branches, code changing constantly, agents that must find the exact lines and change them). Decision 0004 adds those: new targets OpenTelemetry Demo (polyglot, gRPC, HTTP, Kafka, feature flags; about 75k lines) and Grafana (multi-team monorepo; about 17,800 hand-written code files, 3.7M lines, 47 owning teams, 423 commits in one week); new tiers 5 (ownership), 6 (change localization, graded by file set F1), 7 (stale index); calibration against the baseline before freezing. Graphify on OpenTelemetry Demo: 8,367 nodes, 13,049 edges, 0 network level cross-service edges (6 into a shared library). Fixed `kenning stats`, which had counted .NET `packages.lock.json` links as hand-written cross-service edges (80 became 6); 3 tests added. Files: `notes/decisions/0004-eval-v2-big-team-conditions.md`, `src/kenning/graph_stats.py`, `tests/test_graph_stats.py`.

- 2026-12-16: **Phase 0 complete: ceiling result, rethink point.** Run `phase0` (120 runs, 0 errors, 0 isolation violations, about 23 min). Scores Arm 1 vs Arm 2: Tier 1 1.00 vs 1.00, Tier 2 0.87 vs 0.93, Tier 3 1.00 vs 1.00, Tier 4 0.90 vs 0.93 (noise level). Arm 2 used 17% to 46% more tokens. 7 of 8 non-correct grades came from the strict symbol rule, not real errors. Blind graders found one ground truth error (T2-02, frontend card check); fixed openly with a `revised` note and all 6 entries regraded. Conclusion: Online Boutique is too small to show agents getting lost, so Phase 2 cannot be measured on it. This triggers section 10 ("stop and rethink"). Proposal: decision 0003 (larger target such as OpenTelemetry Demo, questions calibrated against the baseline, efficiency as a headline metric, softer symbol rule, optional Haiku side check). Grades are a first pass by four blind grader agents; owner spot check pending. Files: `notes/phase0_results.md`, `notes/decisions/0003-phase0-pivot.md`, `notes/decisions/0002-grpc-boundary-extractor.md` (on hold), `eval/results/phase0.*`, `eval/questions.yaml`.

- 2026-12-16: **Pilot runs (2 questions x 2 arms) and harness fixes.** Pilot 1 worked end to end but showed both arms were offered about 15 unrelated host tools (Artifact, CronCreate, SendMessage and others). Fix: `--tools Read,Grep,Glob,Bash` for every arm, plus a check on each session's init event that flags any extra tool, any MCP server, or Graphify in Arm 1. Pilot 2: all 4 sessions saw exactly the 4 tools, 0 isolation violations, 9 to 15 s and 1 to 3 tool calls per run; Arm 2 used `graphify` commands. Grader verified against the raw answers (T4-02 answers cite `main.go:377` but not `chargeCard`, so automatic grade is partial). Pilot results are kept in `eval/results/pilot-*` but are not part of Phase 0 numbers, since the setup changed between pilots. Full run `phase0` (20 questions x 2 arms x 3 repeats) started.

- 2026-12-16: **Owner decisions.** (1) Eval runs use the owner's Claude Code subscription (claude.ai login, no API key), so runs count against plan usage limits, not a separate bill; dollar figures in results are estimates reported by the CLI. Runs are spread out if limits are reached; interrupted runs resume. (2) ripgrep installed (16.0.0) so Graphify's `callers` cross check works in Arm 2. (3) Edge audit verdicts and the 20 questions accepted after spot check. (4) LSP for Arm 1 deferred to later. Commit `7262246` pushed by owner.

- 2026-12-16: **Week 2 research done early (free).** Open-source Graphify has no protocol aware cross-service stitching; `cross_repo_*` passes link type names only during `merge-graphs`. INFERRED edge precision: 64% in a 50 edge sample; exact count shows at least 354 of 769 INFERRED edges (46%) are wrong, all from one cause in `go_dispatch.py` (client interfaces matched across vendored packages). Kill rule check: precision far below 90%, so Phase 3 stays. Preliminary recommendation for the section 6 decision: contribute two small fixes upstream (cross-package Go dispatch, generated protobuf handling) and build cross-service stitching as Kenning's own layer. Files: `notes/graphify_findings.md`, `notes/edge_audit/inferred-50.yaml`, `notes/upstream/go-dispatch-cross-package.md`, `src/kenning/edge_audit.py` (`kenning audit sample | summary`).

- 2026-12-16: **Eval harness built and verified (free).** `kenning validate` checks structure plus 35 cited paths (23 with symbols) against the pinned target; `kenning run` builds isolated workspaces, refuses to spend without `--confirm-spend`, prints max spend, resumes interrupted runs; `kenning review` writes a blind sheet; `kenning report` gives tier by arm tables and lists regressions. Dry run of the full plan: 40 workspaces built and preflight checked. 44 tests pass, including an end to end run with a fake `claude`. Found and fixed a leak: Graphify's `.graphify_root` pointed Arm 2 at this repo. Files: `src/kenning/`, `tests/`, `.github/workflows/ci.yml`, `pyproject.toml`.
- 2026-12-16: **Decisions while building:** LSP deferred from Arm 1 (no language servers installed); Arm 2 uses Graphify's official project install in soft mode; ripgrep missing, which weakens Graphify's `callers` cross-check in Arm 2 (owner to approve `brew install ripgrep` before Arm 2 runs).
- 2026-12-16: **Package layout.** Code moved into `src/kenning` with one `kenning` command (section 9).

- 2026-12-16: **Tech stack decided.** Recorded as decision 0001. Files: `notes/decisions/0001-tech-stack.md`, `PLAN.md` section 13.
- 2026-12-16: **Renamed to Kenning Graph.** Repo: https://github.com/Govindrm7/kenning-graph
- 2026-12-15: **Week 1 setup.** Scaffold, AGENTS.md, four skills, Online Boutique pinned, Graphify graph built, 20 draft questions, first findings (0 hand-written cross-service edges; 354 of 769 INFERRED edges link duplicated stubs).
