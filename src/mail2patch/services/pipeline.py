from __future__ import annotations

from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

from mail2patch.adapters.email_files import parse_mail_path, parse_message_bytes
from mail2patch.adapters.git_candidates import GitCandidateAdapter
from mail2patch.adapters.pull_requests import (
    GitHubPullRequestAdapter,
    LocalPullRequestAdapter,
)
from mail2patch.adapters.sqlite_store import RecordConflictError, SQLiteStore
from mail2patch.domain.audit import verify_audit_chain
from mail2patch.domain.classification import classify_message
from mail2patch.domain.identifiers import stable_id
from mail2patch.domain.issue_draft import build_issue_draft
from mail2patch.domain.models import (
    AuditEvent,
    CaseRecord,
    MessageCategory,
    PatchProposal,
    PullRequestMode,
    PullRequestResult,
    SupportMessage,
)
from mail2patch.domain.proposals import approve_proposal, reject_proposal
from mail2patch.domain.redaction import Redactor
from mail2patch.services.workspace import Workspace

Clock = Callable[[], datetime]


class ServiceError(RuntimeError):
    """Raised when a requested use case violates product policy."""


def utc_now() -> datetime:
    return datetime.now(UTC)


class Mail2PatchService:
    def __init__(
        self,
        workspace: Path,
        *,
        clock: Clock = utc_now,
        git_executable: str = "git",
        python_executable: str | None = None,
    ) -> None:
        self.workspace = Workspace(workspace)
        self.store = SQLiteStore(self.workspace.database)
        self.clock = clock
        self.git_candidates = GitCandidateAdapter(
            self.workspace.root,
            executable=git_executable,
            python_executable=python_executable,
        )

    @staticmethod
    def _redact_event_fields(
        *,
        actor: str,
        reason: str | None = None,
    ) -> tuple[str, str | None]:
        fields = {"actor": actor}
        if reason is not None:
            fields["reason"] = reason
        redacted, _ = Redactor().redact_fields(fields)
        return redacted["actor"], redacted.get("reason")

    def _persist_messages(
        self,
        messages: tuple[SupportMessage, ...],
        *,
        actor: str,
    ) -> tuple[CaseRecord, ...]:
        actor, _ = self._redact_event_fields(actor=actor)
        records: list[CaseRecord] = []
        for message in messages:
            classification = classify_message(message.subject, message.body)
            issue = build_issue_draft(message, classification)
            case_id = stable_id("case", message.message_id)
            record = CaseRecord(
                case_id=case_id,
                message=message,
                classification=classification,
                issue=issue,
                created_at=self.clock(),
            )
            try:
                self.store.save_case(record)
            except RecordConflictError:
                existing = self.store.get_case(case_id)
                if existing.message != record.message:
                    raise ServiceError(f"stable case identifier collision for {case_id}") from None
                records.append(existing)
                continue

            export = self.workspace.issue_exports / f"{case_id}.md"
            export.write_text(issue.render_markdown(), encoding="utf-8")
            self.store.append_audit(
                timestamp=self.clock(),
                action="case.created",
                actor=actor,
                case_id=case_id,
                details={
                    "category": classification.category.value,
                    "source": message.source_name,
                    "redactions": str(message.redaction_count),
                },
            )
            records.append(record)
        return tuple(records)

    def ingest_path(self, path: Path, *, actor: str = "cli") -> tuple[CaseRecord, ...]:
        return self._persist_messages(parse_mail_path(path), actor=actor)

    def ingest_bytes(
        self,
        data: bytes,
        *,
        source_name: str,
        actor: str = "api",
    ) -> tuple[CaseRecord, ...]:
        message = parse_message_bytes(data, source_name=source_name)
        return self._persist_messages((message,), actor=actor)

    def list_cases(self) -> tuple[CaseRecord, ...]:
        return self.store.list_cases()

    def get_case(self, case_id: str) -> CaseRecord:
        return self.store.get_case(case_id)

    def propose(
        self,
        case_id: str,
        *,
        repository: Path,
        actor: str = "cli",
        progress: Callable[[str], None] | None = None,
    ) -> PatchProposal:
        actor, _ = self._redact_event_fields(actor=actor)
        record = self.store.get_case(case_id)
        if record.classification.category is not MessageCategory.BUG:
            raise ServiceError(
                f"case {case_id} is {record.classification.category.value}; "
                "candidate patches require a bug classification"
            )
        proposal = self.git_candidates.create_candidate(
            source_repository=repository,
            case_id=case_id,
            subject=record.message.subject,
            body=record.message.body,
            created_at=self.clock(),
            progress=progress,
        )
        self.store.save_proposal(proposal)
        self.store.append_audit(
            timestamp=self.clock(),
            action="proposal.created",
            actor=actor,
            case_id=case_id,
            proposal_id=proposal.proposal_id,
            details={
                "branch": proposal.branch_name,
                "before_exit": str(proposal.before.exit_code),
                "after_exit": str(proposal.after.exit_code),
            },
        )
        return proposal

    def approve(
        self,
        proposal_id: str,
        *,
        actor: str,
        reason: str,
    ) -> PatchProposal:
        actor, clean_reason = self._redact_event_fields(actor=actor, reason=reason)
        if clean_reason is None:
            raise ServiceError("approval reason could not be sanitized")
        proposal = self.store.get_proposal(proposal_id)
        approved = approve_proposal(
            proposal,
            actor=actor,
            reason=clean_reason,
            approved_at=self.clock(),
        )
        self.store.update_proposal(approved)
        self.store.append_audit(
            timestamp=self.clock(),
            action="proposal.approved",
            actor=actor,
            case_id=proposal.case_id,
            proposal_id=proposal_id,
            details={"reason": clean_reason},
        )
        return approved

    def reject(self, proposal_id: str, *, actor: str) -> PatchProposal:
        actor, _ = self._redact_event_fields(actor=actor)
        proposal = self.store.get_proposal(proposal_id)
        rejected = reject_proposal(proposal)
        self.store.update_proposal(rejected)
        self.store.append_audit(
            timestamp=self.clock(),
            action="proposal.rejected",
            actor=actor,
            case_id=proposal.case_id,
            proposal_id=proposal_id,
            details={},
        )
        return rejected

    def create_pull_request(
        self,
        proposal_id: str,
        *,
        mode: PullRequestMode,
        actor: str,
        base_branch: str = "main",
    ) -> PullRequestResult:
        actor, _ = self._redact_event_fields(actor=actor)
        proposal = self.store.get_proposal(proposal_id)
        case = self.store.get_case(proposal.case_id)
        title = case.issue.title
        body = (
            f"{case.issue.render_markdown()}\n"
            "## Candidate test evidence\n\n"
            f"- Before patch: exit `{proposal.before.exit_code}` in "
            f"`{proposal.before.duration_ms} ms`\n"
            f"- After patch: exit `{proposal.after.exit_code}` in "
            f"`{proposal.after.duration_ms} ms`\n\n"
            "## Candidate diff\n\n"
            f"```diff\n{proposal.diff.rstrip()}\n```\n"
        )
        if mode is PullRequestMode.LOCAL:
            adapter = LocalPullRequestAdapter(self.workspace.pr_exports)
            result = adapter.create(
                proposal,
                title=title,
                body=body,
                base_branch=base_branch,
            )
            action = "pr.local-exported"
        else:
            online = GitHubPullRequestAdapter()
            result = online.create(
                proposal,
                title=title,
                body=body,
                base_branch=base_branch,
            )
            self.store.update_proposal(result.proposal)
            action = "pr.created"
        self.store.append_audit(
            timestamp=self.clock(),
            action=action,
            actor=actor,
            case_id=proposal.case_id,
            proposal_id=proposal_id,
            details={"mode": mode.value, "url": result.url},
        )
        return result

    def audit(self) -> tuple[tuple[AuditEvent, ...], tuple[str, ...]]:
        events = self.store.list_audit()
        return events, verify_audit_chain(events)
