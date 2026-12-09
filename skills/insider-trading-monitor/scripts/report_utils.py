#!/usr/bin/env python3
"""
Standard output format shared by Claude Trading Skills scripts.

Every script writes two files to --output-dir:
  <prefix>_<YYYY-MM-DD_HHMMSS>.json   machine-readable, standard envelope
  <prefix>_<YYYY-MM-DD_HHMMSS>.md     human-readable report

JSON envelope:
{
  "skill": "relative-strength-momentum-scanner",
  "script": "screen_momentum_stocks.py",
  "generated_at": "2026-12-09T15:00:00Z",
  "parameters": {...},
  "summary": {...},
  "results": [...],
  "warnings": [...],
  "disclaimer": "..."
}
"""

from __future__ import annotations

import json
import math
from collections.abc import Iterable
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

DISCLAIMER = (
    "For research and educational purposes only. Not investment advice. "
    "Data may be delayed or incomplete; verify before trading."
)

SPARK_CHARS = "▁▂▃▄▅▆▇█"


def _clean(obj: Any) -> Any:
    """Make values JSON-safe (NaN/inf -> None, round floats)."""
    if isinstance(obj, float):
        if math.isnan(obj) or math.isinf(obj):
            return None
        return round(obj, 4)
    if isinstance(obj, dict):
        return {k: _clean(v) for k, v in obj.items()}
    if isinstance(obj, (list, tuple)):
        return [_clean(v) for v in obj]
    return obj


def envelope(
    skill: str,
    script: str,
    parameters: dict,
    results: Any,
    summary: dict | None = None,
    warnings: list[str] | None = None,
) -> dict:
    return {
        "skill": skill,
        "script": script,
        "generated_at": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        "parameters": parameters,
        "summary": summary or {},
        "results": results,
        "warnings": warnings or [],
        "disclaimer": DISCLAIMER,
    }


def save_report(data: dict, markdown: str, output_dir: str, prefix: str) -> tuple[Path, Path]:
    out = Path(output_dir)
    out.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now().strftime("%Y-%m-%d_%H%M%S")
    jpath = out / f"{prefix}_{stamp}.json"
    mpath = out / f"{prefix}_{stamp}.md"
    jpath.write_text(json.dumps(_clean(data), indent=2, ensure_ascii=False))
    mpath.write_text(markdown + f"\n\n---\n*{DISCLAIMER}*\n")
    return jpath, mpath


def md_table(headers: list[str], rows: Iterable[Iterable[Any]]) -> str:
    def fmt(v: Any) -> str:
        if v is None:
            return "–"
        if isinstance(v, float):
            if math.isnan(v):
                return "–"
            return f"{v:,.2f}"
        return str(v)

    lines = ["| " + " | ".join(headers) + " |", "|" + "|".join("---" for _ in headers) + "|"]
    for r in rows:
        lines.append("| " + " | ".join(fmt(v) for v in r) + " |")
    return "\n".join(lines)


def sparkline(values: list[float], width: int = 24) -> str:
    vals = [v for v in values if v is not None and not (isinstance(v, float) and math.isnan(v))]
    if not vals:
        return ""
    if len(vals) > width:
        step = len(vals) / width
        vals = [vals[int(i * step)] for i in range(width)]
    lo, hi = min(vals), max(vals)
    if hi == lo:
        return SPARK_CHARS[3] * len(vals)
    return "".join(SPARK_CHARS[int((v - lo) / (hi - lo) * (len(SPARK_CHARS) - 1))] for v in vals)


def pct(v: float | None, digits: int = 1) -> str:
    return "–" if v is None else f"{v:+.{digits}f}%"
