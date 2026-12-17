# How large engineering organizations index code and point AI at it

Date: 2026-12-16. Sources are public papers, books and engineering blogs. Details after mid 2026 may be missing; re-check the links before citing this in public.

## 1. The building blocks everyone ends up with

Large organizations converge on the same five layers, built at different times for humans first and reused for AI later.

| Layer | What it answers | Public examples |
|---|---|---|
| **Fast text search** | "Where does this string or regex appear?" in milliseconds over billions of lines | Google Code Search; Zoekt (trigram index, used by Sourcegraph and GitLab); GitHub's code search engine ("Blackbird", 2023); Livegrep |
| **Precise cross references** | "Where is this defined, who references it?" with compiler accuracy | Google **Kythe** (open source); Meta **Glean** (open source, 2024); Sourcegraph **SCIP**; Microsoft **LSIF/LSP** |
| **Build and dependency graph** | "What depends on this target, what must rebuild and retest?" | Google Blaze/**Bazel**; Meta **Buck2**; Twitter Pants |
| **Ownership and metadata** | "Who owns this, who must review?" | Google `OWNERS` files; GitHub `CODEOWNERS`; Kubernetes OWNERS per directory |
| **Change tooling at scale** | "How do I change 10,000 files safely?" | Google **Rosie** (splits a large change into per-owner pieces, *Software Engineering at Google*, ch. 22); Uber **Piranha** (automated stale feature flag removal); Meta and Google codemod tooling |

The lesson for us: **precise references, the build graph, and ownership already exist inside big companies, as separate systems.** AI assistants mostly consume the first one or two. Few join all five for an agent.

## 2. Company by company (what is publicly documented)

- **Google.** One monorepo (Piper), described in "Why Google Stores Billions of Lines of Code in a Single Repository" (CACM, 2016). Kythe powers cross references in Code Search. Bazel holds the build graph. OWNERS files gate reviews, and Rosie shards large changes by owner. AI layer: ML code completion (Google Research blog, 2022), DIDACT (2023, trained on the development process, not just code), and published reports on LLM assisted code migrations (2024 to 2025), where an LLM proposes edits and the existing build, test and review machinery verifies them.
- **Meta.** Glean indexes code facts in stacked, immutable databases, so each commit or diff adds a small layer instead of a full rebuild (Meta engineering blog, December 2024). Buck2 is the build graph. AI layer: CodeCompose (2023 paper) for completion, and LLM based test generation (TestGen-LLM, 2024), with an automated filter that only keeps tests that build, pass and add coverage.
- **GitHub and Microsoft.** A purpose built code search engine (2023 blog). Copilot added repository indexing and semantic code search for chat and agent modes (2024 to 2025). LSP and LSIF came from Microsoft and are now industry standards.
- **Sourcegraph.** SCIP for precise navigation; Zoekt for search; its Cody assistant combined keyword search, precise navigation and, at times, embeddings. Its public writing describes moving between retrieval strategies as scale and cost forced trade offs.
- **Cursor.** Splits code into chunks, embeds them for semantic search, and uses a Merkle tree of file hashes so only changed files are re-indexed (Cursor blog on secure codebase indexing). Reports better answer accuracy with semantic search than without.
- **Anthropic (Claude Code).** No pre-built index by default: the agent searches with grep, glob and file reads, which is always fresh. LSP plugins add precise navigation.
- **Amazon.** Amazon Q Developer code transformation for large Java version upgrades (2024 to 2025); Amazon reported very large internal savings on upgrade work.
- **Airbnb.** Public account (2025) of an LLM driven migration of thousands of test files between testing libraries, finished far faster than the manual estimate, with automated validation loops.
- **Research.** RepoGraph and LocAgent (graph guided localization), SWE-bench (fix real GitHub issues), and many follow ups. A consistent finding: **finding the right place to change (localization) is where agents fail most**, and graphs help only when paired with a good lexical entry point.

## 3. The patterns that matter for AI agents

1. **Retrieval is hybrid, and agentic is winning.** The field moved from "embed everything" toward agents that call several tools (text search, precise references, sometimes embeddings) and decide for themselves. Our Phase 0 agrees: grep alone aced a small repo.
2. **Freshness is solved with incremental, per commit indexes.** Glean's stacked databases, Cursor's Merkle tree, and per commit SCIP uploads all avoid full rebuilds. Branches are handled by indexing the default branch fully and other branches as small deltas.
3. **Verification closes the loop.** At Google, Meta, Amazon and Airbnb, AI proposes and existing build, test and review systems decide. No one trusts unverified multi-file edits.
4. **Large changes are split by ownership.** A change touching 40 teams becomes 40 reviewable pieces (Rosie). Ownership is part of the change pipeline, not an afterthought.
5. **Cross-service links are the weak spot.** Precise indexers stop at language and service boundaries (an RPC call, a queue topic, a flag name, an env var). Inside companies this is covered partly by service catalogs and tracing (for example OpenTelemetry), rarely by the code index itself.

## 4. Where Kenning fits

Each piece exists somewhere, usually inside one company and for humans. What is missing in open tools, and what our measurements point at:

- **Cross-boundary edges** (gRPC, HTTP, Kafka topics, feature flags, env vars) joined to the code graph. Graphify has none at the network level on two repos we measured.
- **Edge precision with provenance.** 46% of Graphify's inferred edges on Online Boutique are wrong; every Kenning edge carries its evidence and a confidence label.
- **Ownership and change scope joined to the graph**, so an agent can answer "what does this change affect, and which teams must approve" in one step.
- **Freshness per branch** with content addressed facts (decision 0001), the Glean and Cursor pattern, in an open tool.
- **An honest eval** that tests these conditions, including where the free baseline already wins.

## References

- Potvin and Levenberg, "Why Google Stores Billions of Lines of Code in a Single Repository", CACM 2016.
- Winters, Manshreck, Wright, *Software Engineering at Google* (O'Reilly, 2020), chapters on code search (17) and large scale changes (22).
- Kythe: https://kythe.io
- Meta Glean: https://engineering.fb.com/2024/12/19/developer-tools/glean-open-source-code-indexing/
- GitHub code search: https://github.blog/2023-02-06-the-technology-behind-githubs-new-code-search/
- Sourcegraph SCIP: https://sourcegraph.com/blog/announcing-scip
- Zoekt: https://github.com/sourcegraph/zoekt
- Cursor indexing: https://cursor.com/blog/secure-codebase-indexing
- Uber Piranha: https://github.com/uber/piranha
- Bazel: https://bazel.build ; Buck2: https://buck2.build
- RepoGraph: https://arxiv.org/abs/2410.14684 ; LocAgent: https://arxiv.org/abs/2503.09089 ; SWE-bench: https://www.swebench.com
