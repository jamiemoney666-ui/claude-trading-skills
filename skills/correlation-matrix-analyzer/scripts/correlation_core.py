#!/usr/bin/env python3
"""
Portfolio correlation, risk-decomposition and diversification metrics (numpy).
"""

from __future__ import annotations

import math

import numpy as np


def align_returns(
    price_map: dict[str, list[dict]], lookback: int
) -> tuple[list[str], list[str], np.ndarray]:
    """Daily log returns on common dates. Returns (symbols, dates, R[T x N])."""
    common = None
    for bars in price_map.values():
        d = {b["date"] for b in bars}
        common = d if common is None else common & d
    dates = sorted(common or [])[-(lookback + 1) :]
    syms = list(price_map)
    closes = np.array(
        [[next_close for next_close in (_close_on(price_map[s], dates))] for s in syms]
    ).T
    rets = np.diff(np.log(closes), axis=0)
    return syms, dates[1:], rets


def _close_on(bars: list[dict], dates: list[str]) -> list[float]:
    m = {b["date"]: b["close"] for b in bars}
    return [m[d] for d in dates]


def spearman(R: np.ndarray) -> np.ndarray:
    ranks = np.argsort(np.argsort(R, axis=0), axis=0).astype(float)
    return np.corrcoef(ranks, rowvar=False)


def avg_pairwise(C: np.ndarray, w: np.ndarray | None = None) -> float:
    n = C.shape[0]
    if n < 2:
        return float("nan")
    iu = np.triu_indices(n, 1)
    if w is None:
        return float(C[iu].mean())
    ww = np.outer(w, w)[iu]
    return float((C[iu] * ww).sum() / ww.sum())


def risk_decomposition(R: np.ndarray, w: np.ndarray, periods: int = 252) -> dict:
    cov = np.cov(R, rowvar=False) * periods
    vols = np.sqrt(np.diag(cov))
    var_p = float(w @ cov @ w)
    vol_p = math.sqrt(var_p)
    mrc = cov @ w
    rc = w * mrc / var_p  # fraction of variance, sums to 1
    dr = float(w @ vols / vol_p)  # diversification ratio
    # PCA on correlation for "effective number of independent factors"
    C = np.corrcoef(R, rowvar=False)
    lam = np.clip(np.linalg.eigvalsh(C), 0, None)
    enb_eig = float(lam.sum() ** 2 / (lam**2).sum())
    # Effective number of bets: participation ratio of the eigenvalues of the
    # weight-scaled covariance D·Σ·D (D = diag(w)). Equals N for N independent,
    # equally-risky, equally-weighted assets; 1 when everything is one bet.
    # (More stable than entropy on raw principal components, whose eigenvectors are
    # arbitrary when eigenvalues are close.)
    D = np.diag(w)
    lam_w = np.clip(np.linalg.eigvalsh(D @ cov @ D), 0, None)
    enb_weighted = float(lam_w.sum() ** 2 / (lam_w**2).sum())
    return {
        "portfolio_vol": vol_p,
        "asset_vols": vols,
        "risk_contrib": rc,
        "diversification_ratio": dr,
        "enb_eigen": enb_eig,
        "enb_weighted": enb_weighted,
        "enb_naive": float(1 / (w**2).sum()),
        "first_pc_share": float(lam.max() / lam.sum()),
    }


def cluster(C: np.ndarray, threshold: float = 0.7) -> list[list[int]]:
    """Average-linkage agglomerative clustering; merge while average correlation >= threshold."""
    groups = [[i] for i in range(C.shape[0])]
    while len(groups) > 1:
        best, pair = -2.0, None
        for a in range(len(groups)):
            for b in range(a + 1, len(groups)):
                avg = float(np.mean([C[i, j] for i in groups[a] for j in groups[b]]))
                if avg > best:
                    best, pair = avg, (a, b)
        if best < threshold:
            break
        a, b = pair
        groups[a] = groups[a] + groups[b]
        del groups[b]
    return sorted(groups, key=len, reverse=True)


def diversification_score(avg_corr: float, enb: float, n: int, dr: float) -> tuple[int, str]:
    clip = lambda x: max(0.0, min(1.0, x))  # noqa: E731
    s1 = 40 * clip(1 - avg_corr / 0.8)
    s2 = 30 * clip((enb - 1) / (min(n, 10) - 1)) if n > 1 else 0
    s3 = 30 * clip((dr - 1) / 0.6)
    score = round(s1 + s2 + s3)
    grade = (
        "A"
        if score >= 80
        else "B"
        if score >= 65
        else "C"
        if score >= 50
        else "D"
        if score >= 35
        else "F"
    )
    return score, grade


