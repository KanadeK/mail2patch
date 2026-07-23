# Benchmark

The release benchmark processes the six committed synthetic `.eml` messages,
exports all issue drafts, creates three isolated Git candidates, executes each
focused test before and after its change, proves the approval gate blocks an
early PR operation, exports one approved local PR request, and verifies the
audit chain. It makes no network calls.

## v0.1.0 measurement

Recorded 2026-07-23 by `python scripts/demo.py`:

| Field | Result |
| --- | ---: |
| Platform | Windows 11 `10.0.26200` |
| Python | 3.12.13 |
| Messages | 6 |
| Attachment metadata records | 2 |
| Redacted occurrences | 15 |
| Categories | 3 bug, 1 configuration, 1 feature request, 1 unknown |
| Mail analysis and issue export | 176 ms |
| Three isolated candidate branches and six focused test runs | 14,170 ms |
| Full demo including Git setup, approval, PR export, and audit | 15,311 ms |
| Candidate test transitions | 3 × exit 1 → exit 0 |
| Audit | valid, 11 events |

The committed screenshot and values came from the same report:
`demo-output/report.json` generated the terminal capture in
`docs/assets/demo.png`.

## Method

- One process, no warm-up, wall time measured with `time.perf_counter()`.
- Fixture Git repositories and state live below a project-owned temporary root.
- Every candidate clones the same clean fixture source.
- Candidate subprocesses use the active Python interpreter, `PYTHONHASHSEED=0`,
  and a 30-second timeout.
- Timings include local Git and pytest startup but exclude dependency
  installation.

## Interpretation

Mail analysis is comfortably below the five-second sample target. The three
candidate workflows together complete below 30 seconds, so every individual
candidate is also below the 30-second target. These numbers describe the tiny
committed fixture on one machine; they are not a general repository performance
claim. Run `python scripts/demo.py` on the deployment host for a comparable
local measurement.
