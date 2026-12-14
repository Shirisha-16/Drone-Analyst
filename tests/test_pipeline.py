from pathlib import Path

from analyst.pipeline import Mission


def mission(tmp_path: Path) -> Mission:
    return Mission(tmp_path / "t.db").run()


def test_truck_logged_at_garage_noon(tmp_path: Path) -> None:
    m = mission(tmp_path)
    logs = m.index.logs()
    assert any("Blue Ford F150 spotted at garage, 12:00" in line for line in logs)


def test_f150_entered_twice(tmp_path: Path) -> None:
    m = mission(tmp_path)
    f150 = next(t for t in m.tracker.tracks.values() if "F150" in t.label)
    assert f150.visit_count == 2
    assert "main_gate" in f150.locations
    assert "garage" in f150.locations


def test_midnight_loitering_alert(tmp_path: Path) -> None:
    m = mission(tmp_path)
    hits = [a for a in m.alerts if a.rule == "loitering_gate"]
    assert hits
    assert any("00:01" in a.message and "main gate" in a.message.lower() for a in hits)
    assert hits[0].severity == "critical"


def test_after_hours_vehicle(tmp_path: Path) -> None:
    m = mission(tmp_path)
    assert any(a.rule == "after_hours_vehicle" for a in m.alerts)


def test_unattended_backpack(tmp_path: Path) -> None:
    m = mission(tmp_path)
    assert any(a.rule == "unattended_object" and "backpack" in a.message.lower() for a in m.alerts)


def test_summary_mentions_repeat_and_loiter(tmp_path: Path) -> None:
    m = mission(tmp_path)
    assert m.summary
    s = m.summary.sentence.lower()
    assert "f150" in s or "ford" in s
    assert "midnight" in s
    assert m.summary.frame_count == 16
