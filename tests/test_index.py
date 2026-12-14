from pathlib import Path

from analyst.pipeline import Mission


def test_query_truck_events(tmp_path: Path) -> None:
    m = Mission(tmp_path / "t.db").run()
    rows = m.index.events_for_object("f150")
    assert len(rows) >= 4
    times = {r["ts"][11:16] for r in rows}
    assert "12:00" in times
    assert "16:40" in times


def test_query_by_time_window(tmp_path: Path) -> None:
    m = Mission(tmp_path / "t.db").run()
    night = m.index.search(ts_from="2026-12-12T22:00:00")
    assert night
    assert all(r["ts"] >= "2026-12-12T22:00:00" for r in night)


def test_query_by_location(tmp_path: Path) -> None:
    m = Mission(tmp_path / "t.db").run()
    gate = m.index.search(location="main_gate")
    assert len(gate) >= 5


def test_fts_hoodie(tmp_path: Path) -> None:
    m = Mission(tmp_path / "t.db").run()
    rows = m.index.search(query="hoodie")
    assert rows
    assert all("hoodie" in r["caption"].lower() for r in rows)
