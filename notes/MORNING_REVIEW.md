# Morning review

Decisions waiting for the owner, and the commits to make. Claude adds to this file overnight instead of stopping to ask. Each decision has a default that work continues with until you say otherwise.

## Decisions waiting

**Decided by the owner on 2026-12-16 (about 11:30 pm local):** all nine items below accepted as defaulted. 1: use first pass blind grades, labeled. 2: accept the hard suites. 3: Arm 3 stays kenning-tools alone; combining with Graphify is revisited later. 4: do NOT send anything upstream. 5: keep every hard question, no filtering. 6: accept the path matcher fix. 7: keep grafana-coord with the caveat. 8 and 9: accept the key revisions. Commits: owner will make them in the morning.

| # | Question | Default Claude is using | Where to read |
|---|---|---|---|
| 1 | Accept the first pass blind grades for the v2 comparison, or spot check them? | Use them, flagged as first pass in every report | `eval/results/*-v2.review.yaml` |
| 2 | Accept the new hard suites (`grafana-coord`, `otel-coord`) after Claude's spot checks? | Calibrate and freeze them, with any doubts listed below | `eval/targets/*-coord/questions.yaml` |
| 3 | Should Arm 3 also include Graphify (Arm 2 plus kenning-tools), or stay Arm 1 plus kenning-tools? | Arm 1 plus kenning-tools, so the tools' own effect is measured cleanly | `notes/decisions/0006-owners-and-freshness-tools.md` |
| 4 | Send the Graphify upstream issue draft? | Not sent; your call and your account | `notes/upstream/go-dispatch-cross-package.md` |

New items are added below this line as they come up.

| 13 | M2 kill rule met: gRPC stitching did not help. Next: (A) contract-free link finder for HTTP, JSON and Kafka, (B) stop building and publish, or (C) change tool delivery? | Wait for the owner; no new tools built meanwhile; the local model round continues | `notes/decisions/0007-after-m2-grpc.md` |

| 12 | What next after the clean test: publish the article (a), continue M2 extractors (b), or a weaker or local model round (c)? | Prepare (a), the article draft; no new experiments until you decide | `notes/results_v2.md`, `notes/article_outline.md` |

| 11 | Grafana hard set T7-04 asks yes or no (can they set three flags false to get the old table back?), but requires three file paths. Two graders in separate runs called that stricter than the question. Move the paths to nice_to_mention (keeping "no code reads them" and "legacy table code removed" required), for all arms? | NOT applied, because it would raise Kenning's score the most; both versions will be reported until you decide | `eval/targets/grafana-coord/questions.yaml` T7-04 |

| 10 | For a clean test of kenning-tools v0.2, commission a fresh, independent question set (ownership, removed code, change localization) on Grafana? | Yes, proposed for the morning; the v0.2 rerun tonight is on already seen questions and is labeled as such | this file |

| 9 | Accept the three otel-demo key revisions made after run otel-v2 (T3-04 summary fix; T2-03 and T1-02 out of scope items moved to nice_to_mention)? | Yes; one is a code fact, two follow the rule that required items must be asked by the question | `eval/targets/otel-demo/questions.yaml` revised notes |

| 8 | Accept the three otel-coord key revisions made after the run (react-native proto optional, T7-04 item dropped, T7-01 item reworded)? | Yes; each rests on code evidence or answerability, applied blind to arm | `eval/targets/otel-coord/questions.yaml` revised notes |

| 7 | The grafana-coord writer used kenning-tools to double check ownership answers. Keep the suite, with that caveat in the write-up? | Keep it, state the caveat; ownership ground truth was also computed by an independent script and both agreed | `eval/targets/grafana-coord/questions.yaml` |

| 5 | Keep every hard question (no calibration filtering) and run all arms directly? | Yes: nothing is dropped, so there is no selection bias; the Arm 1 results double as calibration | `eval/targets/*-coord/questions.yaml` |
| 6 | Accept the path matcher change (extensionless files such as Dockerfile, bracket folders such as [productId])? | Yes; it only widens matching, all suites still validate, 3 tests added | `src/kenning/evaluation/questions.py` |

## Overnight log

Each entry: time (UTC), what finished, result, next step.

- Start: v2 comparison running (34 of 162 OpenTelemetry Demo runs done, 0 errors); two agents writing the hard suites; kenning-tools and Arm 3 built and tested (105 tests). Mac on battery at 60%: owner asked to plug in.

- otel-coord suite received (8 questions: 4 semantic change localization, 4 removed or rewritten code), validated, 3 claims spot checked (generated files contain OrderResult; Cypress asserts 10 cards; initTracerProvider only in product-catalog). Grader gap fixed: extensionless files and bracket folders. Older commit graphs built. Frozen without filtering; Arm 1, 2, 3 at 3 repeats started (`otel-coord-v1`, 72 runs).

