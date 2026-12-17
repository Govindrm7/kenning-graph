---
name: design-review
description: Review a design, plan, architecture, or feature idea the way a senior engineer would before committing time to it, and write the result as a short decision record. Use this whenever the user asks to plan a phase, design a component, choose between approaches, decide whether an idea is worth building, compare against an existing tool, or write an ADR, and also when they ask "is this a good idea", "how should I build X", or "what am I missing", even if they never say the word review.
---

# Design review

The goal is a decision the owner can defend in six months, backed by evidence, with the cheapest next step that would change their mind. A generic pros and cons list does not meet that bar. A good review often makes the plan smaller.

## Workflow

Work through the steps in order. Skipping step 2 is the most common way reviews go wrong, because every idea looks good next to a strawman.

### 1. Restate the problem in one paragraph

Who has the problem (a coding agent, the owner, a reviewer of the eval), what question they cannot answer today, and how we would measure success. In this repo, success should map to a tier in `eval/questions.yaml`. If you cannot write this paragraph, stop and ask; the design is not ready to review.

### 2. Find the strongest existing alternative

Before evaluating the proposal, describe what the user could do today with no new code: grep, LSP, Graphify commands (`graphify affected`, `callers`, `query`, `path`), or a known tool (Glean, SCIP, Sourcegraph). Try it when you can and report what happened. The proposal has to beat this, not an imaginary naive baseline.

### 3. Lay out two or three real options

Include "do nothing" or "use the existing tool" as one of them. For each, give the core idea in two sentences and fill this table:

| | Option A | Option B | Option C |
|---|---|---|---|
| Fixes which failure mode (wrong / missing / stale edge, context flood, cost, latency) | | | |
| Correctness risk | | | |
| Security risk (untrusted input, secrets, execution) | | | |
| Cost to build (days) | | | |
| Cost to run (time, money, maintenance) | | | |
| Scales to 100k files? Why | | | |
| How we would know it failed | | | |

### 4. Stress the leading option

Ask the questions a skeptical staff engineer would ask:

- What input breaks it? (dynamic dispatch, generated code, runtime built strings, monorepo with duplicated code)
- What happens when it is wrong? Does an agent notice, or does it trust a false edge?
- What does it depend on that might change? (Graphify's schema, a language server, a build that must succeed)
- What is the operational burden? Who reruns it, how often, and what goes stale?
- Is there a version of this that is 10 times smaller and still answers the question?

### 5. Define evidence and kill criteria

State the experiment that decides it, the number that means "keep going", and the number that means "stop". Tie these to the kill rules in `PLAN.md` section 10 where they apply.

### 6. Recommend

Pick one option. Give the smallest next step (ideally under a day of work) that produces a measurement.

## Output format

Write the review to `notes/decisions/NNNN-short-title.md` when the owner wants it kept, otherwise reply inline. Use this structure:

```markdown
# NNNN: <decision title>
Date: YYYY-MM-DD   Status: proposed | accepted | rejected | superseded

## Problem
## Baseline today (what we tried, what happened)
## Options (table)
## Risks of the recommended option
## Evidence and kill criteria
## Decision and next step
## Verified vs assumed
```

The last section lists which claims you checked (with file paths or commands) and which you are assuming. Reviewers trust a review more when they can see its limits.

## Gotchas

- Do not accept the framing of the question without checking it. "Should we use Neo4j or SQLite?" may hide the real question, "do we need a graph database at all?"
- Do not survey endlessly. Three options are plenty; give a recommendation.
- Numbers over adjectives. "354 of 769 INFERRED edges link duplicated generated stubs" persuades; "many edges look wrong" does not.
- Cite file paths and line numbers for any claim about code.
- Respect the current phase. A brilliant Phase 4 idea during Phase 0 goes in `notes/ideas.md`, not into the build.
