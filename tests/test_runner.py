from __future__ import annotations

import json
import os
import stat
from pathlib import Path

import pytest

from kenning.evaluation.questions import GroundTruth, Question, QuestionSet
from kenning.evaluation.runner import (
    RunMeta,
    append_record,
    build_command,
    completed_keys,
    load_records,
    parse_stream,
    run_question,
)
from kenning.evaluation.workspace import ARMS, DISALLOWED_TOOLS, build_workspace

STREAM = [
    json.dumps(
        {
            "type": "system",
            "subtype": "init",
            "model": "claude-sonnet-5-5",
            "tools": ["Read", "Grep", "Bash"],
            "mcp_servers": [],
        }
    ),
    json.dumps(
        {
            "type": "assistant",
            "message": {
                "content": [
                    {"type": "text", "text": "looking"},
                    {"type": "tool_use", "name": "Grep", "input": {}},
                    {"type": "tool_use", "name": "Read", "input": {}},
                ]
            },
        }
    ),
    "not json at all",
    json.dumps(
        {"type": "assistant", "message": {"content": [{"type": "tool_use", "name": "Grep"}]}}
    ),
    json.dumps(
        {
            "type": "result",
            "subtype": "success",
            "is_error": False,
            "result": "It is convert in src/currencyservice/server.js",
            "usage": {"input_tokens": 100, "output_tokens": 20, "cache_read_input_tokens": 5},
            "total_cost_usd": 0.0123,
            "num_turns": 3,
            "duration_ms": 4000,
        }
    ),
]

META = RunMeta(
    run_id="r1",
    model="claude-sonnet-5-5",
    target_repo="https://example.com/demo",
    target_commit="c" * 40,
    graphify_version="graphify 0.9.130",
    claude_version="2.1.295",
    kenning_version="0.0.1",
    prompt_version="p",
    max_budget_usd=0.5,
)


def test_build_command_keeps_every_isolation_flag() -> None:
    cmd = build_command(prompt="Q", arm=ARMS["arm1"], model="m", max_budget_usd=0.5)
    for flag in ("--strict-mcp-config", "--disable-slash-commands", "--no-session-persistence"):
        assert flag in cmd
    assert cmd[cmd.index("--setting-sources") + 1] == "project"
    assert cmd[cmd.index("--tools") + 1] == "Read,Grep,Glob,Bash"
    assert cmd[cmd.index("--max-budget-usd") + 1] == "0.50"
    assert cmd[-len(DISALLOWED_TOOLS) :] == list(DISALLOWED_TOOLS)
    assert "Bash(graphify *)" not in cmd
    arm2 = build_command(prompt="Q", arm=ARMS["arm2"], model="m", max_budget_usd=0.5)
    assert "Bash(graphify *)" in arm2


def test_parse_stream_counts_tools_and_usage() -> None:
    parsed = parse_stream(STREAM)
    assert parsed.answer.startswith("It is convert")
    assert parsed.tool_calls == {"Grep": 2, "Read": 1}
    assert (parsed.input_tokens, parsed.output_tokens, parsed.cache_read_tokens) == (100, 20, 5)
    assert parsed.cost_usd == pytest.approx(0.0123)
    assert parsed.malformed_lines == 1
    assert parsed.session_model == "claude-sonnet-5-5"
    assert not parsed.is_error


def test_parse_stream_without_result_is_an_error() -> None:
    assert parse_stream(STREAM[:2]).is_error


def _fake_claude(bin_dir: Path, lines: list[str], exit_code: int = 0) -> None:
    """A stand in `claude` that prints a fixed stream. Lets us test runs without paying."""
    bin_dir.mkdir(parents=True, exist_ok=True)
    payload = bin_dir / "stream.txt"
    payload.write_text("\n".join(lines) + "\n")
    script = bin_dir / "claude"
    script.write_text(f'#!/bin/sh\ncat "{payload}"\nexit {exit_code}\n')
    script.chmod(script.stat().st_mode | stat.S_IEXEC)


