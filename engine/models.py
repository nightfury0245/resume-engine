from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any


@dataclass(frozen=True)
class ExperienceEntry:
    role: str
    company: str
    technologies: list[str] = field(default_factory=list)
    bullet_points: list[str] = field(default_factory=list)
    quantified_metrics: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProjectEntry:
    name: str
    description: str
    technologies: list[str] = field(default_factory=list)
    bullet_points: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class MasterResume:
    name: str
    contact: dict[str, str]
    summary: str
    skills: dict[str, list[str]]
    experience: list[ExperienceEntry]
    projects: list[ProjectEntry] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class JobDescriptionAnalysis:
    required_skills: list[str]
    preferred_skills: list[str]
    tools: list[str]
    repeated_keywords: list[dict[str, Any]]
    action_verbs: list[str]
    jd_hash: str


@dataclass(frozen=True)
class ScoredBullet:
    text: str
    score: float


@dataclass(frozen=True)
class ScoredExperience:
    experience: ExperienceEntry
    score: float
    top_bullets: list[ScoredBullet]


@dataclass(frozen=True)
class MatchReport:
    scored_experiences: list[ScoredExperience]
    missing_keywords: list[str]
