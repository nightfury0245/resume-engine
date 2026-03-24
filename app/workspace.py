from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path


def default_workspace_root() -> Path:
    local_app_data = os.getenv("LOCALAPPDATA")
    if local_app_data:
        return Path(local_app_data) / "ResumeEngine"
    return Path.cwd() / ".resume_engine_workspace"


@dataclass(frozen=True)
class WorkspacePaths:
    root: Path
    sources_dir: Path
    drafts_dir: Path
    canonical_dir: Path
    backups_dir: Path
    outputs_dir: Path
    logs_dir: Path
    db_path: Path

    @classmethod
    def from_root(cls, root: Path | None = None) -> "WorkspacePaths":
        base = root or default_workspace_root()
        return cls(
            root=base,
            sources_dir=base / "source_documents",
            drafts_dir=base / "drafts",
            canonical_dir=base / "canonical",
            backups_dir=base / "backups",
            outputs_dir=base / "outputs",
            logs_dir=base / "logs",
            db_path=base / "app.db",
        )

    def ensure(self) -> None:
        for path in (
            self.root,
            self.sources_dir,
            self.drafts_dir,
            self.canonical_dir,
            self.backups_dir,
            self.outputs_dir,
            self.logs_dir,
        ):
            path.mkdir(parents=True, exist_ok=True)

        (self.outputs_dir / "tailored_resumes").mkdir(parents=True, exist_ok=True)
        (self.outputs_dir / "diffs").mkdir(parents=True, exist_ok=True)
        (self.outputs_dir / "analysis").mkdir(parents=True, exist_ok=True)
        (self.outputs_dir / "ats").mkdir(parents=True, exist_ok=True)

    @property
    def canonical_resume_path(self) -> Path:
        return self.canonical_dir / "master_resume.json"

    @property
    def canonical_taxonomy_path(self) -> Path:
        return self.canonical_dir / "skills_taxonomy.json"

    @property
    def draft_resume_path(self) -> Path:
        return self.drafts_dir / "master_resume_draft.json"

    @property
    def draft_taxonomy_path(self) -> Path:
        return self.drafts_dir / "skills_taxonomy_draft.json"

    @property
    def draft_manifest_path(self) -> Path:
        return self.drafts_dir / "draft_manifest.json"

    def is_initialized(self) -> bool:
        return self.canonical_resume_path.exists() and self.canonical_taxonomy_path.exists()
