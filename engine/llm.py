from __future__ import annotations

"""
Optional LLM integration.

This module is intentionally unused by default: the engine is fully runnable without
any paid APIs. If you enable `openai.enabled: true` in `config.yaml` and install the
`openai` package, you can wire JD parsing/rewriting helpers through this wrapper.
"""

import os
from dataclasses import dataclass
from typing import Any


@dataclass(frozen=True)
class LlmConfig:
    enabled: bool
    api_key_env: str
    model: str
    base_url: str | None = None


class OpenAIWrapper:
    def __init__(self, cfg: LlmConfig) -> None:
        self._cfg = cfg
        if not cfg.enabled:
            raise RuntimeError("OpenAIWrapper is disabled (set openai.enabled=true in config.yaml).")

        key = os.getenv(cfg.api_key_env)
        if not key:
            raise RuntimeError(f"Missing API key in environment variable: {cfg.api_key_env}")

        try:
            from openai import OpenAI  # type: ignore
        except Exception as e:  # pragma: no cover
            raise RuntimeError("openai package not installed. Add `openai>=1.0` to requirements.") from e

        kwargs: dict[str, Any] = {"api_key": key}
        if cfg.base_url:
            kwargs["base_url"] = cfg.base_url
        self._client = OpenAI(**kwargs)

    def complete(self, prompt: str, *, system: str = "You are a helpful assistant.") -> str:
        # Keep this intentionally minimal; callers must enforce "no fabrication" policies.
        resp = self._client.chat.completions.create(
            model=self._cfg.model,
            messages=[
                {"role": "system", "content": system},
                {"role": "user", "content": prompt},
            ],
        )
        return (resp.choices[0].message.content or "").strip()

