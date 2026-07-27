from __future__ import annotations

import os
import subprocess
import sys
import tempfile
from pathlib import Path


def run(*args: str) -> None:
    environment = os.environ.copy()
    environment.setdefault("PYTHONUTF8", "1")
    subprocess.run([sys.executable, *args], check=True, env=environment)


def main() -> None:
    run("-m", "ruff", "check", ".")
    run("-m", "ruff", "format", "--check", ".")
    run("-m", "mypy", "src", "scripts")
    with tempfile.TemporaryDirectory(prefix="mail2patch-pytest-") as base_temp:
        run(
            "-m",
            "pytest",
            "-q",
            "-p",
            "no:cacheprovider",
            f"--basetemp={base_temp}",
            "--cov=src",
            "--cov-report=term-missing",
            "--cov-report=xml:test-results/coverage.xml",
            "--cov-fail-under=80",
        )
    with tempfile.TemporaryDirectory(prefix="mail2patch-build-") as build_temp:
        build_args = ["-m", "build", "--outdir", str(Path(build_temp) / "dist")]
        if os.environ.get("MAIL2PATCH_BUILD_NO_ISOLATION") == "1":
            build_args.append("--no-isolation")
        run(*build_args)


if __name__ == "__main__":
    main()
