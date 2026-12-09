"""--heatmap degrades cleanly when the optional matplotlib dependency is absent."""

import sys

import analyze_correlations


def test_heatmap_without_matplotlib(monkeypatch, tmp_path):
    monkeypatch.setitem(sys.modules, "matplotlib", None)
    res = {
        "correlation_matrix": [[1.0, 0.2], [0.2, 1.0]],
        "symbols": ["A", "B"],
        "method": "pearson",
        "observations": 100,
    }
    assert analyze_correlations.heatmap(res, str(tmp_path)) is None
    assert not list(tmp_path.iterdir())
