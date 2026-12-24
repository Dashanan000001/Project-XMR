# Paste the whole block in a standard, interactive Windows PowerShell session.
& {
    $ErrorActionPreference = 'Stop'
    if ($env:CI -or $env:GITHUB_ACTIONS -or $env:CODEX_CLOUD -or
        $env:OS -ne 'Windows_NT' -or ![Environment]::Is64BitOperatingSystem) {
        throw 'Use a local Windows x64 computer.'
    }
    $identity = [Security.Principal.WindowsIdentity]::GetCurrent()
    if (([Security.Principal.WindowsPrincipal]$identity).IsInRole([Security.Principal.WindowsBuiltInRole]::Administrator)) {
        throw 'Use standard PowerShell, without elevation.'
    }
    $root = Join-Path $HOME Project-XMR
    if (Test-Path -LiteralPath $root) { throw "Existing folder preserved at $root" }
    if (!(Get-Command winget.exe -ErrorAction SilentlyContinue)) {
        throw 'Install Microsoft App Installer from Microsoft Store first.'
    }
    $git = (Get-Command git.exe -ErrorAction SilentlyContinue).Source
    if (!$git) {
        winget.exe install -e --id Git.Git --source winget --scope machine
        if ($LASTEXITCODE -ne 0) { throw 'Git installation failed.' }
        $git = "$env:ProgramFiles\Git\cmd\git.exe"
    }
    & $git clone -b installer-1 --depth 1 https://github.com/Dashanan000001/Project-XMR.git $root
    if ($LASTEXITCODE -ne 0) { throw 'Check your GitHub access and connection.' }
    $revision = & $git -C $root rev-parse HEAD
    if ($revision -ne '7ecc49b641c5908aed6fe36182029ef4bb930208') {
        throw 'Unexpected installer revision. Stopping.'
    }
    # start.cmd installs Python 3.12 via WinGet and opens the interactive worker.
    & "$root\start.cmd"
    if ($LASTEXITCODE -ne 0) { throw 'Setup stopped. Review the console output.' }
}
