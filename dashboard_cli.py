"""Local CLI for the Project-XMR monitoring dashboard (never starts a miner)."""

import argparse
import getpass
import os
from pathlib import Path
import struct
import subprocess
import sys

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv-dashboard-cli"


def environment_python():
    return ENV / ("Scripts/python.exe" if os.name == "nt" else "bin/python")


def arguments():
    parser = argparse.ArgumentParser(
        description="Set up and run the local, read-only PROJECT XMR dashboard."
    )
    parser.add_argument("--mode", choices=("demo", "live"), default="demo",
                        help="demo uses simulated data; live reads a configured pool account")
    parser.add_argument("--check", action="store_true",
                        help="check prerequisites without installing or starting anything")
    parser.add_argument("--serve", action="store_true", help=argparse.SUPPRESS)
    return parser.parse_args()


def prerequisites(mode):
    if sys.version_info[:2] != (3, 12) or struct.calcsize("P") != 8:
        raise ValueError("Use 64-bit Python 3.12.")
    for path in ("requirements.txt", "config/requirements.txt", "backend/app.py",
                 "dashboard/index.html", "database/schema.sql"):
        if not (ROOT / path).is_file():
            raise ValueError(f"Missing project file: {path}. Retrieve the complete reviewed source.")
    if mode == "live" and not (ROOT / "config/local.json").is_file():
        raise ValueError("Live monitoring needs a private, already configured config/local.json.")
    if mode == "live" and any(os.getenv(k) for k in ("CI", "GITHUB_ACTIONS", "CODEX_CLOUD")):
        raise ValueError("Use simulated monitoring in CI or cloud development.")


def setup(mode):
    python = environment_python()
    if not python.is_file():
        subprocess.run([sys.executable, "-m", "venv", str(ENV)],
                       cwd=ROOT, check=True)
    subprocess.run([str(python), "-m", "pip", "--disable-pip-version-check",
                    "install", "--require-hashes", "--only-binary=:all:",
                    "-r", str(ROOT / "requirements.txt")], cwd=ROOT, check=True)
    subprocess.run([str(python), "-m", "pip", "check"], cwd=ROOT, check=True)
    return subprocess.run([str(python), str(Path(__file__).resolve()),
                           "--mode", mode, "--serve"], cwd=ROOT).returncode


def serve(mode):
    import uvicorn
    from backend.password import encode

    if not sys.stdin.isatty():
        raise ValueError("Open an interactive terminal to set the dashboard password.")
    print("PROJECT XMR | Local read-only monitor")
    print("Mode:", mode, "| No mining software is installed or launched.")
    first = getpass.getpass("Dashboard password (14-256 characters): ")
    second = getpass.getpass("Confirm password: ")
    if first != second:
        raise ValueError("Passwords do not match. No server was started.")
    # Explicit session settings; do not read or overwrite any existing .env file.
    os.environ.update({
        "XMR_PASSWORD_HASH": encode(first),
        "XMR_LOCAL_HTTP": "1",
        "XMR_DEMO": "1" if mode == "demo" else "0",
        "XMR_CONFIG": str(ROOT / "config/local.json"),
        "XMR_DATABASE": str(ROOT / "database/monitor.sqlite3"),
        "XMR_DEMO_DATABASE": str(ROOT / "database/demo.sqlite3"),
    })
    del first, second
    print("Open http://127.0.0.1:8787 after the server reports startup.")
    print("Press Ctrl+C to stop. The password is not written to disk.")
    uvicorn.run("backend.app:create_app", factory=True, host="127.0.0.1",
                port=8787, proxy_headers=False, workers=1)
    return 0


def main():
    args = arguments()
    try:
        prerequisites(args.mode)
        if args.check:
            print("Prerequisites passed. No dependencies installed or server started.")
            return 0
        if args.serve:
            return serve(args.mode)
        print("Setting up the isolated dashboard virtual environment.", flush=True)
        return setup(args.mode)
    except (ValueError, OSError, subprocess.CalledProcessError) as exc:
        print(f"Dashboard setup stopped: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
