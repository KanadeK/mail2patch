# Repository instructions

- Keep the domain layer deterministic, local-first, and independent of FastAPI, Typer, subprocesses, and the network.
- A candidate patch may be created in an isolated local clone, but no command may push a branch or create a pull request before a recorded human approval.
- Treat parsed mail, attachments, logs, Git diffs, and audit details as untrusted input.
- Redact sensitive values before classification, persistence, logging, or rendering.
- Every defect fix needs a regression test. Never weaken a quality gate to make it pass.
- Use injected clocks for persisted timestamps and deterministic identifiers in tests.
- Keep synthetic examples free of real personal data and third-party copyrighted content.

