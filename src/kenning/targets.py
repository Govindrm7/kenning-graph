"""Fetch eval targets at their pinned commits and build Graphify graphs for them.

Graphs at the pinned commit live in `<target>/graphify-out`. Graphs at older commits (Tier 7,
stale index) are built in a detached git worktree under `targets/.graphs/<suite>/<commit>/`, so
Graphify records the right commit and the main checkout is never moved.
"""

from __future__ import annotations

import os
import subprocess
from collections.abc import Iterable
from pathlib import Path

from kenning.paths import GRAPHS_DIR

GRAPHIFY_ENV = {"GRAPHIFY_BACKEND": "none", "GRAPHIFY_QUERY_LOG_DISABLE": "1"}


class TargetError(RuntimeError):
    pass


def _run(cmd: list[str], cwd: Path | None = None, timeout: int = 1800) -> str:
    env = {**os.environ, **GRAPHIFY_ENV}
    try:
        result = subprocess.run(
            cmd, cwd=cwd, env=env, capture_output=True, text=True, timeout=timeout, check=True
        )
    except FileNotFoundError as exc:
        raise TargetError(f"command not found: {cmd[0]}") from exc
    except subprocess.CalledProcessError as exc:
        raise TargetError(f"{' '.join(cmd[:4])} failed: {exc.stderr.strip()[-800:]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise TargetError(f"{' '.join(cmd[:4])} timed out after {timeout}s") from exc
    return result.stdout


def fetch_target(repo_url: str, dest: Path, commits: Iterable[str]) -> str:
    """Clone (without blobs) if needed, fetch every needed commit, check out the first one."""
    wanted = list(dict.fromkeys(commits))
    if not wanted:
        raise TargetError("no commits to fetch")
    if not (dest / ".git").exists():
        dest.parent.mkdir(parents=True, exist_ok=True)
        _run(
            ["git", "clone", "--quiet", "--filter=blob:none", "--no-checkout", repo_url, str(dest)]
        )
    for commit in wanted:
        _run(["git", "-C", str(dest), "fetch", "--quiet", "--depth", "1", "origin", commit])
    _run(["git", "-C", str(dest), "checkout", "--quiet", "--detach", wanted[0]])
    return _run(["git", "-C", str(dest), "rev-parse", "HEAD"]).strip()


def build_graph(source_dir: Path) -> Path:
    """Run Graphify offline, code only, on source_dir. Returns the graphify-out folder."""
    _run(["graphify", "extract", ".", "--code-only"], cwd=source_dir)
    _run(["graphify", "cluster-only", ".", "--no-label", "--no-viz"], cwd=source_dir)
    out = source_dir / "graphify-out"
    if not (out / "graph.json").exists():
        raise TargetError(f"Graphify wrote no graph.json in {out}")
    return out


def build_graph_at(target_dir: Path, suite: str, commit: str) -> Path:
    """Build a graph at an older commit inside a detached worktree. Idempotent."""
    tree = GRAPHS_DIR / suite / commit
    if not tree.exists():
        tree.parent.mkdir(parents=True, exist_ok=True)
        _run(["git", "-C", str(target_dir), "worktree", "add", "--detach", str(tree), commit])
    if (tree / "graphify-out" / "graph.json").exists():
        return tree / "graphify-out"
    return build_graph(tree)
