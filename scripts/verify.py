from __future__ import annotations

import os
import subprocess
import sys


def run(*args: str) -> None:
    subprocess.run([sys.executable, *args], check=True)


def main() -> None:
    run("-m", "ruff", "check", ".")
    run("-m", "ruff", "format", "--check", ".")
    run("-m", "mypy", "src", "scripts")
    run(
        "-m",
        "pytest",
        "-q",
        "--cov=src",
        "--cov-report=term-missing",
        "--cov-report=xml:test-results/coverage.xml",
        "--cov-fail-under=80",
    )
    build_args = ["-m", "build"]
    if os.environ.get("MAIL2PATCH_BUILD_NO_ISOLATION") == "1":
        build_args.append("--no-isolation")
    run(*build_args)


if __name__ == "__main__":
    main()
