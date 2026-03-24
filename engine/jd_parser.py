from __future__ import annotations

"""Job description parsing and keyword extraction.

Goal: turn raw JD text into a structured analysis that can be matched against a structured
master resume. This stays deterministic and avoids hallucination/fabrication.
"""

import hashlib
import json
import re
from collections import Counter
from dataclasses import dataclass
from pathlib import Path

from engine.models import JobDescriptionAnalysis


_DEFAULT_STOPWORDS = {
    "a",
    "an",
    "and",
    "are",
    "as",
    "at",
    "be",
    "but",
    "by",
    "for",
    "from",
    "in",
    "into",
    "is",
    "it",
    "of",
    "on",
    "or",
    "our",
    "that",
    "the",
    "their",
    "this",
    "to",
    "with",
    "you",
    "your",
}

_ACTION_VERBS = {
    "built",
    "designed",
    "implemented",
    "owned",
    "led",
    "optimized",
    "improved",
    "reduced",
    "increased",
    "delivered",
    "migrated",
    "automated",
    "scaled",
    "refactored",
    "shipped",
    "collaborated",
    "mentored",
    "architected",
    "developed",
    "deployed",
    "integrated",
    "analyzed",
    "measured",
    "monitored",
}


def _normalize(text: str) -> str:
    return re.sub(r"\s+", " ", text.strip())


def _hash_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:12]


def _split_sections(text: str) -> dict[str, str]:
    # Simple heuristic split for headings like "Required", "Preferred", "Qualifications".
    lines = [ln.rstrip() for ln in text.splitlines()]
    joined = "\n".join(lines)

    patterns = {
        "required": r"(?im)^(required|requirements|minimum qualifications)\s*:?$",
        "preferred": r"(?im)^(preferred|nice to have|preferred qualifications)\s*:?$",
    }

    spans: list[tuple[int, str]] = []
    for key, pat in patterns.items():
        m = re.search(pat, joined)
        if m:
            spans.append((m.start(), key))
    spans.sort()

    if not spans:
        return {"required": joined, "preferred": ""}

    sections: dict[str, str] = {"required": "", "preferred": ""}
    for i, (start, key) in enumerate(spans):
        end = spans[i + 1][0] if i + 1 < len(spans) else len(joined)
        sections[key] = joined[start:end]

    # If one section missing, treat all as required.
    if not sections["required"]:
        sections["required"] = joined
    return sections


def _load_taxonomy(path: Path) -> dict[str, list[str]]:
    data = json.loads(path.read_text(encoding="utf-8"))
    # Expected: {"category": ["Python", "AWS", ...], ...}
    return {
        str(k): [str(x) for x in v]
        for k, v in data.items()
        if isinstance(v, list)
    }


def _extract_terms(text: str, taxonomy: dict[str, list[str]]) -> tuple[list[str], list[str]]:
    # Returns (skills, tools) using vocabulary matches.
    low = text.lower()
    skills: set[str] = set()
    tools: set[str] = set()

    tool_categories = {"tools", "cloud", "databases", "devops"}

    for cat, terms in taxonomy.items():
        for t in terms:
            t_norm = t.strip()
            if not t_norm:
                continue
            # Phrase match with very light boundary handling.
            pat = re.escape(t_norm.lower())
            if re.search(rf"(?<![\w/#.+-]){pat}(?![\w/#.+-])", low):
                if cat.lower() in tool_categories:
                    tools.add(t_norm)
                else:
                    skills.add(t_norm)

    return sorted(skills), sorted(tools)


def _repeated_keywords(text: str, limit: int = 25) -> list[dict[str, object]]:
    words = re.findall(r"[A-Za-z][A-Za-z0-9+.#/-]{1,}", text)
    norm = [w.lower() for w in words]
    norm = [w for w in norm if w not in _DEFAULT_STOPWORDS]
    counts = Counter(norm)

    items = [(k, v) for k, v in counts.items() if len(k) >= 3 and v >= 2]
    items.sort(key=lambda kv: (-kv[1], kv[0]))
    return [{"term": k, "count": v} for k, v in items[:limit]]


def _extract_action_verbs(text: str) -> list[str]:
    words = {w.lower() for w in re.findall(r"[A-Za-z]+", text)}
    return sorted(_ACTION_VERBS.intersection(words))


@dataclass
class JobDescriptionAnalyzer:
    skills_taxonomy_path: Path
    use_spacy: bool = False

    def analyze(self, text: str) -> JobDescriptionAnalysis:
        """Analyze raw JD text into required/preferred skills, tools, keywords, and verbs."""
        text = _normalize(text)
        jd_hash = _hash_text(text)
        taxonomy = _load_taxonomy(self.skills_taxonomy_path)

        sections = _split_sections(text)
        required_skills, required_tools = _extract_terms(sections.get("required", ""), taxonomy)
        preferred_skills, preferred_tools = _extract_terms(sections.get("preferred", ""), taxonomy)

        tools = sorted(set(required_tools).union(preferred_tools))
        repeated = _repeated_keywords(text)
        verbs = _extract_action_verbs(text)

        # Optional enrichment hook: if enabled and spaCy is available, treat noun chunks as extra keywords.
        if self.use_spacy:
            try:
                import spacy  # type: ignore

                # Requires `python -m spacy download en_core_web_sm`.
                nlp = spacy.load("en_core_web_sm")
                doc = nlp(text)
                chunks = [
                    re.sub(r"\s+", " ", c.text.strip()).lower()
                    for c in doc.noun_chunks
                    if 3 <= len(c.text.strip()) <= 40
                ]
                if chunks:
                    counts = Counter(chunks)
                    for term, count in counts.most_common(10):
                        repeated.append({"term": term, "count": int(count)})
            except Exception:
                # Stay robust: spaCy is strictly optional.
                pass

        return JobDescriptionAnalysis(
            required_skills=required_skills,
            preferred_skills=preferred_skills,
            tools=tools,
            repeated_keywords=repeated,
            action_verbs=verbs,
            jd_hash=jd_hash,
        )
