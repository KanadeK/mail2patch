from __future__ import annotations

import subprocess
import sys
from collections.abc import Callable
from datetime import datetime
from pathlib import Path

import pytest

from mail2patch.domain.models import ProposalStatus
from mail2patch.services.pipeline import Mail2PatchService

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    "mail_name",
    (
        "01-pagination.eml",
        "02-admin-role.eml",
        "03-pricing-rounding.eml",
    ),
)
def test_candidate_makes_the_focused_failing_test_pass(
    mail_name: str,
    tmp_path: Path,
    project_root: Path,
    fixture_repo: Path,
    fixed_clock: Callable[[], datetime],
) -> None:
    service = Mail2PatchService(
        tmp_path / "workspace",
        clock=fixed_clock,
        python_executable=sys.executable,
    )
    record = service.ingest_path(project_root / "examples" / "mail" / mail_name)[0]

    proposal = service.propose(record.case_id, repository=fixture_repo)
    candidate = Path(proposal.repository_path)
    author = subprocess.run(
        ["git", "log", "-1", "--format=%an <%ae>"],
        cwd=candidate,
        capture_output=True,
        check=True,
        text=True,
    ).stdout.strip()

    assert proposal.status is ProposalStatus.PROPOSED
    assert proposal.before.exit_code != 0
    assert proposal.after.exit_code == 0
    assert "diff --git" in proposal.diff
    assert candidate.is_relative_to((tmp_path / "workspace").resolve())
    assert author == "Test Maintainer <maintainer@example.test>"
    assert (
        subprocess.run(
            ["git", "status", "--porcelain"],
            cwd=fixture_repo,
            capture_output=True,
            check=True,
            text=True,
        ).stdout
        == ""
    )
