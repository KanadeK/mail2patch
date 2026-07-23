from __future__ import annotations

from mail2patch.domain.classification import classify_message
from mail2patch.domain.issue_draft import build_issue_draft, extract_reproduction
from mail2patch.domain.models import AttachmentMetadata, SupportMessage


def _message() -> SupportMessage:
    return SupportMessage(
        message_id="msg_123",
        source_name="pagination.eml",
        subject="Pagination drops the final row",
        sender="[REDACTED_EMAIL_1]",
        recipients=("[REDACTED_EMAIL_2]",),
        body=(
            "The second page contains one row instead of two.\n\n"
            "Steps to reproduce:\n"
            "1. Start the fixture API.\n"
            "2) Request /items?page=2&page_size=2.\n"
            "- Read the JSON items array.\n"
            "Expected: the array contains charlie and delta.\n"
            "Actual: the array contains only charlie.\n"
            "Environment: fixture-app 1.0 on Python 3.12"
        ),
        attachments=(
            AttachmentMetadata(
                filename="trace.txt",
                content_type="text/plain",
                size_bytes=120,
                sha256="a" * 64,
            ),
        ),
    )


def test_extracts_numbered_and_bulleted_reproduction_steps() -> None:
    reproduction = extract_reproduction(_message().body)

    assert reproduction.steps == (
        "Start the fixture API.",
        "Request /items?page=2&page_size=2.",
        "Read the JSON items array.",
    )
    assert reproduction.expected == "the array contains charlie and delta."
    assert reproduction.actual == "the array contains only charlie."
    assert reproduction.environment == ("fixture-app 1.0 on Python 3.12",)


def test_builds_structured_issue_and_markdown() -> None:
    message = _message()
    classification = classify_message(message.subject, message.body)

    draft = build_issue_draft(message, classification)
    markdown = draft.render_markdown()

    assert draft.source_message_id == message.message_id
    assert draft.title == "[bug] Pagination drops the final row"
    assert draft.reproduction.steps[1].startswith("Request /items")
    assert draft.labels == ("bug", "mail2patch", "needs-human-review")
    assert "- [ ] Start the fixture API." in markdown
    assert "trace.txt (text/plain, 120 bytes)" in markdown
    assert "[REDACTED_EMAIL_1]" not in markdown
