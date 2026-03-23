from __future__ import annotations

import json
from pathlib import Path

from engine.models import ExperienceEntry, MasterResume, ProjectEntry


def load_master_resume(path: Path) -> MasterResume:
    data = json.loads(path.read_text(encoding="utf-8"))

    if "personal_information" in data:
        personal_information = dict(data.get("personal_information", {}))
        contact = {
            "email": str(personal_information.get("email", "")),
            "phone": str(personal_information.get("phone", "")),
            "location": str(personal_information.get("location", "")),
            "linkedin": str(personal_information.get("linkedin", "")),
            "github": str(personal_information.get("github", "")),
        }
        experience = []
        for item in data.get("experience", []):
            areas = list(item.get("areas", []))
            bullet_points: list[str] = []
            tags: list[str] = list(item.get("tags", []))
            for area in areas:
                bullet_points.extend([str(point) for point in area.get("bullet_points", [])])
                tags.extend([str(tag) for tag in area.get("tags", [])])

            experience.append(
                ExperienceEntry(
                    role=str(item.get("role", "")),
                    company=str(item.get("company", "")),
                    technologies=list(item.get("technologies", [])),
                    bullet_points=bullet_points or list(item.get("bullet_points", [])),
                    quantified_metrics=list(item.get("quantified_metrics", [])),
                    tags=list(dict.fromkeys(tags)),
                )
            )

        projects = [
            ProjectEntry(
                name=p["name"],
                description=p.get("description", ""),
                technologies=list(p.get("technologies", [])),
                bullet_points=list(p.get("bullet_points", [])),
                tags=list(p.get("tags", [])),
            )
            for p in data.get("projects", [])
        ]

        return MasterResume(
            name=str(personal_information.get("full_name", "Your Name")),
            contact=contact,
            summary=str(personal_information.get("summary", "")),
            skills={str(k): list(v) for k, v in data.get("technical_skills", {}).items()},
            experience=experience,
            projects=projects,
            certifications=list(data.get("certifications", [])),
        )

    # Keep templates resilient even if some contact keys are omitted.
    contact_in = dict(data.get("contact", {}))
    contact = {
        "email": str(contact_in.get("email", "")),
        "phone": str(contact_in.get("phone", "")),
        "location": str(contact_in.get("location", "")),
        "linkedin": str(contact_in.get("linkedin", "")),
        "github": str(contact_in.get("github", "")),
    }

    exp = [
        ExperienceEntry(
            role=e["role"],
            company=e["company"],
            technologies=list(e.get("technologies", [])),
            bullet_points=list(e.get("bullet_points", [])),
            quantified_metrics=list(e.get("quantified_metrics", [])),
            tags=list(e.get("tags", [])),
        )
        for e in data.get("experience", [])
    ]

    proj = [
        ProjectEntry(
            name=p["name"],
            description=p.get("description", ""),
            technologies=list(p.get("technologies", [])),
            bullet_points=list(p.get("bullet_points", [])),
            tags=list(p.get("tags", [])),
        )
        for p in data.get("projects", [])
    ]

    return MasterResume(
        name=data.get("name", "Your Name"),
        contact=contact,
        summary=data.get("summary", ""),
        skills=dict(data.get("skills", {})),
        experience=exp,
        projects=proj,
        certifications=list(data.get("certifications", [])),
    )
