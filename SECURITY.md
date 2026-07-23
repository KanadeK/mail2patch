# Security policy

## Supported version

Security fixes are applied to the latest released minor version.

## Reporting a vulnerability

Use GitHub's private vulnerability reporting for this repository. Do not open a
public issue containing exploit details, credentials, support mail, or personal
data. Include the affected version, a minimal synthetic reproducer, and the
expected impact.

## Product boundary

Mail2Patch treats mail and repositories as untrusted. It redacts before
persistence, creates candidate patches only in isolated local clones, and
requires a recorded approval before any Git push or pull-request operation. It
does not make generated patches safe by itself: a maintainer must review the
diff and test evidence.

