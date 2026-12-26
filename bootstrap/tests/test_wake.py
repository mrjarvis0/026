"""The Windows task that wakes the laptop for big news keeps its own times fresh. Nothing here talks to Windows."""
import json
from datetime import datetime, timedelta, timezone

import pytest

from agents.A006_Macro_Econ_Intelligence import agenda
from bootstrap import wake

NOW = datetime(2026, 12, 26, 9, tzinfo=timezone.utc)


def release(key, at, moves=True):
    return {"id": key, "group": key.split(":")[0], "title": key.split(":")[0].upper(), "at": at.isoformat(), "moves": {"crypto": 2.0} if moves else {}}


def events(jobs_day=8):
    d = lambda month, day, h=13, m=30: datetime(2027, month, day, h, m, tzinfo=timezone.utc)  # noqa: E731
    return [release("jobs:a", d(1, jobs_day)), release("gdp:b", d(1, 28)), release("pce:b", d(1, 28)), release("in_cpi:c", d(1, 12), moves=False),
            release("minutes:d", d(1, 20)), release("cpi:far", d(4, 13)), release("cpi:past", NOW - timedelta(days=16)), release("ppi:now", NOW + timedelta(minutes=5))]


class Windows:
    def __init__(self, error=None):
        self.asked, self.error = [], error

    def __call__(self, starts):
        self.asked.append(starts)
        if self.error:
            raise self.error


@pytest.fixture
def path(tmp_path):
    return tmp_path / "wake.json"


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def test_the_times_are_the_big_releases_of_60_days_nine_minutes_before():
    t = wake.times(events(), NOW)
    assert [(x["ids"], x["start"]) for x in t] == [(["jobs:a"], "2027-01-08T13:21:00+00:00"), (["gdp:b", "pce:b"], "2027-01-28T13:21:00+00:00")]
    assert t[1]["titles"] == ["GDP", "PCE"] and wake.BEFORE * 60 < agenda.LEAD, "the run must still be early enough to wait for the release"


def test_without_the_task_nothing_is_done(path):
    w = Windows()
    assert wake.renew(events(), NOW, path, w) is None and w.asked == [] and not path.exists(), "never installed, or removed by the operator: it does not come back by itself"


def test_every_seven_days_the_task_gets_new_times(path):
    w = Windows()
    wake.record(events(), NOW, path)
    assert wake.renew(events(), NOW + timedelta(days=6, hours=23), path, w) is None and w.asked == []
    assert "renewed" in wake.renew(events() + [release("jobs:new", datetime(2027, 2, 20, 13, 30, tzinfo=timezone.utc))], NOW + timedelta(days=7), path, w)
    assert w.asked == [["2027-01-08T13:21:00+00:00", "2027-01-28T13:21:00+00:00", "2027-02-20T13:21:00+00:00"]]
    assert read(path)["renewed_at"] == (NOW + timedelta(days=7)).isoformat() and read(path)["times"][-1]["ids"] == ["jobs:new"]


def test_a_date_that_moves_is_not_left_waiting_for_the_week_to_end(path):
    w = Windows()
    wake.record(events(), NOW, path)
    assert "renewed" in wake.renew(events(jobs_day=6), NOW + timedelta(hours=1), path, w) and w.asked[0][0] == "2027-01-06T13:21:00+00:00"


def test_a_failure_is_written_down_keeps_the_old_times_and_is_tried_again(path):
    wake.record(events(), NOW, path)
    later, bad = NOW + timedelta(days=8), Windows(OSError("access denied"))
    assert "access denied" in wake.renew(events(), later, path, bad)
    assert read(path)["renewed_at"] == NOW.isoformat() and "access denied" in read(path)["error"] and len(read(path)["times"]) == 2
    assert wake.renew(events(), later + timedelta(minutes=10), path, bad) is None and len(bad.asked) == 1, "not every ten minutes"
    good = Windows()
    assert "renewed" in wake.renew(events(), later + timedelta(hours=2), path, good) and read(path)["error"] is None


def test_an_empty_calendar_never_empties_the_task(path):
    w = Windows()
    wake.record(events(), NOW, path)
    assert "no release" in wake.renew([], NOW + timedelta(days=8), path, w) and w.asked == [] and len(read(path)["times"]) == 2


def test_a_torn_record_counts_as_due_not_as_removed(path):
    path.write_text('{"schema": 1, "tim', encoding="utf-8")
    w = Windows()
    assert "renewed" in wake.renew(events(), NOW, path, w) and len(read(path)["times"]) == 2


def test_only_plain_times_reach_the_command_line():
    text = wake.command(["2027-01-08T13:21:00+00:00"])
    assert "Set-ScheduledTask" in text and wake.NAME in text and "'20" in text
    with pytest.raises(ValueError):
        wake.command(["2027-01-08'; Remove-Item x; '"])
