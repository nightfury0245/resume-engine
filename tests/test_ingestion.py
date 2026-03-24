from __future__ import annotations

from app.domain import ExtractedDocument, ImportedDocument
from app.ingestion import DraftGenerator


def test_draft_generator_merges_documents_into_reviewable_draft() -> None:
    generator = DraftGenerator(
        starter_taxonomy={
            "languages": ["Python", "Java"],
            "cloud": ["AWS", "Azure"],
            "tools": ["Docker", "Git"],
        }
    )

    text = """
    Dheeraj Kaushik
    Full Stack Software Engineer
    dheeraj@example.com | +91 9000000000 | Hyderabad, India
    SUMMARY
    Backend and platform engineer with experience in Python, AWS, Docker, and distributed systems.
    SKILLS
    Languages: Python, Java
    Cloud: AWS, Azure
    EXPERIENCE
    Senior Engineer | Example Corp | Jan 2024 - Present
    - Built Python services for cloud automation.
    - Improved Docker-based deployment workflows.
    PROJECTS
    Resume Engine
    - Built a desktop app for resume tailoring.
    CERTIFICATIONS
    - AWS Certified Developer
    """

    extracted = [
        ExtractedDocument(
            document_id="doc1",
            file_name="resume_1.docx",
            source_path="resume_1.docx",
            text=text,
            document_type="docx",
            checksum="abc12345",
            warnings=[],
        )
    ]
    imported = [
        ImportedDocument(
            document_id="doc1",
            original_path="resume_1.docx",
            stored_path="workspace/source_documents/resume_1.docx",
            document_type="docx",
            checksum="abc12345",
            extraction_status="extracted",
            warnings=[],
            last_imported_at="2026-03-24T00:00:00Z",
        )
    ]

    draft = generator.generate(extracted, imported)

    assert draft.resume_draft.personal_information.email == "dheeraj@example.com"
    assert draft.resume_draft.technical_skills["languages"] == ["Java", "Python"]
    assert draft.resume_draft.experience
    assert draft.taxonomy_draft.categories["languages"]
    assert "resume_1.docx" in draft.source_excerpts
