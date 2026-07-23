# Privacy and security

## Data lifecycle

Mail2Patch reads local `.eml` and `mbox` files. It retains sanitized message
fields, attachment name/type/size metadata, derived issue content, proposal
evidence, approval records, and audit hashes. Attachment bytes and raw message
sources are not copied into the workspace.

The default workspace is `.mail2patch/` and should not be committed. Delete that
directory to remove local cases, proposals, clones, and audit state.

## Redaction

The deterministic redactor covers email addresses, bearer/API tokens, common
secret assignments, IPv4 addresses, phone-like numbers, and home-directory
paths. Matches are replaced with typed stable markers such as
`[REDACTED_EMAIL_1]` so reproduction steps remain readable without retaining
the original value.

No regex-only redactor is perfect. Review exported drafts before publishing.
Binary attachment content is intentionally ignored in v0.1.0.

## Command safety

- Repository paths are resolved and must stay within the configured workspace.
- Git commands use argument arrays, never a shell string.
- Patch rules modify only allow-listed fixture paths and verify the expected
  preimage before writing.
- Candidate tests have a configurable timeout.
- Git push and GitHub PR creation require an approved persisted proposal.

## Threat model

Mail2Patch reduces accidental disclosure and unreviewed automation. It does not
claim to sandbox malicious code. Running tests from an untrusted repository can
execute that repository's code; use an operating-system sandbox or disposable
machine for untrusted sources.

## Network use

Parsing, classification, draft generation, sample patching, and local PR export
work offline. The GitHub adapter is opt-in and invokes an authenticated `gh`
client only after approval.

