from __future__ import annotations

from pathlib import Path

import pytest

from mail2patch.adapters.email_files import (
    MailLimits,
    MailParseError,
    parse_mail_path,
    parse_message_bytes,
)
from mail2patch.domain.classification import classify_message
from mail2patch.domain.models import MessageCategory

pytestmark = pytest.mark.integration


def test_parses_real_multipart_eml_and_keeps_only_attachment_metadata(
    project_root: Path,
) -> None:
    path = project_root / "examples" / "mail" / "01-pagination.eml"

    message = parse_mail_path(path)[0]
    serialized = message.model_dump_json()

    assert message.subject == "Bug: pagination drops the final row"
    assert message.redaction_count >= 4
    assert len(message.attachments) == 1
    attachment = message.attachments[0]
    assert attachment.filename == "pagination-trace.txt"
    assert attachment.content_type == "text/plain"
    assert attachment.size_bytes > 0
    assert len(attachment.sha256) == 64
    for sensitive in (
        "alice.customer@example.test",
        "synthetic-secret-314159",
        "203.0.113.42",
    ):
        assert sensitive not in serialized


def test_parses_six_message_mbox_with_expected_categories(project_root: Path) -> None:
    path = project_root / "examples" / "mail" / "all-support.mbox"

    messages = parse_mail_path(path)
    categories = tuple(
        classify_message(message.subject, message.body).category for message in messages
    )

    assert len(messages) == 6
    assert categories == (
        MessageCategory.BUG,
        MessageCategory.BUG,
        MessageCategory.BUG,
        MessageCategory.CONFIGURATION,
        MessageCategory.FEATURE_REQUEST,
        MessageCategory.UNKNOWN,
    )


def test_rejects_missing_unsupported_and_oversized_inputs(tmp_path: Path) -> None:
    with pytest.raises(MailParseError, match="does not exist"):
        parse_mail_path(tmp_path / "missing.eml")

    unsupported = tmp_path / "message.txt"
    unsupported.write_text("Subject: hello\n\nbody", encoding="utf-8")
    with pytest.raises(MailParseError, match="supported mail extensions"):
        parse_mail_path(unsupported)

    with pytest.raises(MailParseError, match="exceeds"):
        parse_message_bytes(
            b"Subject: large\n\n" + (b"x" * 64),
            source_name="large.eml",
            limits=MailLimits(max_source_bytes=32),
        )
