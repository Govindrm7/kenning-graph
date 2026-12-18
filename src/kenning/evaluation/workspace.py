"""Build one isolated workspace per eval run.

Why a fresh workspace per run:
- Claude Code may write auto memory keyed by the project path. A unique path per run means no
  run can learn from an earlier one.
- Claude Code loads CLAUDE.md from every parent folder, so workspaces live outside this repo
  (see `kenning.paths.workspaces_root`) and preflight refuses any ancestor instruction file.
- Arm 1 must never see Graphify. Preflight checks that, instead of trusting the setup code.
"""

from __future__ import annotations

import io
import json
import shutil
import subprocess
import tarfile
from dataclasses import dataclass
from pathlib import Path

INSTRUCTION_FILES = ("CLAUDE.md", "AGENTS.md", "CLAUDE.local.md")


class WorkspaceError(RuntimeError):
    """Workspace could not be built, or failed an isolation check."""


@dataclass(frozen=True, slots=True)
class Arm:
    """One configuration of the agent under test. Data, so arms are easy to compare."""

    name: str
    description: str
    uses_graphify: bool
    allowed_tools: tuple[str, ...]
    uses_kenning: bool = False


READ_ONLY_TOOLS = (
    "Read",
    "Grep",
    "Glob",
    "Bash(ls *)",
    "Bash(find *)",
    "Bash(grep *)",
    "Bash(rg *)",
    "Bash(cat *)",
    "Bash(head *)",
    "Bash(tail *)",
    "Bash(wc *)",
)
# The exact built in tools every arm gets (passed with --tools). Anything else offered in a
# session is an isolation violation.
BASE_TOOLS = ("Read", "Grep", "Glob", "Bash")
# Denied in every arm: nothing may change files or reach the network, and subagents are off so
# tool calls and tokens are counted in one place.
DISALLOWED_TOOLS = ("Edit", "Write", "NotebookEdit", "WebFetch", "WebSearch", "Agent", "Task")

ARMS: dict[str, Arm] = {
    "arm1": Arm(
        name="arm1",
        description="Baseline: built in search and read tools only (LSP pending, see PLAN.md)",
        uses_graphify=False,
        allowed_tools=READ_ONLY_TOOLS,
    ),
    "arm2": Arm(
        name="arm2",
        description="Arm 1 plus Graphify project install (soft mode) and a prebuilt graph",
        uses_graphify=True,
        allowed_tools=(*READ_ONLY_TOOLS, "Bash(graphify *)"),
    ),
    "arm3": Arm(
        name="arm3",
        description="Arm 1 plus kenning-tools (owners, usages); no Graphify",
        uses_graphify=False,
        allowed_tools=(*READ_ONLY_TOOLS, "Bash(kenning-tools *)"),
        uses_kenning=True,
    ),
}

KENNING_MARKER = "## kenning-tools"
# Appended to the workspace CLAUDE.md, the same delivery Graphify uses for Arm 2. Short on
# purpose: what each command answers, when to use it, and that normal search still applies.
KENNING_INSTRUCTIONS = f"""

{KENNING_MARKER}

This checkout has a read only helper, `kenning-tools`, for two questions plain search answers
poorly. Grep and file reads work as usual; use them to confirm details.

- `kenning-tools owners <path> [<path> ...]`: owning teams per GitHub CODEOWNERS (the last
  matching rule wins), the line that decides, the earlier rules it overrides, and a note when
  the rules are ambiguous. Use it instead of resolving CODEOWNERS by hand.
- `kenning-tools usages <name>`: every file that mentions an exact name, plus readers that use
  an alias defined in generated code (for example a constant or hook generated for a flag),
  grouped as hand-written code, tests, generated, config, docs and history, with a verdict:
  LIVE, NOT IN CODE, or RESIDUAL. Treat the verdict as a lead, not proof: it is a text search,
  so confirm by reading the code before you conclude something is unused or removed.

- `kenning-tools rpc <Service | Service.Method | Method | --list>`: gRPC links across services
  from the .proto files: where each rpc is served (file and line) and every call site with its
  enclosing function, in any language; also clients that are constructed but never called.

Whatever the tools say, when a question names specific files, views, components or functions,
open them and base your answer on what that code does now. A tool verdict alone is not an
answer; cite the code you read.
"""


@dataclass(frozen=True, slots=True)
class Workspace:
    path: Path
    arm: Arm


