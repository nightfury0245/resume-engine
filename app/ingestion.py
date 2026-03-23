from __future__ import annotations

import hashlib
import json
import re
from dataclasses import dataclass
from pathlib import Path

from app.domain import (
    DraftGenerationResult,
    DraftWarning,
    ExperienceArea,
    ExperienceEntryV2,
    ExtractedDocument,
    ImportedDocument,
    MasterResumeV2,
    PersonalInfo,
    ProjectEntryV2,
    SkillsTaxonomyV2,
)
from app.repository import utc_now


CONTACT_PATTERNS = {
    "email": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}\b"),
    "phone": re.compile(r"(\+?\d[\d\s().-]{7,}\d)"),
    "linkedin": re.compile(r"(https?://(?:www\.)?linkedin\.com/[^\s]+|linkedin\.com/[^\s]+)", re.I),
    "github": re.compile(r"(https?://(?:www\.)?github\.com/[^\s]+|github\.com/[^\s]+)", re.I),
}
EXPERIENCE_HEADINGS = {"experience", "work experience", "professional experience", "employment"}
PROJECT_HEADINGS = {"projects", "personal projects", "selected projects"}
SKILLS_HEADINGS = {"skills", "technical skills", "core skills", "technologies"}
CERT_HEADINGS = {"certifications", "certification", "licenses"}
SUMMARY_HEADINGS = {"summary", "profile", "professional summary", "headline"}


def _slug(value: str) -> str:
    return "_".join("".join(ch.lower() if ch.isalnum() else " " for ch in value).split())


def _checksum_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()[:16]


def _normalize_text(text: str) -> str:
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def _split_sections(text: str) -> dict[str, list[str]]:
    lines = [ln.strip() for ln in text.splitlines()]
    sections: dict[str, list[str]] = {"__root__": []}
    current = "__root__"
    for line in lines:
        lowered = line.lower().strip(":")
        if lowered in EXPERIENCE_HEADINGS | PROJECT_HEADINGS | SKILLS_HEADINGS | CERT_HEADINGS | SUMMARY_HEADINGS:
            current = lowered
            sections.setdefault(current, [])
            continue
        sections.setdefault(current, []).append(line)
    return sections


def _first_match(pattern: re.Pattern[str], text: str) -> str:
    match = pattern.search(text)
    return match.group(1) if match and match.groups() else (match.group(0) if match else "")


def _guess_location(lines: list[str]) -> str:
    for line in lines[:8]:
        if "@" in line or "linkedin" in line.lower() or "github" in line.lower():
            continue
        if re.search(r"[A-Za-z]+,\s*[A-Za-z]+", line):
            return line.strip()
    return ""


def _parse_contact(text: str, lines: list[str]) -> tuple[PersonalInfo, list[str]]:
    warnings: list[str] = []
    first_non_empty = next((line for line in lines if line.strip()), "")
    non_empty_lines = [line.strip() for line in lines if line.strip()]
    headline = non_empty_lines[1] if len(non_empty_lines) > 1 else ""

    email = _first_match(CONTACT_PATTERNS["email"], text)
    phone = _first_match(CONTACT_PATTERNS["phone"], text)
    linkedin = _first_match(CONTACT_PATTERNS["linkedin"], text)
    github = _first_match(CONTACT_PATTERNS["github"], text)
    location = _guess_location(lines)

    if not email:
        warnings.append("No email confidently detected in uploaded documents.")
    if not phone:
        warnings.append("No phone number confidently detected in uploaded documents.")

    return (
        PersonalInfo(
            full_name=first_non_empty,
            email=email,
            phone=phone,
            location=location,
            linkedin=linkedin,
            github=github,
            headline=headline if headline != first_non_empty else "",
        ),
        warnings,
    )


def _clean_bullet(line: str) -> str:
    return re.sub(r"^[\-\*\u2022]+\s*", "", line).strip()


def _normalize_skill_token(token: str) -> str:
    cleaned = token.strip().strip(",;")
    cleaned = re.sub(r"\s{2,}", " ", cleaned)
    return cleaned if len(cleaned) >= 2 else ""


