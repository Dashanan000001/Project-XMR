import io
from unittest.mock import Mock
import pytest
import thermal_setup as sensor


@pytest.mark.parametrize("values", [[75], [50, None], [50, 60, 81], [float("nan")]])
def test_block_unsafe_samples(values, monkeypatch, tmp_path):
    monkeypatch.setattr(sensor.time, "sleep", lambda delay: None)
    with pytest.raises(ValueError):
        sensor.preflight(Mock(side_effect=values), 75, tmp_path, None)


def test_reject_archive(tmp_path):
    with pytest.raises(ValueError, match="SHA-256"):
        sensor.unpack(b"bad", tmp_path)
    assert not list(tmp_path.iterdir())


def test_simulated_sensor_setup(monkeypatch, tmp_path):
    monkeypatch.setattr(sensor.time, "sleep", lambda delay: None)
    monkeypatch.setattr(sensor.urllib.request, "urlopen", lambda *a, **kw: io.BytesIO(b"fake"))
    monkeypatch.setattr(sensor, "unpack", lambda data, base: base / "fake.exe")
    launch = Mock()
    monkeypatch.setattr(sensor.os, "startfile", launch, raising=False)
    consent = Mock()
    sensor.preflight(Mock(side_effect=[None, None, 45, 47, 50]), 75, tmp_path, consent)
    consent.assert_called_once()
    launch.assert_called_once()
