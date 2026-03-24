from __future__ import annotations

import difflib


def generate_unified_diff(
    *,
    old_text: str,
    new_text: str,
    from_name: str,
    to_name: str,
) -> str:
    old_lines = old_text.splitlines(keepends=True)
    new_lines = new_text.splitlines(keepends=True)

    diff = difflib.unified_diff(
        old_lines,
        new_lines,
        fromfile=from_name,
        tofile=to_name,
        lineterm="",
    )
    return "\n".join(diff) + "\n"

