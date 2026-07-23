PYTHON ?= python

.PHONY: install verify demo package release-check

install:
	$(PYTHON) -m pip install -e ".[dev]"

verify:
	$(PYTHON) scripts/verify.py

demo:
	$(PYTHON) scripts/demo.py

package:
	$(PYTHON) -m build
	$(PYTHON) scripts/package_release.py

release-check:
	$(PYTHON) scripts/release_check.py

