# Resume Engine

Resume Engine is an open source, Windows-first desktop application for tailoring resumes to job descriptions with a local-first workflow. It combines document ingestion, canonical resume generation, job-description matching, ATS analysis, and artifact review in a single PySide6 GUI, while retaining a scriptable CLI for automation.

The app is designed for users who want a reviewable, deterministic workflow:
- Upload multiple `DOCX` or text-based `PDF` source documents on first run.
- Generate draft `master_resume.json` and `skills_taxonomy.json` files automatically.
- Review and confirm those drafts before they become canonical.
- Paste a job description directly into the app.
- Generate tailored resume artifacts and inspect them in the GUI.

## Recommended Usage

Use the desktop GUI as the primary way to run Resume Engine.

The GUI is the intended user experience for this project because it supports:
- first-run document upload
- draft review and confirmation
- pasted job descriptions
- in-app artifact inspection through the Output tab

The command-line interface is still available, but it is best treated as an optional advanced workflow for automation, debugging, or scripted runs.

## Features

- Windows desktop GUI built with `PySide6`
- Local-first workspace under `%LOCALAPPDATA%`
- Multi-document first-run ingestion
- Draft review and confirmation workflow
- Resume tailoring with JD analysis, ATS scoring, and unified diff generation
- Expand/collapse output viewer for generated artifacts
- Optional PDF export through `pandoc`
- Retained CLI for scripted runs

## Why This Project Exists

Most resume-tailoring tools either hide too much logic or rely too heavily on opaque rewriting. Resume Engine takes the opposite direction:
- keep core matching deterministic
- avoid fabricating experience
- preserve review checkpoints before canonical data is changed
- let users keep data local by default

## Tech Stack

- Python
- PySide6
- Jinja2
- PyYAML
- `python-docx`
- `pypdf`
- SQLite

## Project Layout

```text
resume-engine/
|-- app/                    # Desktop app models, services, repository, ingestion, GUI
|-- data/                   # Starter taxonomy, sample inputs, legacy seed data
|-- docs/                   # Supporting project documentation
|-- engine/                 # Core scoring, parsing, rendering, ATS, diff logic
|-- packaging/              # PyInstaller spec and Inno Setup installer config
|-- scripts/                # Local build helpers
|-- templates/              # Resume rendering templates
|-- tests/                  # Non-GUI tests
|-- desktop_app.py          # Desktop GUI entrypoint
|-- main.py                 # CLI entrypoint
|-- requirements.txt
`-- README.md
```

## Installation

### Prerequisites

- Windows 10 or Windows 11
- Python 3.9+
- `pip`
- Optional: `pandoc` for PDF export

### Local Setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
```

### Launch the Desktop App

```powershell
python desktop_app.py
```

## Desktop Workflow

1. Launch the app.
2. Upload one or more `DOCX` or text-based `PDF` resume/source documents.
3. Review side-by-side source excerpts and generated draft JSON.
4. Confirm the generated `master_resume.json` and `skills_taxonomy.json`.
5. Paste a full job description into the Tailor Resume tab.
6. Generate outputs.
7. Review the tailored resume, diff, JD analysis, and ATS analysis in the Output tab.

## Workspace and Data Storage

By default the app writes to:

- `%LOCALAPPDATA%\ResumeEngine\source_documents`
- `%LOCALAPPDATA%\ResumeEngine\drafts`
- `%LOCALAPPDATA%\ResumeEngine\canonical`
- `%LOCALAPPDATA%\ResumeEngine\outputs`
- `%LOCALAPPDATA%\ResumeEngine\backups`
- `%LOCALAPPDATA%\ResumeEngine\app.db`

What gets stored there:

- uploaded source files
- generated draft JSON files
- confirmed canonical JSON files
- generated resume artifacts
- run history metadata
- backups before canonical data is replaced

## Generated Outputs

The app can generate:

- Tailored resume Markdown
- Unified diff against the previous version
- JD analysis JSON
- ATS analysis JSON
- Optional PDF export

## Troubleshooting

### `PySide6 is not installed`

Install dependencies again:

```powershell
pip install -r requirements.txt
```

### `python-docx is not installed` or `pypdf is not installed`

