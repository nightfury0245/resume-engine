from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any


def maybe_git_add_and_commit(*, paths: list[Path], message: str, logger: Any) -> None:
    if shutil.which("git") is None:
        logger.warning("git integration skipped: git not found")
        return

    try:
        subprocess.run(["git", "rev-parse", "--is-inside-work-tree"], check=True, capture_output=True)
    except subprocess.CalledProcessError:
        logger.warning("git integration skipped: not a git repo")
        return

    try:
        subprocess.run(["git", "add"] + [str(p) for p in paths], check=True, capture_output=True, text=True)
        subprocess.run(["git", "commit", "-m", message], check=True, capture_output=True, text=True)
        logger.info("Committed outputs to git")
    except subprocess.CalledProcessError as e:
        msg = (e.stderr or e.stdout or str(e)).strip()
        logger.warning("git commit skipped/failed: %s", msg)

