# Contributing

Thank you for improving Mail2Patch. Start with an issue that describes the user
problem and the privacy implications. Small, reviewable changes are preferred.

## Development setup

```bash
python -m venv .venv
python -m pip install -e ".[dev]"
python scripts/verify.py
```

Python 3.12 is required. Use synthetic mail in tests; never commit real support
messages, credentials, production logs, or customer identifiers.

## Pull requests

1. Add or update tests for every behavior change.
2. Run `python scripts/verify.py`.
3. Explain the failure mode, security boundary, and user-visible effect.
4. Keep domain logic free from framework and network dependencies.
5. Do not include generated caches, local audit databases, or secrets.

By contributing, you agree that your contribution is licensed under the MIT
License.

