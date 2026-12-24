"""Owner-operated Windows sensor preflight for the combined launcher."""
import hashlib
import io
import os
import tempfile
import time
import urllib.request
import zipfile
from pathlib import Path

URL = ("https://github.com/LibreHardwareMonitor/LibreHardwareMonitor/"
       "releases/download/v0.9.6/LibreHardwareMonitor.zip")
SHA256 = "086d9f1b5a99e643edc2cfaaac16051685b551e4c5ac0b32a57c58c0e529c001"


def unpack(data, base):
    if hashlib.sha256(data).hexdigest() != SHA256:
        raise ValueError("LibreHardwareMonitor archive failed SHA-256 verification.")
    base.mkdir(parents=True, exist_ok=True)
    folder = Path(tempfile.mkdtemp(prefix="LHM-", dir=base))
    with zipfile.ZipFile(io.BytesIO(data)) as archive:
        archive.extractall(folder)
    exe = folder / "LibreHardwareMonitor.exe"
    if not exe.is_file():
        raise ValueError("Unexpected monitor archive layout.")
    return exe


def preflight(read, stop, base, confirm):
    sample = read()
    if sample is None:
        confirm(f"No CPU sensor. Download {URL} and open the verified monitor "
                "with a Windows administrator prompt? Only the monitor needs elevation.", "SENSOR")
        with urllib.request.urlopen(URL, timeout=45) as response:
            exe = unpack(response.read(64 * 1024 * 1024), base)
        print("Keep LibreHardwareMonitor open:", exe)
        os.startfile(str(exe), "runas", cwd=str(exe.parent))
        for _ in range(30):
            time.sleep(2)
            sample = read()
            if sample is not None:
                break
    for _ in range(3):
        if sample is None or not 0 < sample < stop:
            raise ValueError("CPU sensor unavailable or too hot. Check WMI and cooling.")
        print(f"Hottest CPU sensor: {sample:.1f} C (stop at {stop} C)")
        if _ < 2:
            time.sleep(2)
            sample = read()
