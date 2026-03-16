from __future__ import annotations

"""Matching engine: score and rank resume content against a JD analysis."""

from engine.models import (
    JobDescriptionAnalysis,
    MasterResume,
    MatchReport,
    ScoredBullet,
    ScoredExperience,
)
from engine.scorer import score_terms_overlap


class Matcher:
    def __init__(self, *, bullet_limit: int = 6) -> None:
        self._bullet_limit = bullet_limit

    def match(self, master: MasterResume, analysis: JobDescriptionAnalysis) -> MatchReport:
        """Return ranked experiences/bullets and missing JD keywords."""
        jd_terms = set(
            [s.lower() for s in analysis.required_skills]
            + [s.lower() for s in analysis.preferred_skills]
            + [t.lower() for t in analysis.tools]
        )

        scored_exps: list[ScoredExperience] = []
        for exp in master.experience:
            exp_blob = "\n".join(
                [
                    exp.role,
                    exp.company,
                    " ".join(exp.technologies),
                    " ".join(exp.tags),
                    "\n".join(exp.bullet_points),
                ]
            )
            exp_score = score_terms_overlap(jd_terms, exp_blob)

            bullets: list[ScoredBullet] = [
                ScoredBullet(text=b, score=score_terms_overlap(jd_terms, b)) for b in exp.bullet_points
            ]
            bullets.sort(key=lambda x: x.score, reverse=True)
            top_bullets = bullets[: self._bullet_limit]

            scored_exps.append(
                ScoredExperience(
                    experience=exp,
                    score=exp_score,
                    top_bullets=top_bullets,
                )
            )

        scored_exps.sort(key=lambda x: x.score, reverse=True)

        all_resume_text = "\n".join(
            [master.summary]
            + [" ".join(v) for v in master.skills.values()]
            + [" ".join(e.technologies + e.tags + e.bullet_points) for e in master.experience]
        ).lower()

        missing = [t for t in sorted(jd_terms) if t not in all_resume_text]
        return MatchReport(scored_experiences=scored_exps, missing_keywords=missing)
