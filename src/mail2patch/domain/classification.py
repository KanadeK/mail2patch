from __future__ import annotations

import re

from mail2patch.domain.models import Classification, MessageCategory

_RULES: dict[MessageCategory, dict[str, int]] = {
    MessageCategory.BUG: {
        "actual:": 2,
        "broken": 3,
        "bug": 4,
        "crash": 5,
        "error": 3,
        "expected:": 2,
        "fails": 3,
        "incorrect": 3,
        "instead of": 2,
        "regression": 5,
        "stack trace": 4,
        "steps to reproduce": 6,
        "wrong": 3,
    },
    MessageCategory.CONFIGURATION: {
        "config": 4,
        "configuration": 5,
        "environment variable": 5,
        "how do i set": 4,
        "installation": 2,
        "setup": 2,
        "setting": 3,
        "timezone": 4,
    },
    MessageCategory.FEATURE_REQUEST: {
        "add support": 4,
        "could you add": 4,
        "enhancement": 4,
        "export": 2,
        "feature request": 6,
        "new feature": 5,
        "please add": 4,
        "support for": 3,
        "would like": 3,
    },
}

_CATEGORY_ORDER = (
    MessageCategory.BUG,
    MessageCategory.CONFIGURATION,
    MessageCategory.FEATURE_REQUEST,
)


def _contains(text: str, phrase: str) -> bool:
    if re.fullmatch(r"[a-z0-9]+", phrase):
        return re.search(rf"\b{re.escape(phrase)}\b", text) is not None
    return phrase in text


def classify_message(subject: str, body: str) -> Classification:
    text = f"{subject}\n{body}".casefold()
    scores = {category: 0 for category in MessageCategory}
    matched: dict[MessageCategory, list[tuple[str, int]]] = {
        category: [] for category in _CATEGORY_ORDER
    }

    for category, rules in _RULES.items():
        for phrase, weight in rules.items():
            if _contains(text, phrase):
                scores[category] += weight
                matched[category].append((phrase, weight))

    ranked = sorted(
        _CATEGORY_ORDER,
        key=lambda category: (-scores[category], _CATEGORY_ORDER.index(category)),
    )
    winner = ranked[0]
    top_score = scores[winner]
    if top_score < 2:
        return Classification(
            category=MessageCategory.UNKNOWN,
            confidence=0.0,
            scores=scores,
            reasons=(),
        )

    second_score = scores[ranked[1]]
    confidence = min(1.0, 0.5 + (top_score - second_score) / (2 * max(top_score, 1)))
    reasons = tuple(
        f"{winner.value}:{phrase} (+{weight})"
        for phrase, weight in sorted(matched[winner], key=lambda item: (-item[1], item[0]))
    )
    return Classification(
        category=winner,
        confidence=round(confidence, 3),
        scores=scores,
        reasons=reasons,
    )
