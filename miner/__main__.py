"""Local owner commands only. No server imports this module."""

import json
import os
import sys
import zipfile
from pathlib import Path

from config.settings import load
from miner import control, install, windows

ROOT = Path(__file__).resolve().parents[1]


def execute(action, base):
    folder = base / "worker"
    if action == "identify":
        print("Local device ID:", windows.device(base, create=True))
        return
    if action == "status":
        print("Managed folder:", folder)
        if folder.exists():
            info = install.manifest(folder)
            print(f"Installed XMRig {info['version']} for {info['name']}")
        else:
            print("No installation.")
        return
    if action in {"disablestartup", "uninstall"}:
        windows.shortcut(False, ROOT)
        if action == "uninstall" and folder.exists():
            install.remove(folder)
            print(
                "Removed worker files. Local identity and your source configuration remain."
            )
        return
    settings = load(ROOT / "config" / "local.json")
    worker = settings.assigned(windows.device(base))
    if action in {"install", "run", "enablestartup"}:
        from worker_cli import confirm

        if action == "install":
            print(install.URL, install.SHA256)
            if folder.exists():
                install.verify(folder, worker)
                print("Already installed and verified.")
                return
        phrase = {"install": "INSTALL", "run": "START", "enablestartup": "LOGON"}[
            action
        ]
        confirm(
            f"Authorize {action} for {worker.name} on this owned PC? Logon authorization permits future visible starts.",
            phrase,
        )
    if action == "enablestartup":
        windows.allow_startup(worker)
        install.verify(folder, worker)
        windows.shortcut(True, ROOT)
        return
    if action not in {"check", "install", "run", "logon"}:
        raise ValueError("Unknown worker command.")
    if action == "logon":
        windows.allow_startup(worker)
    hardware = windows.hardware()
    print(json.dumps(hardware, indent=2))
    threads = control.preflight(hardware, worker)
    if hardware["storage_mb"] < 128:
        raise ValueError("Free at least 128 MiB on the worker drive")
    control.check_thermal_policy(worker, threads, hardware["logical"])
    if not worker.temperature_c:
        print("WARNING: software thermal protection unavailable.")
    if worker.temperature_c and hardware["cpu_temperature_c"] is None:
        raise ValueError(
            "Configured CPU sensor unavailable. Check LibreHardwareMonitor WMI."
        )
    print(
        f"{worker.name} | {threads} CPU threads | TLS {settings.pool.host}:{settings.pool.port}"
    )
    config = control.render(settings, worker, threads)
    if action == "check":
        print("Compatibility check passed. No mining performed.")
    elif action == "install":
        install.install(folder, config, hardware, worker)
    else:
        install.verify(folder, worker)
        install.save(folder / "config.json", config)
        install.save(folder / "hardware.json", hardware)
        return control.supervise(
            folder,
            worker,
            windows.available_mb,
            windows.temperature,
            windows.tie_to_console,
            config,
            windows.cpu_usage(),
        )


def main():
    windows.require_windows()
    windows.check_dependencies()
    action = sys.argv[1] if len(sys.argv) == 2 else ""
    base = Path(os.environ["LOCALAPPDATA"]) / "Project-XMR"
    base.mkdir(exist_ok=True)
    if not install.regular_path(base):
        raise ValueError("Refusing to use a redirected Project-XMR folder.")
    if action in {"status", "identify", "disablestartup"}:
        return execute(action, base)
    with windows.exclusive(base):
        return execute(action, base)


if __name__ == "__main__":
    try:
        sys.exit(main())
    except (
        EOFError,
        RuntimeError,
        OSError,
        ValueError,
        KeyError,
        ImportError,
        zipfile.BadZipFile,
    ) as exc:
        print(f"PROJECT XMR stopped: {exc}", file=sys.stderr)
        sys.exit(1)
