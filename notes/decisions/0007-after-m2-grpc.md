# 0007: After the M2 clean test (gRPC links did not help)

Date: 2026-12-17   Status: proposed (owner to decide); kill rule in `PLAN.md` section 10 met

## What the data says

- gRPC links are easy for a frontier agent with grep: proto contracts are explicit and named. Baseline 1.00 on five of six fresh gRPC questions; the `rpc` tool did not raise the score (0.80 vs 0.83 baseline, `notes/results_v2.md` section 2c).
- The cross-service failures that remain, for every arm, are links with no shared contract: a Go service sending a generated proto message to a Rust service as JSON (the rename breaks it silently), callers reached through HTTP routes, and Kafka consumers of a message field.
- Every Kenning tool so far has shown the same side effect: its output becomes the edge of the agent's search (removed code T7-04, ownership T5-04, now T4-01).

## Options

| | A: Contract-free link finder (HTTP routes, JSON payloads, Kafka topics), output framed as starting points | B: Stop building tools; publish the evaluation and its negative results | C: Change delivery instead of content (for example, inject a short "also check" list into the prompt rather than a tool) |
|---|---|---|---|
| Targets a measured failure | Yes, exactly the T4-07, T4-09, T4-10 pattern | n/a | Yes, the search narrowing side effect |
| Risk | Same narrowing effect; HTTP and JSON links are hard to match precisely | None | Harder to keep the comparison fair |
| Cost | 3 to 5 days plus a fresh question set | About 1 to 2 days for the article | 2 to 3 days |
| How we know it failed | Fresh HTTP, JSON and Kafka questions not improved by 0.2 | n/a | No gain on fresh questions |

## Recommendation

B now, A only as a clearly scoped follow up. Four clean or semi clean tests in a row show that a frontier agent with grep is hard to beat on read only questions, and that tool output tends to narrow its search. That is a publishable result with careful evidence behind it. If you want to keep building, A is the only option that targets where agents actually failed, and it should be tested on fresh questions written blind to the tool, as before.

Pending: the local model round (`ob-local-qwen3`) may change this picture for weaker agents.
