from __future__ import annotations

import math
import re


def _tokenize(text: str) -> set[str]:
    toks = re.findall(r"[A-Za-z0-9+.#/-]+", text.lower())
    return {t for t in toks if len(t) >= 2}


def score_terms_overlap(jd_terms: set[str], doc_text: str) -> float:
    if not jd_terms:
        return 0.0
    doc_terms = _tokenize(doc_text)
    inter = jd_terms.intersection(doc_terms)

    # Smooth normalization: reward coverage, lightly penalize verbosity.
    coverage = len(inter) / max(1, len(jd_terms))
    penalty = 1.0 / (1.0 + math.log(1 + len(doc_terms)))
    return coverage / penalty

