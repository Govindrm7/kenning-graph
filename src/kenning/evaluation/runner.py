"""Run one question in one isolated workspace through Claude Code headless, and record it.

Design choices:
- The command is built by a pure function, so tests can assert every isolation flag.
- Output is stream-json, parsed event by event, so tool calls are counted exactly.
- Results are appended as JSON lines, one per run, flushed immediately. A crash loses at most
  the run in progress, and `completed_keys` lets a rerun skip what is already done.
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from collections import Counter
from collections.abc import Iterable
from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from pathlib import Path
from typing import Any

from kenning.evaluation.questions import Question
from kenning.evaluation.workspace import (
    BASE_TOOLS,
    DISALLOWED_TOOLS,
    Arm,
    Workspace,
    preflight,
)

PROMPT_TEMPLATE = """You are answering a question about the codebase in the current directory.
Do not modify any files. Investigate as needed, then answer.

Question: {question}

In your final answer, cite the specific files (repo relative paths) and the function or symbol
names that support it. If something is uncertain, say so."""

# Change localization (Tier 6) is scored on an explicit file list, so files mentioned while
# explaining do not count against precision.
FILES_MARKER = "FILES TO CHANGE:"
TIER6_SUFFIX = f"""

End your answer with a line that says {FILES_MARKER} followed by every file that must change,
one repo relative path per line, and nothing after the list."""

PROMPT_VERSION = hashlib.sha256((PROMPT_TEMPLATE + TIER6_SUFFIX).encode()).hexdigest()[:12]


def backend_env(
    backend: str, model: str, base_url: str = "http://localhost:11434"
) -> dict[str, str]:
    """Environment that points Claude Code at a backend. Empty for the default Anthropic API.

    For a local Ollama server every model role (including the small model Claude Code uses for
    background tasks) is mapped to the local model, so no request silently goes elsewhere.
    """
    if backend == "anthropic":
        return {}
    if backend == "ollama":
        return {
            "ANTHROPIC_BASE_URL": base_url,
            "ANTHROPIC_AUTH_TOKEN": "ollama",
            "ANTHROPIC_API_KEY": "",
            "ANTHROPIC_MODEL": model,
            "ANTHROPIC_DEFAULT_OPUS_MODEL": model,
            "ANTHROPIC_DEFAULT_SONNET_MODEL": model,
            "ANTHROPIC_DEFAULT_HAIKU_MODEL": model,
            "ANTHROPIC_SMALL_FAST_MODEL": model,
            "CLAUDE_CODE_DISABLE_NONESSENTIAL_TRAFFIC": "1",
        }
    raise ValueError(f"unknown backend {backend!r}")


def build_prompt(question: Question) -> str:
    prompt = PROMPT_TEMPLATE.format(question=question.question)
    return prompt + TIER6_SUFFIX if question.tier == 6 else prompt


def build_command(*, prompt: str, arm: Arm, model: str, max_budget_usd: float) -> list[str]:
    """The exact claude invocation. Every flag here exists to keep arms isolated and comparable."""
    return [
        "claude",
        "-p",
        prompt,
        "--output-format",
        "stream-json",
        "--verbose",  # required by stream-json in print mode
        "--model",
        model,
        # Only the workspace's own settings: no user plugins, hooks, or permissions.
        "--setting-sources",
        "project",
        # No MCP servers at all unless an arm passes its own config (none do yet).
        "--strict-mcp-config",
        # Skills off for every arm. Arm 2 still gets Graphify's CLAUDE.md rules and hooks.
        "--disable-slash-commands",
        "--no-session-persistence",
        # Exactly these built in tools, nothing else from the host environment.
        "--tools",
        ",".join(BASE_TOOLS),
        "--max-budget-usd",
        f"{max_budget_usd:.2f}",
        "--allowedTools",
        *arm.allowed_tools,
        "--disallowedTools",
        *DISALLOWED_TOOLS,
    ]


@dataclass(slots=True)
class ParsedStream:
    answer: str = ""
    is_error: bool = False
    tool_calls: Counter[str] = field(default_factory=Counter)
    bash_programs: Counter[str] = field(default_factory=Counter)  # first word of each command
    input_tokens: int = 0
    output_tokens: int = 0
    cache_read_tokens: int = 0
    cache_write_tokens: int = 0
    cost_usd: float | None = None
    num_turns: int | None = None
    duration_ms: int | None = None
    session_model: str | None = None
    session_tools: tuple[str, ...] = ()
    session_mcp_servers: tuple[str, ...] = ()
    malformed_lines: int = 0
    saw_result: bool = False


def bash_program(tool_input: object) -> str:
    """The program a Bash tool call runs: first word after any VAR=value assignments."""
    command = tool_input.get("command", "") if isinstance(tool_input, dict) else ""
    for word in str(command).split():
        if "=" in word and not word.startswith(("-", "/", ".")):
            continue
        return word.rsplit("/", 1)[-1][:40]
    return "unknown"


def parse_stream(lines: Iterable[str]) -> ParsedStream:
    """Pure: stream-json lines in, summary out.

    Unknown event types are ignored; malformed lines are counted, never fatal.
    """
    parsed = ParsedStream()
    for raw in lines:
        line = raw.strip()
        if not line:
            continue
        try:
            event = json.loads(line)
        except json.JSONDecodeError:
            parsed.malformed_lines += 1
            continue
        if not isinstance(event, dict):
            parsed.malformed_lines += 1
            continue
        kind = event.get("type")
        if kind == "system" and event.get("subtype") == "init":
            parsed.session_model = event.get("model")
            parsed.session_tools = tuple(sorted(str(t) for t in event.get("tools") or []))
            parsed.session_mcp_servers = tuple(
                sorted(
                    str(m.get("name", m)) if isinstance(m, dict) else str(m)
                    for m in event.get("mcp_servers") or []
                )
            )
        elif kind == "assistant":
            content = (event.get("message") or {}).get("content") or []
            for block in content:
                if isinstance(block, dict) and block.get("type") == "tool_use":
                    name = str(block.get("name", "unknown"))
                    parsed.tool_calls[name] += 1
                    if name == "Bash":
                        parsed.bash_programs[bash_program(block.get("input"))] += 1
        elif kind == "result":
            parsed.saw_result = True
            parsed.answer = str(event.get("result") or "")
            parsed.is_error = bool(event.get("is_error")) or event.get("subtype") != "success"
            usage: dict[str, Any] = event.get("usage") or {}
            parsed.input_tokens = int(usage.get("input_tokens") or 0)
            parsed.output_tokens = int(usage.get("output_tokens") or 0)
            parsed.cache_read_tokens = int(usage.get("cache_read_input_tokens") or 0)
            parsed.cache_write_tokens = int(usage.get("cache_creation_input_tokens") or 0)
            cost = event.get("total_cost_usd")
            parsed.cost_usd = float(cost) if cost is not None else None
            parsed.num_turns = event.get("num_turns")
            parsed.duration_ms = event.get("duration_ms")
    if not parsed.saw_result:
        parsed.is_error = True
    return parsed


@dataclass(frozen=True, slots=True)
class RunMeta:
    """Identical for every record in one eval run."""

    run_id: str
    model: str
    target_repo: str
    target_commit: str
    graphify_version: str
    claude_version: str
    kenning_version: str
    prompt_version: str
    max_budget_usd: float
    suite: str = ""
    backend: str = "anthropic"


@dataclass(frozen=True, slots=True)
class RunRecord:
    run_id: str
    key: str  # opaque id used for blind grading
    question_id: str
    tier: int
    arm: str
    repeat: int
    started_at: str
    wall_seconds: float
    exit_code: int | None
    answer: str
    is_error: bool
    error: str
    tool_calls: dict[str, int]
    bash_programs: dict[str, int]
    tool_call_total: int
    input_tokens: int
    output_tokens: int
    cache_read_tokens: int
    cache_write_tokens: int
    cost_usd: float | None
    num_turns: int | None
    session_model: str | None
    session_tools: list[str]
    session_mcp_servers: list[str]
    isolation_violations: list[str]
    malformed_lines: int
    prompt: str
    meta: dict[str, Any]


def isolation_violations(arm: Arm, parsed: ParsedStream) -> list[str]:
    """Problems seen in the session's own init event. Observed, not assumed from our flags."""
    problems = [f"MCP server loaded: {name}" for name in parsed.session_mcp_servers]
    problems += [f"MCP tool available: {t}" for t in parsed.session_tools if t.startswith("mcp__")]
    if not arm.uses_graphify:
        problems += [
            f"Graphify visible in baseline: {t}"
            for t in parsed.session_tools
            if "graphify" in t.lower()
        ]
    for tool in parsed.session_tools:
        if tool not in BASE_TOOLS and not tool.startswith("mcp__"):
            problems.append(f"unexpected tool offered: {tool}")
    return problems


