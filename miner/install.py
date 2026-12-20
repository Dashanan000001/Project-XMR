"""Install only the pinned, official Windows console executable."""

import hashlib
import json
import re
import shutil
import stat
import tempfile
import urllib.request
import zipfile
from pathlib import Path

from miner.windows import require_windows

VERSION = "6.27.0"
URL = f"https://github.com/xmrig/xmrig/releases/download/v{VERSION}/xmrig-{VERSION}-windows-x64.zip"
SHA256 = "9511d0a00da3e7474e81bd7fb12ad58a8c95853cbd51fdc198fd2a05b6b74f34"
LIMIT = 40 * 1024 * 1024
MANAGED = {"xmrig.exe", "install.json", "config.json", "hardware.json"}


def digest(path):
    with path.open("rb") as source:
        return hashlib.file_digest(source, "sha256").hexdigest()


class SecureRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        if not newurl.lower().startswith("https://"):
            raise ValueError("Refusing non-HTTPS release redirect.")
        return super().redirect_request(req, fp, code, msg, headers, newurl)


def download(target):
    require_windows()
    print(f"Downloading {URL}")
    opener = urllib.request.build_opener(SecureRedirect())
    with opener.open(URL, timeout=45) as response, target.open("xb") as out:
        if not response.url.startswith("https://"):
            raise ValueError("expected an HTTPS release download")
        for chunk in iter(lambda: response.read(128 * 1024), b""):
            if out.tell() + len(chunk) > LIMIT:
                raise ValueError("release archive exceeds size limit")
            out.write(chunk)


def unpack(archive, destination):
    with archive.open("rb") as handle:
        if hashlib.file_digest(handle, "sha256").hexdigest() != SHA256:
            raise ValueError("XMRig SHA-256 mismatch. Installation stopped.")
        handle.seek(0)
        extract_executable(handle, destination)


def extract_executable(handle, destination):
    with zipfile.ZipFile(handle) as release:
        files = [
            f for f in release.infolist() if f.filename.split("/")[-1] == "xmrig.exe"
        ]
        if len(files) != 1 or not 0 < files[0].file_size <= LIMIT:
            raise ValueError("unexpected XMRig release layout")
        with release.open(files[0]) as source, destination.open("xb") as out:
            shutil.copyfileobj(source, out)


def save(path, data):
    temp = path.with_suffix(".new")
    with temp.open("x", encoding="utf-8") as out:
        json.dump(data, out, indent=2)
        out.write("\n")
    temp.replace(path)


def install(directory: Path, config, hardware, worker):
    if directory.exists():
        raise FileExistsError(
            "Existing installation or directory. Inspect Status first."
        )
    with tempfile.TemporaryDirectory(dir=directory.parent) as stage:
        archive = Path(stage) / "xmrig.zip"
        download(archive)
        payload = Path(stage) / "worker"
        payload.mkdir()
        exe = payload / "xmrig.exe"
        unpack(archive, exe)
        save(
            payload / "install.json",
            {
                "product": "PROJECT XMR",
                "version": VERSION,
                "sha256": digest(exe),
                "name": worker.name,
                "device_id": worker.device_id,
            },
        )
        save(payload / "config.json", config)
        save(payload / "hardware.json", hardware)
        payload.rename(directory)
    print(
        f"Verified XMRig {VERSION} installed at {directory}. Review config.json before Run."
    )


def regular_path(path):
    attributes = getattr(path.lstat(), "st_file_attributes", 0)
    return not path.is_symlink() and not attributes & stat.FILE_ATTRIBUTE_REPARSE_POINT


def manifest(directory):
    if directory.exists() and not regular_path(directory):
        raise ValueError("Refusing to manage a redirected installation folder.")
    path = directory / "install.json"
    if not path.is_file() or not regular_path(path):
        raise ValueError(
            "No managed installation. Inspect the worker folder and run Install."
        )
    data = json.loads(path.read_text(encoding="utf-8"))
    fields = {
        "sha256": r"[0-9a-f]{64}",
        "device_id": r"[0-9a-f]{32}",
        "name": r"[A-Za-z0-9][A-Za-z0-9-]{0,31}",
        "version": r"[0-9]+[.][0-9]+[.][0-9]+",
    }
    if (
        not isinstance(data, dict)
        or data.get("product") != "PROJECT XMR"
        or not all(
            isinstance(data.get(key), str) and re.fullmatch(pattern, data[key])
            for key, pattern in fields.items()
        )
    ):
        raise ValueError("Unrecognized folder. No changes made.")
    return data


def check_contents(directory):
    if any(
        p.name not in MANAGED or not p.is_file() or not regular_path(p)
        for p in directory.iterdir()
    ):
        raise ValueError(
            "Unexpected files in worker folder. Inspect and move them before continuing."
        )


def verify(directory, worker, expected_config=None):
    info = manifest(directory)
    check_contents(directory)
    if expected_config is not None:
        current = (directory / "config.json").read_text(encoding="utf-8")
        if current != json.dumps(expected_config, indent=2) + "\n":
            raise ValueError(
                "Generated configuration changed. Inspect it and run the worker again."
            )
    exe = directory / "xmrig.exe"
    if info.get("name") != worker.name or info.get("device_id") != worker.device_id:
        raise ValueError(
            "Installed identity differs. Review the roster before reinstalling."
        )
    if (
        info.get("version") != VERSION
        or not exe.is_file()
        or not regular_path(exe)
        or digest(exe) != info.get("sha256")
    ):
        raise ValueError(
            "Installed XMRig is missing, modified or outdated. Inspect and reinstall."
        )
    return exe


def remove(directory):
    manifest(directory)
    check_contents(directory)
    for name in ["xmrig.exe", "hardware.json", "config.json", "install.json"]:
        (directory / name).unlink(missing_ok=True)
    directory.rmdir()
