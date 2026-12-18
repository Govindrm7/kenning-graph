# Results: eval v2 and the hard suites (2026-12-16 to 2026-12-17)

All runs: Claude Code 2.1.295, model `claude-sonnet-5-5` unless noted (Haiku runs use `claude-haiku-5-5`), isolated workspaces, exactly four built in tools plus each arm's own tool, 3 repeats, first pass blind grading by grader agents with arm names and tool names hidden. Every answer key change after a run is recorded with a dated `revised` note in the suite file and applied to all arms. 
## 1. Graphify vs plain grep (frozen v2 suites)

| Suite | Runs | Baseline score | Graphify score | Tokens per correct answer (baseline vs Graphify) |
|---|---|---|---|---|
| OpenTelemetry Demo (75k lines) | 162 | 0.951 | 0.914 | 56,239 vs 76,189 (+35%) |
| Grafana (3.7M lines, 47 teams) | 186 | 0.887 | 0.849 | 80,627 vs 105,717 (+31%) |

Per tier, Graphify was better only on Grafana cross-service questions (0.89 vs 0.81) and change localization (1.00 vs 0.93), and worse on semantic questions in both repos (0.75 vs 0.92; 0.88 vs 1.00) and on Grafana ownership (0.57 vs 0.90). It was slower in every Grafana tier (up to 66% more wall time). Run health: 0 errors and 0 isolation violations in all 348 runs.

**Finding:** at this scale, Graphify's graph does not make a frontier agent more accurate, and it costs about a third more tokens per correct answer.

## 1b. Smaller model check (Haiku, 1 repeat, 116 runs)

| Suite | Model | Baseline | Graphify | Tokens per correct (baseline) | Mean cost per run (baseline) |
|---|---|---|---|---|---|
| OpenTelemetry Demo | Sonnet | 0.951 | 0.914 | 56,239 | about $0.06 |
| OpenTelemetry Demo | Haiku | 0.981 | 0.944 | 86,934 | about $0.007 |
| Grafana | Sonnet | 0.887 | 0.849 | 80,627 | about $0.09 |
| Grafana | Haiku | 0.919 | 0.903 | 153,187 | about $0.008 |

**Findings:** Haiku matched or beat Sonnet on these questions at roughly a tenth of the cost per run; it reads more (55% to 90% more tokens per correct answer) but cheaper tokens. Graphify did not help the smaller model either. Caveats: one repeat for Haiku versus three for Sonnet, and Sonnet's answers hedge more often ("I did not open that file"), which costs partial grades.

## 2. Kenning tools (Arm 3) on independent hard suites

| Suite and tier | Baseline | Graphify | Kenning v0.1 | Kenning v0.2 (same questions, not clean) |
|---|---|---|---|---|
| Grafana T5 ownership | 0.73 | 0.87 | **0.93** | **0.90** |
| Grafana T6 change localization | 0.83 | 0.80 | 0.80 | 0.83 |
| Grafana T7 removed code | 0.96 | 1.00 | 0.79 | 0.75 |
| OTel T6 change localization | 0.92 | 0.92 | 0.92 | 0.96 |
| OTel T7 removed code | 0.96 | 1.00 | 1.00 | 1.00 |

Kenning tools were used in at least 35 of 42 Grafana runs and 16 of 24 OTel runs (v0.2 measured; v0.1 inferred from answers).

**Findings:**

- **Ownership is the one place a tool clearly helps:** +0.17 to +0.20 over the baseline, at lower cost and time than the baseline. Exact CODEOWNERS resolution is something grep does badly and a small deterministic tool does perfectly.
- **A tool can hurt when agents trust it too much.** On Grafana removed code questions Kenning scored below the baseline. Two causes: an alias bug in `usages` (fixed in v0.2), and agents stopping after a correct RESIDUAL verdict without reading the code the question named (T7-04: 0.33 vs 0.83 baseline). A possible scope revision of T7-04 is parked for the owner (decision 11) because it would favor our own tool.
- **Change localization:** no tool moved it; the baseline already finds most files.

## 2b. Clean test: fresh questions, kenning-tools v0.3 (60 runs)

`grafana-fresh`: 10 questions written by an agent with no access to the tools or their code, frozen before any run, Arm 1 vs Arm 3 at 3 repeats. Kenning tools were called in 25 of 30 Arm 3 runs.

| Tier | Baseline | Kenning v0.3 |
|---|---|---|
| 5 ownership | 0.83 | 0.75 |
| 6 change localization | 0.92 | 1.00 |
| 7 live or removed (2 names read only through generated aliases, 2 residual) | 1.00 | 0.96 |
| Overall | 0.917 | 0.883 |
| Tokens per correct answer | 77,228 | 82,867 |

**Findings:**

- **The ownership win did not replicate on fresh questions.** Both arms answered 3 of 4 ownership questions perfectly; the gap is one question (T5-04) that both arms mostly failed (1 of 3 vs 0 of 3), by claiming that every owner listed on a CODEOWNERS line must approve. GitHub needs one approval from any of them. The `owners` output now states this rule (not re-run on these questions, to avoid tuning on the test set).
- **The over trust regression did not reappear.** Both arms handled flags that look unused but are read through generated constants and hooks perfectly, which is consistent with the v0.3 instruction to read the code a question names.
- **Net: on clean questions, kenning-tools v0.3 does not measurably help a frontier agent.** The earlier ownership gain (grafana-coord) is best read as question specific, since those questions were also cross checked with the tool by their writer.

