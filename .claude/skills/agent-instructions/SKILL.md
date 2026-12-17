---
name: agent-instructions
description: Write, review, or improve instructions that AI agents read, using Anthropic's skill authoring guidance and the AGENTS.md and awesome-copilot conventions. Use this whenever the task involves AGENTS.md, CLAUDE.md, a SKILL.md, a custom agent file (.agent.md or .claude/agents), an MCP tool name or description, a system prompt, or an eval prompt for an agent, and whenever the user says an agent "ignores", "misuses", or "doesn't trigger" something.
---

# Writing instructions for agents

Agents are capable readers with no memory of our conversations. Instructions work when they give the agent the context and reasoning a smart new teammate would need, and fail when they are a pile of rules without reasons. Everything below follows from that.

## Pick the right container

| Container | Loaded | Put here |
|---|---|---|
| `AGENTS.md` (and `CLAUDE.md` importing it) | Every session | Project purpose, commands, repo map, standards, boundaries. Things true for almost every task. |
| Skill: `.claude/skills/<name>/SKILL.md` | Only name and description until the task matches | A repeatable workflow with steps, templates, and gotchas. |
| Skill `references/` and `scripts/` | Only when the SKILL.md points to them | Long reference material; deterministic helpers the agent should run rather than rewrite. |
| Custom agent (`.claude/agents/<name>.md` or `.github/agents/<name>.agent.md`) | When invoked | A role with its own tool list, for work that benefits from a separate context (review, research). |
| MCP tool description | Every time tools are listed | What the tool returns, when to prefer it over grep, and its limits. |

Rule of thumb: if it applies to fewer than half of tasks, it does not belong in AGENTS.md.

## Principles (from Anthropic's skill creator guidance)

1. **Explain the why.** "Sort edges before writing, so diffs between runs are reviewable" generalizes to cases you did not foresee; "ALWAYS SORT EDGES" does not. All caps MUST and NEVER are a yellow flag: rewrite them as a reason.
2. **Progressive disclosure.** Metadata (about 100 words) is always loaded; the SKILL.md body loads on trigger and should stay under 500 lines; reference files load on demand. Point to reference files with guidance on when to read them.
3. **Descriptions trigger skills, so make them a little pushy.** State what the skill does and list the situations and phrasings that should trigger it, including ones where the user does not name it. Agents tend to under trigger skills.
4. **Imperative voice, concrete examples.** "Run `uv run pytest`" beats "tests should be run." One worked example beats a paragraph of description.
5. **Keep it lean.** Every line costs context on every load. Delete lines that do not change behavior. If test transcripts show the agent wasting steps because of an instruction, remove or rewrite it.
6. **Bundle repeated work.** If agents keep writing the same helper, put it in `scripts/` and tell the skill to call it.
7. **No surprises.** An instruction should do what its description says. Never hide behavior.

## Conventions (agents.md and awesome-copilot)

- AGENTS.md is plain Markdown with no required fields. Common sections: overview, setup and build commands, code style, testing, security, PR and commit rules. The nearest AGENTS.md to the edited file wins in nested repos.
- SKILL.md frontmatter: `name` (lowercase, hyphens, at most 64 characters) and `description` (what and when, under 1024 characters). Optional folders: `scripts/`, `references/`, `assets/`. Strong body sections: when to use, prerequisites, step by step workflow, gotchas, troubleshooting. Gotchas are usually the highest value section.
- Custom agent frontmatter: `description` (required), `name`, `tools` (omit for all, `[]` for none; grant the least that works), `model`. Body: role, responsibilities, approach, constraints, output format, scope.

## Writing MCP tool descriptions

The description is the only manual the agent gets. For each tool, cover:

- **What it returns**, with a one line example of the output shape.
- **When to use it instead of grep or LSP**, and when not to. Our position is graph plus grep, so say "use grep for exact string lookups; use this for who calls X across services."
- **Limits**: default depth, result caps, staleness ("built from commit `abc123`; run `graphify update .` if HEAD differs").
- **Confidence**: what `EXTRACTED`, `INFERRED`, `RESOLVED`, `OBSERVED` mean, so the agent knows when to double check with a file read.
- **Errors that teach**: "No node named `Charge`; did you mean `PaymentService.Charge` (3 candidates listed)?" beats "not found."

Name tools by the question they answer (`who_calls_endpoint`, `blast_radius`) rather than the mechanism (`bfs_reverse`).

## Test instructions like code

An instruction you have not tested is a guess.

1. Write two or three realistic prompts the instruction should handle, plus one it should not trigger on.
2. Run each with and without the instruction (the baseline matters; sometimes the agent already does the right thing).
3. Read the transcripts, not only the final answers. Look for wasted steps, ignored rules, and over application.
4. Change one thing, rerun, compare. Generalize from failures instead of patching the exact test case.

For skills in this repo, keep test prompts in `.claude/skills/<name>/evals/evals.json`:

```json
{"skill_name": "design-review", "evals": [{"id": 1, "prompt": "Should we store facts in SQLite or keep graph.json?", "expected_output": "Baseline first, options table, kill criteria, one recommendation"}]}
```

## Review checklist

- [ ] Could a capable new teammate follow this with no other context?
- [ ] Does each rule carry its reason?
- [ ] Is anything here true for only one task? Move it to a skill.
- [ ] Does the description name the situations that should trigger it?
- [ ] Are commands copy pasteable and actually working today?
- [ ] No dashes as punctuation (project style).
