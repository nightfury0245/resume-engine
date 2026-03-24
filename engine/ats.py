from __future__ import annotations

import re
from collections import Counter

from engine.models import JobDescriptionAnalysis


def keyword_density(text: str) -> dict[str, int]:
    words = re.findall(r"[A-Za-z0-9+.#/-]+", text.lower())
    return dict(Counter(words))


def estimate_ats_score(analysis: JobDescriptionAnalysis, resume_text: str) -> dict[str, object]:
    resume_low = resume_text.lower()

    required = [s.lower() for s in analysis.required_skills]
    preferred = [s.lower() for s in analysis.preferred_skills]
    tools = [t.lower() for t in analysis.tools]

    def present(term: str) -> bool:
        return term in resume_low

    required_hit = sum(1 for t in required if present(t))
    preferred_hit = sum(1 for t in preferred if present(t))
    tools_hit = sum(1 for t in tools if present(t))

    required_score = required_hit / max(1, len(required))
    preferred_score = preferred_hit / max(1, len(preferred))
    tools_score = tools_hit / max(1, len(tools))

    score = 100.0 * (0.65 * required_score + 0.25 * preferred_score + 0.10 * tools_score)

    return {
        "score": round(score, 2),
        "required_coverage": round(required_score, 3),
        "preferred_coverage": round(preferred_score, 3),
        "tools_coverage": round(tools_score, 3),
    }