def _run(cmd: list[str], cwd: Path | None = None, timeout: int = 120) -> str:
    try:
        result = subprocess.run(
            cmd, cwd=cwd, capture_output=True, text=True, timeout=timeout, check=True
        )
    except FileNotFoundError as exc:
        raise WorkspaceError(f"command not found: {cmd[0]}") from exc
    except subprocess.CalledProcessError as exc:
        raise WorkspaceError(f"{' '.join(cmd)} failed: {exc.stderr.strip()[:500]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise WorkspaceError(f"{' '.join(cmd)} timed out after {timeout}s") from exc
    return result.stdout


def export_commit(target_root: Path, commit: str, dest: Path) -> None:
    """Extract the tree at `commit` into dest, without .git, using tarfile's safe data filter."""
    try:
        archive = subprocess.run(
            ["git", "-C", str(target_root), "archive", "--format=tar", commit],  # noqa: S607
            capture_output=True,
            timeout=120,
            check=True,
        ).stdout
    except (OSError, subprocess.SubprocessError) as exc:
        raise WorkspaceError(f"git archive of {commit} failed: {exc}") from exc
    with tarfile.open(fileobj=io.BytesIO(archive)) as tar:
        # "data" rejects absolute paths, .. traversal, device files and unsafe links.
        tar.extractall(dest, filter="data")


def _read_text(path: Path) -> str:
    try:
        return path.read_text(encoding="utf-8").strip()
    except OSError:
        return ""


def read_graph_commit(graph_dir: Path) -> str | None:
    graph_file = graph_dir / "graph.json"
    try:
        value = json.loads(graph_file.read_text(encoding="utf-8")).get("built_at_commit")
    except (OSError, json.JSONDecodeError):
        return None
    return str(value) if value else None


def _assert_no_path_leak(folder: Path, forbidden: Path) -> None:
    """Fail if any file under folder still mentions the original target location."""
    needle = str(forbidden).encode()
    for file in sorted(p for p in folder.rglob("*") if p.is_file()):
        if needle in file.read_bytes():
            raise WorkspaceError(f"{file} still references {forbidden}")


def preflight(workspace: Workspace) -> None:
    """Raise if isolation is broken. Runs before every agent call."""
    path = workspace.path.resolve()
    for ancestor in path.parents:
        for name in INSTRUCTION_FILES:
            if (ancestor / name).exists():
                raise WorkspaceError(
                    f"instruction file {ancestor / name} would leak into the run; "
                    "move the workspace root (KENNING_WORKSPACES)"
                )
    has_graph = (path / "graphify-out" / "graph.json").exists()
    has_skill = (path / ".claude" / "skills" / "graphify").exists()
    if workspace.arm.uses_graphify and not (has_graph and has_skill):
        raise WorkspaceError(f"{workspace.arm.name}: Graphify graph or project install missing")
    if not workspace.arm.uses_graphify and (has_graph or has_skill):
        raise WorkspaceError(f"{workspace.arm.name}: Graphify present in a baseline workspace")
    claude_md = path / "CLAUDE.md"
    has_kenning = claude_md.exists() and KENNING_MARKER in claude_md.read_text(errors="ignore")
    if workspace.arm.uses_kenning:
        if not has_kenning:
            raise WorkspaceError(f"{workspace.arm.name}: kenning-tools instructions missing")
        if shutil.which("kenning-tools") is None:
            raise WorkspaceError(f"{workspace.arm.name}: kenning-tools is not on PATH")
    elif has_kenning:
        raise WorkspaceError(f"{workspace.arm.name}: kenning-tools present in another arm")


def build_workspace(
    *,
    arm: Arm,
    target_root: Path,
    commit: str,
    dest: Path,
    graph_dir: Path | None = None,
    graph_commit: str | None = None,
) -> Workspace:
    """Create dest with the target at `commit`; add Graphify for arms that use it.

    graph_commit is the commit the graph must have been built at: the workspace commit by
    default, an older one for stale index (Tier 7) questions.
    """
    expected_graph = graph_commit or commit
    if dest.exists():
        raise WorkspaceError(f"workspace already exists: {dest}")
    dest.mkdir(parents=True)
    try:
        export_commit(target_root, commit, dest)
        if arm.uses_graphify:
            if graph_dir is None:
                raise WorkspaceError(f"{arm.name} needs graph_dir (graphify-out)")
            built = read_graph_commit(graph_dir)
            if built != expected_graph:
                raise WorkspaceError(
                    f"graph was built at {built}, not the expected commit {expected_graph}; "
                    "rebuild it with kenning build-graph"
                )
            original_root = _read_text(graph_dir / ".graphify_root")
            out = dest / "graphify-out"
            # The extraction cache is only needed to rebuild, and it is the biggest folder.
            shutil.copytree(graph_dir, out, ignore=shutil.ignore_patterns("cache"))
            # Graphify records the absolute folder it was built in. Point it at the workspace,
            # otherwise the agent is told about a path inside this repo.
            (out / ".graphify_root").write_text(str(dest.resolve()), encoding="utf-8")
            _assert_no_path_leak(out, target_root.resolve())
            if original_root:
                _assert_no_path_leak(out, Path(original_root))
            _run(["graphify", "install", "--project"], cwd=dest)
        if arm.uses_kenning:
            with (dest / "CLAUDE.md").open("a", encoding="utf-8") as handle:
                handle.write(KENNING_INSTRUCTIONS)
        workspace = Workspace(path=dest, arm=arm)
        preflight(workspace)
    except Exception:
        shutil.rmtree(dest, ignore_errors=True)
        raise
    return workspace


def tool_version(command: str) -> str:
    """First line of `<command> --version`, or 'unavailable'."""
    try:
        return _run([command, "--version"], timeout=30).strip().splitlines()[0]
    except (WorkspaceError, IndexError):
        return "unavailable"