def test_run_question_end_to_end_with_fake_claude(
    tmp_path: Path,
    target_repo: tuple[Path, str],
    question_set: QuestionSet,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, commit = target_repo
    _fake_claude(tmp_path / "bin", STREAM)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    workspace = build_workspace(
        arm=ARMS["arm1"], target_root=repo, commit=commit, dest=tmp_path / "w"
    )
    record = run_question(
        question=question_set.questions[0], workspace=workspace, repeat=1, meta=META
    )
    assert not record.is_error, record.error
    assert record.tool_call_total == 3
    assert record.arm == "arm1" and record.question_id == "T1-01"
    assert record.meta["target_commit"] == "c" * 40

    results = tmp_path / "results" / "r1.jsonl"
    append_record(results, record)
    assert completed_keys(results) == {("T1-01", "arm1", 1)}
    assert load_records(results)[0]["key"] == record.key


def test_failed_agent_is_recorded_not_raised(
    tmp_path: Path,
    target_repo: tuple[Path, str],
    question_set: QuestionSet,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    repo, commit = target_repo
    _fake_claude(tmp_path / "bin", ["garbage"], exit_code=1)
    monkeypatch.setenv("PATH", f"{tmp_path / 'bin'}{os.pathsep}{os.environ['PATH']}")
    workspace = build_workspace(
        arm=ARMS["arm1"], target_root=repo, commit=commit, dest=tmp_path / "w"
    )
    record = run_question(
        question=question_set.questions[0], workspace=workspace, repeat=1, meta=META
    )
    assert record.is_error
    results = tmp_path / "r.jsonl"
    append_record(results, record)
    assert completed_keys(results) == set()  # errors are retried on resume


def test_corrupt_results_line_names_file_and_line(tmp_path: Path) -> None:
    bad = tmp_path / "r.jsonl"
    bad.write_text('{"ok": 1}\n{broken\n')
    with pytest.raises(ValueError, match=r"r\.jsonl:2"):
        load_records(bad)


def test_isolation_violations_are_detected() -> None:
    from kenning.evaluation.runner import ParsedStream, isolation_violations

    clean = ParsedStream(session_tools=("Bash", "Grep", "Read"))
    assert isolation_violations(ARMS["arm1"], clean) == []
    leaky = ParsedStream(
        session_tools=("Read", "mcp__graphify__query", "Edit"), session_mcp_servers=("graphify",)
    )
    problems = isolation_violations(ARMS["arm1"], leaky)
    assert "MCP server loaded: graphify" in problems
    assert "unexpected tool offered: Edit" in problems
    assert any("Graphify visible in baseline" in p for p in problems)


def test_tier6_prompt_asks_for_a_file_list() -> None:
    import dataclasses

    from kenning.evaluation.runner import FILES_MARKER, build_prompt

    q = _question_for_prompt()
    assert FILES_MARKER not in build_prompt(q)
    assert FILES_MARKER in build_prompt(dataclasses.replace(q, tier=6))


def _question_for_prompt() -> Question:

    return Question("T1-01", 1, "Where?", GroundTruth("s", ("x",), (), ()), "w", "v", ())


def test_bash_program_is_recorded() -> None:
    from kenning.evaluation.runner import bash_program

    assert bash_program({"command": "kenning-tools usages foo"}) == "kenning-tools"
    assert bash_program({"command": "GRAPHIFY_X=1 graphify callers Foo"}) == "graphify"
    assert bash_program({"command": "/usr/bin/rg -n x ."}) == "rg"
    assert bash_program({}) == "unknown"
    stream = [
        json.dumps(
            {
                "type": "assistant",
                "message": {
                    "content": [
                        {
                            "type": "tool_use",
                            "name": "Bash",
                            "input": {"command": "kenning-tools owners a"},
                        },
                        {"type": "tool_use", "name": "Bash", "input": {"command": "rg -n b"}},
                    ]
                },
            }
        ),
        json.dumps({"type": "result", "subtype": "success", "result": "x"}),
    ]
    assert parse_stream(stream).bash_programs == {"kenning-tools": 1, "rg": 1}


def test_backend_env_maps_every_model_role_to_the_local_model() -> None:
    from kenning.evaluation.runner import backend_env

    assert backend_env("anthropic", "m") == {}
    env = backend_env("ollama", "qwen3:8b")
    assert env["ANTHROPIC_BASE_URL"] == "http://localhost:11434"
    roles = ("ANTHROPIC_MODEL", "ANTHROPIC_DEFAULT_HAIKU_MODEL", "ANTHROPIC_SMALL_FAST_MODEL")
    assert all(env[k] == "qwen3:8b" for k in roles)
    with pytest.raises(ValueError):
        backend_env("other", "m")
