from __future__ import annotations

from datetime import datetime

from mail2patch.domain.models import Approval, PatchProposal, ProposalStatus


class ProposalError(ValueError):
    """Base error for proposal state violations."""


class ApprovalRequiredError(ProposalError):
    """Raised when an external code change is attempted before approval."""


class InvalidTransitionError(ProposalError):
    """Raised when a proposal state transition is not valid."""


def approve_proposal(
    proposal: PatchProposal,
    *,
    actor: str,
    reason: str,
    approved_at: datetime,
) -> PatchProposal:
    if proposal.status is not ProposalStatus.PROPOSED:
        raise InvalidTransitionError(
            f"proposal {proposal.proposal_id} is {proposal.status.value}, not proposed"
        )
    approval = Approval(actor=actor.strip(), reason=reason.strip(), approved_at=approved_at)
    return proposal.model_copy(update={"status": ProposalStatus.APPROVED, "approval": approval})


def reject_proposal(proposal: PatchProposal) -> PatchProposal:
    if proposal.status not in {ProposalStatus.PROPOSED, ProposalStatus.APPROVED}:
        raise InvalidTransitionError(
            f"proposal {proposal.proposal_id} cannot be rejected from {proposal.status.value}"
        )
    return proposal.model_copy(update={"status": ProposalStatus.REJECTED, "approval": None})


def require_approved(proposal: PatchProposal) -> None:
    if proposal.status is not ProposalStatus.APPROVED or proposal.approval is None:
        raise ApprovalRequiredError(
            f"proposal {proposal.proposal_id} requires recorded human approval"
        )


def mark_pr_created(proposal: PatchProposal, url: str) -> PatchProposal:
    require_approved(proposal)
    clean_url = url.strip()
    if not clean_url:
        raise ValueError("pull request URL must not be empty")
    return proposal.model_copy(
        update={
            "status": ProposalStatus.PR_CREATED,
            "pull_request_url": clean_url,
        }
    )