def _extract_skills_from_lines(lines: list[str], starter_taxonomy: dict[str, list[str]]) -> dict[str, list[str]]:
    categorized: dict[str, list[str]] = {}
    joined = "\n".join(lines)

    for line in lines:
        if ":" not in line:
            continue
        maybe_cat, values = line.split(":", 1)
        category = _slug(maybe_cat)
        tokens = [_normalize_skill_token(item) for item in re.split(r"[,|/]", values)]
        tokens = [item for item in tokens if item]
        if tokens:
            categorized.setdefault(category, [])
            categorized[category].extend(tokens)

    low = joined.lower()
    for category, skills in starter_taxonomy.items():
        for skill in skills:
            if re.search(rf"(?<![\w+#./-]){re.escape(skill.lower())}(?![\w+#./-])", low):
                categorized.setdefault(category, []).append(skill)

    return {key: sorted(dict.fromkeys(values), key=str.lower) for key, values in categorized.items() if values}


def _extract_summary(lines: list[str], sections: dict[str, list[str]]) -> str:
    for heading in SUMMARY_HEADINGS:
        section_lines = sections.get(heading)
        if section_lines:
            return " ".join(line.strip() for line in section_lines if line.strip())

    paragraphs = [line.strip() for line in lines if line.strip()]
    for paragraph in paragraphs[2:6]:
        if len(paragraph.split()) >= 8 and not paragraph.startswith("-"):
            return paragraph
    return ""


def _skills_in_text(text: str, taxonomy: dict[str, list[str]]) -> list[str]:
    found: list[str] = []
    low = text.lower()
    for items in taxonomy.values():
        for skill in items:
            if re.search(rf"(?<![\w+#./-]){re.escape(skill.lower())}(?![\w+#./-])", low):
                found.append(skill)
    return sorted(dict.fromkeys(found), key=str.lower)


def _split_blocks(lines: list[str]) -> list[list[str]]:
    blocks: list[list[str]] = []
    current: list[str] = []
    for line in lines:
        stripped = line.strip()
        if not stripped:
            if current:
                blocks.append(current)
                current = []
            continue
        looks_like_header = bool(re.search(r"\b(19|20)\d{2}\b", stripped)) or "|" in stripped or " at " in stripped.lower()
        if looks_like_header and current:
            blocks.append(current)
            current = [stripped]
        else:
            current.append(stripped)
    if current:
        blocks.append(current)
    return blocks


def _parse_role_company(header: str) -> tuple[str, str]:
    if "|" in header:
        left, right = [part.strip() for part in header.split("|", 1)]
        return left, right
    if " at " in header.lower():
        parts = re.split(r"\bat\b", header, maxsplit=1, flags=re.I)
        if len(parts) == 2:
            return parts[0].strip(" ,-"), parts[1].strip(" ,-")
    if "," in header:
        left, right = [part.strip() for part in header.split(",", 1)]
        return left, right
    return header.strip(), ""


def _extract_dates(text: str) -> tuple[str, str]:
    matches = re.findall(
        r"((?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)?\.?\s*\d{4})\s*[-–]\s*((?:Present)|(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)?\.?\s*\d{4})",
        text,
        flags=re.I,
    )
    if not matches:
        return "", ""
    start, end = matches[0]
    return start.strip(), end.strip()


def _parse_experience(
    sections: dict[str, list[str]],
    starter_taxonomy: dict[str, list[str]],
) -> tuple[list[ExperienceEntryV2], list[str]]:
    warnings: list[str] = []
    lines = []
    for heading in EXPERIENCE_HEADINGS:
        lines.extend(sections.get(heading, []))

    if not lines:
        warnings.append("No experience section confidently detected; generated draft may need manual review.")
        return [], warnings

    blocks = _split_blocks(lines)
    experience: list[ExperienceEntryV2] = []
    for block in blocks:
        if not block:
            continue
        header = block[0]
        role, company = _parse_role_company(header)
        bullet_lines = [_clean_bullet(line) for line in block[1:] if line.strip()]
        if not bullet_lines and len(block) > 1:
            bullet_lines = [line.strip() for line in block[1:] if len(line.strip()) > 10]
        technologies = _skills_in_text("\n".join(block), starter_taxonomy)
        start_date, end_date = _extract_dates(" ".join(block))
        experience.append(
            ExperienceEntryV2(
                company=company or "Unknown Company",
                role=role or "Unknown Role",
                start_date=start_date,
                end_date=end_date,
                technologies=technologies,
                areas=[
                    ExperienceArea(
                        title="Highlights",
                        bullet_points=list(dict.fromkeys([item for item in bullet_lines if item])),
                        tags=technologies[:6],
                    )
                ],
                tags=technologies[:6],
            )
        )
    return experience, warnings


