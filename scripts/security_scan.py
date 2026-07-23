from __future__ import annotations

import re
import subprocess
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Finding:
    path: str
    line: int
    rule: str


_RULES = {
    "github-token": re.compile(r"(?:gh[pousr]_[A-Za-z0-9]{36,}|github_pat_[A-Za-z0-9_]{50,})"),
    "aws-access-key": re.compile(r"AKIA[0-9A-Z]{16}"),
    "private-key": re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----"),
    "openai-key": re.compile(r"\bsk-[A-Za-z0-9_-]{40,}\b"),
    "slack-token": re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{20,}\b"),
}
_SENSITIVE_NAMES = {".env", ".env.local", ".env.production", "id_rsa", "id_ed25519"}
_SENSITIVE_SUFFIXES = {".key", ".p12", ".pfx"}


def _tracked_files(repository: Path) -> tuple[Path, ...]:
    result = subprocess.run(
        ["git", "ls-files", "-z"],
        cwd=repository,
        capture_output=True,
        check=False,
    )
    if result.returncode != 0:
        raise RuntimeError(result.stderr.decode("utf-8", errors="replace").strip())
    return tuple(
        repository / item.decode("utf-8", errors="strict")
        for item in result.stdout.split(b"\0")
        if item
    )


def scan_repository(repository: Path) -> tuple[Finding, ...]:
    root = repository.expanduser().resolve()
    findings: list[Finding] = []
    for path in _tracked_files(root):
        relative = path.relative_to(root).as_posix()
        if path.name.casefold() in _SENSITIVE_NAMES or path.suffix.casefold() in (
            _SENSITIVE_SUFFIXES
        ):
            findings.append(Finding(relative, 0, "sensitive-file"))
            continue
        try:
            data = path.read_bytes()
        except OSError as error:
            raise RuntimeError(f"unable to scan {relative}: {error}") from error
        if len(data) > 2_000_000 or b"\0" in data:
            continue
        text = data.decode("utf-8", errors="replace")
        for line_number, line in enumerate(text.splitlines(), start=1):
            for rule, pattern in _RULES.items():
                if pattern.search(line):
                    findings.append(Finding(relative, line_number, rule))
    return tuple(findings)


def main() -> None:
    repository = Path(__file__).resolve().parents[1]
    findings = scan_repository(repository)
    if findings:
        for finding in findings:
            print(f"{finding.path}:{finding.line}: {finding.rule}")
        raise SystemExit(1)
    print("Secret scan passed: no high-confidence credentials in tracked files.")


if __name__ == "__main__":
    main()
