# I Gave AI Agents a Code Graph for a 3.7 Million Line Repo. Plain Grep Won.

*Draft 1, 2026-12-17. Numbers come from `notes/results_v2.md`, `notes/phase0_results.md` and `notes/calibration_v2.md`. Figures to add are marked [FIGURE].*

## The short version

AI coding agents are supposed to get lost in big codebases, so the popular fix is to give them a map: a code graph of every function and how it connects. I built an evaluation to test that idea properly, on repos from 200 files up to Grafana's 3.7 million lines and 47 owning teams, with 900+ agent runs graded blind.

The map did not help. A frontier agent with plain text search (grep) scored 0.89 to 0.95. Adding a popular open source code graph made it slightly worse overall and cost about a third more tokens per correct answer. A model ten times cheaper did just as well with grep. Even tools I designed for the agent's weak spots looked like a win on one question set and then failed to replicate on fresh questions.

The most useful thing I built turned out to be the evaluation itself.

## Why I built this

I wanted to know how big companies help AI understand huge codebases. Inside Google and Meta, code search, precise cross references (Kythe, Glean), build graphs (Bazel, Buck) and ownership files work together. Open tools give agents only a slice of that. My plan was to add the missing pieces, especially links between services (RPC calls, queues, feature flags), and prove they helped.

The first rule I set: measure before building. That rule ended up deciding the whole project.

## A few terms, in plain English

- **Agent:** an AI model that works in a loop, running tools like search and file reads until it can answer.
- **grep:** plain text search. Fast, always up to date, knows nothing about code structure.
- **Code graph:** a precomputed map of functions, files and the calls between them.
- **Edge:** one link in that map, such as "function A calls function B".
- **CODEOWNERS:** a file that says which team must review changes to which paths.
- **Blind grading:** the person (here, a separate AI grader) scoring an answer cannot see which setup produced it.

## The setup: an evaluation you can trust

Every run got a fresh copy of the target repo at a pinned commit, outside my own project folder. That matters: Claude Code reads instruction files from parent folders, and an early version would have leaked my own project notes into the baseline. Each session was given exactly four tools (Read, Grep, Glob, Bash), and every run's startup log was checked automatically for anything extra. Across all runs: 0 errors and 0 isolation leaks.

Three setups ("arms"):

1. **Baseline:** Claude Code with grep and file reads.
2. **Graph:** the baseline plus Graphify, a popular open source code graph tool, installed the official way.
3. **Kenning tools:** the baseline plus two small tools I built (below).

Questions came in tiers: simple lookups, meaning based search, multi step traces, cross service links, team ownership, "which files must change" tasks, and questions about code that was removed or moved. Every answer key was checked against the code, with the evidence recorded, before any run.

[FIGURE: the seven question tiers with one example each]

## The plot twist: the baseline was already near perfect

On the first repo, Google's Online Boutique (about 200 files), the baseline scored between 0.87 and 1.00 per tier. Fine, small repo. So I moved to the OpenTelemetry Demo (75,000 lines, 8 languages, Kafka, feature flags) and then Grafana (3.7 million lines, 17,800 hand written code files, 47 teams, 423 commits in a single week).

The baseline scored about 0.93 and 0.89. A frontier agent with grep did not get lost, even there. Its few misses clustered in two places: working out which team owns a file when ownership rules override each other, and treating leftovers of deleted code as live.

## Putting the graph to the test

On 348 runs across both large repos, three repeats each:

| Repo | Baseline | With Graphify | Tokens per correct answer |
|---|---|---|---|
| OpenTelemetry Demo | 0.951 | 0.914 | 56k vs 76k (+35%) |
| Grafana | 0.887 | 0.849 | 81k vs 106k (+31%) |

[FIGURE: score by tier, baseline vs graph, both repos]

The graph helped a little on Grafana's cross service questions (0.89 vs 0.81) and hurt elsewhere, most on ownership (0.57 vs 0.90). It was also slower everywhere.

Looking inside the graph explained part of it. On Online Boutique, it had no edges at all between the hand written code of different services. And 354 of its 769 guessed edges (46%) were wrong. Every Go service keeps its own copy of the generated RPC code, and the tool linked those copies to each other by method name. A wrong edge is worse than a missing one: an agent that trusts the map stops searching.

