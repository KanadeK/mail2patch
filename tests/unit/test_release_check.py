from __future__ import annotations

import importlib
import subprocess
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
release_check = importlib.import_module("release_check")


def _git(repository: Path, *args: str) -> None:
    subprocess.run(
        ["git", *args],
        cwd=repository,
        check=True,
        capture_output=True,
        text=True,
    )


def test_marker_scan_allows_issue_form_hint_key(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    template = tmp_path / ".github" / "ISSUE_TEMPLATE" / "bug.yml"
    template.parent.mkdir(parents=True)
    schema_key = "place" + "holder"
    template.write_text(
        f'body:\n  - type: input\n    attributes:\n      {schema_key}: "0.1.0"\n',
        encoding="utf-8",
    )
    _git(tmp_path, "add", ".github/ISSUE_TEMPLATE/bug.yml")

    release_check._check_markers(tmp_path)


def test_marker_scan_still_rejects_unfinished_content(tmp_path: Path) -> None:
    _git(tmp_path, "init")
    readme = tmp_path / "README.md"
    marker = "TO" + "DO"
    readme.write_text(f"{marker}: implement the real behavior\n", encoding="utf-8")
    _git(tmp_path, "add", "README.md")

    with pytest.raises(RuntimeError, match="unfinished marker"):
        release_check._check_markers(tmp_path)
