import importlib.util
import json
import zipfile
from unittest.mock import Mock, patch

import pytest
from conftest import synthetic_address
from pydantic import ValidationError

from config.settings import Schedule, Settings, Temperature, load, valid_address
from miner import control, install, windows


@pytest.mark.parametrize(
    "value",
    [
        "",
        "4" + "1" * 94,
        "z" * 95,
        "0" * 95,
        synthetic_address(53),
        synthetic_address()[:-1] + "0",
        "seed phrase",
    ],
)
def test_wallet_rejects_invalid(value):
    assert not valid_address(value)


def test_wallet_checksum_and_redaction(raw, tmp_path):
    assert valid_address(synthetic_address(42))
    raw["wallet"] = raw["wallet"][:-1] + ("2" if raw["wallet"][-1] == "1" else "1")
    path = tmp_path / "config.json"
    path.write_text(json.dumps(raw))
    with pytest.raises(ValueError, match="checksummed") as error:
        load(path)
    assert raw["wallet"] not in str(error.value)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("port", 80),
        ("port", "443"),
        ("port", 65536),
        ("host", "https://gulf.moneroocean.stream"),
        ("host", "evil.example"),
    ],
)
def test_pool(raw, key, value):
    raw["pool"][key] = value
    with pytest.raises(ValidationError):
        Settings.model_validate(raw)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("startup", "service"),
        ("profile", "turbo"),
        ("threads", 0),
        ("name", "=SUM()"),
        ("name", "global"),
        ("temperature_c", {"stop": 70, "resume": 69}),
        ("schedule", {"start": "23:10", "end": "23:10"}),
        ("unknown", True),
    ],
)
def test_reject_worker(raw, key, value):
    raw["workers"][0][key] = value
    with pytest.raises(ValidationError):
        Settings.model_validate(raw)


@pytest.mark.parametrize(
    ("name", "device_id"), [("xmr-pc-001", "b" * 32), ("XMR-PC-002", "a" * 32)]
)
def test_uniqueness(raw, name, device_id):
    raw["workers"].append({"name": name, "device_id": device_id})
    with pytest.raises(ValidationError, match="duplicate"):
        Settings.model_validate(raw)


def test_identity(settings, tmp_path):
    with pytest.raises(ValueError, match="Identify"):
        windows.device(tmp_path)
    current = windows.device(tmp_path, True)
    assert current == windows.device(tmp_path, True)
    assert settings.assigned("a" * 32).name == "XMR-PC-001"
    with pytest.raises(ValueError, match="not enrolled"):
        settings.assigned("b" * 32)


@pytest.mark.parametrize(
    ("profile", "threads"),
    [("ECO", 1), ("BALANCED", 2), ("PERFORMANCE", 3), ("MAXIMUM", 4)],
)
def test_hardware_and_render(profile, threads, settings):
    worker = settings.workers[0]
    worker.profile = profile
    hw = {
        "architecture": "AMD64",
        "flags": ["sse2", "aes"],
        "available_mb": 5000,
        "logical": 4,
    }
    assert control.preflight(hw, worker) == threads
    with pytest.raises(ValueError):
        control.preflight({**hw, "available_mb": 3100}, worker)
    with pytest.raises(ValueError):
        control.preflight({**hw, "architecture": "arm64"}, worker)
    worker.threads = 5
    with pytest.raises(ValueError):
        control.preflight(hw, worker)
    cfg = control.render(settings, worker, threads)
    assert (
        cfg["cpu"]["rx"] == [-1] * threads
        and not cfg["background"]
        and not cfg["http"]["enabled"]
    )
    assert cfg["pools"][0]["pass"] == worker.name and cfg["pools"][0]["tls"]
    assert not cfg["randomx"]["wrmsr"] and not cfg["cuda"]


def test_dependencies_and_opt_in(monkeypatch, settings):
    monkeypatch.setattr(importlib.util, "find_spec", lambda _: None)
    with pytest.raises(RuntimeError, match="Prepare"):
        windows.check_dependencies()
    w = settings.workers[0]
    with pytest.raises(ValueError, match="logon"):
        windows.allow_startup(w)
    w.startup = "logon"
    windows.allow_startup(w)