def record_key(run_id: str, question_id: str, arm: str, repeat: int) -> str:
    return hashlib.sha256(f"{run_id}|{question_id}|{arm}|{repeat}".encode()).hexdigest()[:10]


def run_question(
    *,
    question: Question,
    workspace: Workspace,
    repeat: int,
    meta: RunMeta,
    timeout_s: int = 900,
) -> RunRecord:
    """Call Claude Code once. Never raises for agent failures; they are recorded as errors."""
    preflight(workspace)
    prompt = build_prompt(question)
    cmd = build_command(
        prompt=prompt, arm=workspace.arm, model=meta.model, max_budget_usd=meta.max_budget_usd
    )
    env = {
        **os.environ,
        "GRAPHIFY_QUERY_LOG_DISABLE": "1",
        **backend_env(meta.backend, meta.model),
    }
    started = datetime.now(UTC).isoformat(timespec="seconds")
    t0 = time.monotonic()
    exit_code: int | None = None
    error = ""
    stdout = ""
    try:
        proc = subprocess.run(
            cmd,
            cwd=workspace.path,
            env=env,
            capture_output=True,
            text=True,
            timeout=timeout_s,
            check=False,
        )
        exit_code, stdout = proc.returncode, proc.stdout
        if proc.returncode != 0:
            error = proc.stderr.strip()[-2000:]
    except subprocess.TimeoutExpired as exc:
        error = f"timed out after {timeout_s}s"
        stdout = exc.stdout.decode() if isinstance(exc.stdout, bytes) else (exc.stdout or "")
    except OSError as exc:
        error = f"could not start claude: {exc}"
    wall = round(time.monotonic() - t0, 2)

    parsed = parse_stream(stdout.splitlines())
    if parsed.is_error and not error:
        error = "no successful result event in stream"
    return RunRecord(
        run_id=meta.run_id,
        key=record_key(meta.run_id, question.id, workspace.arm.name, repeat),
        question_id=question.id,
        tier=question.tier,
        arm=workspace.arm.name,
        repeat=repeat,
        started_at=started,
        wall_seconds=wall,
        exit_code=exit_code,
        answer=parsed.answer,
        is_error=parsed.is_error or bool(error),
        error=error,
        tool_calls=dict(sorted(parsed.tool_calls.items())),
        bash_programs=dict(sorted(parsed.bash_programs.items())),
        tool_call_total=sum(parsed.tool_calls.values()),
        input_tokens=parsed.input_tokens,
        output_tokens=parsed.output_tokens,
        cache_read_tokens=parsed.cache_read_tokens,
        cache_write_tokens=parsed.cache_write_tokens,
        cost_usd=parsed.cost_usd,
        num_turns=parsed.num_turns,
        session_model=parsed.session_model,
        session_tools=list(parsed.session_tools),
        session_mcp_servers=list(parsed.session_mcp_servers),
        isolation_violations=isolation_violations(workspace.arm, parsed),
        malformed_lines=parsed.malformed_lines,
        prompt=prompt,
        meta=asdict(meta),
    )


def append_record(path: Path, record: RunRecord) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("a", encoding="utf-8") as handle:
        handle.write(json.dumps(asdict(record), sort_keys=True) + "\n")
        handle.flush()
        os.fsync(handle.fileno())


def load_records(path: Path) -> list[dict[str, Any]]:
    if not path.exists():
        return []
    records = []
    for number, line in enumerate(path.read_text(encoding="utf-8").splitlines(), start=1):
        if line.strip():
            try:
                records.append(json.loads(line))
            except json.JSONDecodeError as exc:
                raise ValueError(f"{path}:{number}: corrupt result line") from exc
    return records


def completed_keys(path: Path) -> set[tuple[str, str, int]]:
    """(question_id, arm, repeat) already recorded without error, so reruns can skip them."""
    return {
        (r["question_id"], r["arm"], int(r["repeat"]))
        for r in load_records(path)
        if not r.get("is_error")
    }
