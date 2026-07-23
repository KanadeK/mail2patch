from __future__ import annotations

import json
from pathlib import Path

import pytest
from typer.testing import CliRunner

from mail2patch.cli import app

pytestmark = pytest.mark.e2e


def _json_output(output: str) -> object:
    lines = output.splitlines()
    for index, line in enumerate(lines):
        if line.startswith(("{", "[")):
            return json.loads("\n".join(lines[index:]))
    raise AssertionError(f"command did not produce JSON: {output}")


def test_cli_bug_to_approved_local_pr_workflow(
    tmp_path: Path,
    project_root: Path,
    fixture_repo: Path,
) -> None:
    runner = CliRunner()
    workspace = tmp_path / "cli-workspace"
    email_path = project_root / "examples" / "mail" / "01-pagination.eml"
    root_args = ["--workspace", str(workspace)]

    ingested = runner.invoke(app, [*root_args, "ingest", str(email_path)])
    assert ingested.exit_code == 0, ingested.output
    records = _json_output(ingested.output)
    assert isinstance(records, list)
    case_id = records[0]["case_id"]

    proposed = runner.invoke(
        app,
        [*root_args, "propose", case_id, "--repo", str(fixture_repo)],
    )
    assert proposed.exit_code == 0, proposed.output
    proposal = _json_output(proposed.output)
    assert isinstance(proposal, dict)
    proposal_id = proposal["proposal_id"]
    assert proposal["before"]["exit_code"] != 0
    assert proposal["after"]["exit_code"] == 0

    blocked = runner.invoke(
        app,
        [
            *root_args,
            "create-pr",
            proposal_id,
            "--by",
            "maintainer",
            "--mode",
            "local",
        ],
    )
    assert blocked.exit_code == 2
    assert "requires recorded human approval" in blocked.output
    assert not list(workspace.glob("exports/pr-requests/*.json"))

    approved = runner.invoke(
        app,
        [
            *root_args,
            "approve",
            proposal_id,
            "--by",
            "maintainer",
            "--reason",
            "Reviewed the isolated diff and before/after test evidence.",
        ],
    )
    assert approved.exit_code == 0, approved.output

    created = runner.invoke(
        app,
        [
            *root_args,
            "create-pr",
            proposal_id,
            "--by",
            "maintainer",
            "--mode",
            "local",
        ],
    )
    assert created.exit_code == 0, created.output
    result = _json_output(created.output)
    assert isinstance(result, dict)
    assert result["mode"] == "local"
    assert Path(result["artifact_path"]).is_file()

    audit = runner.invoke(app, [*root_args, "audit"])
    assert audit.exit_code == 0, audit.output
    report = _json_output(audit.output)
    assert isinstance(report, dict)
    assert report["valid"] is True
    assert [event["action"] for event in report["events"]] == [
        "case.created",
        "proposal.created",
        "proposal.approved",
        "pr.local-exported",
    ]


def test_cli_mbox_ingestion_exports_six_cases(
    tmp_path: Path,
    project_root: Path,
) -> None:
    runner = CliRunner()
    workspace = tmp_path / "mbox-workspace"
    mbox = project_root / "examples" / "mail" / "all-support.mbox"

    result = runner.invoke(
        app,
        ["--workspace", str(workspace), "ingest", str(mbox)],
    )

    assert result.exit_code == 0, result.output
    records = _json_output(result.output)
    assert isinstance(records, list)
    assert len(records) == 6
    assert sorted(item["classification"]["category"] for item in records) == [
        "bug",
        "bug",
        "bug",
        "configuration",
        "feature-request",
        "unknown",
    ]
    assert len(list(workspace.glob("exports/issues/*.md"))) == 6