def beta(r: np.ndarray, m: np.ndarray) -> float:
    v = float(np.var(m, ddof=1))
    return float(np.cov(r, m)[0, 1] / v) if v else float("nan")


def analyze(
    syms: list[str],
    R: np.ndarray,
    weights: np.ndarray,
    method: str = "pearson",
    recent: int = 63,
    cluster_threshold: float = 0.7,
    pair_threshold: float = 0.8,
    concentration_pct: float = 30.0,
) -> dict:
    w = weights / weights.sum()
    C = spearman(R) if method == "spearman" else np.corrcoef(R, rowvar=False)
    n = len(syms)
    rd = risk_decomposition(R, w)
    avg_c = avg_pairwise(C)
    wavg_c = avg_pairwise(C, w)
    recent_avg = (
        avg_pairwise(np.corrcoef(R[-recent:], rowvar=False)) if R.shape[0] > recent + 10 else None
    )

    pairs = []
    for i in range(n):
        for j in range(i + 1, n):
            if C[i, j] >= pair_threshold:
                pairs.append({"a": syms[i], "b": syms[j], "corr": float(C[i, j])})
    pairs.sort(key=lambda p: -p["corr"])

    groups = cluster(C, cluster_threshold)
    clusters = []
    for g in groups:
        if len(g) < 2:
            continue
        clusters.append(
            {
                "members": [syms[i] for i in g],
                "weight_pct": float(w[g].sum() * 100),
                "risk_contrib_pct": float(rd["risk_contrib"][g].sum() * 100),
                "avg_internal_corr": float(np.mean([C[i, j] for i in g for j in g if i < j])),
            }
        )
    warnings = []
    for c in clusters:
        if c["weight_pct"] >= concentration_pct or c["risk_contrib_pct"] >= concentration_pct + 10:
            warnings.append(
                f"Hidden concentration: {', '.join(c['members'])} move together "
                f"(avg ρ {c['avg_internal_corr']:.2f}) = {c['weight_pct']:.0f}% of capital, "
                f"{c['risk_contrib_pct']:.0f}% of risk"
            )
    positions = []
    for i, s in enumerate(syms):
        rcp = float(rd["risk_contrib"][i] * 100)
        wp = float(w[i] * 100)
        positions.append(
            {
                "symbol": s,
                "weight_pct": wp,
                "ann_vol_pct": float(rd["asset_vols"][i] * 100),
                "risk_contrib_pct": rcp,
                "risk_to_weight": rcp / wp if wp else None,
                "avg_corr_to_others": float((C[i].sum() - 1) / (n - 1)) if n > 1 else None,
            }
        )
        if wp and rcp / wp >= 1.5 and rcp >= 10:
            warnings.append(f"{s}: {wp:.0f}% of capital but {rcp:.0f}% of portfolio risk")
    if recent_avg is not None and recent_avg - avg_c >= 0.15:
        warnings.append(
            f"Correlations rising: last {recent} days avg ρ {recent_avg:.2f} vs {avg_c:.2f} full period"
        )
    if rd["first_pc_share"] >= 0.6:
        warnings.append(
            f"One factor explains {rd['first_pc_share'] * 100:.0f}% of co-movement — portfolio behaves like a single bet"
        )

    score, grade = diversification_score(wavg_c, rd["enb_weighted"], n, rd["diversification_ratio"])
    return {
        "symbols": syms,
        "n": n,
        "observations": int(R.shape[0]),
        "method": method,
        "correlation_matrix": C.round(4).tolist(),
        "avg_pairwise_corr": avg_c,
        "weighted_avg_pairwise_corr": wavg_c,
        "recent_avg_corr": recent_avg,
        "portfolio_vol_pct": rd["portfolio_vol"] * 100,
        "diversification_ratio": rd["diversification_ratio"],
        "effective_bets": rd["enb_weighted"],
        "effective_factors_eigen": rd["enb_eigen"],
        "effective_positions_naive": rd["enb_naive"],
        "first_pc_share": rd["first_pc_share"],
        "high_corr_pairs": pairs,
        "clusters": clusters,
        "positions": positions,
        "diversification_score": score,
        "grade": grade,
        "warnings": warnings,
    }
