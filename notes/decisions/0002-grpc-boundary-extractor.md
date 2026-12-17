# 0002: gRPC boundary extractor (Phase 2, first extractor)

Date: 2026-12-16   Status: proposed (finalize after Phase 0 results)

## Problem

Tier 4 questions ask how services connect: who calls an RPC, which code serves it, what breaks when a proto message changes. Graphify's graph has 0 edges between hand-written files of different services on Online Boutique, and its name matched `dispatches_to` edges across services are wrong (`notes/graphify_findings.md`). An agent therefore has to rediscover every RPC link with grep in every session.

## Baseline today (what we tried)

Pilot runs (`eval/results/pilot-2.jsonl`) show grep is already good at the simple case. For "who calls PaymentService.Charge", Arm 1 found the caller in 2 to 3 tool calls (`grep NewPaymentServiceClient`). **So an extractor that only answers "who calls RPC X" may not beat the baseline.** The value has to come from what grep makes slow or unreliable:

- **Many hops.** "If currency is down, what fails?" needs callers of callers across 3 services.
- **Field level impact.** "Rename `CartItem.quantity`" needs accessor names that differ per language (`GetQuantity()`, `.Quantity`, `quantity`, Jinja `item.item.quantity`).
- **Indirect links.** A client connection created from an env var in one function and used in another, or HTTP calls to an address from config.

Phase 0 results per question will confirm or refute this. If Arm 1 already scores high on Tier 4, this design shrinks or stops (kill rule in `PLAN.md` section 10).

## Options

| | A: Protocol aware extractor on our side (recommended) | B: Patch Graphify's resolvers upstream | C: Runtime traces only |
|---|---|---|---|
| Fixes | Missing cross-service edges, field impact | Same, inside Graphify | Missing edges, but only for exercised paths |
| Correctness risk | Low: both ends matched to a proto definition | Same | Very low for what it sees, blind to the rest |
| Security | Parses text only | Same | Needs running the target app |
| Build cost | About 1 week for Go, Python, Node; C# and Java after | Higher: large codebase, review cycle, overlaps paid product | Needs Kubernetes setup |
| Run cost | Seconds per build | Same | Minutes, plus infrastructure |
| Scales to 100k files | Yes: index protos once, one pass per file | Yes | Depends on traffic |
| How we know it failed | Arm 3 does not beat Arm 2 on Tier 4 | Same | Same |

C stays planned as Phase 5 (`OBSERVED` edges) and as a ground truth check for A.

## Design of option A

**1. Proto facts.** Parse `.proto` files into services, RPCs, messages and fields. Proto3 is a small grammar; use a dedicated parser with tests (or tree-sitter if a maintained proto grammar fits), and fail with file and line on anything unsupported. Deduplicate copies of the same proto by `package` plus content hash, so vendored copies collapse to one definition.

**2. Client call sites, per language** (tree-sitter queries):

| Language | Client creation | Call |
|---|---|---|
| Go | `pb.New<Service>Client(conn)` | `.<Rpc>(ctx, ...)` on that value, inline or via a variable |
| Python | `<module>_pb2_grpc.<Service>Stub(channel)` | `stub.<Rpc>(...)` |
| Node | `new <pkg>.<Service>(addr, creds)` | `client.<rpc>(...)` |
| C# | `new <Service>.<Service>Client(channel)` | `client.<Rpc>Async(...)` |
| Java | `<Service>Grpc.newBlockingStub(channel)` | `stub.<rpc>(...)` |

**3. Server handlers, per language:**

| Language | Registration | Handler |
|---|---|---|
| Go | `pb.Register<Service>Server(srv, impl)` | methods of `impl`'s type named like the RPC |
| Node | `server.addService(<x>.<Service>.service, {rpc: fn})` | the mapped function |
| Python | `add_<Service>Servicer_to_server(impl, server)` | methods of `impl`'s class |
| Java | `extends <Service>Grpc.<Service>ImplBase` | overriding methods |
| C# | `: <Service>.<Service>Base` | `override` methods |

**4. Edges written** (all with `_origin: "kenning:grpc"`, `source_file`, `source_location`):

- client function `calls_rpc` proto RPC node
- proto RPC node `served_by` handler function
- derived: client function `rpc_calls` handler function, `context: "cross_service"`
- later in Phase 2: function `uses_field` proto field, for field level impact

Confidence: `EXTRACTED` only when both the client stub and the server registration match the same proto service; anything matched by name alone is `INFERRED` and says so.

**5. Output.** Never modify Graphify's `graph.json`. Write `graph.kenning.json` = Graphify graph + our nodes and edges, valid for Graphify's own `query`, `path`, `affected` commands. Arm 3 = Arm 2 with this graph.

## Risks

- Clients wrapped in helpers or dependency injection: start with direct patterns, measure coverage on Online Boutique (target: every RPC client in `src/*` found), report misses rather than guess.
- Streaming RPCs and reflection based clients: out of scope for the first version, counted and reported.
- Two services with the same proto service name in different packages: key everything by proto `package` plus service name.

## Evidence and kill criteria

- Coverage: every `pb.New*Client` / stub / registration in Online Boutique matched (checked by a test against grep counts).
- Precision: 100% of `kenning:grpc` edges correct in a hand audit (`kenning audit sample --confidence EXTRACTED` filtered to our origin).
- Value: Arm 3 beats Arm 2 by at least 0.2 mean score on Tier 4, with no tier worse. If not, stop and rethink (`PLAN.md` section 10).

## Decision and next step

Pending Phase 0 results. If Tier 4 shows a gap, build Go client and server matching first (4 of 11 services, including the frontend and checkout, which make most calls), then Python and Node.

## Verified vs assumed

- Verified: Graphify has no gRPC stitching (source review); client and server patterns for Go, Python and Node exist as listed in Online Boutique (`src/checkoutservice/main.go`, `src/recommendationservice/recommendation_server.py`, `src/paymentservice/server.js`, `src/currencyservice/server.js`).
- Assumed: C# and Java patterns as listed (to check in `src/cartservice` and `src/adservice` before building); that multi-hop and field questions are where grep struggles (Phase 0 will show).