def _parse_projects(
    sections: dict[str, list[str]],
    starter_taxonomy: dict[str, list[str]],
) -> list[ProjectEntryV2]:
    lines = []
    for heading in PROJECT_HEADINGS:
        lines.extend(sections.get(heading, []))

    projects: list[ProjectEntryV2] = []
    for block in _split_blocks(lines):
        if not block:
            continue
        name = block[0]
        bullet_points = [_clean_bullet(line) for line in block[1:] if line.strip()]
        description = bullet_points[0] if bullet_points else ""
        technologies = _skills_in_text("\n".join(block), starter_taxonomy)
        projects.append(
            ProjectEntryV2(
                name=name,
                description=description,
                technologies=technologies,
                bullet_points=bullet_points,
                tags=technologies[:6],
            )
        )
    return projects


def _parse_certifications(sections: dict[str, list[str]]) -> list[str]:
    lines = []
    for heading in CERT_HEADINGS:
        lines.extend(sections.get(heading, []))
    return [_clean_bullet(line) for line in lines if line.strip()]


def _build_taxonomy(
    starter_taxonomy: dict[str, list[str]],
    resume_skills: dict[str, list[str]],
    extracted_docs: list[ExtractedDocument],
) -> SkillsTaxonomyV2:
    generated = {key: list(values) for key, values in starter_taxonomy.items()}
    for category, values in resume_skills.items():
        generated.setdefault(category, [])
        generated[category].extend(values)

    combined_text = "\n".join(doc.text for doc in extracted_docs)
    generic_skills = re.findall(r"\b[A-Z][A-Za-z0-9+#./-]{1,}\b", combined_text)
    for token in generic_skills:
        if len(token) < 3:
            continue
        target = "tools"
        if token.lower() in {"python", "java", "c++", "javascript", "typescript", "sql"}:
            target = "languages"
        generated.setdefault(target, []).append(token)

    normalized = {key: sorted(dict.fromkeys(values), key=str.lower) for key, values in generated.items() if values}
    return SkillsTaxonomyV2(categories=normalized)


class DocumentExtractor:
    def extract_text(self, path: Path) -> tuple[str, list[str]]:
        suffix = path.suffix.lower()
        if suffix == ".docx":
            return self._extract_docx(path)
        if suffix == ".pdf":
            return self._extract_pdf(path)
        raise ValueError(f"Unsupported file type: {path.suffix}. Upload DOCX or text-based PDF files only.")

    def _extract_docx(self, path: Path) -> tuple[str, list[str]]:
        try:
            from docx import Document  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise RuntimeError("python-docx is not installed. Install requirements to enable DOCX import.") from exc

        document = Document(str(path))
        text = "\n".join(paragraph.text for paragraph in document.paragraphs)
        return _normalize_text(text), []

    def _extract_pdf(self, path: Path) -> tuple[str, list[str]]:
        try:
            from pypdf import PdfReader  # type: ignore
        except Exception as exc:  # pragma: no cover
            raise RuntimeError("pypdf is not installed. Install requirements to enable PDF import.") from exc

        reader = PdfReader(str(path))
        warnings: list[str] = []
        chunks = []
        for page_index, page in enumerate(reader.pages):
            page_text = page.extract_text() or ""
            if not page_text.strip():
                warnings.append(f"Page {page_index + 1} did not yield extractable text.")
            chunks.append(page_text)
        text = _normalize_text("\n".join(chunks))
        if not text.strip():
            raise ValueError("This PDF does not contain extractable text. Scanned/image PDFs are not supported in v1.")
        return text, warnings


