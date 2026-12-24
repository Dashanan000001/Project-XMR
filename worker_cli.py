"""Local, interactive Project-XMR worker setup. Never used by the dashboard."""

import argparse
import ctypes
import json
import os
import struct
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
ENV = ROOT / ".venv-worker"
CONFIG = ROOT / "config" / "local.json"
GUIDED = os.getenv("PROJECT_XMR_GUIDED") == "1"


def confirm(message, phrase, read=input):
    if read(f"{message}\nType {phrase} to continue: ").strip() != phrase:
        raise ValueError("Cancelled. No further actions were performed.")


def check_host():
    if sys.platform != "win32" or struct.calcsize("P") != 8:
        raise ValueError("Use a local Windows 10/11 x64 computer.")
    if sys.getwindowsversion().major != 10 or sys.version_info[:2] != (3, 12):
        raise ValueError("Use Windows 10/11 and 64-bit Python 3.12.")
    if any(os.getenv(k) for k in ("CI", "GITHUB_ACTIONS", "CODEX_CLOUD")):
        raise ValueError("Do not run workers in CI or cloud development.")
    if ctypes.windll.shell32.IsUserAnAdmin():
        raise ValueError("Open normal PowerShell, not Administrator PowerShell.")
    if not sys.stdin.isatty() or not sys.stdout.isatty():
        raise ValueError("An interactive local terminal is required.")
    for item in (
        "setup/requirements.txt",
        "config/requirements.txt",
        "miner/__main__.py",
        "config.example.json",
    ):
        if not (ROOT / item).is_file():
            raise ValueError(f"Missing source file: {item}")


def run(python, *args):
    subprocess.run([str(python), *args], cwd=ROOT, check=True)


def bootstrap():
    confirm(
        "Only use this on a computer you own or have explicit permission to mine on. "
        "Setup installs pinned Python dependencies locally. Mining consumes power and creates heat.",
        "PREPARE",
    )
    python = ENV / "Scripts" / "python.exe"
    if not python.is_file():
        run(sys.executable, "-m", "venv", str(ENV))
    run(
        python,
        "-m",
        "pip",
        "--disable-pip-version-check",
        "install",
        "--require-hashes",
        "--only-binary=:all:",
        "-r",
        str(ROOT / "setup/requirements.txt"),
    )
    run(python, "-m", "pip", "check")
    run(python, str(Path(__file__).resolve()), "--session")


def new_roster(device_id):
    # Never collect private keys or a recovery phrase. Keep the original template
    # unchanged and validate the new roster before saving it locally.
    from config.settings import Settings

    raw = json.loads((ROOT / "config.example.json").read_text(encoding="utf-8"))
    raw["wallet"] = input("Your PUBLIC XMR mainnet address: ").strip()
    raw["pool"]["host"] = "gulf.moneroocean.stream"
    worker = raw["workers"][0]
    worker["name"] = input("Unique worker name (letters, numbers, hyphens): ").strip()
    worker["device_id"] = device_id
    worker["profile"] = (
        input("ECO [default], BALANCED, PERFORMANCE, CUSTOM-80 or CUSTOM: " if GUIDED else "ECO, BALANCED, PERFORMANCE, CUSTOM-80 [default] or CUSTOM: ")
        .strip()
        .upper()
        or ("ECO" if GUIDED else "CUSTOM-80")
    )
    if worker["profile"] == "CUSTOM":
        worker["target_percent"] = int(input("Target percentage (1-100): "))
    worker["startup"] = "manual"
    print("Choose CPU temperature stop/resume limits appropriate to your hardware.")
    worker["temperature_c"] = {
        "stop": int(input("Stop temperature (degrees C) [75]: ") or "75"),
        "resume": int(input("Resume temperature (degrees C) [65]: ") or "65"),
    }
    return Settings.model_validate(raw)


