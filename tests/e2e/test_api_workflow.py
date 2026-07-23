from __future__ import annotations

import base64
from collections.abc import Callable
from datetime import datetime
from pathlib import Path
from typing import cast

import pytest
from fastapi.testclient import TestClient

from mail2patch.api import create_app

pytestmark = pytest.mark.e2e


def _import(
    client: TestClient,
    path: Path,
    *,
    actor: str = "api-e2e",
) -> dict[str, object]:
    response = client.post(
        "/v1/cases/import",
        json={
            "source_name": path.name,
            "content_base64": base64.b64encode(path.read_bytes()).decode("ascii"),
            "actor": actor,
        },
    )
    assert response.status_code == 200, response.text
    payload = response.json()
    assert isinstance(payload, list)
    return cast(dict[str, object], payload[0])


def test_api_enforces_approval_and_exports_sanitized_pr_request(
    tmp_path: Path,
    project_root: Path,
    fixture_repo: Path,
    fixed_clock: Callable[[], datetime],
) -> None:
    workspace = tmp_path / "api-workspace"
    client = TestClient(create_app(workspace, clock=fixed_clock))
    record = _import(
        client,
        project_root / "examples" / "mail" / "02-admin-role.eml",
    )
    case_id = str(record["case_id"])

    proposed = client.post(
        f"/v1/cases/{case_id}/proposals",
        json={"repository_path": str(fixture_repo), "actor": "api-e2e"},
    )
    assert proposed.status_code == 200, proposed.text
    proposal = proposed.json()
    proposal_id = proposal["proposal_id"]

    blocked = client.post(
        f"/v1/proposals/{proposal_id}/pull-request",
        json={"actor": "api-e2e", "mode": "local", "base_branch": "main"},
    )
    assert blocked.status_code == 403
    assert not list(workspace.glob("exports/pr-requests/*.json"))

    approved = client.post(
        f"/v1/proposals/{proposal_id}/approve",
        json={
            "actor": "reviewer@example.test",
            "reason": "Reviewed evidence; token=synthetic-approval-secret.",
        },
    )
    assert approved.status_code == 200, approved.text
    assert approved.json()["approval"]["actor"] == "[REDACTED_EMAIL_1]"
    assert "synthetic-approval-secret" not in approved.text

    created = client.post(
        f"/v1/proposals/{proposal_id}/pull-request",
        json={"actor": "api-e2e", "mode": "local", "base_branch": "main"},
    )
    assert created.status_code == 200, created.text
    artifact = Path(created.json()["artifact_path"])
    assert artifact.is_file()
    assert "synthetic-approval-secret" not in artifact.read_text(encoding="utf-8")

    audit = client.get("/v1/audit")
    assert audit.status_code == 200
    assert audit.json()["valid"] is True
    assert len(audit.json()["events"]) == 4


def test_api_reports_invalid_input_and_non_bug_policy_errors(
    tmp_path: Path,
    project_root: Path,
    fixture_repo: Path,
) -> None:
    client = TestClient(create_app(tmp_path / "api-errors"))

    invalid = client.post(
        "/v1/cases/import",
        json={
            "source_name": "invalid.eml",
            "content_base64": "!!!!",
            "actor": "api-e2e",
        },
    )
    assert invalid.status_code == 400

    missing = client.get("/v1/cases/case_missing")
    assert missing.status_code == 404

    config_record = _import(
        client,
        project_root / "examples" / "mail" / "04-timezone-config.eml",
    )
    rejected = client.post(
        f"/v1/cases/{config_record['case_id']}/proposals",
        json={"repository_path": str(fixture_repo), "actor": "api-e2e"},
    )
    assert rejected.status_code == 400
    assert "candidate patches require a bug classification" in rejected.text
