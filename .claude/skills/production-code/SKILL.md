---
name: production-code
description: Write or review Python code so it is reliable, secure, and scalable, using the standards real infrastructure teams apply to code that parses untrusted repositories. Use this whenever you write a new module, extractor, script, eval runner, or MCP server tool in this repo, whenever you review a diff, and whenever the user asks for code that is "production ready", "robust", "secure", or "scales", even for a small script.
---

# Production code

This repo parses other people's code and feeds the result to agents that act on it. That shapes the priorities: hostile input is normal, a silent wrong answer is worse than a crash, and output must be reproducible so the eval means something.

Use the three passes below. The first takes two minutes and prevents most rework.

## Pass 1: before writing

Answer these in a sentence each, in your head or in the PR description:

1. **Inputs and trust.** Where does the data come from? Anything under `targets/` is untrusted.
2. **Output contract.** What exactly does this produce, and who consumes it? (Graphify `graph.json`, an eval result file, an MCP response.) Write the type first.
3. **Failure behavior.** For each kind of bad input, does it raise, skip and count, or degrade? Decide now, not when a test fails.
4. **Size.** What happens at 100 times today's input? Which loop becomes the problem?
5. **Test.** What is the smallest real example that proves it works? Copy it from the target repo into a fixture.

## Pass 2: while writing

### Structure

- Pure functions for logic (text in, dataclasses out); a thin layer does file IO, CLI parsing, and JSON writing. This keeps tests free of temp directories and makes the logic reusable by the MCP server.
- Typed data: `@dataclass(frozen=True, slots=True)` or `TypedDict` for records. Type hints everywhere; no `Any` in public signatures.
- Small modules with one job. If a file passes about 300 lines, look for a seam.
- Use the standard library first. Every new dependency is attack surface and maintenance; justify it in one line.

### Reliability

- Deterministic output: sort collections before writing; `json.dumps(..., sort_keys=True, indent=2)`; no timestamps inside data files except in a dedicated metadata field.
- Idempotent: running twice gives the same result, never duplicated edges.
- Errors carry context: `raise ExtractionError(f"{path}:{line}: expected service block")`. Catch narrow exception types; never bare `except:`. If you skip input deliberately, count it and report the count at the end.
- Logging via `logging`, not `print`, for anything that is not the program's real output.
- Timeouts on every subprocess and network call.

### Security

- Never execute, import, or build target code. Parse as text or with tree-sitter.
- No `eval`, `exec`, `pickle.load` on untrusted data, `yaml.load` (use `safe_load`), or `shell=True`.
- `subprocess.run([...], timeout=..., check=True, capture_output=True)` with an argument list; never interpolate paths into a shell string.
- Paths: `p = (root / rel).resolve()` then confirm `p.is_relative_to(root.resolve())`. Do not follow symlinks out of the repo.
- Secrets: record names of env vars and secrets, never values. Never write file contents of `.env`, `*secret*`, or credentials files to logs, results, or the graph.
- Bound everything an attacker controls: file size (skip files over a limit and count them), recursion depth, regex input (avoid patterns with nested quantifiers that can backtrack badly).
- MCP tools: read only by default, validate and bound every argument, cap response size, return errors that explain what to do next.

### Scalability

- Stream: iterate files with a generator; do not read the whole repo into a list of strings.
- Index, then look up: build dicts keyed by name or file once, instead of scanning all nodes inside a loop over nodes.
- Cache by content hash so unchanged files are skipped on rerun.
- Expose limits (depth, max results, token budget) as parameters with sane defaults, and say in the output when a limit was hit.

## Pass 3: before calling it done

Run and report the result of each:

```bash
uv run ruff check . && uv run ruff format --check .
uv run mypy scripts extractors precision eval
uv run pytest
```

Then check:

- [ ] Tests include at least one malformed or hostile input, not only the happy path.
- [ ] Output is byte identical across two runs on the same input.
- [ ] No secret values, absolute home paths, or personal data in output files.
- [ ] Every new edge has `_origin`, `source_file`, `source_location`, and a confidence tag (see AGENTS.md).
- [ ] Comments explain why, not what. No dashes as punctuation in comments or docs.
- [ ] You can state the complexity of the main loop.

If any check could not run, say so explicitly in your summary instead of implying success.

## Reviewing someone else's diff

Read it in this order, because earlier problems make later ones moot: correctness against the output contract, security of input handling, failure behavior, determinism, performance, then style. Report findings with file and line, the concrete input that triggers the problem, and a suggested fix. Separate "must fix" from "nice to have".
