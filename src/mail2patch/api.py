from __future__ import annotations

import base64
import binascii
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, ConfigDict, Field, field_validator

from mail2patch import __version__
from mail2patch.adapters.email_files import MailParseError
from mail2patch.adapters.git_candidates import CandidateError
from mail2patch.adapters.pull_requests import PullRequestError
from mail2patch.adapters.sqlite_store import (
    RecordConflictError,
    RecordNotFoundError,
    StoreError,
)
from mail2patch.domain.models import (
    AuditEvent,
    CaseRecord,
    PatchProposal,
    PullRequestMode,
    PullRequestResult,
)
from mail2patch.domain.proposals import ApprovalRequiredError, ProposalError
from mail2patch.services.pipeline import Clock, Mail2PatchService, ServiceError, utc_now


class _Request(BaseModel):
    model_config = ConfigDict(extra="forbid")


class ImportMailRequest(_Request):
    source_name: str = Field(min_length=5, max_length=255)
    content_base64: str = Field(min_length=4, max_length=7_000_000)
    actor: str = Field(default="api", min_length=1, max_length=200)

    @field_validator("source_name")
    @classmethod
    def require_eml_name(cls, value: str) -> str:
        if not value.casefold().endswith(".eml"):
            raise ValueError("API imports require an .eml source name")
        return value


class ProposeRequest(_Request):
    repository_path: str = Field(min_length=1, max_length=2_000)
    actor: str = Field(default="api", min_length=1, max_length=200)


class ApprovalRequest(_Request):
    actor: str = Field(min_length=1, max_length=200)
    reason: str = Field(min_length=8, max_length=2_000)


class RejectionRequest(_Request):
    actor: str = Field(min_length=1, max_length=200)


class PullRequestRequest(_Request):
    actor: str = Field(min_length=1, max_length=200)
    mode: PullRequestMode = PullRequestMode.LOCAL
    base_branch: str = Field(default="main", pattern=r"^[A-Za-z0-9._/-]+$")


class HealthResponse(BaseModel):
    status: str
    version: str
    network_required: bool


class AuditResponse(BaseModel):
    valid: bool
    problems: tuple[str, ...]
    events: tuple[AuditEvent, ...]


def _http_error(error: Exception) -> HTTPException:
    if isinstance(error, RecordNotFoundError):
        return HTTPException(status_code=404, detail=str(error))
    if isinstance(error, RecordConflictError):
        return HTTPException(status_code=409, detail=str(error))
    if isinstance(error, ApprovalRequiredError):
        return HTTPException(status_code=403, detail=str(error))
    return HTTPException(status_code=400, detail=str(error))


_API_ERRORS = (
    MailParseError,
    CandidateError,
    PullRequestError,
    StoreError,
    ProposalError,
    ServiceError,
    OSError,
    ValueError,
)


def create_app(
    workspace: Path | None = None,
    *,
    clock: Clock = utc_now,
    git_executable: str = "git",
    python_executable: str | None = None,
) -> FastAPI:
    service = Mail2PatchService(
        workspace or Path(".mail2patch"),
        clock=clock,
        git_executable=git_executable,
        python_executable=python_executable or sys.executable,
    )
    api = FastAPI(
        title="Mail2Patch",
        version=__version__,
        description=(
            "Local-first support mail triage and approval-gated patch proposals. "
            "The GitHub adapter is opt-in."
        ),
    )

    @api.get("/health", response_model=HealthResponse)
    def health() -> HealthResponse:
        return HealthResponse(
            status="ok",
            version=__version__,
            network_required=False,
        )

    @api.post("/v1/cases/import", response_model=list[CaseRecord])
    def import_mail(request: ImportMailRequest) -> list[CaseRecord]:
        try:
            data = base64.b64decode(request.content_base64, validate=True)
            return list(
                service.ingest_bytes(
                    data,
                    source_name=request.source_name,
                    actor=request.actor,
                )
            )
        except (binascii.Error, *_API_ERRORS) as error:
            raise _http_error(error) from error

    @api.get("/v1/cases", response_model=list[CaseRecord])
    def list_cases() -> list[CaseRecord]:
        try:
            return list(service.list_cases())
        except _API_ERRORS as error:
            raise _http_error(error) from error

    @api.get("/v1/cases/{case_id}", response_model=CaseRecord)
    def get_case(case_id: str) -> CaseRecord:
        try:
            return service.get_case(case_id)
        except _API_ERRORS as error:
            raise _http_error(error) from error

    @api.post("/v1/cases/{case_id}/proposals", response_model=PatchProposal)
    def create_proposal(case_id: str, request: ProposeRequest) -> PatchProposal:
        try:
            return service.propose(
                case_id,
                repository=Path(request.repository_path),
                actor=request.actor,
            )
        except _API_ERRORS as error:
            raise _http_error(error) from error

    @api.post("/v1/proposals/{proposal_id}/approve", response_model=PatchProposal)
    def approve(proposal_id: str, request: ApprovalRequest) -> PatchProposal:
        try:
            return service.approve(
                proposal_id,
                actor=request.actor,
                reason=request.reason,
            )
        except _API_ERRORS as error:
            raise _http_error(error) from error

    @api.post("/v1/proposals/{proposal_id}/reject", response_model=PatchProposal)
    def reject(proposal_id: str, request: RejectionRequest) -> PatchProposal:
        try:
            return service.reject(proposal_id, actor=request.actor)
        except _API_ERRORS as error:
            raise _http_error(error) from error

    @api.post(
        "/v1/proposals/{proposal_id}/pull-request",
        response_model=PullRequestResult,
    )
    def create_pull_request(
        proposal_id: str,
        request: PullRequestRequest,
    ) -> PullRequestResult:
        try:
            return service.create_pull_request(
                proposal_id,
                mode=request.mode,
                actor=request.actor,
                base_branch=request.base_branch,
            )
        except _API_ERRORS as error:
            raise _http_error(error) from error

    @api.get("/v1/audit", response_model=AuditResponse)
    def audit() -> AuditResponse:
        try:
            events, problems = service.audit()
            return AuditResponse(
                valid=not problems,
                problems=problems,
                events=events,
            )
        except _API_ERRORS as error:
            raise _http_error(error) from error

    return api


app = create_app()