## What about a cheaper model?

Maybe graphs help weaker agents more. I reran the same questions with Haiku, a much smaller model:

| Repo | Sonnet baseline | Haiku baseline | Cost per run |
|---|---|---|---|
| OpenTelemetry Demo | 0.951 | 0.981 | about $0.06 vs $0.007 |
| Grafana | 0.887 | 0.919 | about $0.09 vs $0.008 |

Haiku read more but matched or beat the bigger model at about a tenth of the cost. The graph did not help it either. (Caveat: one repeat for Haiku against three for Sonnet.)

## My own tools: a win, a loss, and a non replication

The data pointed at two weak spots, so I built two small, deterministic tools:

- `owners <path>`: exact CODEOWNERS resolution, with the rule that decides and the rules it overrides.
- `usages <name>`: every place a name appears, grouped into code, tests, generated files, config, docs and history, with a verdict: live, config only, or residual.

On a hard question set aimed at those weak spots, the results looked great for ownership (baseline 0.73, my tools 0.93) and bad for removed code (0.96 down to 0.79). The removed code drop had two causes. First, a real bug: my tool missed readers that use generated names for a flag (a `FlagX` constant in Go, a `useFlagX` hook in TypeScript), so it called live flags dead. Second, even when the tool was right, agents trusted the verdict and stopped reading the code the question asked about.

I fixed the bug, changed the instructions to "read the code the question names; a tool verdict is not an answer", and ran a clean test on fresh questions written by an agent that never saw my tools. Result: baseline 0.917, my tools 0.883. The ownership win did not replicate; both setups got three of four ownership questions right, and the gap was one question both mostly failed. The over trust problem was gone. Net effect on clean questions: none measurable.

## Ten times my answer key was wrong

The most humbling part. Blind graders flagged answers that disagreed with my answer key, and I checked each one against the code. Ten times, the agent under test was right and the key was wrong or asked for more than the question did. One example: my key said the frontend never validates card numbers; one line in `validator.go` does. Every fix was recorded with a date and applied to all setups the same way. One fix that would have raised my own tool's score is still waiting for a second opinion instead of being applied quietly.

My own scoring tools had bugs too: they counted .NET lock files as calls between services, ignored files at the repo root, and could not read file names without an extension. Each one would have flattered or punished a setup unfairly.

## Where it still falls short

- Two large repos and one small one is not every codebase. Monorepos with heavy code generation or many languages per service might behave differently.
- The agent was not given LSP (precise go to definition), which would likely make the baseline even stronger.
- Grades are first pass AI grades with human spot checks, not full human review.
- Questions are read only. Making and testing real multi file changes is the next frontier.

## Questions you might be asking

**Why not a vector database?** Semantic search finds code that sounds similar; most hard questions here were about connections and rules, and the baseline already handled meaning based questions well.

**Why Graphify?** It is popular, open source, fast (Grafana's 177,000 node graph built in about 4 minutes) and installs into Claude Code officially. It is a fair representative of "give the agent a graph".

**Is this reproducible?** Every target is pinned to a commit, every question file records how its answer was verified, and every run records the model, tool versions and prompt version. The harness is one command: `kenning run`.

**What did it cost?** The runs used a Claude subscription rather than a pay per token API. The tool reported estimated costs of a few cents per run; for example, the 120 run first phase was about $5.80 estimated.

## What I would tell a team today

1. Before buying or building a code index for your agents, measure your agent with plain search on your own questions. It may already be good enough.
2. Every tool must earn its tokens. A third more tokens for no gain is a real cost at scale.
3. A confident tool can make an agent lazier. Tool output should say what it does not know.
4. Model choice may matter more than tooling: a cheaper model with grep matched the bigger one here.
5. Your eval will lie to you in small ways. Blind grading and checking every disagreement against the code is what kept this one honest.

## The tech stack

Python 3.12, uv, ruff, mypy (strict), pytest (115 tests), Claude Code in headless mode, Graphify, tree-sitter, ripgrep, GitHub Actions. Targets: Online Boutique, OpenTelemetry Demo, Grafana.

*Code and data: https://github.com/Govindrm7/kenning-graph*