## 2c. M2 clean test: gRPC links (kenning-tools v0.4 with `rpc`), 90 runs

`otel-xsvc`: 10 fresh cross-service questions written without access to the tools (6 gRPC, 2 where the link only looks like gRPC, 1 HTTP, 1 Kafka), Arms 1, 2, 3 at 3 repeats on Sonnet, blind graded. Arm 3 called kenning-tools in 30 of 30 runs.

| Arm | Score | Tokens per correct answer |
|---|---|---|
| Baseline | 0.833 | 97,581 |
| Graphify | 0.850 | 99,926 |
| Kenning v0.4 (`rpc`) | 0.800 | 110,727 |

**Findings:**

- **gRPC links were already easy:** the baseline scored 1.00 on five of the six gRPC questions. Proto contracts are explicit and named, so grep follows them well.
- **The hard cross-service links are not gRPC.** Every arm lost points on the same three questions: a proto field renamed while checkout sends the message to a Rust service as JSON (T4-07, 0.50 for all arms), callers reached through HTTP routes (T4-09, 0.67 for all), and a field read by Kafka and JSON consumers (T4-10, 0.50 to 0.67).
- **Tool output narrowed the search again:** on T4-01 the `rpc` tool listed the gRPC caller but not the HTTP route one level above it, and Arm 3 answers stopped there (0.67 vs 1.00).
- Kill rule (`PLAN.md` section 10) met: gRPC stitching does not beat the baseline on Tier 4.

## 2d. Local model round: qwen3:8b on a laptop (60 runs)

`ob-local-qwen3`, 2026-12-17: Online Boutique (20 questions, the easiest suite), Arms 1, 2, 3 at 1 repeat, `qwen3:8b` through Ollama on a 16 GB Mac (`uv run kenning --suite online-boutique run --arms arm1,arm2,arm3 --repeats 1 --backend ollama --model qwen3:8b`), blind graded by 3 grader agents (no answer key errors found). On this suite Claude Code's baseline was essentially perfect (`notes/phase0_results.md`).

| Arm | Correct | Partial | Wrong | Score |
|---|---|---|---|---|
| Baseline (grep) | 2 | 1 | 17 | 0.125 |
| Graphify | 2 | 1 | 17 | 0.125 |
| Kenning v0.4 | 5 | 3 | 12 | 0.325 |

**Findings:**

- **The local model, not the codebase, is the bottleneck.** An 8B model in the same agent harness answered about 1 in 8 questions on a repo that frontier models answer almost perfectly. Typical failures: empty answers, stopping after 2 tool calls, invented files and functions, and saying real code does not exist.
- **Tools were barely used.** Arm 3 called kenning-tools in 1 of 20 runs; Arm 2 called graphify in 14 of 20 but scored no better than the baseline. Arm 3's higher score therefore does not come from the tools. The one difference that reached the model is the Arm 3 instruction text ("open the code a question names"), which may push a weak model to read more; with 1 repeat and 20 questions, a gap of 3 correct answers is also within noise.
- **Cost is local, time is not:** 5 to 8 minutes per run on the laptop (Sonnet: 10 to 60 seconds). The 11 GB model left 6% of memory free and froze the Mac; one run stalled during sleep and was stopped by hand (recorded as an error, graded wrong). The runner's timeout uses a clock that pauses while the Mac sleeps.
- **Conclusion for decision 13:** a weaker model does not make the graph or the tools useful, because a weak model rarely calls them. Tools help only an agent able to use them, and that agent already does well with grep.

## 3. What the graders caught

Across all runs, blind graders surfaced answer key problems that led to 10 dated fixes (mine and the question writing agents'), with 1 more parked for the owner; separately, 3 bugs in my own scoring tools (lock files, files at the repo root, extensionless paths) were found and fixed. In most, the agents under test were right and the key was wrong or asked for more than the question. Each was checked against the code before changing anything; one revision that would favor Kenning was not applied without the owner.

## 4. What this means for the project

1. The original premise ("agents get lost in big repos, so give them a code graph") does not hold for frontier agents on find, trace and impact questions, even at 3.7M lines.
2. Neither gRPC stitching (M2) nor ownership and liveness tools held up on fresh questions; what remains is a small, correct tool that answers ownership exactly and cheaply, with no measured accuracy gain for a frontier agent.
3. Every tool must earn its tokens and must not invite over trust; tool output should state its limits.
4. A smaller, cheaper model with grep was as accurate as the larger one here; for teams, model choice and plain search matter more than an index. A local 8B model was far worse (0.125 on the easiest suite) and rarely used any tool, so tools do not rescue a weak agent either.
5. The strongest, best supported contribution of this project is the evaluation itself: an isolated, blind graded harness that showed where a popular tool and my own tools did and did not help, and caught ten answer key errors (plus one pending) along the way.
