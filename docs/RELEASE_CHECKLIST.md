# Release checklist

## Product

- Six synthetic messages parse offline, including one `mbox`.
- At least three bug messages produce the expected reproduction steps.
- All three fixture defects have a candidate whose target test fails before and
  passes after the change.
- Push and PR attempts fail before recorded approval.
- CLI and API execute the same service-layer policy.

## Quality and security

- Ruff lint and format checks pass.
- Mypy strict mode passes.
- Unit, integration, and end-to-end suites pass with source coverage at least 80%.
- Dependency audit and repository secret scan pass.
- Generated example output contains no source secrets or unredacted fixture PII.
- Wheel and sdist install successfully in a clean temporary environment.

## Repository

- Version, changelog, tag, and artifact names agree on `0.1.0`.
- Worktree is clean and every author/committer matches the authenticated owner.
- No joint-author trailers or unfamiliar contributors are present.
- CI is green on `main`.

## Distribution

- Wheel, sdist, Docker demo archive, and synthetic mail archive exist.
- `SHA256SUMS.txt` matches every release asset.
- Annotated `v0.1.0` tag points to the expected `main` commit.
- Public GitHub Release is non-draft and assets are downloadable.

