# Mail2Patch

> Turn support mail into redacted issue drafts, reproducible hypotheses, and
> candidate patch tasks—while keeping every Git push and pull request behind a
> human approval gate.

**Status:** v0.1.0 release engineering in progress · Python 3.12 · MIT

Mail2Patch is local-first support automation for SaaS teams, open-source
maintainers, and internal IT. It is intentionally narrower than a helpdesk: it
focuses on the evidence path from a raw `.eml` or `mbox` file to a reviewable
software-maintenance proposal.

## Core value

- Parse and redact support mail locally before classification or persistence.
- Produce structured issue drafts and explicit reproduction checklists.
- Test candidate patches in isolated Git clones; require human approval before
  any push or pull-request operation.

## Development bootstrap

```bash
python -m pip install -e ".[dev]"
python scripts/verify.py
```

The executable workflow, generated demo, API, package instructions, and release
evidence are documented in this file as each verified milestone lands.

## Privacy boundary

Input is untrusted and may contain secrets or personal data. Mail2Patch redacts
supported sensitive patterns before storing derived content. Attachment bytes
are not persisted by default; only sanitized metadata is retained. A generated
patch is a proposal, not a security verdict, and must be reviewed by a human.

## Why this shape?

The public-repository sample in [the competitor scan](docs/COMPETITOR_SCAN.md)
found no active project with the same name and highly isomorphic workflow. Most
nearby tools stop at inbox management, ticket creation, classification, or
reply drafting. Mail2Patch differentiates itself with an offline,
evidence-bearing patch loop and an enforceable approval gate.

Chinese documentation: [README.zh-CN.md](README.zh-CN.md)

## License

[MIT](LICENSE)

