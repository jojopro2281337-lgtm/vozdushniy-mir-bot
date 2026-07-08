$ErrorActionPreference = "Stop"

$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

function Test-PythonExecutable {
    param([string]$Command, [string[]]$Arguments)

    try {
        $versionOutput = & $Command @Arguments -c "import sys; print(sys.version_info.major, sys.version_info.minor)" 2>$null
        if (-not $versionOutput) {
            return $false
        }

        $parts = $versionOutput.Trim().Split(" ")
        if ($parts.Count -lt 2) {
            return $false
        }

        $major = [int]$parts[0]
        $minor = [int]$parts[1]
        return ($major -eq 3 -and $minor -ge 11)
    }
    catch {
        return $false
    }
}

if (Test-Path ".venv\Scripts\python.exe") {
    & ".\.venv\Scripts\python.exe" main.py
    exit $LASTEXITCODE
}

if (Get-Command py -ErrorAction SilentlyContinue) {
    if (Test-PythonExecutable "py" @("-3.11")) {
        & py -3.11 main.py
        exit $LASTEXITCODE
    }

    if (Test-PythonExecutable "py" @("-3")) {
        & py -3 main.py
        exit $LASTEXITCODE
    }
}

if (Get-Command python -ErrorAction SilentlyContinue) {
    if (Test-PythonExecutable "python" @()) {
        & python main.py
        exit $LASTEXITCODE
    }
}

Write-Error "Python 3.11+ was not found. Install Python from https://www.python.org/downloads/windows/ and enable 'Add python.exe to PATH', or use the py launcher."
