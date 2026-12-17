"""Well known locations, resolved once, overridable by environment variables."""

from __future__ import annotations

import os
from pathlib import Path

# Repo root is two levels above src/kenning/.
REPO_ROOT = Path(__file__).resolve().parents[2]

QUESTIONS_FILE = REPO_ROOT / "eval" / "questions.yaml"
RESULTS_DIR = REPO_ROOT / "eval" / "results"
DEFAULT_TARGET = REPO_ROOT / "targets" / "microservices-demo"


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
