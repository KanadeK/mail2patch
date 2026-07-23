# Mail2Patch fixture application

This deliberately small package contains three independently reproducible
defects used to prove candidate-patch behavior. Run its baseline tests with:

```bash
python -m pytest -q
```

All three tests must fail in the pristine fixture. Mail2Patch selects one
repository-owned repair rule from sanitized mail evidence, creates an isolated
branch, proves the relevant test fails, applies the exact preimage change, and
then proves the focused test passes.

The repair manifest cannot run arbitrary shell text: commands are argument
arrays, paths must remain inside the clone, and the expected source preimage
must occur exactly once.