def test_limits(settings):
    w = settings.workers[0]
    w.schedule = Schedule(start="21:00", end="06:30")
    w.temperature_c = Temperature(stop=85, resume=72)
    limits = control.Limits(w)
    assert limits.reason("06:30", 5500, False, 60) == "outside local schedule"
    assert limits.reason("21:00", 5500, False, 60) is None
    assert limits.reason("03:00", 5500, True, 85) == "cooling down"
    assert limits.reason("03:00", 5500, False, 75) == "cooling down"
    assert limits.reason("03:00", 5500, False, 72) is None
    assert limits.reason("03:00", 5500, True, None) == "temperature sensor unavailable"
    assert limits.reason("03:00", 900, True, 60) == "low available RAM"


def synthetic_zip(path):
    with zipfile.ZipFile(path, "w") as z:
        z.writestr("miner/xmrig.exe", b"non executable test bytes")
        z.writestr("../ignore.bat", b"unwanted")
        z.writestr("driver.sys", b"ignore")


def test_install_verify_duplicate_and_remove(tmp_path, monkeypatch, settings):
    folder = tmp_path / "worker"
    w = settings.workers[0]
    monkeypatch.setattr(install, "download", synthetic_zip)
    with pytest.raises(ValueError, match="SHA-256"):
        install.install(folder, {}, {}, w)
    assert not folder.exists()

    def fake(path):
        synthetic_zip(path)
        monkeypatch.setattr(install, "SHA256", install.digest(path))

    monkeypatch.setattr(install, "download", fake)
    install.install(folder, {}, {}, w)
    assert {p.name for p in folder.iterdir()} == install.MANAGED
    assert not (tmp_path / "ignore.bat").exists()
    with pytest.raises(FileExistsError):
        install.install(folder, {}, {}, w)
    exe = install.verify(folder, w)
    exe.write_bytes(b"altered")
    with pytest.raises(ValueError, match="modified"):
        install.verify(folder, w)
    (folder / "mine.txt").touch()
    with pytest.raises(ValueError, match="Unexpected"):
        install.remove(folder)
    assert exe.exists()
    (folder / "mine.txt").unlink()
    install.remove(folder)
    assert not folder.exists()


def test_maintenance_interrupt_cleans_child(tmp_path, settings):
    child = Mock(pid=100)
    child.poll.return_value = None
    job = Mock()
    with (
        patch.object(control, "verify", return_value=tmp_path / "FAKE"),
        patch.object(control, "launch", return_value=child),
        patch.object(control.time, "sleep", side_effect=KeyboardInterrupt),
    ):
        assert (
            control.supervise(
                tmp_path, settings.workers[0], lambda: 5500, None, lambda pid: job, {}
            )
            == 0
        )
    child.terminate.assert_called_once()
    job.Close.assert_called_once()


def test_shortcut_ownership_and_visibility(tmp_path):
    from pathlib import Path

    script = Mock()
    link = script.CreateShortcut.return_value

    def save():
        Path(script.CreateShortcut.call_args.args[0]).touch()

    link.Save.side_effect = save
    windows.manage_shortcut(True, tmp_path, tmp_path, script)
    assert link.Arguments == "-m miner logon" and link.WindowStyle == 1
    assert link.WorkingDirectory == str(tmp_path)
    shortcut = next(tmp_path.glob("*.lnk"))
    with pytest.raises(FileExistsError):
        windows.manage_shortcut(True, tmp_path, tmp_path, script)
    original = link.Description
    link.Description = "other owner"
    with pytest.raises(ValueError, match="Unrecognized"):
        windows.manage_shortcut(False, tmp_path, tmp_path, script)
    assert shortcut.exists()
    link.Description = original
    windows.manage_shortcut(False, tmp_path, tmp_path, script)
    assert not shortcut.exists()


def test_removal_refuses_redirected_directory(tmp_path):
    safe = tmp_path / "unrelated"
    safe.mkdir()
    (safe / "install.json").write_text('{"product":"PROJECT XMR"}')
    link = tmp_path / "worker"
    try:
        link.symlink_to(safe, target_is_directory=True)
    except OSError:
        pytest.skip("symlinks unavailable")
    with pytest.raises(ValueError, match="redirected"):
        install.remove(link)
    assert (safe / "install.json").exists()


@pytest.mark.parametrize("guard", ["CI", "GITHUB_ACTIONS", "CODEX_CLOUD"])
def test_ci_blocks_real_side_effects(guard, monkeypatch, tmp_path):
    monkeypatch.setenv(guard, "true")
    with (
        patch("urllib.request.build_opener") as urlopen,
        patch("subprocess.Popen") as popen,
    ):
        with pytest.raises(RuntimeError, match="disabled"):
            install.download(tmp_path / "never-created")
        with pytest.raises(RuntimeError, match="disabled"):
            control.launch(tmp_path / "unused", tmp_path)
        urlopen.assert_not_called()
        popen.assert_not_called()
    assert not list(tmp_path.iterdir())


