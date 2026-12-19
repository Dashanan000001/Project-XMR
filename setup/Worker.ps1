#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory, Position = 0)]
    [ValidateSet('Prepare', 'Identify', 'Check', 'Install', 'Run', 'Status',
                 'EnableStartup', 'DisableStartup', 'Uninstall')]
    [string]$Action
)

$ErrorActionPreference = 'Stop'
$Root = Split-Path -Parent $PSScriptRoot
$Python = Join-Path $Root '.venv-worker\Scripts\python.exe'
if ([Environment]::OSVersion.Platform -ne 'Win32NT' -or
    -not [Environment]::Is64BitOperatingSystem -or
    [Environment]::OSVersion.Version.Major -lt 10) {
    throw 'The worker requires Windows 10/11 x64.'
}
if ($env:CI -or $env:GITHUB_ACTIONS -or $env:CODEX_CLOUD) {
    throw 'Worker commands are disabled in CI and cloud development.'
}

Push-Location $Root
try {
    if ($Action -eq 'Prepare') {
        if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
            if (-not (Get-Command py.exe -ErrorAction SilentlyContinue)) {
                throw 'Install 64-bit Python 3.11+ with its Windows py launcher first.'
            }
            & py.exe -3 -m venv .venv-worker
            if ($LASTEXITCODE -ne 0) { throw 'Could not create .venv-worker.' }
        }
        & $Python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) and sys.maxsize > 2**32 else 1)"
        if ($LASTEXITCODE -ne 0) { throw '64-bit Python 3.11+ required.' }
        & $Python -m pip install -r setup/requirements.txt
        if ($LASTEXITCODE -ne 0) { throw 'Worker dependency installation failed.' }
        Write-Host 'Dependencies ready. Run Identify next. No miner has been started.'
    } else {
        if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
            throw 'Worker environment missing. Run .\setup\Worker.ps1 Prepare.'
        }
        & $Python -c "import Crypto.Hash.keccak, pydantic, cpuinfo, win32com.client, win32job, win32api"
        if ($LASTEXITCODE -ne 0) { throw 'Missing dependencies. Run .\setup\Worker.ps1 Prepare.' }
        & $Python -m miner $Action.ToLowerInvariant()
        if ($LASTEXITCODE -ne 0) { throw "Worker command failed: $Action" }
    }
} finally {
    Pop-Location
}
