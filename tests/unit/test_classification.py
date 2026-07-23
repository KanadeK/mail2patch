from __future__ import annotations

import pytest

from mail2patch.domain.classification import classify_message
from mail2patch.domain.models import MessageCategory


@pytest.mark.parametrize(
    ("subject", "body", "expected"),
    [
        (
            "Bug: pagination drops an item",
            "Steps to reproduce:\n1. Request page 2\nExpected: two rows\nActual: one row",
            MessageCategory.BUG,
        ),
        (
            "Configuration help for timezone",
            "Which environment variable controls the timezone setting?",
            MessageCategory.CONFIGURATION,
        ),
        (
            "Feature request: CSV export",
            "Please add support for exporting the issue list as CSV.",
            MessageCategory.FEATURE_REQUEST,
        ),
        (
            "A question",
            "The screen felt different yesterday. Can someone take a look?",
            MessageCategory.UNKNOWN,
        ),
    ],
)
def test_classifies_with_explainable_rules(
    subject: str, body: str, expected: MessageCategory
) -> None:
    result = classify_message(subject, body)

    assert result.category is expected
    if expected is MessageCategory.UNKNOWN:
        assert result.confidence == 0.0
        assert result.reasons == ()
    else:
        assert 0.5 <= result.confidence <= 1.0
        assert result.reasons
        assert result.scores[expected] > 0


def test_bug_evidence_outweighs_polite_feature_language() -> None:
    result = classify_message(
        "Could you fix the checkout crash?",
        "Regression. Steps to reproduce:\n1. Submit checkout\nActual: stack trace",
    )

    assert result.category is MessageCategory.BUG
    assert result.scores[MessageCategory.BUG] > result.scores[MessageCategory.FEATURE_REQUEST]
