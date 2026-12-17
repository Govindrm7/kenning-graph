# Graphify findings

## 2026-12-15: first build on Online Boutique

**Setup**

- Graphify CLI 0.9.130, installed with `uv tool install graphifyy` (official PyPI name, double y, confirmed in the Graphify README).
- Target: microservices-demo at `bf5eb823` (pinned in `eval/questions.yaml`).
- Build, fully offline, no LLM:

```bash
cd targets/microservices-demo
GRAPHIFY_BACKEND=none graphify extract . --code-only
GRAPHIFY_BACKEND=none graphify cluster-only . --no-label
uv run python ../../scripts/graph_stats.py graphify-out/graph.json
```

**Numbers**

| Metric | Value |
|---|---|
| Build time | about 4 s for 208 code files |
| Nodes | 5,141 |
| Edges | 8,788 (91% EXTRACTED, 9% INFERRED = 769) |
| Nodes from generated protobuf code | 1,916 (37%) |
| Cross-service edges touching generated or manifest files | 372 (354 INFERRED) |
| Cross-service edges between hand-written files | **0** |

**What this means**

1. **No real cross-service edges.** Nothing links `checkoutservice/main.go:chargeCard` to `paymentservice/server.js:ChargeServiceHandler`, or the frontend `chatBotHandler` to the Flask route in `shoppingassistantservice`. This supports opportunity 5 in `PLAN.md` section 5 with data, at least for the open source CLI in code only mode. Still to do in Week 2: read the extractor code to confirm there is no gRPC or HTTP stitching behind a flag.
2. **Most cross-service edges are false.** Every Go service vendors its own copy of `genproto/demo_grpc.pb.go`. Graphify links the copies by name with INFERRED `dispatches_to` edges, for example `frontend .AddItem()` to `shippingservice .AddItem()`. That is 354 of the 769 INFERRED edges (46%) describing calls that never happen. A hand check is still needed, but this suggests INFERRED precision is well below the 90% skip threshold in `PLAN.md` section 10, so Phase 3 (precision layer) is likely justified.
3. **Generated code dominates.** 37% of nodes come from protoc output. An agent querying the graph will hit stub nodes before implementations. Worth testing whether excluding `genproto/` and `*_pb2*.py` (via `.graphifyignore`) changes Arm 2 results; if we do, the ignore list must be part of the Arm 2 setup and reported.
4. **Gaps in coverage.** Terraform contributed nothing (needs `graphifyy[terraform]`), Helm templates failed, `src/cartservice/src/Program.cs` yielded no symbols. None are blockers for the eval; noted so we do not misread missing nodes as Graphify design limits.

**Eval hygiene decision**

`graphify install` (without `--project`) registers the skill globally in Claude Code, which would leak Graphify into the Arm 1 baseline. We installed only the CLI. For Arm 2, run `graphify install --project` inside the Arm 2 workspace only. Also set `GRAPHIFY_QUERY_LOG_DISABLE=1` if query logs should stay off; by default Graphify logs every query to `~/.cache/graphify-queries.log`.

**Open questions for Week 2**

- Does `graphify affected` on a proto message find the Go, C#, and Python users of a field? (Directly tests T4-01.)
- Do the duplicated stub edges disappear with `.graphifyignore`, and does anything useful disappear with them?
- How does Graphify resolve `ICartStore` to its three implementations? Correct here, but by name only.

## 2026-12-16: Week 2 source review and edge precision audit

### What open-source Graphify does at service boundaries (verified in source, v0.9.130)

Package path: `~/.local/share/uv/tools/graphifyy/lib/python3.12/site-packages/graphify`.

- **No protocol-aware stitching.** No gRPC, protobuf, HTTP client to route, OpenAPI, env var, or queue matching anywhere in the package (`grep -rniE 'grpc|protobuf|genproto'` finds only a docstring about generated Python files).
- **`cross_repo_calls.py` and `cross_repo_types.py` do not cover this.** They link by type name only, run only inside `graphify merge-graphs` (`cli.py:4163-4171`) or `graphify global add`, and need a per-repo tag. A normal `extract` never runs them. They connect shared library types across repos, not RPC clients to servers.
- **Confidence labels:** only `EXTRACTED`, `INFERRED`, `AMBIGUOUS` (`validate.py:5`). No compiler, LSP, or SCIP verification: `scip_ingest.py` says "Not wired to the CLI".
- **No handling of generated or vendored code** (`detect.py` skip list has no `genproto` or vendor entry). `.graphifyignore` exists and can exclude them.
- **Extension seam:** `resolver_registry.py` (`LanguageResolver(name, suffixes, resolve)`), run after extraction. No external plugin API, so new passes mean a PR or our own post-processing of `graph.json`.

Conclusion: cross-service edges are an open gap in the open-source CLI. The README markets "cross-repo links" as a hosted feature.

### Root cause of the wrong edges

`go_dispatch.py:113-119` infers Go `implements` from method name sets. It requires the same package only when the interface has an unexported method. gRPC **client** interfaces have only exported methods, so each `XServiceClient` interface matches the `xServiceClient` struct in every service's vendored `genproto` copy. Server interfaces carry the unexported `mustEmbedUnimplemented...`, so they stay in one package.

### Edge precision audit

Command: `uv run kenning audit sample targets/microservices-demo/graphify-out/graph.json --out notes/edge_audit/inferred-50.yaml` (seed 20261216), verdicts in that file, summary with `uv run kenning audit summary notes/edge_audit/inferred-50.yaml`.

| Sample (50 of 769 INFERRED) | Correct | Wrong | Precision |
|---|---|---|---|
| `calls` | 10 | 0 | 100% |
| `dispatches_to` | 21 | 18 | 54% |
| `indirect_call` | 1 | 0 | 100% |
| **All** | **32** | **18** | **64%** (95% interval roughly 50% to 76%) |

Exact count over the whole population (not a sample): of 619 `dispatches_to` edges, 360 cross Go package boundaries. 336 link two vendored `genproto` copies and 18 link one service's generated interface to another service's hand-written server: all 354 are wrong. The other 6 link a service's own generated server interface to its real server method (for example `checkoutservice/genproto` `PlaceOrder` to `checkoutservice/main.go:230`), which is correct.

A telling detail: some of the 18 wrong cross-service edges point from one service's generated interface to another service's real server (for example `frontend/genproto` `PlaceOrder` to `checkoutservice/main.go`). As a type edge that is wrong, yet it is close to the cross-service edge an agent needs. Name matching stumbles onto it by accident, with the wrong relation and no protection against name collisions. A protocol aware extractor would produce it on purpose, labeled and traceable to the proto service definition. So **at least 354 of 769 INFERRED edges (46%) are wrong**, consistent with the sample.

Verdicts are a first pass by Claude from the code lines in the sheet; owner spot check pending.

### What this means for the plan

- Kill rule check (`PLAN.md` section 10): INFERRED precision is far below 90%, so **Phase 3 (precision layer) stays**.
- The wrong edges have one cause, so a targeted fix is possible: for implicit Go `implements` across packages, require import evidence (the implementer's package imports the interface's package) or matching parameter types. A package equality rule alone would be too strict, since Go types legitimately implement interfaces from other packages (for example `io.Reader`).
- Two small upstream contributions look worthwhile and low risk: (1) the `go_dispatch` cross-package check, (2) default handling of generated protobuf code. Drafts go in `notes/upstream/` for the owner to send.
- Cross-service stitching (gRPC client to server, HTTP client to route, env var to service address) has no open-source equivalent and overlaps the paid product, so it fits better as Kenning's own layer on `graph.json`.
