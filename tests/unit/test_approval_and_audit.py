from __future__ import annotations

from datetime import UTC, datetime

import pytest

from mail2patch.domain.audit import make_audit_event, verify_audit_chain
from mail2patch.domain.models import (
    CommandEvidence,
    PatchProposal,
    ProposalStatus,
)
from mail2patch.domain.proposals import (
    ApprovalRequiredError,
    approve_proposal,
    mark_pr_created,
    require_approved,
)


def _proposal() -> PatchProposal:
    evidence = CommandEvidence(exit_code=0, stdout="1 passed", stderr="", duration_ms=81)
    return PatchProposal(
        proposal_id="proposal_abc",
        case_id="case_abc",
        branch_name="mail2patch/case-abc-pagination",
        repository_path="C:/workspace/candidates/case_abc",
        diff="diff --git a/app.py b/app.py",
        test_command=("python", "-m", "pytest", "-q", "tests/test_pagination.py"),
        before=CommandEvidence(exit_code=1, stdout="1 failed", stderr="", duration_ms=90),
        after=evidence,
        created_at=datetime(2026, 7, 23, 12, 0, tzinfo=UTC),
    )


def test_pull_request_transition_requires_recorded_approval() -> None:
    proposal = _proposal()

    with pytest.raises(ApprovalRequiredError):
        require_approved(proposal)
    with pytest.raises(ApprovalRequiredError):
        mark_pr_created(proposal, "https://example.invalid/pr/1")

    approved = approve_proposal(
        proposal,
        actor="maintainer",
        reason="Diff and before/after test evidence reviewed.",
        approved_at=datetime(2026, 7, 23, 12, 5, tzinfo=UTC),
    )
    require_approved(approved)
    completed = mark_pr_created(approved, "https://github.com/acme/repo/pull/7")

    assert approved.status is ProposalStatus.APPROVED
    assert approved.approval is not None
    assert completed.status is ProposalStatus.PR_CREATED
    assert completed.pull_request_url == "https://github.com/acme/repo/pull/7"


def test_audit_chain_detects_modified_history() -> None:
    first = make_audit_event(
        sequence=1,
        timestamp=datetime(2026, 7, 23, 12, 0, tzinfo=UTC),
        action="case.created",
        actor="cli",
        case_id="case_abc",
        details={"category": "bug"},
    )
    second = make_audit_event(
        sequence=2,
        timestamp=datetime(2026, 7, 23, 12, 1, tzinfo=UTC),
        action="proposal.created",
        actor="cli",
        case_id="case_abc",
        proposal_id="proposal_abc",
        details={"branch": "mail2patch/case-abc-pagination"},
        previous_hash=first.digest,
    )

    assert verify_audit_chain((first, second)) == ()

    tampered = second.model_copy(update={"details": {"branch": "rewritten"}})
    problems = verify_audit_chain((first, tampered))

    assert problems == ("event 2 digest mismatch",)
