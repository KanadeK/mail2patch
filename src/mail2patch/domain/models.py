from __future__ import annotations

from datetime import datetime
from enum import StrEnum

from pydantic import BaseModel, ConfigDict, Field, model_validator


class FrozenModel(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")


class MessageCategory(StrEnum):
    BUG = "bug"
    CONFIGURATION = "configuration"
    FEATURE_REQUEST = "feature-request"
    UNKNOWN = "unknown"


class ProposalStatus(StrEnum):
    PROPOSED = "proposed"
    APPROVED = "approved"
    REJECTED = "rejected"
    PR_CREATED = "pr-created"


class PullRequestMode(StrEnum):
    LOCAL = "local"
    GITHUB = "github"


class AttachmentMetadata(FrozenModel):
    filename: str = Field(min_length=1, max_length=255)
    content_type: str = Field(min_length=1, max_length=127)
    size_bytes: int = Field(ge=0)
    sha256: str = Field(pattern=r"^[0-9a-f]{64}$")


class SupportMessage(FrozenModel):
    message_id: str = Field(min_length=1, max_length=80)
    source_name: str = Field(min_length=1, max_length=255)
    subject: str = Field(min_length=1, max_length=500)
    sender: str = Field(max_length=500)
    recipients: tuple[str, ...] = ()
    sent_at: datetime | None = None
    body: str = Field(max_length=1_000_000)
    attachments: tuple[AttachmentMetadata, ...] = ()
    redaction_count: int = Field(default=0, ge=0)


class Classification(FrozenModel):
    category: MessageCategory
    confidence: float = Field(ge=0.0, le=1.0)
    scores: dict[MessageCategory, int]
    reasons: tuple[str, ...] = ()


class ReproductionChecklist(FrozenModel):
    steps: tuple[str, ...] = ()
    expected: str | None = None
    actual: str | None = None
    environment: tuple[str, ...] = ()
    hypothesis: str


class IssueDraft(FrozenModel):
    source_message_id: str
    title: str
    category: MessageCategory
    confidence: float = Field(ge=0.0, le=1.0)
    summary: str
    reproduction: ReproductionChecklist
    labels: tuple[str, ...]
    attachments: tuple[AttachmentMetadata, ...] = ()

    def render_markdown(self) -> str:
        lines = [
            f"# {self.title}",
            "",
            "## Summary",
            "",
            self.summary,
            "",
            "## Reproduction checklist",
            "",
        ]
        if self.reproduction.steps:
            lines.extend(f"- [ ] {step}" for step in self.reproduction.steps)
        else:
            lines.append("- [ ] Obtain a minimal synthetic reproduction from the reporter.")
        lines.extend(
            [
                "",
                "## Expected",
                "",
                self.reproduction.expected or "Not stated in the sanitized message.",
                "",
                "## Actual",
                "",
                self.reproduction.actual or "Not stated in the sanitized message.",
                "",
                "## Working hypothesis",
                "",
                self.reproduction.hypothesis,
                "",
                "## Environment",
                "",
            ]
        )
        if self.reproduction.environment:
            lines.extend(f"- {item}" for item in self.reproduction.environment)
        else:
            lines.append("- Not stated in the sanitized message.")
        lines.extend(["", "## Attachment metadata", ""])
        if self.attachments:
            lines.extend(
                f"- {item.filename} ({item.content_type}, {item.size_bytes} bytes)"
                for item in self.attachments
            )
        else:
            lines.append("- None")
        lines.extend(
            [
                "",
                "## Triage evidence",
                "",
                f"- Category: `{self.category.value}`",
                f"- Rule confidence: `{self.confidence:.2f}`",
                f"- Source message ID: `{self.source_message_id}`",
                "",
                "> Generated locally by Mail2Patch. Review all evidence before publishing.",
            ]
        )
        return "\n".join(lines) + "\n"


class CaseRecord(FrozenModel):
    case_id: str = Field(min_length=1, max_length=80)
    message: SupportMessage
    classification: Classification
    issue: IssueDraft
    created_at: datetime


class CommandEvidence(FrozenModel):
    exit_code: int
    stdout: str
    stderr: str
    duration_ms: int = Field(ge=0)


class Approval(FrozenModel):
    actor: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=8, max_length=2_000)
    approved_at: datetime


class PatchProposal(FrozenModel):
    proposal_id: str = Field(min_length=1, max_length=80)
    case_id: str = Field(min_length=1, max_length=80)
    branch_name: str = Field(pattern=r"^[A-Za-z0-9._/-]+$")
    repository_path: str
    diff: str = Field(min_length=1)
    test_command: tuple[str, ...] = Field(min_length=1)
    before: CommandEvidence
    after: CommandEvidence
    created_at: datetime
    status: ProposalStatus = ProposalStatus.PROPOSED
    approval: Approval | None = None
    pull_request_url: str | None = None
    remote_url: str | None = None

    @model_validator(mode="after")
    def validate_test_evidence(self) -> PatchProposal:
        if self.before.exit_code == 0:
            raise ValueError(
                "candidate evidence must show the target test failing before the patch"
            )
        if self.after.exit_code != 0:
            raise ValueError("candidate evidence must show the target test passing after the patch")
        return self


class PullRequestResult(FrozenModel):
    mode: PullRequestMode
    url: str
    artifact_path: str | None = None
    proposal: PatchProposal


class AuditEvent(FrozenModel):
    sequence: int = Field(ge=1)
    timestamp: datetime
    action: str = Field(min_length=1, max_length=100)
    actor: str = Field(min_length=1, max_length=200)
    case_id: str | None = None
    proposal_id: str | None = None
    details: dict[str, str] = Field(default_factory=dict)
    previous_hash: str = Field(pattern=r"^[0-9a-f]{64}$")
    digest: str = Field(pattern=r"^[0-9a-f]{64}$")


class RedactionFinding(FrozenModel):
    kind: str
    marker: str
    occurrences: int = Field(ge=1)


class RedactionResult(FrozenModel):
    text: str
    findings: tuple[RedactionFinding, ...]
