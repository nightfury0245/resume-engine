from __future__ import annotations

import json
from pathlib import Path

from engine.models import ExperienceEntry, MasterResume, ProjectEntry


def load_master_resume(path: Path) -> MasterResume:
    data = json.loads(path.read_text(encoding="utf-8"))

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
