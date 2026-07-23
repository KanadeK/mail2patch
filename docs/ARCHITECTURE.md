# Architecture

Mail2Patch uses a ports-and-adapters layout so the decision-making core is
deterministic and testable without a UI, network, database, or Git executable.

```text
.eml / mbox
    |
    v
mail adapter --> redaction --> classification --> issue + reproduction draft
                                                   |
                                                   v
fixture/local repo --> isolated Git adapter --> tested patch proposal
                                                   |
                                                   v
                                     approval state + hash-chained audit log
                                                   |
                                      approved only |
                                                   v
                                    local PR request or GitHub adapter
```

## Layers

- `domain`: immutable models, redaction, classification, reproduction extraction,
  proposal state rules, and audit hashing.
- `adapters`: email/file decoding, SQLite persistence, subprocess Git, local PR
  export, and optional GitHub CLI integration.
- `services`: orchestration that composes domain rules and adapters.
- `cli` and `api`: user-facing boundaries. They contain no policy shortcuts.

## Trust boundaries

1. Raw mail is decoded with bounded input and attachment metadata limits.
2. Redaction occurs before derived text enters storage, logs, issue output, or
   API responses.
3. Patch work occurs in a dedicated clone below the Mail2Patch workspace.
4. Tests must fail before and pass after a candidate change.
5. Push and PR methods check persisted approval independently of the UI or CLI.
6. Audit events form a SHA-256 chain so later edits are detectable.

## Determinism

IDs derive from normalized redacted content plus a namespace, clocks are
injected, classification is rule-based, and sample data is synthetic. Online
adapters are optional and excluded from deterministic tests.

