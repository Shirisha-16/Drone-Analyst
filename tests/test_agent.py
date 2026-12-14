from pathlib import Path

from analyst.agent import answer
from analyst.pipeline import Mission


def _idx(tmp_path: Path):
    m = Mission(tmp_path / "t.db").run()
    return m.index, m.summary


def test_ask_objects(tmp_path: Path) -> None:
    index, summary = _idx(tmp_path)
    out = answer("What objects were in the video?", index, summary)
    assert "Ford" in out["answer"] or "person" in out["answer"].lower()
    assert out["tool"] == "list_objects"


def test_ask_truck_events(tmp_path: Path) -> None:
    index, summary = _idx(tmp_path)
    out = answer("show all truck events", index, summary)
    assert "12:00" in out["answer"]
    assert "16:40" in out["answer"]
    assert out["answer"].count("12:00") == 1


def test_ask_midnight(tmp_path: Path) -> None:
    index, summary = _idx(tmp_path)
    out = answer("What happened at midnight?", index, summary)
    assert "loiter" in out["answer"].lower()


def test_ask_summary(tmp_path: Path) -> None:
    index, summary = _idx(tmp_path)
    out = answer("Summarize the patrol", index, summary)
    assert "frames" in out["answer"].lower()