- grafana-coord suite received (14 questions: 5 ownership, 5 semantic change localization, 4 removed or renamed code), validated, spot checked (no tier 5 answer depends on an ambiguous CODEOWNERS rule; lines 813 and 835 have no owners; cujTracking rename). Note: the question writer cross checked its ownership answers with `kenning-tools owners` as well as its own script (they agreed), so these questions were not written fully blind to the tools; reported as a caveat. Frozen without filtering; building 4 older commit graphs, then Arms 1, 2, 3 at 3 repeats (`grafana-coord-v1`, 126 runs).

- otel-coord-v1 finished: 72 of 72 runs, 0 errors, 0 isolation violations. Arm 3 answers mention kenning-tools in 9 of 24, so agents did use it. Runner now records which program each Bash call ran (from the Grafana hard set onward). Tool names redacted before blind grading, which is now two commands (`kenning blind-export`, `kenning blind-import`, 3 tests, 112 total). Three blind graders working.

- otel-coord-v1 graded (3 blind graders, tool names redacted). Graders found 3 key problems, fixed with dated `revised` notes and applied to all arms: T6-01 react-native proto copy made optional (new `optional_files` schema field: neither rewarded nor penalized; 1 test); T7-04 dropped a required item the question did not ask for; T7-01 "were removed" is unanswerable without git history, now "do not exist in the current code". 11 entries regraded by question and grader note, never by arm.
- **Result, otel-coord (8 questions x 3 arms x 3 repeats):** baseline 0.94, Graphify 0.96, Kenning tools 0.96: no clear difference (noise level). Tokens vs baseline: Graphify +29% to +33%, Kenning tools +8% on change tasks and +27% on removed code questions. Even questions written to be hard did not trip the baseline on this repo. Waiting for grafana-coord (ownership heavy).

- **Result, otel-v2 (27 questions x 2 arms x 3 repeats, Sonnet, 162 runs, blind graded):** Graphify is never better than the baseline, worse on Tier 2 semantic (0.75 vs 0.92) and Tier 4 cross-service (0.83 vs 0.88), and uses 6% to 86% more tokens (+86% on stale index questions). Five questions regress with Graphify, none improve. Graders found 3 key issues, fixed with dated notes and applied blind to arm: T3-04 summary was wrong about the GC throttle (code shows it never carries across requests); T2-03 and T1-02 required items outside their questions (moved to nice_to_mention; 9 entries regraded).

- grafana-coord-v1 finished: 126 of 126 runs, 0 errors, 0 isolation violations. Arm 3 used kenning-tools in all 15 ownership answers and in most removed code answers. Five blind graders working. grafana-v2 at 127 of 186. Mac on AC power since about 11:40 pm.

- **Result, grafana-coord (14 questions x 3 arms x 3 repeats, 126 runs, blind graded), Kenning tools v0.1:** Tier 5 ownership: baseline 0.73, Graphify 0.87, Kenning tools **0.93** (+0.20, the first real win, with fewer tokens than Graphify and lower cost and time than the baseline). Tier 6 change localization: 0.83 / 0.80 / 0.80 (no gain). Tier 7 removed code: 0.96 / 1.00 / **0.79** (regression). Overall 0.83 / 0.88 / 0.85.
- **Why Tier 7 regressed:** (a) a real bug: `usages` missed readers that use generated aliases (Go `FlagX` constants, TS `useFlagX` hooks), so it under reported live flags and agents concluded "no readers" (also hurt T5-04); (b) on T7-04 the RESIDUAL verdict was right, but agents trusted it and skipped reading the component files the question asked for. Fixed in tool v0.2: follows generated aliases one level, and both the output and the CLAUDE.md instructions now say a verdict is a lead to confirm, not proof (1 test, 114 total). Arm 3 rerun with v0.2 on both hard suites is running; it is NOT a clean test (same questions, seen after v0.1), so a fresh question set is needed for a clean one.

- **Result, kenning-tools v0.2 rerun (same questions as v0.1, so NOT a clean test; 66 runs, blind graded; kenning-tools used in at least 35 of 42 Grafana runs and 16 of 24 OTel runs):** Grafana ownership 0.90 (v0.1 0.93, baseline 0.73: the win holds); change localization 0.83; removed code 0.75 (v0.1 0.79, baseline 0.96: the regression remains). OTel hard set: 0.96 change localization, 1.00 removed code. The alias fix did not move Tier 7. Most of the Tier 7 gap is T7-04 (Kenning 0.33 vs baseline 0.83, Graphify 1.00): agents trust the tool's correct verdict and skip reading the three component files the answer key requires. Without T7-04, Tier 7 is 0.89 to 0.94 for Kenning vs 1.00 for the others, so a smaller regression remains (a T7-03 slip).

- **Result, grafana-v2 (31 questions x 2 arms x 3 repeats, 186 runs, blind graded):** baseline 0.887, Graphify 0.849; Graphify better on cross-service (0.89 vs 0.81) and change localization (1.00 vs 0.93), worse on semantic (0.88 vs 1.00) and ownership (0.57 vs 0.90), slower everywhere, +31% tokens per correct answer. One key revision, applied to both arms: T2-04 validRedirectPath guards the orgId switch flow, not the post login redirect (moved to nice_to_mention; 5 entries regraded). **Consolidated write-up: `notes/results_v2.md`.**