@dataclass
class DraftGenerator:
    starter_taxonomy: dict[str, list[str]]

    @classmethod
    def from_starter_file(cls, path: Path) -> "DraftGenerator":
        payload = json.loads(path.read_text(encoding="utf-8")) if path.exists() else {}
        starter = {str(key): [str(item) for item in values] for key, values in payload.items() if key != "schema_version"}
        return cls(starter_taxonomy=starter)

    def generate(self, extracted_docs: list[ExtractedDocument], imported_docs: list[ImportedDocument]) -> DraftGenerationResult:
        all_text = "\n\n".join(doc.text for doc in extracted_docs if doc.text.strip())
        all_lines = [line.strip() for line in all_text.splitlines()]
        sections = _split_sections(all_text)

        personal, personal_warnings = _parse_contact(all_text, all_lines)
        summary = _extract_summary(all_lines, sections)
        personal = PersonalInfo(
            full_name=personal.full_name,
            email=personal.email,
            phone=personal.phone,
            location=personal.location,
            linkedin=personal.linkedin,
            github=personal.github,
            headline=personal.headline,
            summary=summary,
        )

        skill_lines = []
        for heading in SKILLS_HEADINGS:
            skill_lines.extend(sections.get(heading, []))
        resume_skills = _extract_skills_from_lines(skill_lines, self.starter_taxonomy)
        if not resume_skills:
            resume_skills = {"tools": _skills_in_text(all_text, self.starter_taxonomy)}

        experience, experience_warnings = _parse_experience(sections, self.starter_taxonomy)
        projects = _parse_projects(sections, self.starter_taxonomy)
        certifications = _parse_certifications(sections)

        warnings = [DraftWarning(level="warning", message=message) for message in personal_warnings + experience_warnings]
        conflicts = self._detect_conflicts(extracted_docs)
        if not summary:
            warnings.append(DraftWarning(level="warning", message="No summary paragraph confidently detected; review the draft summary."))
        if not experience:
            warnings.append(DraftWarning(level="warning", message="No structured experience entries were generated from the uploaded documents."))

        resume = MasterResumeV2(
            personal_information=personal,
            technical_skills=resume_skills,
            experience=experience,
            projects=projects,
            certifications=certifications,
        )
        taxonomy = _build_taxonomy(self.starter_taxonomy, resume_skills, extracted_docs)

        provenance = {
            "document_count": len(extracted_docs),
            "documents": [
                {
                    "document_id": doc.document_id,
                    "file_name": doc.file_name,
                    "source_path": doc.source_path,
                    "warnings": doc.warnings,
                }
                for doc in extracted_docs
            ],
        }
        excerpts = {doc.file_name: doc.text[:4000] for doc in extracted_docs}

        return DraftGenerationResult(
            created_at=utc_now(),
            resume_draft=resume,
            taxonomy_draft=taxonomy,
            source_documents=imported_docs,
            source_excerpts=excerpts,
            provenance=provenance,
            warnings=warnings,
            conflicts=conflicts,
        )

    def _detect_conflicts(self, extracted_docs: list[ExtractedDocument]) -> list[str]:
        emails = []
        phones = []
        for doc in extracted_docs:
            emails.extend(CONTACT_PATTERNS["email"].findall(doc.text))
            phones.extend(CONTACT_PATTERNS["phone"].findall(doc.text))

        conflicts: list[str] = []
        if len({email.strip().lower() for email in emails if email.strip()}) > 1:
            conflicts.append("Multiple email addresses were detected across uploaded documents.")
        if len({phone.strip() for phone in phones if phone.strip()}) > 1:
            conflicts.append("Multiple phone numbers were detected across uploaded documents.")
        return conflicts


def make_document_id(path: Path, checksum: str) -> str:
    return f"{_slug(path.stem)}_{checksum[:8]}"


def importable_document_from_file(path: Path, stored_path: Path, status: str, checksum: str, warnings: list[str]) -> ImportedDocument:
    return ImportedDocument(
        document_id=make_document_id(path, checksum),
        original_path=str(path),
        stored_path=str(stored_path),
        document_type=path.suffix.lower().lstrip("."),
        checksum=checksum,
        extraction_status=status,
        warnings=warnings,
        last_imported_at=utc_now(),
    )


def checksum_for_path(path: Path) -> str:
    return _checksum_bytes(path.read_bytes())
