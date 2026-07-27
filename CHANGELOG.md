# Changelog

All notable changes use the structure from Keep a Changelog. This project follows
Semantic Versioning.

## [Unreleased]

- No user-visible changes yet.

## [0.1.0] - 2026-07-23

- Parse local `.eml` and `mbox` sources with sanitized attachment metadata.
- Redact supported secret and personal-data patterns before persistence.
- Classify support evidence and generate structured issue/reproduction drafts.
- Create isolated, test-backed fixture patch proposals with exact preimage checks.
- Require persisted human approval before local or GitHub PR operations.
- Record and verify a SHA-256 hash-chained SQLite audit trail.
- Provide Typer CLI, FastAPI, six-message offline demo, three-defect fixture,
  bilingual documentation, packaging, and release automation.
- Harden the release marker scan with regression coverage for valid GitHub Issue
  Form hint schema keys.
- Upgrade FastAPI, Starlette, pytest, and pytest-cov to versions that clear the
  release dependency-audit findings.
- Isolate Windows verification build and pytest scratch paths from inherited
  workspace caches and non-UTF-8 child-process output.
- Validate 30 unit/integration/end-to-end tests at 82.01% branch-aware coverage.

[Unreleased]: https://github.com/KanadeK/mail2patch/compare/v0.1.0...HEAD
[0.1.0]: https://github.com/KanadeK/mail2patch/releases/tag/v0.1.0
