from __future__ import annotations

import shutil
import subprocess
from pathlib import Path
from typing import Any


def maybe_convert_markdown_to_pdf(
    *,
    md_path: Path,
    pdf_path: Path,
    pandoc_command: str,
    logger: Any,
) -> None:
    if shutil.which(pandoc_command) is None:
        logger.warning("PDF generation skipped: '%s' not found in PATH", pandoc_command)
        return

    try:
        subprocess.run(
            [pandoc_command, str(md_path), "-o", str(pdf_path)],
            check=True,
            capture_output=True,
            text=True,
        )
        logger.info("Wrote PDF: %s", pdf_path)
    except subprocess.CalledProcessError as e:
        msg = (e.stderr or e.stdout or str(e)).strip()
        logger.warning("PDF generation failed: %s", msg)

