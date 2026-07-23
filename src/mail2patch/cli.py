from __future__ import annotations

import json
import sys
from pathlib import Path
from typing import Annotated, NoReturn, cast

import typer
from pydantic import BaseModel

from mail2patch import __version__
from mail2patch.adapters.email_files import MailParseError
from mail2patch.adapters.git_candidates import CandidateError
from mail2patch.adapters.pull_requests import PullRequestError
from mail2patch.adapters.sqlite_store import StoreError
from mail2patch.domain.models import PullRequestMode
from mail2patch.domain.proposals import ProposalError
from mail2patch.services.pipeline import Mail2PatchService, ServiceError

app = typer.Typer(
    name="mail2patch",
    help="Local-first support mail triage with approval-gated patch proposals.",
    no_args_is_help=True,
    pretty_exceptions_show_locals=False,
)


class _State:
    def __init__(self, workspace: Path) -> None:
        self.workspace = workspace
        self._service: Mail2PatchService | None = None

    @property
    def service(self) -> Mail2PatchService:
        if self._service is None:
            self._service = Mail2PatchService(
                self.workspace,
                python_executable=sys.executable,
            )
        return self._service


def _state(context: typer.Context) -> _State:
    return cast(_State, context.obj)


def _print_json(value: BaseModel | tuple[BaseModel, ...]) -> None:
    if isinstance(value, BaseModel):
        payload: object = value.model_dump(mode="json")
    else:
        payload = [item.model_dump(mode="json") for item in value]
    typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))


def _fail(error: Exception) -> NoReturn:
    typer.echo(f"Error: {error}", err=True)
    raise typer.Exit(code=2)


_KNOWN_ERRORS = (
    MailParseError,
    CandidateError,
    PullRequestError,
    StoreError,
    ProposalError,
    ServiceError,
    OSError,
    ValueError,
)


@app.callback()
def configure(
    context: typer.Context,
    workspace: Annotated[
        Path,
        typer.Option(
            "--workspace",
            "-w",
            envvar="MAIL2PATCH_WORKSPACE",
            help="Local state, candidate, audit, and export directory.",
        ),
    ] = Path(".mail2patch"),
) -> None:
    context.obj = _State(workspace)


@app.command()
def version() -> None:
    """Print the installed Mail2Patch version."""
    typer.echo(__version__)


@app.command()
def ingest(
    context: typer.Context,
    path: Annotated[Path, typer.Argument(help="A local .eml or .mbox file.")],
) -> None:
    """Parse, redact, classify, persist, and export issue drafts."""
    try:
        records = _state(context).service.ingest_path(path)
    except _KNOWN_ERRORS as error:
        _fail(error)
    _print_json(records)


@app.command("cases")
def list_cases(context: typer.Context) -> None:
    """List persisted sanitized cases."""
    try:
        records = _state(context).service.list_cases()
    except _KNOWN_ERRORS as error:
        _fail(error)
    _print_json(records)


@app.command()
def show(
    context: typer.Context,
    case_id: Annotated[str, typer.Argument(help="Stable case identifier.")],
    markdown: Annotated[
        bool,
        typer.Option("--markdown", help="Render the generated issue Markdown."),
    ] = False,
) -> None:
    """Show one sanitized case."""
    try:
        record = _state(context).service.get_case(case_id)
    except _KNOWN_ERRORS as error:
        _fail(error)
    if markdown:
        typer.echo(record.issue.render_markdown(), nl=False)
    else:
        _print_json(record)


@app.command()
def propose(
    context: typer.Context,
    case_id: Annotated[str, typer.Argument(help="Bug case identifier.")],
    repository: Annotated[
        Path,
        typer.Option(
            "--repo",
            help="Clean local Git repository with a mail2patch.toml repair manifest.",
        ),
    ],
) -> None:
    """Create and test a candidate patch in an isolated local branch."""
    try:
        proposal = _state(context).service.propose(
            case_id,
            repository=repository,
            progress=lambda message: typer.echo(message, err=True),
        )
    except _KNOWN_ERRORS as error:
        _fail(error)
    _print_json(proposal)


@app.command()
def approve(
    context: typer.Context,
    proposal_id: Annotated[str, typer.Argument(help="Proposal identifier.")],
    actor: Annotated[
        str,
        typer.Option("--by", help="Human reviewer identity."),
    ],
    reason: Annotated[
        str,
        typer.Option("--reason", help="Recorded review rationale."),
    ],
) -> None:
    """Record explicit human approval for a tested proposal."""
    try:
        proposal = _state(context).service.approve(
            proposal_id,
            actor=actor,
            reason=reason,
        )
    except _KNOWN_ERRORS as error:
        _fail(error)
    _print_json(proposal)


@app.command()
def reject(
    context: typer.Context,
    proposal_id: Annotated[str, typer.Argument(help="Proposal identifier.")],
    actor: Annotated[
        str,
        typer.Option("--by", help="Human reviewer identity."),
    ],
) -> None:
    """Reject a proposal and prevent later PR creation."""
    try:
        proposal = _state(context).service.reject(proposal_id, actor=actor)
    except _KNOWN_ERRORS as error:
        _fail(error)
    _print_json(proposal)


@app.command("create-pr")
def create_pull_request(
    context: typer.Context,
    proposal_id: Annotated[str, typer.Argument(help="Approved proposal identifier.")],
    actor: Annotated[
        str,
        typer.Option("--by", help="Human initiating the PR operation."),
    ],
    mode: Annotated[
        PullRequestMode,
        typer.Option(
            "--mode",
            case_sensitive=False,
            help="local exports JSON; github pushes and creates a PR.",
        ),
    ] = PullRequestMode.LOCAL,
    base_branch: Annotated[
        str,
        typer.Option("--base", help="Pull-request base branch."),
    ] = "main",
) -> None:
    """Create a PR request only after persisted human approval."""
    try:
        result = _state(context).service.create_pull_request(
            proposal_id,
            mode=mode,
            actor=actor,
            base_branch=base_branch,
        )
    except _KNOWN_ERRORS as error:
        _fail(error)
    _print_json(result)


@app.command()
def audit(context: typer.Context) -> None:
    """Export and verify the hash-chained audit history."""
    try:
        events, problems = _state(context).service.audit()
    except _KNOWN_ERRORS as error:
        _fail(error)
    payload = {
        "valid": not problems,
        "problems": list(problems),
        "events": [event.model_dump(mode="json") for event in events],
    }
    typer.echo(json.dumps(payload, ensure_ascii=False, indent=2))
    if problems:
        raise typer.Exit(code=1)


@app.command()
def serve(
    context: typer.Context,
    host: Annotated[
        str,
        typer.Option("--host", help="Bind address; keep 127.0.0.1 for local-only use."),
    ] = "127.0.0.1",
    port: Annotated[int, typer.Option("--port", min=1, max=65535)] = 8765,
) -> None:
    """Run the FastAPI interface against the selected workspace."""
    import uvicorn

    from mail2patch.api import create_app

    uvicorn.run(create_app(_state(context).workspace), host=host, port=port)


if __name__ == "__main__":
    app()
