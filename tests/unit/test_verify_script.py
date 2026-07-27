from __future__ import annotations

import importlib
import sys
from pathlib import Path

import pytest

PROJECT_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(PROJECT_ROOT / "scripts"))
verify = importlib.import_module("verify")


def test_run_enables_utf8_for_child_tools(monkeypatch: pytest.MonkeyPatch) -> None:
    captured: dict[str, object] = {}

    def fake_run(*args: object, **kwargs: object) -> None:
        captured["args"] = args
        captured["kwargs"] = kwargs

    monkeypatch.delenv("PYTHONUTF8", raising=False)
    monkeypatch.setattr(verify.subprocess, "run", fake_run)

    verify.run("-m", "build")

    assert captured["args"] == ([verify.sys.executable, "-m", "build"],)
    kwargs = captured["kwargs"]
    assert isinstance(kwargs, dict)
    assert kwargs["check"] is True
    environment = kwargs["env"]
    assert isinstance(environment, dict)
    assert environment["PYTHONUTF8"] == "1"


def test_main_uses_an_owned_temporary_pytest_directory(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    calls: list[tuple[str, ...]] = []
    monkeypatch.setattr(verify, "run", lambda *args: calls.append(args))

    verify.main()

    pytest_call = next(call for call in calls if call[:2] == ("-m", "pytest"))
    assert "-p" in pytest_call
    assert "no:cacheprovider" in pytest_call
    assert any(argument.startswith("--basetemp=") for argument in pytest_call)
    build_call = next(call for call in calls if call[:2] == ("-m", "build"))
    assert "--outdir" in build_call
