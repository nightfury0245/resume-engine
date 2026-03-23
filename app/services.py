from __future__ import annotations

import json
import logging
import shutil
from dataclasses import asdict
from datetime import date
from pathlib import Path

from app.adapters import canonical_to_engine_resume
from app.domain import (
    ConfirmationResult,
    DraftGenerationResult,
    DraftWarning,
    ExperienceArea,
    ExperienceEntryV2,
    ExtractedDocument,
    GeneratedArtifact,
    ImportedDocument,
    MasterResumeV2,
    PersonalInfo,
    ProjectEntryV2,
    SkillsTaxonomyV2,
    TailoringJobRequest,
    TailoringJobResult,
)
from app.ingestion import DraftGenerator, DocumentExtractor, checksum_for_path, importable_document_from_file
from app.repository import WorkspaceRepository
from app.workspace import WorkspacePaths
from engine.ats import estimate_ats_score
from engine.diff_generator import generate_unified_diff
from engine.jd_parser import JobDescriptionAnalyzer
from engine.logging_config import setup_logging
from engine.matcher import Matcher
from engine.pdf import maybe_convert_markdown_to_pdf
from engine.resume_builder import ResumeBuilder


def _slug(s: str) -> str:
    return "_".join("".join(ch.lower() if ch.isalnum() else " " for ch in s).split())


def _pick_output_stem(out_dir: Path, company: str, role: str, run_date: date) -> str:
    base = f"{_slug(company)}_{_slug(role)}_{run_date.strftime('%Y%m%d')}"
    candidate = base
    i = 2
    while (out_dir / f"{candidate}.md").exists() or (out_dir / f"{candidate}.pdf").exists():
        candidate = f"{base}_v{i}"
        i += 1
    return candidate


def _find_previous_version(out_dir: Path, company: str, role: str) -> Path | None:
    prefix = f"{_slug(company)}_{_slug(role)}_"
    candidates = sorted(out_dir.glob(f"{prefix}*.md"))
    return candidates[-1] if candidates else None


