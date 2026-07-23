from __future__ import annotations

import json
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from mail2patch.domain.models import (
    PatchProposal,
    PullRequestMode,
    PullRequestResult,
)
from mail2patch.domain.proposals import mark_pr_created, require_approved
from mail2patch.domain.redaction import Redactor


class PullRequestError(RuntimeError):
    """Raised when a pull-request adapter cannot complete safely."""


def _repository_name(remote_url: str) -> str:
    if remote_url.startswith("git@") and ":" in remote_url:
        path = remote_url.split(":", 1)[1]
    else:
        parsed = urlsplit(remote_url)
        if not parsed.hostname:
            raise PullRequestError("remote URL is not a network Git repository")
        path = parsed.path
    parts = [part for part in path.removesuffix(".git").split("/") if part]
    if len(parts) < 2:
        raise PullRequestError("remote URL does not contain owner and repository")
    return "/".join(parts[-2:])


class LocalPullRequestAdapter:
    def __init__(self, output_directory: Path) -> None:
        self.output_directory = output_directory.expanduser().resolve()
        self.output_directory.mkdir(parents=True, exist_ok=True)

    def create(
        self,
        proposal: PatchProposal,
        *,
        title: str,
        body: str,
        base_branch: str,
    ) -> PullRequestResult:
        require_approved(proposal)
        artifact = self.output_directory / f"{proposal.proposal_id}.json"
        payload = {
            "schema_version": 1,
            "proposal_id": proposal.proposal_id,
            "case_id": proposal.case_id,
            "title": title,
            "body": body,
            "base_branch": base_branch,
            "head_branch": proposal.branch_name,
            "candidate_repository": proposal.repository_path,
            "remote_url": proposal.remote_url,
            "approval": (proposal.approval.model_dump(mode="json") if proposal.approval else None),
            "test_evidence": {
                "command": list(proposal.test_command),
                "before_exit_code": proposal.before.exit_code,
                "after_exit_code": proposal.after.exit_code,
                "before_duration_ms": proposal.before.duration_ms,
                "after_duration_ms": proposal.after.duration_ms,
            },
            "diff": proposal.diff,
        }
        artifact.write_text(
            json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
            encoding="utf-8",
        )
        return PullRequestResult(
            mode=PullRequestMode.LOCAL,
            url=f"local://pr-requests/{proposal.proposal_id}",
            artifact_path=str(artifact),
            proposal=proposal,
        )


class GitHubPullRequestAdapter:
    def __init__(
        self,
        *,
        git_executable: str = "git",
        gh_executable: str = "gh",
        timeout_seconds: int = 120,
    ) -> None:
        self.git_executable = git_executable
        self.gh_executable = gh_executable
        self.timeout_seconds = timeout_seconds

    def _run(self, args: list[str], *, cwd: Path) -> str:
        result = subprocess.run(
            args,
            cwd=cwd,
            capture_output=True,
            check=False,
            text=True,
            timeout=self.timeout_seconds,
        )
        if result.returncode != 0:
            output = Redactor().redact(f"{result.stdout}\n{result.stderr}").text.strip()
            raise PullRequestError(f"{args[0]} command failed: {output}")
        return result.stdout.strip()

    def create(
        self,
        proposal: PatchProposal,
        *,
        title: str,
        body: str,
        base_branch: str,
    ) -> PullRequestResult:
        require_approved(proposal)
        if not proposal.remote_url:
            raise PullRequestError("proposal has no authenticated network remote")
        repository = _repository_name(proposal.remote_url)
        candidate = Path(proposal.repository_path).expanduser().resolve()
        if not candidate.is_dir():
            raise PullRequestError("candidate repository no longer exists")

        current_branch = self._run(
            [self.git_executable, "branch", "--show-current"],
            cwd=candidate,
        )
        if current_branch != proposal.branch_name:
            raise PullRequestError(
                f"candidate is on {current_branch}, expected {proposal.branch_name}"
            )
        if self._run([self.git_executable, "status", "--porcelain"], cwd=candidate):
            raise PullRequestError("candidate repository must be clean before push")

        body_file = candidate / ".git" / "mail2patch-pr-body.md"
        body_file.write_text(body, encoding="utf-8")
        self._run(
            [
                self.git_executable,
                "push",
                "-u",
                "origin",
                proposal.branch_name,
            ],
            cwd=candidate,
        )
        url = self._run(
            [
                self.gh_executable,
                "pr",
                "create",
                "--repo",
                repository,
                "--base",
                base_branch,
                "--head",
                proposal.branch_name,
                "--title",
                title,
                "--body-file",
                str(body_file),
            ],
            cwd=candidate,
        ).splitlines()[-1]
        completed = mark_pr_created(proposal, url)
        return PullRequestResult(
            mode=PullRequestMode.GITHUB,
            url=url,
            proposal=completed,
        )
