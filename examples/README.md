# Synthetic examples

Everything under `examples/` is original synthetic data covered by the
repository's MIT License. Names, domains, identifiers, logs, and incidents do
not refer to real people or systems.

- `mail/` contains six standalone support messages and one mbox containing the
  same six messages.
- `fixture_app/` is a tiny Python package with three intentional defects. Its
  repository-owned `mail2patch.toml` declares bounded repair recipes, expected
  preimages, and focused tests.

The fixture defects are deliberate evidence targets, not production examples:

1. pagination returns one fewer item than requested;
2. an administrator role check is case-sensitive;
3. tax totals are rounded to one decimal place instead of two.

Mail2Patch copies the fixture into a temporary Git repository for demos and
tests. The main project never commits a nested `.git` directory.

