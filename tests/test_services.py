from __future__ import annotations

from pathlib import Path

from app.domain import TailoringJobRequest
from app.services import ResumeAppService
from app.workspace import WorkspacePaths


def test_service_generates_confirms_and_tailors(tmp_path: Path) -> None:
    workspace = WorkspacePaths.from_root(tmp_path / "workspace")
    source_one = tmp_path / "resume_primary.docx"
    source_two = tmp_path / "resume_secondary.docx"
    source_one.write_bytes(b"fake-docx-1")
    source_two.write_bytes(b"fake-docx-2")
    service = ResumeAppService(workspace=workspace, starter_taxonomy_path=Path("data/skills_taxonomy.json"))

    sample_text = """
    Dheeraj Kaushik
    Platform Engineer
    dheeraj@example.com | +91 9000000000 | Hyderabad, India
    SUMMARY
    Platform engineer experienced in Python, AWS, Docker, and Git.
    SKILLS
    Languages: Python
    Cloud: AWS
    Tools: Docker, Git
    EXPERIENCE
    Software Engineer | Example Corp | Jan 2024 - Present
    - Built Python services.
    - Improved deployment reliability with Docker.
    """

    service.extractor.extract_text = lambda _path: (sample_text, [])  # type: ignore[method-assign]

    draft = service.import_documents_and_generate_draft([str(source_one), str(source_two)])
    assert draft.resume_draft.personal_information.full_name == "Dheeraj Kaushik"
    assert workspace.draft_resume_path.exists()
    assert workspace.draft_taxonomy_path.exists()

    confirmation = service.confirm_current_draft()
    assert Path(confirmation.canonical_resume_path).exists()
    assert Path(confirmation.canonical_taxonomy_path).exists()

    result = service.run_tailoring(
        request=TailoringJobRequest(
            company="BeamNG",
            role="Senior SDE",
            jd_text="Looking for Python, AWS, Docker, distributed systems, and Git.",
            run_date="2026-03-24",
            enable_pdf=False,
        )
    )
    assert Path(result.markdown_path).exists()
    assert Path(result.diff_path).exists()
    assert Path(result.analysis_path).exists()
    assert Path(result.ats_path).exists()
    assert [artifact.title for artifact in result.artifacts] == [
        "Tailored Resume",
        "Diff",
        "JD Analysis",
        "ATS Analysis",
    ]
    assert service.load_history()
