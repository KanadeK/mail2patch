# Benchmark protocol

The release benchmark processes the six committed synthetic messages, produces
all issue drafts, and plans three fixture patches on a local machine with no
network calls. `scripts/demo.py` records wall-clock timing, Python version,
platform, message count, attachment count, and generated proposal count in the
demo report.

Release measurements are generated from the exact `v0.1.0` code and copied here
after the full demo gate. The performance objective is under five seconds for
mail analysis and under thirty seconds for each isolated fixture patch,
excluding environment creation.

