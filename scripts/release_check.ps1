$ErrorActionPreference = "Stop"
$pythonCommand = if ($env:MAIL2PATCH_PYTHON) {
    $env:MAIL2PATCH_PYTHON
} elseif (Test-Path ".venv\Scripts\python.exe") {
    ".venv\Scripts\python.exe"
} else {
    "python"
}
& $pythonCommand "scripts/release_check.py"

