"""Windows-only system calls. Imported libraries are resolved only on an actual worker."""

import ctypes
import math
import os
import platform
import secrets
import shutil
import socket
import sys
from contextlib import contextmanager
from pathlib import Path
from queue import Empty, Queue
from threading import Thread

from config.settings import Worker


def require_windows():
    if any(os.getenv(k) for k in ("CI", "GITHUB_ACTIONS", "CODEX_CLOUD")):
        raise RuntimeError("Worker operation is disabled in cloud development and CI.")
    if (
        sys.platform != "win32"
        or sys.maxsize <= 2**32
        or sys.getwindowsversion().major != 10
    ):
        raise RuntimeError("Worker requires Windows 10/11 x64 and 64-bit Python.")


def check_dependencies():
    import importlib.util

    for name in ("cpuinfo", "win32com", "win32job", "win32api"):
        if not importlib.util.find_spec(name):
            raise RuntimeError(f"Missing {name}. Run .\\setup\\Worker.ps1 Prepare.")


def device(base: Path, create=False):
    path = base / "device.id"
    if create and not path.exists():
        with path.open("x", encoding="ascii") as stream:
            stream.write(secrets.token_hex(16))
    if not path.is_file():
        raise ValueError("Run Identify on this PC before enrollment.")
    return path.read_text(encoding="ascii").strip()


@contextmanager
def exclusive(base):
    import msvcrt

    with (base / "operation.lock").open("a+b") as handle:
        handle.seek(0)
        try:
            msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1)
        except OSError as exc:
            raise RuntimeError(
                "Another worker command is active. Stop Run first."
            ) from exc
        try:
            yield
        finally:
            handle.seek(0)
            msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)


def available_mb():
    # MEMORYSTATUSEX starts with two DWORDs and seven DWORDLONGs.
    memory = (ctypes.c_uint64 * 8)()
    memory[0] = ctypes.sizeof(memory)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(memory)):
        raise ctypes.WinError()
    return memory[2] // 1048576


def cpu_usage():
    def sample():
        times = [ctypes.c_uint64() for _ in range(3)]
        if not ctypes.windll.kernel32.GetSystemTimes(*(ctypes.byref(t) for t in times)):
            raise ctypes.WinError()
        return times[0].value, times[1].value + times[2].value

    idle, total = sample()

    def report():
        nonlocal idle, total
        i, t = sample()
        value = (
            f"{100 * (1 - (i - idle) / (t - total)):.1f}%"
            if t > total
            else "warming up"
        )
        idle, total = i, t
        return value

    return report


def hardware():
    import cpuinfo
    import win32com.client

    service = win32com.client.GetObject(r"winmgmts:root\cimv2")
    cpus = list(
        service.ExecQuery(
            "SELECT Name,Manufacturer,NumberOfCores,NumberOfLogicalProcessors FROM Win32_Processor"
        )
    )
    return {
        "manufacturer": [cpu.Manufacturer for cpu in cpus],
        "total_mb": int(
            next(
                iter(
                    service.ExecQuery(
                        "SELECT TotalPhysicalMemory FROM Win32_ComputerSystem"
                    )
                )
            ).TotalPhysicalMemory
        )
        // 1048576,
        "storage_mb": shutil.disk_usage(os.environ["LOCALAPPDATA"]).free // 1048576,
        "admin": bool(ctypes.windll.shell32.IsUserAnAdmin()),
        "pool_tcp_443": connectivity(),
        "cpu_temperature_c": temperature(),
        "model": [cpu.Name.strip() for cpu in cpus],
        "physical": sum(cpu.NumberOfCores for cpu in cpus),
        "logical": sum(cpu.NumberOfLogicalProcessors for cpu in cpus),
        "available_mb": available_mb(),
        "os": platform.platform(),
        "architecture": platform.machine(),
        "flags": sorted(cpuinfo.get_cpu_info().get("flags", [])),
    }


def connectivity():
    try:
        with socket.create_connection(("gulf.moneroocean.stream", 443), timeout=5):
            return True
    except OSError:
        return False


def temperature(timeout=5):
    """A stalled COM query must not keep the active child running indefinitely."""
    result = Queue(maxsize=1)

    def read():
        import pythoncom

        pythoncom.CoInitialize()
        try:
            result.put(read_cpu_temperature())
        finally:
            pythoncom.CoUninitialize()

    Thread(target=read, daemon=True, name="CPU temperature check").start()
    try:
        return result.get(timeout=timeout)
    except Empty as exc:
        raise RuntimeError(
            "CPU sensor timed out. Check LibreHardwareMonitor before restarting."
        ) from exc


def read_cpu_temperature():
    import pywintypes
    import win32com.client

    try:
        service = win32com.client.GetObject(r"winmgmts:root\LibreHardwareMonitor")
        sensors = service.ExecQuery(
            "SELECT * FROM Sensor WHERE SensorType='Temperature'"
        )
        values = [
            float(sensor.Value)
            for sensor in sensors
            if "cpu" in str(sensor.Parent).lower()
        ]
        if any(not math.isfinite(t) or not 0 < t < 150 for t in values):
            return None
        return max(values, default=None)
    except (pywintypes.com_error, TypeError, ValueError):
        return None


def tie_to_console(pid):
    """Stop the child if the supervisor exits unexpectedly."""
    import win32api
    import win32con
    import win32job

    job = win32job.CreateJobObject(None, None)
    kind = win32job.JobObjectExtendedLimitInformation
    info = win32job.QueryInformationJobObject(job, kind)
    info["BasicLimitInformation"]["LimitFlags"] |= (
        win32job.JOB_OBJECT_LIMIT_KILL_ON_JOB_CLOSE
    )
    win32job.SetInformationJobObject(job, kind, info)
    process = win32api.OpenProcess(
        win32con.PROCESS_SET_QUOTA | win32con.PROCESS_TERMINATE, False, pid
    )
    win32job.AssignProcessToJobObject(job, process)
    return job


def allow_startup(worker: Worker):
    if worker.startup != "logon":
        raise ValueError(
            "Logon startup requires startup=logon in this worker's configuration."
        )


def shortcut(enable, root):
    import win32com.client
    from win32com.shell import shell, shellcon

    startup = Path(shell.SHGetFolderPath(0, shellcon.CSIDL_STARTUP, None, 0))
    script = win32com.client.Dispatch("WScript.Shell")
    manage_shortcut(enable, root, startup, script)


def manage_shortcut(enable, root, startup, script):
    path = startup / "PROJECT XMR - Visible Worker.lnk"
    args = "-m miner logon"
    label = "PROJECT XMR V1.0 - visible CPU mining at sign-in"
    if path.exists():
        link = script.CreateShortcut(str(path))
        if (
            link.Description != label
            or link.Arguments != args
            or Path(link.TargetPath) != Path(sys.executable)
            or Path(link.WorkingDirectory) != root
        ):
            raise ValueError(
                f"Unrecognized startup shortcut. Inspect it manually: {path}"
            )
        if not enable:
            path.unlink()
            print("Removed logon shortcut.")
            return
        raise FileExistsError(f"Startup already enabled: {path}")
    if enable:
        link = script.CreateShortcut(str(path))
        link.TargetPath = sys.executable
        link.Arguments = args
        link.WorkingDirectory = str(root)
        link.Description = label
        link.WindowStyle = 1
        link.Save()
        print(f"Visible logon shortcut: {path}")
    else:
        print("No startup shortcut is present.")
