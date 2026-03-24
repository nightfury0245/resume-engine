from __future__ import annotations

from engine.models import ExperienceEntry, MasterResume, ProjectEntry

from app.domain import ExperienceArea, ExperienceEntryV2, MasterResumeV2, PersonalInfo, ProjectEntryV2


def _flatten_bullets(areas: list[ExperienceArea]) -> list[str]:
    bullets: list[str] = []
    for area in areas:
        for bullet in area.bullet_points:
            if bullet and bullet not in bullets:
                bullets.append(bullet)
    return bullets


def canonical_to_engine_resume(master: MasterResumeV2) -> MasterResume:
    experience = [
        ExperienceEntry(
            role=item.role,
            company=item.company,
            technologies=list(item.technologies),
            bullet_points=_flatten_bullets(item.areas),
            quantified_metrics=[],
            tags=list(dict.fromkeys(item.tags + [tag for area in item.areas for tag in area.tags])),
        )
        for item in master.experience
    ]

    projects = [
        ProjectEntry(
            name=item.name,
            description=item.description,
            technologies=list(item.technologies),
            bullet_points=list(item.bullet_points),
            tags=list(item.tags),
        )
        for item in master.projects
    ]

    personal = master.personal_information
    return MasterResume(
        name=personal.full_name or "Your Name",
        contact={
            "email": personal.email,
            "phone": personal.phone,
            "location": personal.location,
            "linkedin": personal.linkedin,
            "github": personal.github,
        },
        summary=personal.summary,
        skills={k: list(v) for k, v in master.technical_skills.items()},
        experience=experience,
        projects=projects,
        certifications=list(master.certifications),
    )


def engine_to_canonical_resume(master: MasterResume) -> MasterResumeV2:
    experience = []
    for item in master.experience:
        experience.append(
            ExperienceEntryV2(
                company=item.company,
                role=item.role,
                technologies=list(item.technologies),
                areas=[ExperienceArea(title="Highlights", bullet_points=list(item.bullet_points), tags=list(item.tags))],
                tags=list(item.tags),
            )
        )

    projects = [
        ProjectEntryV2(
            name=item.name,
            description=item.description,
            technologies=list(item.technologies),
            bullet_points=list(item.bullet_points),
            tags=list(item.tags),
        )
        for item in master.projects
    ]

    return MasterResumeV2(
        personal_information=PersonalInfo(
            full_name=master.name,
            email=master.contact.get("email", ""),
            phone=master.contact.get("phone", ""),
            location=master.contact.get("location", ""),
            linkedin=master.contact.get("linkedin", ""),
            github=master.contact.get("github", ""),
            summary=master.summary,
        ),
        technical_skills={k: list(v) for k, v in master.skills.items()},
        experience=experience,
        projects=projects,
        certifications=list(master.certifications),
    )
