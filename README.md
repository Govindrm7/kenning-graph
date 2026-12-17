# Kenning Graph

Can a code graph with real cross-service edges and verified edge precision help coding agents understand large multi-service codebases better than grep plus LSP?

A *kenning* is an Old English and Norse figure of speech that names a thing by what it is connected to ("whale-road" for the sea). Kenning Graph does the same for code: it describes each function and service by its edges, across service boundaries.

This repo builds on [Graphify](https://github.com/Graphify-Labs/graphify) and measures the answer with an eval on Google's [Online Boutique](https://github.com/GoogleCloudPlatform/microservices-demo).

**Status:** Phase 0 (eval harness and baseline). See [PLAN.md](PLAN.md).

**First result:** on Online Boutique, Graphify's graph has 0 edges between hand-written files of different services, and 354 of its 769 inferred edges link duplicated generated stubs rather than real calls. Details in [notes/graphify_findings.md](notes/graphify_findings.md).

## Quick start

```bash
uv sync                                  # Python env and dev tools
bash scripts/setup_target.sh             # Online Boutique at the pinned commit
uv tool install graphifyy                # Graphify CLI
(cd targets/microservices-demo && GRAPHIFY_BACKEND=none graphify extract . --code-only)
uv run kenning validate                  # ground truth matches the target
uv run kenning stats targets/microservices-demo/graphify-out/graph.json
uv run kenning run --dry-run             # plan the eval without spending anything
uv run pytest
```

## Layout

| Path | What |
|---|---|
| `PLAN.md` | Phases, eval design, kill rules |
| `AGENTS.md` | How agents (and people) work in this repo |
| `eval/questions.yaml` | 20 questions in 4 tiers with ground truth |
| `src/kenning/` | The `kenning` package: eval harness now, extractors and precision later |
| `scripts/` | Target setup |
| `notes/` | Dated findings with the commands that produced them |
| `.claude/skills/` | Skills for design review, production code, agent instructions, eval work |

## License

MIT (to be added).
