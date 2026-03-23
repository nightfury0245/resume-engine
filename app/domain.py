from __future__ import annotations

from dataclasses import asdict, dataclass, field, is_dataclass
from typing import Any


def _serialize(value: Any) -> Any:
    if is_dataclass(value):
        return {k: _serialize(v) for k, v in asdict(value).items()}
    if isinstance(value, dict):
        return {str(k): _serialize(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_serialize(v) for v in value]
    return value


@dataclass(frozen=True)
class PersonalInfo:
    full_name: str = ""
    email: str = ""
    phone: str = ""
    location: str = ""
    linkedin: str = ""
    github: str = ""
    headline: str = ""
    summary: str = ""


@dataclass(frozen=True)
class ExperienceArea:
    title: str
    bullet_points: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ExperienceEntryV2:
    company: str
    role: str
    location: str = ""
    employment_type: str = ""
    start_date: str = ""
    end_date: str = ""
    technologies: list[str] = field(default_factory=list)
    areas: list[ExperienceArea] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class ProjectEntryV2:
    name: str
    description: str = ""
    technologies: list[str] = field(default_factory=list)
    bullet_points: list[str] = field(default_factory=list)
    tags: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class MasterResumeV2:
    schema_version: int = 2
    personal_information: PersonalInfo = field(default_factory=PersonalInfo)
    technical_skills: dict[str, list[str]] = field(default_factory=dict)
    experience: list[ExperienceEntryV2] = field(default_factory=list)
    projects: list[ProjectEntryV2] = field(default_factory=list)
    certifications: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return _serialize(self)


@dataclass(frozen=True)
class SkillsTaxonomyV2:
    schema_version: int = 2
    categories: dict[str, list[str]] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        payload = _serialize(self)
        categories = payload.pop("categories", {})
        payload.update(categories)
        return payload


@dataclass(frozen=True)
class ImportedDocument:
    document_id: str
    original_path: str
    stored_path: str
    document_type: str
    checksum: str
    extraction_status: str
    warnings: list[str] = field(default_factory=list)
    last_imported_at: str = ""


@dataclass(frozen=True)
class ExtractedDocument:
    document_id: str
    file_name: str
    source_path: str
    text: str
    document_type: str
    checksum: str
    warnings: list[str] = field(default_factory=list)


@dataclass(frozen=True)
class DraftWarning:
    level: str
    message: str


@dataclass(frozen=True)
class DraftGenerationResult:
    created_at: str
    resume_draft: MasterResumeV2
    taxonomy_draft: SkillsTaxonomyV2
    source_documents: list[ImportedDocument]
    source_excerpts: dict[str, str]
    provenance: dict[str, Any]
    warnings: list[DraftWarning] = field(default_factory=list)
    conflicts: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return _serialize(self)


@dataclass(frozen=True)
class ConfirmationResult:
    accepted_at: str
    canonical_resume_path: str
    canonical_taxonomy_path: str
    backup_dir: str
    replaced_previous: bool


@dataclass(frozen=True)
class TailoringJobRequest:
    company: str
    role: str
    jd_text: str = ""
    jd_path: str = ""
    run_date: str | None = None
    enable_pdf: bool = False


@dataclass(frozen=True)
class GeneratedArtifact:
    title: str
    file_type: str
    path: str
    content: str


@dataclass(frozen=True)
class TailoringJobResult:
    markdown_path: str
    pdf_path: str | None
    diff_path: str
    analysis_path: str
    ats_path: str
    artifacts: list[GeneratedArtifact] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
