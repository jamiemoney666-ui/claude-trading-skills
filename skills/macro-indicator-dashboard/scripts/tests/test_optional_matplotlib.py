"""--charts degrades cleanly when the optional matplotlib dependency is absent."""

import sys

import generate_dashboard


def test_make_charts_without_matplotlib(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "matplotlib", None)
    data = {"UNRATE": [("2026-01-01", 4.0), ("2026-02-01", 4.1)]}
    assert generate_dashboard.make_charts(data, ["UNRATE"], tmp_path) == []
    assert not list(tmp_path.iterdir())
