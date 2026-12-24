@echo off
setlocal
cd /d "%~dp0" || exit /b 1
if defined CI exit /b 1
if defined GITHUB_ACTIONS exit /b 1
if defined CODEX_CLOUD exit /b 1
py -3.12 -V >nul 2>&1
if errorlevel 1 (
    winget install -e --id Python.Python.3.12 --source winget --architecture x64 --scope user || exit /b 1
)
set "PATH=%PATH%;%LocalAppData%\Programs\Python\Launcher;%LocalAppData%\Programs\Python\Python312"
set "PROJECT_XMR_GUIDED=1"
py -3.12 -V >nul 2>&1
if errorlevel 1 (
    "%LocalAppData%\Programs\Python\Python312\python.exe" worker_cli.py
) else (
    py -3.12 worker_cli.py
)