def show(settings, worker):
    print("\nReview local mining settings")
    print("Public payout address:", settings.wallet)
    print("Pool:", f"{settings.pool.host}:{settings.pool.port}", "(TLS)")
    print("Worker:", worker.name)
    print("CPU profile:", worker.profile, "| Explicit threads:", worker.threads)
    print("Memory reserve (MiB):", worker.reserve_ram_mb)
    print("Thermal limits:", worker.temperature_c)
    print("Schedule:", worker.schedule or "While the visible session is running")
    print("Startup: manual | Stop: Ctrl+C | No remote management")


def enforce_policy(worker):
    if worker.startup != "manual":
        raise ValueError(
            "This CLI only supports manual, foreground operation. Review the existing roster."
        )
    if worker.temperature_c is None:
        raise ValueError("Configure CPU temperature monitoring before using this CLI.")


def session():
    from config.settings import load
    from miner import install, windows

    if Path(sys.executable).resolve() != (ENV / "Scripts/python.exe").resolve():
        raise ValueError("Launch the CLI normally to prepare its worker environment.")
    windows.check_dependencies()
    run(sys.executable, "-m", "miner", "identify")
    base = Path(os.environ["LOCALAPPDATA"]) / "Project-XMR"
    local_id = windows.device(base)
    if CONFIG.exists():
        if not install.regular_path(CONFIG):
            raise ValueError("Refusing to read a redirected configuration file.")
        settings = load(CONFIG)
        worker = settings.assigned(local_id)
        enforce_policy(worker)
        show(settings, worker)
    else:
        settings = new_roster(local_id)
        worker = settings.assigned(local_id)
        enforce_policy(worker)
        show(settings, worker)
        confirm("Save this private, local configuration?", "SAVE")
        with CONFIG.open("x", encoding="utf-8") as stream:
            stream.write(settings.model_dump_json(indent=2) + "\n")
    if GUIDED:
        from thermal_setup import preflight
        preflight(windows.temperature, worker.temperature_c.stop, base / "sensors", confirm)
    # The existing worker performs compatibility, memory and sensor checks.
    run(sys.executable, "-m", "miner", "check")
    folder = base / "worker"
    if folder.exists():
        if not install.regular_path(folder):
            raise ValueError("Refusing to use a redirected worker directory.")
        install.verify(folder, worker)
        print("Existing worker verified; no reinstall.")
    else:
        print("Review the release at", install.URL, "SHA256", install.SHA256)
        run(sys.executable, "-m", "miner", "install")
    install.verify(folder, worker)
    # Re-check the private configuration after installation before displaying it.
    current = load(CONFIG)
    if current != settings:
        raise ValueError("Configuration changed. Review it by restarting the CLI.")
    show(current, current.assigned(local_id))
    print(
        "Mining uses electricity. Keep the visible terminal open and press Ctrl+C to stop."
    )
    if load(CONFIG) != current:
        raise ValueError("Configuration changed. Mining was not started.")
    if GUIDED:
        print("Set the live dashboard password in the new console. Open http://127.0.0.1:8787")
        subprocess.Popen([sys._base_executable, str(ROOT / "dashboard_cli.py"), "--mode", "live"],
                         cwd=ROOT, creationflags=subprocess.CREATE_NEW_CONSOLE)
    run(sys.executable, "-m", "miner", "run")


def main():
    parser = argparse.ArgumentParser(
        description="Interactive, visible local XMR worker installer"
    )
    parser.add_argument("--check", action="store_true", help="Check prerequisites only")
    parser.add_argument("--session", action="store_true", help=argparse.SUPPRESS)
    args = parser.parse_args()
    try:
        check_host()
        if args.check:
            print("Host prerequisites passed. No miner downloaded or started.")
        elif args.session:
            session()
        else:
            bootstrap()
        return 0
    except (
        ValueError,
        OSError,
        RuntimeError,
        ImportError,
        KeyError,
        subprocess.CalledProcessError,
        EOFError,
    ) as exc:
        print(f"Worker setup stopped: {exc}", file=sys.stderr)
        return 1
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
