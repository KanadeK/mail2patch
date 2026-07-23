from __future__ import annotations

import os
import shutil
import subprocess
import sys
import time
import tomllib
from collections.abc import Callable, Sequence
from datetime import datetime
from pathlib import Path
from urllib.parse import urlsplit, urlunsplit

from pydantic import BaseModel, ConfigDict, Field

from mail2patch.domain.identifiers import safe_slug, stable_id
from mail2patch.domain.models import CommandEvidence, PatchProposal
from mail2patch.domain.redaction import Redactor


class CandidateError(RuntimeError):
    """Base candidate-generation error."""


class CandidateValidationError(CandidateError):
    """Raised when preimage or before/after test evidence is invalid."""


class PatchRule(BaseModel):
    model_config = ConfigDict(frozen=True, extra="forbid")

    rule_id: str = Field(alias="id", pattern=r"^[a-z0-9-]+$")
    title: str = Field(min_length=1, max_length=120)
    keywords: tuple[str, ...] = Field(min_length=1)
    path: str
    before: str = Field(min_length=1)
    after: str = Field(min_length=1)
    test_command: tuple[str, ...] = Field(min_length=2)


def _sanitize_remote_url(value: str) -> str | None:
    clean = value.strip()
    if not clean:
        return None
    if clean.startswith("git@") and ":" in clean:
        return clean
    parsed = urlsplit(clean)
    if parsed.scheme in {"http", "https"} and parsed.hostname:
        host = parsed.hostname
        if parsed.port:
            host = f"{host}:{parsed.port}"
        return urlunsplit((parsed.scheme, host, parsed.path, parsed.query, ""))
    if parsed.scheme == "ssh" and parsed.hostname and parsed.password is None:
        return clean
    return None


def _run(
    args: Sequence[str],
    *,
    cwd: Path,
    timeout_seconds: int,
) -> CommandEvidence:
    environment = os.environ.copy()
    for key in tuple(environment):
        if key.startswith("COV_CORE_") or key == "COVERAGE_PROCESS_START":
            environment.pop(key)
    environment.update(
        {
            "PYTHONDONTWRITEBYTECODE": "1",
            "PYTHONHASHSEED": "0",
        }
    )
    started = time.perf_counter()
    try:
        result = subprocess.run(
            list(args),
            cwd=cwd,
            env=environment,
            capture_output=True,
            check=False,
            text=True,
            timeout=timeout_seconds,
        )
        exit_code = result.returncode
        stdout = result.stdout
        stderr = result.stderr
    except subprocess.TimeoutExpired as error:
        exit_code = 124
        stdout = str(error.stdout or "")
        stderr = f"command timed out after {timeout_seconds} seconds"
    duration_ms = round((time.perf_counter() - started) * 1000)
    redacted, _ = Redactor().redact_fields({"stdout": stdout[-20_000:], "stderr": stderr[-20_000:]})
    return CommandEvidence(
        exit_code=exit_code,
        stdout=redacted["stdout"],
        stderr=redacted["stderr"],
        duration_ms=duration_ms,
    )


