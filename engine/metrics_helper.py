from __future__ import annotations

import re
from typing import Any


_NUMERIC_RE = re.compile(r"(\b\d+\b|%|\$|ms\b|s\b|sec\b|min\b|hour\b|day\b|week\b|month\b|year\b)")
_WEAK_STARTERS = (
    "responsible for",
    "worked on",
    "helped",
    "assisted",
    "involved in",
)


def suggest_metrics_opportunities(experiences: list[dict[str, Any]]) -> list[str]:
    suggestions: list[str] = []
    for exp in experiences:
        company = exp.get("company", "")
        role = exp.get("role", "")
        for b in exp.get("bullet_points", []) or []:
            b_norm = b.strip().lower()
            if not b_norm:
                continue
            if b_norm.startswith(_WEAK_STARTERS):
                suggestions.append(f"[{company} | {role}] Rewrite weak opener: '{b.strip()}'")
                continue
            if not _NUMERIC_RE.search(b):
                suggestions.append(
                    f"[{company} | {role}] Add measurable impact (latency, cost, throughput, adoption, defects) to: '{b.strip()}'"
                )
    return suggestions[:20]

