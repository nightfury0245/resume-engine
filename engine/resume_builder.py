from __future__ import annotations

"""Resume renderer (ATS-friendly Markdown via Jinja2 templates)."""

from dataclasses import asdict
from pathlib import Path

from jinja2 import Environment, FileSystemLoader, StrictUndefined

from engine.metrics_helper import suggest_metrics_opportunities
from engine.models import JobDescriptionAnalysis, MasterResume, MatchReport


class ResumeBuilder:
    def __init__(self, template_path: Path) -> None:
        self._template_path = template_path
        self._env = Environment(
            loader=FileSystemLoader(str(template_path.parent)),
            undefined=StrictUndefined,
            autoescape=False,
            trim_blocks=True,
            lstrip_blocks=True,
        )

    def build_markdown(
        self,
        *,
        master: MasterResume,
        analysis: JobDescriptionAnalysis,
        match_report: MatchReport,
        company: str,
        role: str,
    ) -> str:
        template = self._env.get_template(self._template_path.name)

        # Tailor summary by appending a safe keyword focus line. No fabrication.
        top_terms = (analysis.required_skills + analysis.preferred_skills + analysis.tools)[:10]
        tailored_summary = master.summary.strip()
        if top_terms:
            tailored_summary = f"{tailored_summary}\nFocus: " + ", ".join(top_terms)

        # Reorder skills by JD relevance.
        jd_set = {t.lower() for t in (analysis.required_skills + analysis.preferred_skills + analysis.tools)}
        skills = {}
        for cat, items in master.skills.items():
            skills[cat] = sorted(items, key=lambda s: (s.lower() not in jd_set, s.lower()))

        # Use top experiences; include bullets ordered by match score.
        experiences = []
        for scored in match_report.scored_experiences[:4]:
            exp = asdict(scored.experience)
            exp["bullet_points"] = [b.text for b in scored.top_bullets if b.text]
            experiences.append(exp)

        metrics_suggestions = suggest_metrics_opportunities(experiences)

        ctx = {
            "name": master.name,
            "contact": master.contact,
            "summary": tailored_summary,
            "skills": skills,
            "experience": experiences,
            "projects": [asdict(p) for p in master.projects],
            "certifications": list(master.certifications),
            "target_company": company,
            "target_role": role,
            "missing_keywords": match_report.missing_keywords,
            "metrics_suggestions": metrics_suggestions,
        }

        return template.render(**ctx).strip() + "\n"
