"""Local operation policy. No HTTP listener, GPU, driver, MSR changes or remote controls."""

import math
import subprocess
import time
from datetime import datetime

from miner.install import verify
from miner.windows import require_windows

DATASET_MB = 2560


def check_thermal_policy(worker, threads, logical):
    if (
        threads * 2 > logical or (worker.threads is None and worker.percent > 50)
    ) and not worker.temperature_c:
        raise ValueError("Above 50% requires configured CPU temperature monitoring")


def preflight(hardware, worker):
    if (
        hardware["architecture"].upper() not in {"AMD64", "X86_64"}
        or "sse2" not in hardware["flags"]
    ):
        raise ValueError("Requires a 64-bit Intel or AMD processor with SSE2")
    if hardware["available_mb"] < DATASET_MB + worker.reserve_ram_mb:
        raise ValueError(
            f"Need {DATASET_MB + worker.reserve_ram_mb} MiB of available memory"
        )
    if "aes" not in hardware["flags"]:
        print("Warning: hardware AES not detected. RandomX performance may be low.")
    return worker.allocation(hardware["logical"])


def render(settings, worker, threads):
    return {
        "autosave": False,
        "background": False,
        "title": True,
        "watch": False,
        "http": {"enabled": False},
        "donate-level": 1,
        "print-time": 60,
        "randomx": {
            "mode": "fast",
            "rdmsr": False,
            "wrmsr": False,
            "numa": False,
            "init": threads,
        },
        "cpu": {
            "enabled": True,
            "huge-pages": False,
            "priority": 1,
            "yield": True,
            "rx": [-1] * threads,
        },
        "opencl": False,
        "cuda": False,
        "retries": 5,
        "retry-pause": 15,
        "pools": [
            {
                "url": f"{settings.pool.host}:{settings.pool.port}",
                "algo": "rx/0",
                "coin": "monero",
                "user": settings.wallet,
                "pass": worker.name,
                "rig-id": worker.name,
                "tls": True,
                "keepalive": True,
                "enabled": True,
            }
        ],
    }


class Limits:
    def __init__(self, worker):
        self.worker = worker
        self.cooling = False

    def reason(self, local_time, available_mb, running, temperature):
        w = self.worker
        if w.temperature_c:
            if (
                type(temperature) not in (int, float)
                or not math.isfinite(temperature)
                or not 0 < temperature < 150
            ):
                self.cooling = True
                return "temperature sensor unavailable"
            self.cooling = (
                temperature > w.temperature_c.resume
                if self.cooling
                else temperature >= w.temperature_c.stop
            )
            if self.cooling:
                return "cooling down"
        if w.schedule and not w.schedule.includes(local_time):
            return "outside local schedule"
        if type(available_mb) is not int or available_mb < 0:
            return "memory reading unavailable"
        if available_mb < w.reserve_ram_mb + (0 if running else DATASET_MB):
            return "low available RAM"
        return None


def stop(child):
    if child is not None and child.poll() is None:
        child.terminate()
        child.wait(timeout=15)


def launch(exe, directory):
    require_windows()
    return subprocess.Popen(
        [str(exe), "--config", str(directory / "config.json")], cwd=directory
    )


def supervise(directory, worker, memory, thermometer, attach, config, usage=None):
    limits = Limits(worker)
    child = None
    job = None
    previous = ""
    print(
        f"{worker.name} · visible RandomX console. Press Ctrl+C to stop this supervisor and miner."
    )
    try:
        while True:
            if child is not None and child.poll() is not None:
                print(f"XMRig exited ({child.returncode}). Supervisor stopping.")
                return child.returncode
            free = memory()
            temp = thermometer() if worker.temperature_c else None
            if usage:
                print(
                    f"System CPU {usage()} | free RAM {free} MiB | CPU temperature {temp if temp is not None else 'unavailable'}"
                )
            reason = limits.reason(
                datetime.now().strftime("%H:%M"),
                free,
                child is not None,
                temp,
            )
            if reason:
                if reason != previous:
                    print(f"Paused: {reason}")
                stop(child)
                child = None
                if job is not None:
                    job.Close()
                    job = None
            elif child is None:
                exe = verify(directory, worker, config)
                print(f"Starting {exe}, configuration at {directory / 'config.json'}")
                child = launch(exe, directory)
                job = attach(child.pid)
            previous = reason
            time.sleep(10)
    except KeyboardInterrupt:
        print("Stopping PROJECT XMR.")
        return 0
    finally:
        try:
            stop(child)
        finally:
            if job is not None:
                job.Close()
