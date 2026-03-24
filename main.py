from __future__ import annotations

import argparse
import json
import logging
import shutil
from dataclasses import asdict
from datetime import date
from pathlib import Path

from app.domain import TailoringJobRequest
from app.services import ResumeAppService
from app.workspace import WorkspacePaths
from engine.config import Config
from engine.ats import estimate_ats_score
from engine.diff_generator import generate_unified_diff
from engine.jd_parser import JobDescriptionAnalyzer
from engine.logging_config import setup_logging
from engine.matcher import Matcher
from engine.pdf import maybe_convert_markdown_to_pdf
from engine.resume_builder import ResumeBuilder
from engine.storage import load_master_resume
from engine.vcs import maybe_git_add_and_commit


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
    if not candidates:
        return None
    return candidates[-1]


def build_arg_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(description="Resume Customization Engine")
    p.add_argument("--config", default="config.yaml", help="Path to config file")
    p.add_argument("--workspace", default=None, help="Use a desktop-app workspace with confirmed canonical JSON files")
    p.add_argument("--jd", required=True, help="Path to raw job description text file")
    p.add_argument("--company", required=True, help="Company name")
    p.add_argument("--role", required=True, help="Role/title")
    p.add_argument("--date", default=None, help="Run date in YYYY-MM-DD (defaults to today)")
    p.add_argument(
        "--no-git",
        action="store_true",
        help="Disable optional git add/commit even if enabled in config",
    )
    return p


def main() -> int:
    args = build_arg_parser().parse_args()

    if args.workspace:
        service = ResumeAppService(workspace=WorkspacePaths.from_root(Path(args.workspace)))
        result = service.run_tailoring(
            TailoringJobRequest(
                jd_path=args.jd,
                company=args.company,
                role=args.role,
                run_date=args.date,
            )
        )
        print(f"Markdown: {result.markdown_path}")
        print(f"Diff: {result.diff_path}")
        print(f"Analysis: {result.analysis_path}")
        print(f"ATS: {result.ats_path}")
        if result.pdf_path:
            print(f"PDF: {result.pdf_path}")
        return 0

    cfg = Config.load(Path(args.config))
    setup_logging(Path(cfg.paths.output_dir), level="INFO")
    log = logging.getLogger("resume-engine")

    run_date = date.today() if args.date is None else date.fromisoformat(args.date)

    master = load_master_resume(Path(cfg.paths.master_resume))

    jd_path = Path(args.jd)
    jd_text = jd_path.read_text(encoding="utf-8")

    analyzer = JobDescriptionAnalyzer(
        skills_taxonomy_path=Path(cfg.paths.skills_taxonomy),
        use_spacy=bool(cfg.features.use_spacy),
    )
    analysis = analyzer.analyze(jd_text)

    out_root = Path(cfg.paths.output_dir)
    tailored_dir = Path(cfg.paths.tailored_resumes_dir)
    diffs_dir = Path(cfg.paths.diffs_dir)
    out_root.mkdir(parents=True, exist_ok=True)
    tailored_dir.mkdir(parents=True, exist_ok=True)
    diffs_dir.mkdir(parents=True, exist_ok=True)

    analysis_path = out_root / (
        f"{_slug(args.company)}_{_slug(args.role)}_{run_date.strftime('%Y%m%d')}_jd_analysis.json"
    )
    analysis_path.write_text(json.dumps(asdict(analysis), indent=2), encoding="utf-8")

    matcher = Matcher()
    match_report = matcher.match(master, analysis)

    builder = ResumeBuilder(template_path=Path(cfg.paths.resume_template))
    resume_md = builder.build_markdown(
        master=master,
        analysis=analysis,
        match_report=match_report,
        company=args.company,
        role=args.role,
    )

    ats = estimate_ats_score(analysis, resume_md)
    ats_path = out_root / f"{_slug(args.company)}_{_slug(args.role)}_{run_date.strftime('%Y%m%d')}_ats.json"
    ats_path.write_text(json.dumps(ats, indent=2), encoding="utf-8")

    stem = _pick_output_stem(tailored_dir, args.company, args.role, run_date)
    md_path = tailored_dir / f"{stem}.md"

    prev_path = _find_previous_version(tailored_dir, args.company, args.role)
    prev_text = prev_path.read_text(encoding="utf-8") if prev_path else ""

    md_path.write_text(resume_md, encoding="utf-8")
    log.info("Wrote tailored resume: %s", md_path)

    diff_text = generate_unified_diff(
        old_text=prev_text,
        new_text=resume_md,
        from_name=str(prev_path.name) if prev_path else "(none)",
        to_name=md_path.name,
    )

    diff_path = diffs_dir / f"{stem}_diff.txt"
    diff_path.write_text(diff_text, encoding="utf-8")
    log.info("Wrote diff: %s", diff_path)

    # Compatibility output folder (prompt requirement).
    job_tailored_dir = Path("Job_Tailored")
    job_tailored_diffs = job_tailored_dir / "diffs"
    job_tailored_dir.mkdir(parents=True, exist_ok=True)
    job_tailored_diffs.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(md_path, job_tailored_dir / md_path.name)
    shutil.copyfile(diff_path, job_tailored_diffs / diff_path.name)

    pdf_path = tailored_dir / f"{stem}.pdf"
    if cfg.features.enable_pdf:
        maybe_convert_markdown_to_pdf(
            md_path=md_path,
            pdf_path=pdf_path,
            pandoc_command=str(cfg.pdf.pandoc_command),
            logger=log,
        )
        if pdf_path.exists():
            shutil.copyfile(pdf_path, job_tailored_dir / pdf_path.name)

    if cfg.features.enable_git_integration and not args.no_git:
        maybe_git_add_and_commit(
            paths=[md_path, diff_path, analysis_path, ats_path],
            message=f"Tailored resume: {args.company} {args.role} {run_date.isoformat()}",
            logger=log,
        )

    log.info(
        "Top missing keywords (sample): %s",
        ", ".join(match_report.missing_keywords[:12]) if match_report.missing_keywords else "(none)",
    )

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
