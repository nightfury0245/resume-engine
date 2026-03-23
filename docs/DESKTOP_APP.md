# Desktop App Notes

## First-Run Ingestion

- Supported inputs: `DOCX` and text-based `PDF`.
- The app copies uploaded documents into the local workspace before parsing them.
- Parsing is heuristic by design. Generated drafts must be reviewed before confirmation.
- Scanned/image PDFs are rejected because v1 does not ship OCR.

## Workspace Layout

- `source_documents/`: uploaded source files kept for regeneration.
- `drafts/`: generated but unconfirmed `master_resume.json` and `skills_taxonomy.json`.
- `canonical/`: confirmed JSON files used for tailoring.
- `outputs/`: tailored resumes, diffs, ATS analysis, and JD analysis.
- `backups/`: snapshots created before canonical files are replaced.
- `app.db`: SQLite metadata for imported documents, settings, and run history.

## Packaging

- `desktop_app.py` is the GUI entrypoint.
- `packaging/resume_engine.spec` builds the Windows executable with PyInstaller.
- `packaging/resume_engine.iss` packages the executable into an Inno Setup installer.
