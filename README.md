# Resume Customization Engine

Local, production-minded "Resume Customization Engine" that tailors a structured master resume to a specific job description, produces ATS-friendly Markdown (optionally PDF), and writes a diff report per job.

## Architecture

- Master resume storage
  - `data/master_resume.json` is the single source of truth for your experience.
  - Entries are structured (role/company/technologies/bullets/metrics/tags) to enable deterministic reordering and filtering without inventing content.
- Job description analysis
  - `engine/jd_parser.py` extracts required skills, preferred skills, tools, repeated keywords, and action verbs.
  - Uses a configurable vocabulary in `data/skills_taxonomy.json` and lightweight heuristics. spaCy can be enabled later.
- Matching + scoring
  - `engine/scorer.py` scores overlap between JD terms and each experience/bullet.
  - `engine/matcher.py` ranks experiences and bullets; suggests missing JD keywords not present anywhere in the resume database.
- Resume generation
  - `engine/resume_builder.py` renders an ATS-friendly Markdown resume using `templates/resume_template.md` (Jinja2).
  - No fabrication: only content from `master_resume.json` is used; the engine mostly reorders and selects.
- Versioning + diffs
  - Tailored resumes are written under `output/tailored_resumes/` with a stable stem: `{company}_{role}_{YYYYMMDD}[_vN].md`.
  - A unified diff is written to `output/diffs/{same_stem}_diff.txt`.
  - Optional git integration can `add` and `commit` generated artifacts.
- Metrics enhancement helper
  - `engine/metrics_helper.py` flags bullets that look weak or unquantified and suggests where to add measurable impact (without inventing numbers).

## Directory Structure

```text
resume-engine/
|-- data/
|   |-- master_resume.json
|   |-- skills_taxonomy.json
|   `-- job_descriptions/
|       `-- sample_jd.txt
|-- engine/
|   |-- __init__.py
|   |-- ats.py
|   |-- config.py
|   |-- diff_generator.py
|   |-- jd_parser.py
|   |-- llm.py
|   |-- logging_config.py
|   |-- matcher.py
|   |-- metrics_helper.py
|   |-- models.py
|   |-- pdf.py
|   |-- scorer.py
|   |-- storage.py
|   `-- vcs.py
|-- templates/
|   `-- resume_template.md
|-- output/
|   |-- tailored_resumes/
|   `-- diffs/
|-- Job_Tailored/
|   `-- diffs/
|-- examples/
|   |-- example_generated_resume.md
|   `-- example_diff.txt
|-- config.yaml
|-- main.py
|-- requirements.txt
`-- README.md
```

## Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
```

Edit `data/master_resume.json` to reflect your real experience, then run:

```powershell
python main.py --jd data/job_descriptions/sample_jd.txt --company Amazon --role SDE2
```

Outputs:
- Tailored resume Markdown: `output/tailored_resumes/`
- Diffs: `output/diffs/`
- Parsed JD analysis JSON: `output/*_jd_analysis.json`
- ATS estimate JSON: `output/*_ats.json`

Compatibility output (per prompt requirement):
- The CLI also writes copies to `Job_Tailored/` and `Job_Tailored/diffs/` so you can use `{company}_{role}_{YYYYMMDD}[_vN]` artifacts from a single folder.

PDF output (optional):
1. Install `pandoc`.
2. Set `features.enable_pdf: true` in `config.yaml`.

## Extending

- Add skills/tools vocabulary: edit `data/skills_taxonomy.json`.
- Tune scoring: adjust normalization/weights in `engine/scorer.py` and `engine/matcher.py`.
- Change formatting: edit `templates/resume_template.md`.
- Add LLM features: keep them behind config flags (see `config.yaml`) and never fabricate experience.

## Notes

- The included `data/master_resume.json` is placeholder content. Replace it with your actual resume before generating real application documents.
