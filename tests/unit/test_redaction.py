from __future__ import annotations

from mail2patch.domain.redaction import Redactor


def test_redacts_sensitive_values_with_stable_typed_markers() -> None:
    text = (
        "Contact alice@example.com or alice@example.com from 203.0.113.42. "
        "Authorization: Bearer abcdefghijklmnop. "
        "password=hunter-42, phone +1 (415) 555-0132, path C:\\Users\\Alice\\logs."
    )

    result = Redactor().redact(text)

    for secret in (
        "alice@example.com",
        "203.0.113.42",
        "abcdefghijklmnop",
        "hunter-42",
        "+1 (415) 555-0132",
        "C:\\Users\\Alice",
    ):
        assert secret not in result.text
    assert result.text.count("[REDACTED_EMAIL_1]") == 2
    assert "[REDACTED_IPV4_1]" in result.text
    assert "[REDACTED_TOKEN_1]" in result.text
    assert "[REDACTED_SECRET_1]" in result.text
    assert "[REDACTED_PHONE_1]" in result.text
    assert "[REDACTED_PATH_1]" in result.text
    assert len(result.findings) == 6


def test_redacts_multiple_fields_in_one_marker_namespace() -> None:
    fields, findings = Redactor().redact_fields(
        {
            "sender": "alice@example.com",
            "body": "Reply to alice@example.com, copy bob@example.net.",
        }
    )

    assert fields["sender"] == "[REDACTED_EMAIL_1]"
    assert "[REDACTED_EMAIL_1]" in fields["body"]
    assert "[REDACTED_EMAIL_2]" in fields["body"]
    assert len(findings) == 2


def test_plain_text_is_unchanged() -> None:
    result = Redactor().redact("Pagination returns one item instead of two.")

    assert result.text == "Pagination returns one item instead of two."
    assert result.findings == ()
