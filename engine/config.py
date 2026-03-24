from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Any

import yaml


@dataclass(frozen=True)
class PathsConfig:
    master_resume: str
    skills_taxonomy: str
    resume_template: str
    output_dir: str
    tailored_resumes_dir: str
    diffs_dir: str


@dataclass(frozen=True)
class FeatureFlags:
    use_spacy: bool = False
    enable_pdf: bool = False
    enable_git_integration: bool = False


@dataclass(frozen=True)
class PdfConfig:
    pandoc_command: str = "pandoc"


@dataclass(frozen=True)
class OpenAIConfig:
    enabled: bool = False
    api_key_env: str = "OPENAI_API_KEY"
    model: str = "gpt-4o-mini"
    base_url: str | None = None


@dataclass(frozen=True)
class Config:
    paths: PathsConfig
    features: FeatureFlags
    pdf: PdfConfig
    openai: OpenAIConfig

    @staticmethod
    def load(path: Path) -> "Config":
        data = yaml.safe_load(path.read_text(encoding="utf-8")) if path.exists() else {}

        def _get(d: dict[str, Any], k: str, default: Any) -> Any:
            return d[k] if k in d else default

        paths_d = data.get("paths", {})
        features_d = data.get("features", {})
        pdf_d = data.get("pdf", {})
        openai_d = data.get("openai", {})

        paths = PathsConfig(
            master_resume=_get(paths_d, "master_resume", "data/master_resume.json"),
            skills_taxonomy=_get(paths_d, "skills_taxonomy", "data/skills_taxonomy.json"),
            resume_template=_get(paths_d, "resume_template", "templates/resume_template.md"),
            output_dir=_get(paths_d, "output_dir", "output"),
            tailored_resumes_dir=_get(paths_d, "tailored_resumes_dir", "output/tailored_resumes"),
            diffs_dir=_get(paths_d, "diffs_dir", "output/diffs"),
        )

        features = FeatureFlags(
            use_spacy=bool(_get(features_d, "use_spacy", False)),
            enable_pdf=bool(_get(features_d, "enable_pdf", False)),
            enable_git_integration=bool(_get(features_d, "enable_git_integration", False)),
        )

        pdf = PdfConfig(
            pandoc_command=str(_get(pdf_d, "pandoc_command", "pandoc")),
        )

        openai = OpenAIConfig(
            enabled=bool(_get(openai_d, "enabled", False)),
            api_key_env=str(_get(openai_d, "api_key_env", "OPENAI_API_KEY")),
            model=str(_get(openai_d, "model", "gpt-4o-mini")),
            base_url=openai_d.get("base_url", None),
        )

        return Config(paths=paths, features=features, pdf=pdf, openai=openai)

