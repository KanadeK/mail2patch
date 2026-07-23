from __future__ import annotations

import sqlite3
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

from mail2patch.domain.models import AuditEvent, MessageCategory
from mail2patch.services.pipeline import Mail2PatchService


def test_pipeline_persists_idempotently_and_reopens_with_valid_audit(
    tmp_path: Path,
    project_root: Path,
    fixed_clock: Callable[[], datetime],
) -> None:
    workspace = tmp_path / "workspace"
    source = project_root / "examples" / "mail" / "01-pagination.eml"
    service = Mail2PatchService(workspace, clock=fixed_clock)

    first = service.ingest_path(source, actor="operator@example.test")
    second = service.ingest_path(source, actor="operator@example.test")
    reopened = Mail2PatchService(workspace, clock=fixed_clock)
    events, problems = reopened.audit()

    assert first == second
    assert len(reopened.list_cases()) == 1
    assert first[0].classification.category is MessageCategory.BUG
    assert (workspace / "exports" / "issues" / f"{first[0].case_id}.md").is_file()
    assert len(events) == 1
    assert events[0].actor == "[REDACTED_EMAIL_1]"
    assert problems == ()

    database_bytes = (workspace / "state.sqlite3").read_bytes()
    issue_bytes = (workspace / "exports" / "issues" / f"{first[0].case_id}.md").read_bytes()
    for sensitive in (
        b"alice.customer@example.test",
        b"synthetic-secret-314159",
        b"203.0.113.42",
    ):
        assert sensitive not in database_bytes
        assert sensitive not in issue_bytes


def test_audit_verification_detects_database_tampering(
    tmp_path: Path,
    project_root: Path,
    fixed_clock: Callable[[], datetime],
) -> None:
    workspace = tmp_path / "workspace"
    service = Mail2PatchService(workspace, clock=fixed_clock)
    source = project_root / "examples" / "mail" / "04-timezone-config.eml"
    service.ingest_path(source)
    event = service.audit()[0][0]
    tampered = event.model_copy(update={"details": {"category": "rewritten"}})

    with sqlite3.connect(workspace / "state.sqlite3") as connection:
        connection.execute(
            "UPDATE audit_events SET payload = ? WHERE sequence = 1",
            (tampered.model_dump_json(),),
        )

    events, problems = service.audit()

    assert isinstance(events[0], AuditEvent)
    assert problems == ("event 1 digest mismatch",)
