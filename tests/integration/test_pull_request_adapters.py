from __future__ import annotations

import subprocess
from datetime import UTC, datetime
from pathlib import Path

import pytest

from mail2patch.adapters.pull_requests import (
    GitHubPullRequestAdapter,
    PullRequestError,
)
from mail2patch.domain.models import CommandEvidence, PatchProposal
from mail2patch.domain.proposals import ApprovalRequiredError, approve_proposal


def _proposal(repository: Path) -> PatchProposal:
    return PatchProposal(
        proposal_id="proposal_gate",
        case_id="case_gate",
        branch_name="main",
        repository_path=str(repository),
        diff="diff --git a/a.py b/a.py\n",
        test_command=("python", "-m", "pytest"),
        before=CommandEvidence(
            exit_code=1,
            stdout="failed",
            stderr="",
            duration_ms=5,
        ),
        after=CommandEvidence(
            exit_code=0,
            stdout="passed",
            stderr="",
            duration_ms=4,
        ),
        created_at=datetime(2026, 7, 23, 12, 0, tzinfo=UTC),
        remote_url="https://github.com/example/project.git",
    )


def test_unapproved_github_request_never_invokes_subprocess(
    fixture_repo: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    def forbidden(*args: object, **kwargs: object) -> subprocess.CompletedProcess[str]:
        raise AssertionError("subprocess must not run before approval")

    monkeypatch.setattr(subprocess, "run", forbidden)

    with pytest.raises(ApprovalRequiredError):
        GitHubPullRequestAdapter().create(
            _proposal(fixture_repo),
            title="candidate",
            body="evidence",
            base_branch="main",
        )


def test_network_push_failure_is_reported_after_approval(
    fixture_repo: Path,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    proposal = approve_proposal(
        _proposal(fixture_repo),
        actor="maintainer",
        reason="Reviewed diff and test evidence.",
        approved_at=datetime(2026, 7, 23, 12, 1, tzinfo=UTC),
    )

    def fake_run(
        args: list[str],
        **kwargs: object,
    ) -> subprocess.CompletedProcess[str]:
        if args[1:3] == ["branch", "--show-current"]:
            return subprocess.CompletedProcess(args, 0, stdout="main\n", stderr="")
        if args[1:3] == ["status", "--porcelain"]:
            return subprocess.CompletedProcess(args, 0, stdout="", stderr="")
        return subprocess.CompletedProcess(
            args,
            1,
            stdout="",
            stderr="network unavailable",
        )

    monkeypatch.setattr(subprocess, "run", fake_run)

    with pytest.raises(PullRequestError, match="network unavailable"):
        GitHubPullRequestAdapter().create(
            proposal,
            title="candidate",
            body="evidence",
            base_branch="main",
        )
