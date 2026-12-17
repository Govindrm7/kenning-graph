"""Well known locations, resolved once, overridable by environment variables.

A "suite" is one eval target: `eval/targets/<suite>/questions.yaml` plus the checkout named by
that file's `target.local_dir`.
"""

from __future__ import annotations

import os
from pathlib import Path

# Repo root is two levels above src/kenning/.
REPO_ROOT = Path(__file__).resolve().parents[2]

SUITES_DIR = REPO_ROOT / "eval" / "targets"
RESULTS_DIR = REPO_ROOT / "eval" / "results"
GRAPHS_DIR = REPO_ROOT / "targets" / ".graphs"  # graphs built at older commits (Tier 7)
DEFAULT_SUITE = "online-boutique"


def suite_questions(suite: str) -> Path:
    return SUITES_DIR / suite / "questions.yaml"


def available_suites() -> list[str]:
    return sorted(p.parent.name for p in SUITES_DIR.glob("*/questions.yaml"))


def graph_dir_for(target_dir: Path, suite: str, pinned: str, commit: str | None) -> Path:
    """Where the Graphify output for a suite at a commit lives."""
    if commit is None or commit == pinned:
        return target_dir / "graphify-out"
    return GRAPHS_DIR / suite / commit / "graphify-out"


def workspaces_root() -> Path:
    """Where isolated eval workspaces are created.

    It must live outside this repo: Claude Code loads every CLAUDE.md in the parent folders of
    its working directory, so a workspace inside the repo would see our own AGENTS.md and
    contaminate the baseline.
    """
    override = os.environ.get("KENNING_WORKSPACES")
    if override:
        return Path(override).expanduser().resolve()
    return (Path.home() / ".cache" / "kenning-graph" / "workspaces").resolve()
