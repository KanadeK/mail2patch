from __future__ import annotations

import hashlib
import os
import re
import subprocess
import sys
import tomllib
from pathlib import Path

from security_scan import scan_repository

from mail2patch import __version__


def _run(repository: Path, *args: str) -> str:
    result = subprocess.run(
        list(args),
        cwd=repository,
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode != 0:
        raise RuntimeError(f"{' '.join(args)} failed: {result.stderr.strip()}")
    return result.stdout


def _sha256(path: Path) -> str:
    digest = hashlib.sha256()
    with path.open("rb") as handle:
        for chunk in iter(lambda: handle.read(1024 * 1024), b""):
            digest.update(chunk)
    return digest.hexdigest()


def _release_output(repository: Path) -> Path:
    configured = os.environ.get("MAIL2PATCH_RELEASE_DIR", "dist-release")
    output = (repository / configured).resolve()
    if output.parent != repository or output.is_symlink():
        raise RuntimeError("MAIL2PATCH_RELEASE_DIR must name a real project-root directory")
    return output


def _check_versions(repository: Path) -> None:
    pyproject = tomllib.loads((repository / "pyproject.toml").read_text(encoding="utf-8"))
    project_version = str(pyproject["project"]["version"])
    if project_version != __version__:
        raise RuntimeError(f"version mismatch: package={__version__}, pyproject={project_version}")
    changelog = (repository / "CHANGELOG.md").read_text(encoding="utf-8")
    if f"## [{__version__}]" not in changelog:
        raise RuntimeError(f"CHANGELOG has no {__version__} release section")


def _check_markers(repository: Path) -> None:
    fragments = (
        "TO" + "DO",
        "FIX" + "ME",
        "Not" + "Implemented",
        "place" + "holder",
        "coming " + "soon",
        "lorem " + "ipsum",
    )
    pattern = re.compile("|".join(re.escape(item) for item in fragments), re.I)
    result = subprocess.run(
        ["git", "grep", "-n", "-I", "-E", pattern.pattern],
        cwd=repository,
        capture_output=True,
        check=False,
        text=True,
    )
    if result.returncode not in {0, 1}:
        raise RuntimeError(f"marker scan failed: {result.stderr.strip()}")
    if result.returncode == 0:
        schema_key = "place" + "holder"
        allowed_issue_form_key = re.compile(
            rf"^\.github/ISSUE_TEMPLATE/[^:]+\.yml:\d+:\s+{schema_key}:"
        )
        findings = [
            line for line in result.stdout.splitlines() if not allowed_issue_form_key.match(line)
        ]
        if findings:
            rendered = "\n".join(findings)
            raise RuntimeError(f"unfinished marker found:\n{rendered}")


def _check_authors(repository: Path) -> None:
    configured_name = (
        os.environ.get("MAIL2PATCH_EXPECTED_AUTHOR")
        or _run(repository, "git", "config", "--get", "user.name").strip()
    )
    configured_email = (
        os.environ.get("MAIL2PATCH_EXPECTED_EMAIL")
        or _run(repository, "git", "config", "--get", "user.email").strip()
    )
    expected = f"{configured_name} <{configured_email}>"
    lines = _run(
        repository,
        "git",
        "log",
        "--format=%an <%ae>|%cn <%ce>",
    ).splitlines()
    if not lines:
        raise RuntimeError("repository has no commits")
    for line in lines:
        author, committer = line.split("|", 1)
        if author != expected or committer != expected:
            raise RuntimeError(
                f"unexpected author/committer: {author} | {committer}; expected {expected}"
            )
    messages = _run(repository, "git", "log", "--format=%B")
    if "co-authored-by:" in messages.casefold():
        raise RuntimeError("joint-author trailer found in commit history")


def _check_assets(repository: Path) -> None:
    output = _release_output(repository)
    expected = {
        f"mail2patch-{__version__}-py3-none-any.whl",
        f"mail2patch-{__version__}.tar.gz",
        f"mail2patch-{__version__}-docker-demo.tar.gz",
        f"mail2patch-{__version__}-synthetic-mail.zip",
    }
    actual = {path.name for path in output.iterdir() if path.is_file()}
    if not expected.issubset(actual) or "SHA256SUMS.txt" not in actual:
        missing = sorted((expected | {"SHA256SUMS.txt"}) - actual)
        raise RuntimeError(f"release assets missing: {missing}")
    lines = (output / "SHA256SUMS.txt").read_text(encoding="utf-8").splitlines()
    recorded: dict[str, str] = {}
    for line in lines:
        digest, filename = line.split("  ", 1)
        recorded[filename] = digest
    if set(recorded) != expected:
        raise RuntimeError("checksum manifest does not match the expected asset set")
    for filename, digest in recorded.items():
        if _sha256(output / filename) != digest:
            raise RuntimeError(f"checksum mismatch for {filename}")


def main() -> None:
    repository = Path(__file__).resolve().parents[1]
    if _run(repository, "git", "status", "--porcelain").strip():
        raise RuntimeError("release check requires a clean Git worktree")
    _check_versions(repository)
    _check_markers(repository)
    findings = scan_repository(repository)
    if findings:
        rendered = ", ".join(
            f"{finding.path}:{finding.line}:{finding.rule}" for finding in findings
        )
        raise RuntimeError(f"secret scan findings: {rendered}")
    _check_authors(repository)
    _check_assets(repository)
    _run(repository, sys.executable, "scripts/verify.py")
    print("Release check passed: clean tree, versions, tests, assets, secrets, and authors.")


if __name__ == "__main__":
    main()