class GitCandidateAdapter:
    def __init__(
        self,
        workspace: Path,
        *,
        timeout_seconds: int = 30,
        executable: str = "git",
        python_executable: str | None = None,
    ) -> None:
        self.workspace = workspace.expanduser().resolve()
        self.candidates_root = self.workspace / "candidates"
        self.candidates_root.mkdir(parents=True, exist_ok=True)
        self.timeout_seconds = timeout_seconds
        self.executable = executable
        self.python_executable = python_executable or sys.executable

    def _git(self, cwd: Path, *args: str, check: bool = True) -> subprocess.CompletedProcess[str]:
        result = subprocess.run(
            [self.executable, *args],
            cwd=cwd,
            capture_output=True,
            check=False,
            text=True,
            timeout=self.timeout_seconds,
        )
        if check and result.returncode != 0:
            clean = Redactor().redact(f"{result.stdout}\n{result.stderr}").text.strip()
            raise CandidateError(f"git {' '.join(args)} failed: {clean}")
        return result

    def _load_rules(self, repository: Path) -> tuple[PatchRule, ...]:
        manifest = repository / "mail2patch.toml"
        if not manifest.is_file():
            raise CandidateValidationError(f"patch manifest not found: {manifest}")
        try:
            data = tomllib.loads(manifest.read_text(encoding="utf-8"))
            rules = tuple(PatchRule.model_validate(item) for item in data["rules"])
        except (KeyError, OSError, tomllib.TOMLDecodeError, ValueError) as error:
            raise CandidateValidationError(f"invalid patch manifest: {error}") from error
        if not rules:
            raise CandidateValidationError("patch manifest contains no rules")
        for rule in rules:
            if rule.test_command[:3] != ("{python}", "-m", "pytest"):
                raise CandidateValidationError(
                    f"rule {rule.rule_id} must invoke pytest through the configured Python"
                )
        return rules

    def _select_rule(
        self,
        rules: tuple[PatchRule, ...],
        *,
        subject: str,
        body: str,
    ) -> PatchRule:
        evidence = f"{subject}\n{body}".casefold()
        scored = [
            (sum(1 for keyword in rule.keywords if keyword.casefold() in evidence), rule)
            for rule in rules
        ]
        scored.sort(key=lambda item: (-item[0], item[1].rule_id))
        if not scored or scored[0][0] == 0:
            raise CandidateValidationError("no patch rule matches the sanitized evidence")
        if len(scored) > 1 and scored[0][0] == scored[1][0]:
            raise CandidateValidationError("patch evidence matches multiple rules equally")
        return scored[0][1]

    def create_candidate(
        self,
        *,
        source_repository: Path,
        case_id: str,
        subject: str,
        body: str,
        created_at: datetime,
        progress: Callable[[str], None] | None = None,
    ) -> PatchProposal:
        source = source_repository.expanduser().resolve()
        if not source.is_dir():
            raise CandidateValidationError(f"source repository does not exist: {source}")
        if self._git(source, "rev-parse", "--is-inside-work-tree", check=False).returncode != 0:
            raise CandidateValidationError(f"source is not a Git repository: {source}")
        if self._git(source, "status", "--porcelain").stdout.strip():
            raise CandidateValidationError("source repository must be clean")

        rule = self._select_rule(
            self._load_rules(source),
            subject=subject,
            body=body,
        )
        destination = self.candidates_root / (f"{safe_slug(case_id)}-{safe_slug(rule.rule_id)}")
        if destination.exists():
            raise CandidateValidationError(f"candidate path already exists: {destination}")
        if progress:
            progress(f"cloning {source.name} into isolated candidate workspace")
        source_remote_result = self._git(source, "remote", "get-url", "origin", check=False)
        remote_url = _sanitize_remote_url(source_remote_result.stdout)
        clone = subprocess.run(
            [
                self.executable,
                "clone",
                "--quiet",
                "--no-hardlinks",
                str(source),
                str(destination),
            ],
            capture_output=True,
            check=False,
            text=True,
            timeout=self.timeout_seconds,
        )
        if clone.returncode != 0:
            raise CandidateError(Redactor().redact(clone.stderr).text.strip())

        try:
            author_name = self._git(source, "config", "--get", "user.name").stdout.strip()
            author_email = self._git(source, "config", "--get", "user.email").stdout.strip()
            if not author_name or not author_email:
                raise CandidateValidationError(
                    "source repository must configure user.name and user.email"
                )
            self._git(destination, "config", "user.name", author_name)
            self._git(destination, "config", "user.email", author_email)
            if remote_url:
                self._git(destination, "remote", "set-url", "origin", remote_url)
            branch = (
                f"mail2patch/{safe_slug(case_id, max_length=24)}-"
                f"{safe_slug(rule.rule_id, max_length=24)}"
            )
            self._git(destination, "switch", "-c", branch)

            command = tuple(
                self.python_executable if part == "{python}" else part for part in rule.test_command
            )
            if progress:
                progress(f"running failing test for rule {rule.rule_id}")
            before = _run(
                command,
                cwd=destination,
                timeout_seconds=self.timeout_seconds,
            )
            if before.exit_code == 0:
                raise CandidateValidationError(
                    f"target test already passes for rule {rule.rule_id}"
                )

            relative = Path(rule.path)
            if relative.is_absolute() or ".." in relative.parts:
                raise CandidateValidationError("patch rule path must be repository-relative")
            target = (destination / relative).resolve()
            if not target.is_relative_to(destination.resolve()) or not target.is_file():
                raise CandidateValidationError(f"patch target is outside repository: {rule.path}")
            content = target.read_text(encoding="utf-8")
            occurrences = content.count(rule.before)
            if occurrences != 1:
                raise CandidateValidationError(
                    f"expected one patch preimage in {rule.path}, found {occurrences}"
                )
            target.write_text(content.replace(rule.before, rule.after), encoding="utf-8")

            if progress:
                progress(f"running passing test for rule {rule.rule_id}")
            after = _run(
                command,
                cwd=destination,
                timeout_seconds=self.timeout_seconds,
            )
            if after.exit_code != 0:
                raise CandidateValidationError(
                    f"candidate test still fails for rule {rule.rule_id}: {after.stderr}"
                )
            raw_diff = self._git(destination, "diff", "--", rule.path).stdout
            if not raw_diff.strip():
                raise CandidateValidationError("candidate produced an empty diff")
            diff = Redactor().redact(raw_diff).text
            proposal_id = stable_id("proposal", case_id, rule.rule_id, diff)
            self._git(destination, "add", "--", rule.path)
            self._git(destination, "commit", "-m", f"fix: {rule.title}")
            return PatchProposal(
                proposal_id=proposal_id,
                case_id=case_id,
                branch_name=branch,
                repository_path=str(destination),
                diff=diff,
                test_command=command,
                before=before,
                after=after,
                created_at=created_at,
                remote_url=remote_url,
            )
        except Exception:
            if not destination.exists():
                shutil.rmtree(destination, ignore_errors=True)
            raise
