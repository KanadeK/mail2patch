from __future__ import annotations

from pathlib import Path


class Workspace:
    def __init__(self, root: Path) -> None:
        self.root = root.expanduser().resolve()
        self.root.mkdir(parents=True, exist_ok=True)

    def child(self, *parts: str) -> Path:
        target = self.root.joinpath(*parts).resolve()
        if not target.is_relative_to(self.root):
            raise ValueError("workspace path escaped the configured root")
        return target

    @property
    def database(self) -> Path:
        return self.child("state.sqlite3")

    @property
    def issue_exports(self) -> Path:
        target = self.child("exports", "issues")
        target.mkdir(parents=True, exist_ok=True)
        return target

    @property
    def pr_exports(self) -> Path:
        target = self.child("exports", "pr-requests")
        target.mkdir(parents=True, exist_ok=True)
        return target
