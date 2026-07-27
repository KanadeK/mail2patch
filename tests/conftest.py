from __future__ import annotations

import shutil
import subprocess
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import pytest


@pytest.fixture
def project_root() -> Path:
    return Path(__file__).resolve().parents[1]


@pytest.fixture
def fixed_clock() -> Callable[[], datetime]:
    instant = datetime(2026, 7, 23, 12, 0, tzinfo=UTC)
    return lambda: instant


@pytest.fixture
def fixture_repo(tmp_path: Path, project_root: Path) -> Path:
    source = project_root / "examples" / "fixture_app"
    destination = tmp_path / "fixture-repository"
    shutil.copytree(
        source,
        destination,
        ignore=shutil.ignore_patterns(".pytest_cache", "__pycache__", "*.pyc"),
    )

    commands = (
        ("init", "-b", "main"),
        ("config", "user.name", "Test Maintainer"),
        ("config", "user.email", "maintainer@example.test"),
        ("add", "-A"),
        ("commit", "-m", "test: initialize fixture repository"),
    )
    for command in commands:
        result = subprocess.run(
            ["git", *command],
            cwd=destination,
            capture_output=True,
            check=False,
            text=True,
        )
        if result.returncode != 0:
            raise RuntimeError(f"fixture Git setup failed: {result.stderr}")
    return destination
