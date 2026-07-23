# Mail2Patch

[![CI](https://github.com/KanadeK/mail2patch/actions/workflows/ci.yml/badge.svg)](https://github.com/KanadeK/mail2patch/actions/workflows/ci.yml)
[![Security](https://github.com/KanadeK/mail2patch/actions/workflows/security.yml/badge.svg)](https://github.com/KanadeK/mail2patch/actions/workflows/security.yml)
[![Release](https://img.shields.io/github/v/release/KanadeK/mail2patch)](https://github.com/KanadeK/mail2patch/releases)
[![License: MIT](https://img.shields.io/badge/License-MIT-38bdf8.svg)](LICENSE)

Turn support mail into redacted issue drafts, reproducible hypotheses, and
tested candidate patches—while keeping every Git push and pull request behind a
persisted human approval gate.

**Current release: `v0.1.0` · Python 3.12 · local-first · MIT**

![Actual Mail2Patch offline demo showing six parsed messages, three tested patches, a blocked pre-approval PR operation, and a valid audit chain](docs/assets/demo.png)

Mail2Patch is intentionally narrower than a helpdesk or an autonomous coding
agent:

- It redacts before classification, storage, logs, or export.
- It turns evidence into structured issues and explicit reproduction checklists.
- It proves a focused test fails before and passes after a candidate change, but
  cannot push or create a PR until a human approval is persisted.

## Quick start

From a source checkout:

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
python scripts/demo.py
```

The offline demo uses the six committed synthetic emails and the three-defect
fixture repository. It writes `demo-output/report.json`, a Markdown report, an
issue draft, a local PR request, and a terminal PNG. It makes no network calls.

Actual v0.1.0 demo result:

```text
[PASS] parsed 6 synthetic messages offline
[PASS] classified bug=3 configuration=1 feature-request=1 unknown=1
[PASS] redacted 15 sensitive occurrences; kept 2 attachment metadata records
[PASS] 3 candidate tests changed from exit 1 to exit 0
[BLOCKED] create-pr before approval
[PASS] audit chain valid=true events=11
```

## How the workflow is enforced

```text
.eml / mbox
  → local parse
  → deterministic redaction
  → explainable classification
  → issue + reproduction draft
  → isolated candidate Git branch
  → failing test → bounded change → passing test
  → persisted human approval
  → local PR request or opt-in GitHub PR
```

The approval rule is checked in the domain state machine, service layer, and
both PR adapters. Calling a different CLI command or API route cannot bypass it.
Audit events are stored in SQLite as a SHA-256 hash chain.

## Features

- Standard-library `.eml` and `mbox` parsing, including decoded attachment
  filename, MIME type, byte size, and SHA-256 metadata.
- Local redaction of emails, bearer/API tokens, secret assignments, IPv4
  addresses, phone-like values, and user-home paths.
- Explainable deterministic classification into `bug`, `configuration`,
  `feature-request`, or `unknown`.
- Structured Markdown issue drafts with extracted numbered/bulleted steps,
  expected and actual behavior, environment, labels, and attachment metadata.
- SQLite case/proposal state plus tamper-evident audit verification.
- Repository-owned `mail2patch.toml` repair rules with exact preimage checks,
  repository-relative paths, argument-array pytest commands, and timeouts.
- Isolated local candidate clones and branches; source repositories stay clean.
- Typer CLI and FastAPI interfaces backed by the same service policies.
- Local JSON PR export for offline review and an opt-in authenticated `gh`
  adapter after approval.

## Non-goals

Mail2Patch v0.1.0 is not an inbox, ticket queue, LLM response writer, arbitrary
autonomous patch generator, code sandbox, or automatic merge system. It never
claims that a passing focused test proves a patch is production-safe.

## Installation

### Release wheel

Download the wheel and `SHA256SUMS.txt` from the
[v0.1.0 release](https://github.com/KanadeK/mail2patch/releases/tag/v0.1.0),
verify the checksum, then run:

```bash
python -m pip install mail2patch-0.1.0-py3-none-any.whl
mail2patch version
```

### Development checkout

```bash
git clone https://github.com/KanadeK/mail2patch.git
cd mail2patch
python -m venv .venv
python -m pip install -e ".[dev]"
python scripts/verify.py
```

All direct runtime and development dependencies are exactly pinned in
`pyproject.toml`; the resolved development environment is recorded in
`requirements-dev.lock`.

## CLI

The global workspace option must appear before the command:

```bash
mail2patch --workspace demo-state ingest examples/mail/01-pagination.eml
mail2patch --workspace demo-state cases
mail2patch --workspace demo-state show CASE_ID --markdown
mail2patch --workspace demo-state propose CASE_ID --repo CLEAN_GIT_REPOSITORY
mail2patch --workspace demo-state approve PROPOSAL_ID \
  --by maintainer --reason "Reviewed diff and before/after test evidence."
mail2patch --workspace demo-state create-pr PROPOSAL_ID \
  --by maintainer --mode local
mail2patch --workspace demo-state audit
```

| Command | Real effect |
| --- | --- |
| `ingest` | Parses, redacts, classifies, persists, audits, and exports issue Markdown. |
| `cases` / `show` | Reads sanitized state; `show --markdown` renders the actual issue draft. |
| `propose` | Clones a clean Git repository, selects one bounded repair rule, proves fail→pass, and commits a local branch. |
| `approve` / `reject` | Persists an explicit human decision and audit event. |
| `create-pr --mode local` | Exports a reviewable JSON request without network or push. |
| `create-pr --mode github` | After approval only, pushes the candidate branch and calls authenticated `gh pr create`. |
| `audit` | Recomputes the full audit hash chain and exits nonzero on corruption. |
| `serve` | Starts the local FastAPI interface. |

## API

```bash
mail2patch --workspace demo-state serve --host 127.0.0.1 --port 8765
```

Open `http://127.0.0.1:8765/docs` for the generated OpenAPI interface. The API
accepts base64-encoded `.eml` bytes, returns typed case/proposal models, and uses
the same approval gate as the CLI.

Key routes:

- `POST /v1/cases/import`
- `GET /v1/cases` and `GET /v1/cases/{case_id}`
- `POST /v1/cases/{case_id}/proposals`
- `POST /v1/proposals/{proposal_id}/approve`
- `POST /v1/proposals/{proposal_id}/reject`
- `POST /v1/proposals/{proposal_id}/pull-request`
- `GET /v1/audit`

The API is local by default and has no authentication layer in v0.1.0. Do not
bind it to an untrusted network without an authenticated reverse proxy.

## Samples and reproducibility

`examples/mail/` contains six original synthetic messages and an mbox containing
the same six messages. `examples/fixture_app/` contains three intentional,
independent defects:

| Bug email | Baseline result | Candidate result |
| --- | --- | --- |
| Pagination drops a row | focused pytest exits 1 | exits 0 after full slice window |
| Uppercase `ADMIN` denied | focused pytest exits 1 | exits 0 after `casefold()` |
| Currency precision lost | focused pytest exits 1 | exits 0 after two-decimal quantization |

The top-level MIT License covers all sample data and fixture code. The examples
contain no real customer, account, incident, or credential data.

## Architecture

The domain layer has no FastAPI, Typer, SQLite, subprocess, or network
dependency. Adapters handle mail, persistence, Git, and PR boundaries; services
compose them; CLI and API remain thin. See
[Architecture](docs/ARCHITECTURE.md) and
[Privacy and security](docs/PRIVACY_AND_SECURITY.md).

## Verification

```bash
python -m ruff check .
python -m ruff format --check .
python -m mypy src scripts
python -m pytest -q --cov=src --cov-report=term-missing --cov-fail-under=80
python -m build
```

The v0.1.0 local gate records **26 passing tests** and **82.15% branch-aware
source coverage** on Python 3.12.13. Tests include unit, real mail/file, SQLite,
temporary Git, CLI, FastAPI, privacy, invalid input, network failure, audit
tampering, and three complete end-to-end paths. See
[Benchmark](docs/BENCHMARK.md).

With GNU Make:

```bash
make verify
make demo
make package
make release-check
```

On systems without Make, run the corresponding Python scripts directly or use
the provided PowerShell wrappers in `scripts/`.

## Privacy and security boundary

- Raw messages and attachment bytes are never copied into the workspace.
- Only redacted derived text and attachment metadata are persisted.
- The regex redactor reduces accidental disclosure but cannot guarantee that
  every possible secret format is recognized; review before publication.
- Candidate tests execute repository code. Use an OS sandbox or disposable
  machine for repositories you do not trust.
- Git commands use argument arrays rather than shell strings.
- No online call is needed except explicit GitHub PR creation.
- `.mail2patch/` contains local state and should never be committed.

Report vulnerabilities through GitHub private vulnerability reporting; see
[SECURITY.md](SECURITY.md).

## Competitive boundary

The [public repository sample scan](docs/COMPETITOR_SCAN.md) reviewed 11 nearby
projects. It found no active repository with the same name and a highly
isomorphic workflow. Full helpdesks manage conversations; mail-to-issue tools
stop at ticket creation; reply agents draft responses; issue triagers start
after publication. Mail2Patch focuses on pre-publication redaction, reproducible
developer evidence, tested local candidates, and an enforceable approval gate.
This is a documented sample, not a uniqueness claim.

## Known limitations

- Classification rules and sample repair keywords are English-focused.
- The CLI reads `.eml` and `mbox`; the HTTP import route accepts one `.eml` per
  request.
- Candidate generation requires an explicit repository-owned repair manifest
  and exact source preimage. It does not synthesize arbitrary changes.
- v0.1.0 stores one local SQLite workspace and does not implement multi-user
  authentication, IMAP/Gmail ingestion, or distributed workers.
- GitHub is the only online PR provider adapter.

## Roadmap

- v0.2: signed repair manifests, configurable redaction policies, and a
  disposable-container test runner.
- v0.3: authenticated multi-user API and provider-neutral issue/PR ports.
- Later evaluation: optional local-model classification that preserves the
  deterministic offline adapter for tests and constrained environments.

## Contributing

Read [CONTRIBUTING.md](CONTRIBUTING.md). Use only synthetic data, add a
regression test for every defect, and run `python scripts/verify.py`.

## FAQ

**Does Mail2Patch send my email to an AI service?**

No. v0.1.0 parsing, redaction, classification, drafting, and sample patching are
deterministic and offline.

**Can it open a PR automatically?**

Only an explicit `create-pr --mode github` after a separate persisted approval
can push and create a PR. The default demo uses local export.

**Can I point it at an untrusted repository?**

Not safely without an external sandbox: candidate validation runs that
repository's pytest code.

**Why require `mail2patch.toml`?**

The exact preimage, allowed path, focused test, and replacement make v0.1.0
bounded and auditable instead of pretending to be a general autonomous fixer.

Chinese documentation: [README.zh-CN.md](README.zh-CN.md)

## License

[MIT](LICENSE)