@pytest.mark.parametrize("value", [None, float("inf"), float("nan"), -1, 0, 150, "71"])
def test_sensor_failures_require_cool_reading(settings, value):
    worker = settings.workers[0]
    worker.temperature_c = Temperature(stop=84, resume=70)
    limits = control.Limits(worker)
    assert limits.reason("09:00", 5000, True, value) == "temperature sensor unavailable"
    assert limits.reason("09:00", 5000, False, 71) == "cooling down"
    assert limits.reason("09:00", 5000, False, 70) is None


def test_ram_hysteresis_and_schedule(settings):
    worker = settings.workers[0]
    worker.schedule = Schedule(start="08:00", end="18:00")
    limits = control.Limits(worker)
    assert limits.reason("07:59", 5000, False, None) == "outside local schedule"
    assert limits.reason("08:00", 4096, False, None) is None
    assert limits.reason("08:01", 1536, True, None) is None
    assert limits.reason("08:02", 1535, True, None) == "low available RAM"
    assert limits.reason("08:03", 4095, False, None) == "low available RAM"
    assert limits.reason("08:04", None, True, None) == "memory reading unavailable"
    assert limits.reason("18:00", 4096, True, None) == "outside local schedule"


def test_sensor_timeout_stops_visible_child(tmp_path, settings, monkeypatch):
    import sys
    import threading

    worker = settings.workers[0]
    worker.temperature_c = Temperature(stop=84, resume=70)
    child = Mock(pid=123)
    child.poll.return_value = None
    job = Mock()
    block = threading.Event()
    monkeypatch.setitem(sys.modules, "pythoncom", Mock())
    monkeypatch.setattr(windows, "read_cpu_temperature", lambda: block.wait(timeout=3))
    readings = iter([True, False])

    def thermometer():
        return 60 if next(readings) else windows.temperature(timeout=0.05)

    try:
        with (
            patch.object(control, "verify", return_value=tmp_path / "FAKE"),
            patch.object(control, "launch", return_value=child),
            patch.object(control.time, "sleep"),
            pytest.raises(RuntimeError, match="timed out"),
        ):
            control.supervise(
                tmp_path, worker, lambda: 6000, thermometer, lambda pid: job, {}
            )
    finally:
        block.set()
    child.terminate.assert_called_once()
    job.Close.assert_called_once()


def test_changed_config_or_extra_files_block_resume(tmp_path, settings, monkeypatch):
    folder = tmp_path / "worker"
    worker = settings.workers[0]

    def fake(path):
        synthetic_zip(path)
        monkeypatch.setattr(install, "SHA256", install.digest(path))

    monkeypatch.setattr(install, "download", fake)
    config = control.render(settings, worker, 1)
    install.install(folder, config, {}, worker)
    install.verify(folder, worker, config)
    install.save(folder / "config.json", {**config, "background": True})
    with pytest.raises(ValueError, match="configuration changed"):
        install.verify(folder, worker, config)
    install.save(folder / "config.json", config)
    (folder / "other.dll").touch()
    with pytest.raises(ValueError, match="Unexpected"):
        install.verify(folder, worker, config)


def test_refuse_weak_manifest_and_non_tls_redirect(tmp_path):
    marker = tmp_path / "install.json"
    marker.write_text('{"product":"PROJECT XMR"}')
    with pytest.raises(ValueError, match="Unrecognized"):
        install.remove(tmp_path)
    assert marker.exists()
    with pytest.raises(ValueError, match="non-HTTPS"):
        install.SecureRedirect().redirect_request(
            None, None, 302, "", {}, "http://example.invalid/file"
        )


def test_explicit_exit_does_not_restart_worker(settings, tmp_path):
    child = Mock(pid=42, returncode=1)
    child.poll.return_value = 1
    with (
        patch.object(control, "verify", return_value=tmp_path / "FAKE"),
        patch.object(control, "launch", return_value=child) as launch,
        patch.object(control.time, "sleep"),
    ):
        code = control.supervise(
            tmp_path, settings.workers[0], lambda: 6000, None, lambda pid: Mock(), {}
        )
    assert code == 1
    launch.assert_called_once()
    child.terminate.assert_not_called()
