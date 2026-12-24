#requires -Version 5.1
[CmdletBinding()]
param(
    [Parameter(Mandatory, Position = 0)]
    [ValidateSet('Setup','Prerequisites','Prepare', 'Identify', 'Check', 'Install', 'Run', 'Status',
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
    if ($Action -in @('Setup','Prerequisites','Prepare')) {
        $Log = Join-Path $Root 'setup.log'
        function Write-SetupEvent([string]$Event) {
            Add-Content -LiteralPath $Log -Value "$(Get-Date -Format o) $Event"
        }
        Write-SetupEvent "Starting $Action"
        if ($Action -ne 'Prepare') {
            foreach ($Package in @('Git.Git','Python.Python.3.12')) {
                if ($Package -eq 'Git.Git' -and (Get-Command git.exe -ErrorAction SilentlyContinue)) { continue }
                if ($Package -like 'Python*' -and (Get-Command py.exe -ErrorAction SilentlyContinue)) {
                    & py.exe -3.12 -c "import sys; sys.exit(int(sys.maxsize <= 2**32))"
                    if ($LASTEXITCODE -eq 0) { continue }
                }
                if (-not (Get-Command winget.exe -ErrorAction SilentlyContinue)) { throw 'Install Microsoft App Installer or install official prerequisites manually.' }
                & winget.exe show --id $Package --exact --source winget
                if ($LASTEXITCODE -ne 0 -or (Read-Host "Type YES to install $Package via WinGet") -cne 'YES') { throw 'Prerequisite installation cancelled.' }
                & winget.exe install --id $Package --exact --source winget --architecture x64
                if ($LASTEXITCODE -ne 0) { throw "WinGet failed for $Package" }
                Write-SetupEvent "Installed $Package"
                $env:Path = [Environment]::GetEnvironmentVariable('Path','Machine') + ';' + [Environment]::GetEnvironmentVariable('Path','User')
            }
            if ($Action -eq 'Setup') {
                & py.exe -3.12 worker_cli.py
                if ($LASTEXITCODE -ne 0) { throw 'Setup stopped. Review the console and retry.' }
                Write-SetupEvent 'Session ended'
                return
            }
        }
        if (-not (Test-Path -LiteralPath $Python -PathType Leaf)) {
            if (-not (Get-Command py.exe -ErrorAction SilentlyContinue)) {
                throw 'Install 64-bit Python 3.11+ with its Windows py launcher first.'
            }
            & py.exe -3.12 -m venv .venv-worker
            if ($LASTEXITCODE -ne 0) { throw 'Could not create .venv-worker.' }
        }
        & $Python -c "import sys; sys.exit(0 if sys.version_info >= (3,11) and sys.maxsize > 2**32 else 1)"
        if ($LASTEXITCODE -ne 0) { throw '64-bit Python 3.11+ required.' }
        & $Python -m pip install -r setup/requirements.txt
        if ($LASTEXITCODE -ne 0) { throw 'Worker dependency installation failed.' }
        & $Python -m pip check
        if ($LASTEXITCODE -ne 0) { throw 'Dependency verification failed.' }
        Write-SetupEvent 'Dependencies checked'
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
} catch {
    if ($Log) { Write-SetupEvent "Stopped $Action" }
    throw
} finally {
    Pop-Location
}