- **Result, Haiku check (116 runs, 1 repeat, blind graded):** Haiku baseline 0.981 (OTel) and 0.919 (Grafana), at or above Sonnet (0.951, 0.887), at about a tenth of the cost per run, though with more tokens per correct answer. Graphify again equal or worse (0.944, 0.903). Graphs did not help the weaker model. Added to `notes/results_v2.md`. All overnight runs are now done and graded: 0 errors and 0 isolation violations across every run.

- **Usage limit reached (5 hour limit on the Claude plan; resets 4:20 am Eastern).** Everything that was running finished and is graded, except the fresh clean question set: its writer agent stopped partway (work so far saved under `eval/targets/grafana-fresh/` if the file exists). Tool v0.3 is built and tested (115 tests) but not yet evaluated. Next, after the reset: tell Claude "continue the fresh question set", then validate and spot check it, freeze it, and run Arm 1 vs Arm 3 (kenning-tools v0.3) at 3 repeats, about 60 runs.

- Owner said continue (decision 10 effectively yes). `grafana-fresh` written (10 questions, no tool access), spot checked, frozen; Arm 1 vs Arm 3 (tools v0.3) at 3 repeats running.

- **Result, clean test (grafana-fresh, 60 runs, blind graded):** baseline 0.917, kenning-tools v0.3 0.883. The ownership win did not replicate on fresh questions (both arms got 3 of 4 right; one question both mostly failed). No over trust regression. Conclusion: on clean questions the tools do not measurably help a frontier agent. Details in `notes/results_v2.md` section 2b.
- **Decision 12 (new): what next?** Options: (a) write and publish the article now, with the evaluation and its negative results as the story; (b) keep going with M2 (cross-service extractors) despite the evidence; (c) a final round on a weaker or local model, where tools might matter more. Default: prepare (a), the article draft, and wait for your call before any new experiments.

- Article draft 1 written: `notes/article_draft.md` (about 1,700 words, LedgerMind structure, figures marked). Also corrected an overcount in earlier notes: 10 answer key fixes plus 1 pending, not 12.

- **Result, M2 clean test (otel-xsvc, 90 runs):** baseline 0.833, Graphify 0.850, Kenning v0.4 with `rpc` 0.800. gRPC links were already easy for grep; the hard links were JSON over HTTP, HTTP routes and Kafka. Kill rule met for M2. Local qwen3 round still running.

- **Result, local round (ob-local-qwen3, 60 runs, blind graded):** qwen3:8b scored 0.125 baseline, 0.125 Graphify, 0.325 Kenning, on the suite where Claude is near perfect. Arm 3 used the tools in 1 of 20 runs, so the gap is not the tools. A weak model rarely uses tools, so it does not change decision 13. The model froze the Mac (11 GB of 16 GB); it is now unloaded.

## If the Mac went to sleep overnight

At 04:47 UTC the Mac was on battery (39%, about 1 h 17 min left) and the Grafana runs needed about 2 more hours, so they may have stopped. Nothing is lost: every finished run is saved, and rerunning the same run id skips finished runs and retries failed ones. Plug in, then either tell Claude "resume the overnight runs", or run these one after another:

```bash
cd ~/Desktop/Projects/kenning-graph
uv run kenning --suite grafana run --repeats 3 --run-id grafana-v2 --timeout 1200 --confirm-spend
uv run kenning --suite grafana-coord run --arms arm1,arm2,arm3 --repeats 3 --run-id grafana-coord-v1 --timeout 1200 --confirm-spend
uv run kenning --suite otel-demo run --repeats 1 --model claude-haiku-5-5 --run-id otel-v2-haiku --timeout 1200 --confirm-spend
uv run kenning --suite grafana run --repeats 1 --model claude-haiku-5-5 --run-id grafana-v2-haiku --timeout 1200 --confirm-spend
```

Status at 04:47 UTC: grafana-v2 21 of 186, grafana-coord-v1 18 of 126, Haiku runs not started; 0 errors so far. Note: grafana-coord-v1 started before Bash program tracking was added, so Arm 3 tool use there is measured from answers that mention kenning-tools.

## Commits to make

GitHub flags bursts, not normal work. Make these one at a time, at least a few minutes apart, and only push after each commit. Check `git status` before each commit.

| Order | When | Command | Status |
|---|---|---|---|
| 1 | Morning | `cd ~/Desktop/Projects/kenning-graph` then `git add . ':(exclude)eval/results/*haiku*'` then `git status` then `git commit -m "Hard suites, kenning-tools v0.2, Graphify vs baseline at scale, blind grading tools, results write-up"` then `git push` | ready |
| 2 | After the Haiku runs are graded, at least a few minutes after 1 | `git add .` then `git commit -m "Haiku results"` then `git push` | waiting |