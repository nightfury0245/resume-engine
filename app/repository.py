from __future__ import annotations

import json
import shutil
import sqlite3
from dataclasses import dataclass
from datetime import datetime
from pathlib import Path
from typing import Any

from app.domain import ImportedDocument
from app.workspace import WorkspacePaths


def utc_now() -> str:
    return datetime.utcnow().replace(microsecond=0).isoformat() + "Z"


@dataclass(frozen=True)
class JobRunRecord:
    run_id: int
    company: str
    role: str
    run_date: str
    markdown_path: str
    diff_path: str
    analysis_path: str
    ats_path: str
    pdf_path: str | None


class WorkspaceRepository:
    def __init__(self, workspace: WorkspacePaths) -> None:
        self._workspace = workspace
        self._workspace.ensure()
        self._init_db()

    def _connect(self) -> sqlite3.Connection:
        conn = sqlite3.connect(self._workspace.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def _init_db(self) -> None:
        with self._connect() as conn:
            conn.executescript(
                """
                CREATE TABLE IF NOT EXISTS settings (
                    key TEXT PRIMARY KEY,
                    value TEXT NOT NULL
                );

                CREATE TABLE IF NOT EXISTS documents (
                    document_id TEXT PRIMARY KEY,
                    original_path TEXT NOT NULL,
                    stored_path TEXT NOT NULL,
                    document_type TEXT NOT NULL,
                    checksum TEXT NOT NULL,
                    extraction_status TEXT NOT NULL,
                    warnings_json TEXT NOT NULL,
                    last_imported_at TEXT NOT NULL,
                    active INTEGER NOT NULL DEFAULT 1
                );

                CREATE TABLE IF NOT EXISTS job_runs (
                    run_id INTEGER PRIMARY KEY AUTOINCREMENT,
                    company TEXT NOT NULL,
                    role TEXT NOT NULL,
                    run_date TEXT NOT NULL,
                    markdown_path TEXT NOT NULL,
                    diff_path TEXT NOT NULL,
                    analysis_path TEXT NOT NULL,
                    ats_path TEXT NOT NULL,
                    pdf_path TEXT
                );
                """
            )

    def save_setting(self, key: str, value: Any) -> None:
        payload = json.dumps(value)
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO settings(key, value) VALUES (?, ?)
                ON CONFLICT(key) DO UPDATE SET value = excluded.value
                """,
                (key, payload),
            )

    def load_setting(self, key: str, default: Any = None) -> Any:
        with self._connect() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        if row is None:
            return default
        return json.loads(row["value"])

    def save_document(self, document: ImportedDocument) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO documents(
                    document_id, original_path, stored_path, document_type, checksum,
                    extraction_status, warnings_json, last_imported_at, active
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1)
                ON CONFLICT(document_id) DO UPDATE SET
                    original_path = excluded.original_path,
                    stored_path = excluded.stored_path,
                    document_type = excluded.document_type,
                    checksum = excluded.checksum,
                    extraction_status = excluded.extraction_status,
                    warnings_json = excluded.warnings_json,
                    last_imported_at = excluded.last_imported_at,
                    active = 1
                """,
                (
                    document.document_id,
                    document.original_path,
                    document.stored_path,
                    document.document_type,
                    document.checksum,
                    document.extraction_status,
                    json.dumps(document.warnings),
                    document.last_imported_at,
                ),
            )

    def list_documents(self) -> list[ImportedDocument]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT document_id, original_path, stored_path, document_type, checksum,
                       extraction_status, warnings_json, last_imported_at
                FROM documents
                WHERE active = 1
                ORDER BY last_imported_at DESC
                """
            ).fetchall()

        documents = []
        for row in rows:
            documents.append(
                ImportedDocument(
                    document_id=row["document_id"],
                    original_path=row["original_path"],
                    stored_path=row["stored_path"],
                    document_type=row["document_type"],
                    checksum=row["checksum"],
                    extraction_status=row["extraction_status"],
                    warnings=json.loads(row["warnings_json"]),
                    last_imported_at=row["last_imported_at"],
                )
            )
        return documents

    def archive_document(self, document_id: str) -> None:
        with self._connect() as conn:
            conn.execute("UPDATE documents SET active = 0 WHERE document_id = ?", (document_id,))

    def write_json(self, path: Path, payload: dict[str, Any]) -> None:
        path.write_text(json.dumps(payload, indent=2), encoding="utf-8")

    def backup_canonical_files(self) -> Path:
        stamp = datetime.utcnow().strftime("%Y%m%d_%H%M%S")
        backup_dir = self._workspace.backups_dir / stamp
        backup_dir.mkdir(parents=True, exist_ok=True)

        if self._workspace.canonical_resume_path.exists():
            shutil.copy2(self._workspace.canonical_resume_path, backup_dir / "master_resume.json")
        if self._workspace.canonical_taxonomy_path.exists():
            shutil.copy2(self._workspace.canonical_taxonomy_path, backup_dir / "skills_taxonomy.json")
        return backup_dir

    def record_job_run(
        self,
        *,
        company: str,
        role: str,
        run_date: str,
        markdown_path: str,
        diff_path: str,
        analysis_path: str,
        ats_path: str,
        pdf_path: str | None,
    ) -> None:
        with self._connect() as conn:
            conn.execute(
                """
                INSERT INTO job_runs(
                    company, role, run_date, markdown_path, diff_path, analysis_path, ats_path, pdf_path
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """,
                (company, role, run_date, markdown_path, diff_path, analysis_path, ats_path, pdf_path),
            )

    def list_job_runs(self) -> list[JobRunRecord]:
        with self._connect() as conn:
            rows = conn.execute(
                """
                SELECT run_id, company, role, run_date, markdown_path, diff_path, analysis_path, ats_path, pdf_path
                FROM job_runs
                ORDER BY run_id DESC
                """
            ).fetchall()

        return [
            JobRunRecord(
                run_id=row["run_id"],
                company=row["company"],
                role=row["role"],
                run_date=row["run_date"],
                markdown_path=row["markdown_path"],
                diff_path=row["diff_path"],
                analysis_path=row["analysis_path"],
                ats_path=row["ats_path"],
                pdf_path=row["pdf_path"],
            )
            for row in rows
        ]
