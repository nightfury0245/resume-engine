from __future__ import annotations

import logging
from pathlib import Path


def setup_logging(output_dir: Path, level: str = "INFO") -> None:
    output_dir.mkdir(parents=True, exist_ok=True)
    log_path = output_dir / "resume_engine.log"

    root = logging.getLogger()
    if root.handlers:
        # Avoid duplicate handlers if called twice.
        return

    root.setLevel(getattr(logging, level.upper(), logging.INFO))

    fmt = logging.Formatter(
        fmt="%(asctime)s %(levelname)s %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    ch = logging.StreamHandler()
    ch.setFormatter(fmt)
    root.addHandler(ch)

    fh = logging.FileHandler(log_path, encoding="utf-8")
    fh.setFormatter(fmt)
    root.addHandler(fh)