These packages are required for first-run document import:

```powershell
pip install -r requirements.txt
```

### PDF import fails

Only text-based PDFs are supported in v1. Scanned or image-only PDFs are rejected. Convert the PDF to a text-based PDF or use a `DOCX` version instead.

### PDF export does not generate a file

Install `pandoc` and ensure it is available on your `PATH`.

Quick check:

```powershell
pandoc --version
```

### The app launches but tailoring is disabled

You must confirm the generated `master_resume.json` and `skills_taxonomy.json` first. Drafts do not become active automatically.

### The imported draft looks incomplete

The ingestion pipeline is heuristic. Review the source documents, replace low-quality inputs, and regenerate the draft. Clear section headings such as `SUMMARY`, `SKILLS`, `EXPERIENCE`, and `PROJECTS` improve extraction quality.

### Outputs are missing

Check:

- that canonical files were confirmed
- that the pasted job description is not empty
- that the workspace under `%LOCALAPPDATA%\ResumeEngine` is writable
- that logs under `%LOCALAPPDATA%\ResumeEngine\logs` do not show an import or render error

## Development

Install dependencies, then run tests:

```powershell
python -m pytest -q tests
```

Compile-check the project:

```powershell
@'
import compileall
print(compileall.compile_dir('.', quiet=1))
'@ | python -
```

## Extending the Project

- Improve import heuristics in `app/ingestion.py`
- Extend the GUI in `app/gui.py`
- Adjust scoring in `engine/scorer.py` and `engine/matcher.py`
- Update taxonomy defaults in `data/skills_taxonomy.json`
- Customize rendering in `templates/resume_template.md`
- Add optional provider-backed features behind explicit config flags

## Optional: Command Prompt Usage

Resume Engine also works through Command Prompt or PowerShell if you want a non-GUI workflow.

Legacy CLI mode using repo data:

```powershell
python main.py --jd data/job_descriptions/sample_jd.txt --company Amazon --role SDE2
```

Workspace-backed CLI mode using canonical files confirmed through the desktop app:

```powershell
python main.py --workspace "$env:LOCALAPPDATA\ResumeEngine" --jd data/job_descriptions/sample_jd.txt --company Amazon --role SDE2
```

Use the CLI only if you specifically want scripted execution. For normal day-to-day usage, prefer the desktop GUI.

## Open Source Project Checklist

Before publishing this publicly on GitHub, make sure the repository also includes:

- a `LICENSE` file
- a `.gitignore`
- screenshots or a short demo GIF
- example inputs that are safe to publish
- a short release note template
- clear contribution guidelines if you want outside PRs

## GitHub Release Steps

### 1. Prepare the release

- Update the README and documentation.
- Verify `requirements.txt`, packaging files, and workflow files are current.
- Run:

```powershell
python -m pytest -q tests
```

### 2. Build the desktop executable

```powershell
.\scripts\build_windows.ps1
```

This uses the PyInstaller spec in `packaging/resume_engine.spec`.

### 3. Package an installer

Use Inno Setup with `packaging/resume_engine.iss` to create a Windows installer from the built executable.

### 4. Commit and tag

```powershell
git add .
git commit -m "Release v0.1.0"
git tag v0.1.0
git push origin main
git push origin v0.1.0
```

### 5. Create the GitHub release

In GitHub:

1. Open the repository.
2. Go to **Releases**.
3. Click **Draft a new release**.
4. Select the tag you pushed, for example `v0.1.0`.
5. Set the release title, for example `Resume Engine v0.1.0`.
6. Add release notes:
   - what was added
   - what changed
   - known limitations
   - upgrade notes
7. Upload the generated `.exe` or installer artifact.
8. Publish the release.

### 6. Optional CI path

This repo already includes a Windows GitHub Actions workflow at `.github/workflows/windows-desktop.yml`. You can use Actions artifacts as part of your release process, or extend that workflow later to publish GitHub Releases automatically when a version tag is pushed.

## Current Limitations

- PDF import supports text-based PDFs only
- Core workflow is local-only and offline-first
- Ingestion is heuristic and intentionally requires user confirmation
- GUI packaging and installer publishing still require a release workflow step