class ResumeAppService:
    def __init__(
        self,
        *,
        workspace: WorkspacePaths | None = None,
        starter_taxonomy_path: Path | None = None,
        template_path: Path | None = None,
        pandoc_command: str = "pandoc",
    ) -> None:
        self.workspace = workspace or WorkspacePaths.from_root()
        self.workspace.ensure()
        self.repository = WorkspaceRepository(self.workspace)
        self.extractor = DocumentExtractor()
        self.generator = DraftGenerator.from_starter_file(
            starter_taxonomy_path or Path("data/skills_taxonomy.json")
        )
        self.template_path = template_path or Path("templates/resume_template.md")
        self.pandoc_command = pandoc_command
        setup_logging(self.workspace.logs_dir, level="INFO")
        self.log = logging.getLogger("resume-engine.desktop")

    def current_documents(self) -> list[ImportedDocument]:
        return self.repository.list_documents()

    def load_history(self):
        return self.repository.list_job_runs()

    def import_documents_and_generate_draft(self, file_paths: list[str]) -> DraftGenerationResult:
        for raw_path in file_paths:
            source = Path(raw_path)
            for existing in self.repository.list_documents():
                if Path(existing.original_path).name.lower() == source.name.lower():
                    self.repository.archive_document(existing.document_id)

            checksum = checksum_for_path(source)
            stored_name = f"{source.stem}_{checksum[:8]}{source.suffix.lower()}"
            stored_path = self.workspace.sources_dir / stored_name
            shutil.copy2(source, stored_path)

            text, warnings = self.extractor.extract_text(stored_path)
            imported_doc = importable_document_from_file(source, stored_path, "extracted", checksum, warnings)
            self.repository.save_document(imported_doc)
        return self.regenerate_draft_from_workspace()

    def regenerate_draft_from_workspace(self) -> DraftGenerationResult:
        documents = self.repository.list_documents()
        if not documents:
            raise RuntimeError("No source documents exist in the workspace yet.")

        extracted: list[ExtractedDocument] = []
        for document in documents:
            stored_path = Path(document.stored_path)
            text, warnings = self.extractor.extract_text(stored_path)
            extracted.append(
                ExtractedDocument(
                    document_id=document.document_id,
                    file_name=stored_path.name,
                    source_path=document.stored_path,
                    text=text,
                    document_type=document.document_type,
                    checksum=document.checksum,
                    warnings=list(dict.fromkeys(document.warnings + warnings)),
                )
            )

        draft = self.generator.generate(extracted, documents)
        self._write_draft_files(draft)
        return draft

    def load_existing_draft(self) -> DraftGenerationResult | None:
        if not (
            self.workspace.draft_resume_path.exists()
            and self.workspace.draft_taxonomy_path.exists()
            and self.workspace.draft_manifest_path.exists()
        ):
            return None

        manifest = json.loads(self.workspace.draft_manifest_path.read_text(encoding="utf-8"))
        resume = _load_resume_from_dict(json.loads(self.workspace.draft_resume_path.read_text(encoding="utf-8")))
        taxonomy = _load_taxonomy_from_dict(json.loads(self.workspace.draft_taxonomy_path.read_text(encoding="utf-8")))
        return DraftGenerationResult(
            created_at=manifest["created_at"],
            resume_draft=resume,
            taxonomy_draft=taxonomy,
            source_documents=self.repository.list_documents(),
            source_excerpts=manifest.get("source_excerpts", {}),
            provenance=manifest.get("provenance", {}),
            warnings=[DraftWarning(**item) for item in manifest.get("warnings", [])],
            conflicts=manifest.get("conflicts", []),
        )

    def confirm_current_draft(self) -> ConfirmationResult:
        draft = self.load_existing_draft()
        if draft is None:
            raise RuntimeError("No draft is available to confirm.")

        replaced_previous = self.workspace.is_initialized()
        backup_dir = self.repository.backup_canonical_files()
        self.repository.write_json(self.workspace.canonical_resume_path, draft.resume_draft.to_dict())
        self.repository.write_json(self.workspace.canonical_taxonomy_path, draft.taxonomy_draft.to_dict())
        self.repository.save_setting("last_confirmed_at", draft.created_at)
        return ConfirmationResult(
            accepted_at=draft.created_at,
            canonical_resume_path=str(self.workspace.canonical_resume_path),
            canonical_taxonomy_path=str(self.workspace.canonical_taxonomy_path),
            backup_dir=str(backup_dir),
            replaced_previous=replaced_previous,
        )

    def load_canonical_resume(self) -> MasterResumeV2:
        if not self.workspace.canonical_resume_path.exists():
            raise RuntimeError("No confirmed master resume exists in the workspace yet.")
        payload = json.loads(self.workspace.canonical_resume_path.read_text(encoding="utf-8"))
        return _load_resume_from_dict(payload)

    def load_canonical_taxonomy(self) -> SkillsTaxonomyV2:
        if not self.workspace.canonical_taxonomy_path.exists():
            raise RuntimeError("No confirmed skills taxonomy exists in the workspace yet.")
        payload = json.loads(self.workspace.canonical_taxonomy_path.read_text(encoding="utf-8"))
        return _load_taxonomy_from_dict(payload)

    def run_tailoring(self, request: TailoringJobRequest) -> TailoringJobResult:
        master = self.load_canonical_resume()
        taxonomy = self.load_canonical_taxonomy()
        engine_resume = canonical_to_engine_resume(master)

        out_root = self.workspace.outputs_dir
        tailored_dir = out_root / "tailored_resumes"
        diffs_dir = out_root / "diffs"
        analysis_dir = out_root / "analysis"
        ats_dir = out_root / "ats"
        for path in (tailored_dir, diffs_dir, analysis_dir, ats_dir):
            path.mkdir(parents=True, exist_ok=True)

        run_date = date.today() if request.run_date is None else date.fromisoformat(request.run_date)
        jd_text = request.jd_text.strip()
        if not jd_text:
            if not request.jd_path:
                raise RuntimeError("Provide either pasted job description text or a job description file path.")
            jd_text = Path(request.jd_path).read_text(encoding="utf-8")

        temp_taxonomy_path = self.workspace.drafts_dir / "_active_taxonomy.json"
        self.repository.write_json(temp_taxonomy_path, taxonomy.to_dict())
        analyzer = JobDescriptionAnalyzer(skills_taxonomy_path=temp_taxonomy_path, use_spacy=False)
        analysis = analyzer.analyze(jd_text)

        matcher = Matcher()
        match_report = matcher.match(engine_resume, analysis)

        builder = ResumeBuilder(template_path=self.template_path)
        resume_md = builder.build_markdown(
            master=engine_resume,
            analysis=analysis,
            match_report=match_report,
            company=request.company,
            role=request.role,
        )

        stem = _pick_output_stem(tailored_dir, request.company, request.role, run_date)
        md_path = tailored_dir / f"{stem}.md"
        prev_path = _find_previous_version(tailored_dir, request.company, request.role)
        prev_text = prev_path.read_text(encoding="utf-8") if prev_path else ""

        md_path.write_text(resume_md, encoding="utf-8")
        diff_text = generate_unified_diff(
            old_text=prev_text,
            new_text=resume_md,
            from_name=str(prev_path.name) if prev_path else "(none)",
            to_name=md_path.name,
        )
        diff_path = diffs_dir / f"{stem}_diff.txt"
        diff_path.write_text(diff_text, encoding="utf-8")

        analysis_path = analysis_dir / f"{stem}_jd_analysis.json"
        analysis_path.write_text(json.dumps(asdict(analysis), indent=2), encoding="utf-8")
        ats_path = ats_dir / f"{stem}_ats.json"
        ats_payload = estimate_ats_score(analysis, resume_md)
        ats_path.write_text(json.dumps(ats_payload, indent=2), encoding="utf-8")

        pdf_path: Path | None = None
        warnings: list[str] = []
        if request.enable_pdf:
            pdf_path = tailored_dir / f"{stem}.pdf"
            maybe_convert_markdown_to_pdf(
                md_path=md_path,
                pdf_path=pdf_path,
                pandoc_command=self.pandoc_command,
                logger=self.log,
            )
            if not pdf_path.exists():
                warnings.append("PDF generation was requested but did not produce a file.")

        self.repository.record_job_run(
            company=request.company,
            role=request.role,
            run_date=run_date.isoformat(),
            markdown_path=str(md_path),
            diff_path=str(diff_path),
            analysis_path=str(analysis_path),
            ats_path=str(ats_path),
            pdf_path=str(pdf_path) if pdf_path and pdf_path.exists() else None,
        )

        artifacts = [
            GeneratedArtifact(
                title="Tailored Resume",
                file_type="markdown",
                path=str(md_path),
                content=resume_md,
            ),
            GeneratedArtifact(
                title="Diff",
                file_type="diff",
                path=str(diff_path),
                content=diff_text,
            ),
            GeneratedArtifact(
                title="JD Analysis",
                file_type="json",
                path=str(analysis_path),
                content=json.dumps(asdict(analysis), indent=2),
            ),
            GeneratedArtifact(
                title="ATS Analysis",
                file_type="json",
                path=str(ats_path),
                content=json.dumps(ats_payload, indent=2),
            ),
        ]
        if pdf_path and pdf_path.exists():
            artifacts.append(
                GeneratedArtifact(
                    title="PDF Export",
                    file_type="pdf",
                    path=str(pdf_path),
                    content="Binary PDF generated successfully. Open it from the workspace if needed.",
                )
            )

        return TailoringJobResult(
            markdown_path=str(md_path),
            pdf_path=str(pdf_path) if pdf_path and pdf_path.exists() else None,
            diff_path=str(diff_path),
            analysis_path=str(analysis_path),
            ats_path=str(ats_path),
            artifacts=artifacts,
            warnings=warnings,
        )

    def _write_draft_files(self, draft: DraftGenerationResult) -> None:
        self.repository.write_json(self.workspace.draft_resume_path, draft.resume_draft.to_dict())
        self.repository.write_json(self.workspace.draft_taxonomy_path, draft.taxonomy_draft.to_dict())
        manifest = {
            "created_at": draft.created_at,
            "source_excerpts": draft.source_excerpts,
            "provenance": draft.provenance,
            "warnings": [asdict(item) for item in draft.warnings],
            "conflicts": list(draft.conflicts),
        }
        self.repository.write_json(self.workspace.draft_manifest_path, manifest)


