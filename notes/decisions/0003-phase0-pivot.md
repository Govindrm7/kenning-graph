# 0003: What to do after a ceiling result in Phase 0

Date: 2026-12-16   Status: proposed (owner to decide)

## Problem

Phase 0 (`notes/phase0_results.md`) shows the baseline at the ceiling on Online Boutique: 0.87 to 1.00 per tier, with Graphify adding 17% to 46% tokens and no measurable accuracy gain. An eval that the baseline aces cannot show whether any graph helps, so Phase 2 would be built blind.

## Baseline today

Grep plus Read in Claude Code answers lookup, multi-hop and cross-service questions in 2 to 4 tool calls on a 200 file repo. The plan's premise is that agents struggle in **large** codebases; Phase 0 did not test that premise, because the repo is small.

## Options

| | A: Harder target and harder questions (recommended) | B: Keep the repo, switch to a weaker model | C: Build Phase 2 anyway |
|---|---|---|---|
| Tests the real premise (scale) | Yes | No | No |
| Headroom for a graph to show value | Likely | Some, but for small models only | None measurable |
| Cost | About 2 to 3 days: new target, new questions, reuse the harness unchanged | Hours | 1 to 2 weeks |
| How we know it failed | Baseline still above 0.85 on the hard tiers | Small model also near ceiling | n/a |

## Recommendation: A, with B as a cheap side check

**1. Add a larger, messier target.** Candidates, to confirm by size and build before choosing:

- **OpenTelemetry Demo** (open-telemetry/opentelemetry-demo): about 15 services in about 12 languages, gRPC plus HTTP plus Kafka, and feature flags through flagd. It exercises exactly the non-code dependencies in the plan (queues, flags, env vars). Its descent from Online Boutique also lets questions be compared across both.
- A **large monorepo** for scale (for example a big Go codebase with many packages), to test "agent gets lost" directly.

**2. Calibrate questions against the baseline before freezing them.** Draft about 40 candidate questions, run Arm 1 once on each (cheap), and keep the ones where the baseline scores below about 0.7, plus a few easy controls so regressions still show. Favor the types grep handles worst:

- impact across 3 or more hops ("if Kafka is down, which user flows fail and why")
- field level impact across languages
- flag and env var driven behavior ("what changes when flag X is on")
- links that exist only in config (service addresses, queue topics, routes)

**3. Make efficiency a headline metric** next to accuracy: tokens, tool calls, and seconds per correct answer.

**4. Soften the strict symbol rule.** Right file and line inside the right function should count as the function, since 7 of 8 non-correct Phase 0 grades were exactly that. Recorded as a rubric change, applied to all arms.

**Side check (B):** rerun the 20 Online Boutique questions with a smaller model (Haiku) on both arms. It takes about 20 minutes and shows whether graphs help weaker agents.

## Evidence and kill criteria

- If the calibrated hard questions still leave the baseline above 0.85 on a large target, the premise is weak for frontier agents. Pivot the project toward efficiency (same answers, fewer tokens) or toward smaller models.
- If the baseline drops below 0.7 and Arm 2 does not close the gap, that gap is the opening for Phase 2.

## Decision and next step

Owner to choose. With A: survey OpenTelemetry Demo (size, languages, services) and draft the candidate questions, at no cost; then a calibration run of Arm 1 only.

## Verified vs assumed

- Verified: Phase 0 numbers, run health, the grading revision (`notes/phase0_results.md`).
- Assumed: OpenTelemetry Demo's service and language counts (from memory, to confirm by cloning); that harder question types lower the baseline (to measure).
