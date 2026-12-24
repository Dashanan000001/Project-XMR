import pytest

from backend.finance import Scenario
from config.copy import copy_config
from config.settings import Worker, load
from miner.control import check_thermal_policy
from worker_cli import confirm


@pytest.mark.parametrize(
    "profile,target,count", [("CUSTOM-80", None, 3), ("CUSTOM", 55, 2)]
)
def test_target(profile, target, count):
    w = Worker(name="CPU", device_id="a" * 32, profile=profile, target_percent=target)
    assert w.allocation(4) == count
    with pytest.raises(ValueError, match="temperature"):
        check_thermal_policy(w, count, 4)


@pytest.mark.parametrize("hours", [5, 10, 15, 20, 24])
def test_currency(hours):
    r = Scenario(
        computers=2,
        per_worker=500,
        hours=hours,
        price=10000,
        difficulty=3600000,
        reward=1,
        fee=0,
        watts=100,
        cost=0,
        currency="INR",
    ).calculate()
    assert r["periods"]["day"]["inr"] == 10000 * hours
    assert r["break_even"] == 50000


def test_copy(settings, tmp_path):
    original = tmp_path / "roster.json"
    original.write_text(settings.model_dump_json())
    backup = tmp_path / "copy.json"
    copy_config(original, backup)
    assert load(backup) == settings
    with pytest.raises(FileExistsError):
        copy_config(original, backup)
    with pytest.raises(ValueError):
        confirm("test", "INSTALL", lambda _: "no")