def _load_resume_from_dict(payload: dict) -> MasterResumeV2:
    personal_info = PersonalInfo(**payload.get("personal_information", {}))
    experience = []
    for item in payload.get("experience", []):
        areas = [
            ExperienceArea(
                title=area.get("title", "Highlights"),
                bullet_points=list(area.get("bullet_points", [])),
                tags=list(area.get("tags", [])),
            )
            for area in item.get("areas", [])
        ]
        experience.append(
            ExperienceEntryV2(
                company=item.get("company", ""),
                role=item.get("role", ""),
                location=item.get("location", ""),
                employment_type=item.get("employment_type", ""),
                start_date=item.get("start_date", ""),
                end_date=item.get("end_date", ""),
                technologies=list(item.get("technologies", [])),
                areas=areas,
                tags=list(item.get("tags", [])),
            )
        )
    projects = [
        ProjectEntryV2(
            name=item.get("name", ""),
            description=item.get("description", ""),
            technologies=list(item.get("technologies", [])),
            bullet_points=list(item.get("bullet_points", [])),
            tags=list(item.get("tags", [])),
        )
        for item in payload.get("projects", [])
    ]
    return MasterResumeV2(
        schema_version=int(payload.get("schema_version", 2)),
        personal_information=personal_info,
        technical_skills={str(k): list(v) for k, v in payload.get("technical_skills", {}).items()},
        experience=experience,
        projects=projects,
        certifications=list(payload.get("certifications", [])),
    )


def _load_taxonomy_from_dict(payload: dict) -> SkillsTaxonomyV2:
    categories = {str(k): list(v) for k, v in payload.items() if k != "schema_version"}
    return SkillsTaxonomyV2(schema_version=int(payload.get("schema_version", 2)), categories=categories)
