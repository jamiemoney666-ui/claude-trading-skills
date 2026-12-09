#!/usr/bin/env python3
"""
Pure analysis of Form 4 insider transactions (FMP insider-trading rows).

Row fields used: symbol, transactionDate, filingDate, reportingName, reportingCik,
typeOfOwner, transactionType (e.g. "P-Purchase", "S-Sale"), securitiesTransacted,
price, securitiesOwned, acquisitionOrDisposition, url.
"""

from __future__ import annotations

from datetime import date, timedelta

# Form 4 transaction codes (first letter of transactionType)
CODES = {
    "P": "Open-market purchase",
    "S": "Open-market sale",
    "A": "Grant/award",
    "M": "Option exercise (exempt)",
    "X": "Option exercise (in-the-money)",
    "C": "Conversion",
    "F": "Tax withholding",
    "G": "Gift",
    "D": "Disposition to issuer",
    "J": "Other",
    "W": "Will/inheritance",
    "I": "Discretionary (plan)",
    "K": "Equity swap",
}
SIGNAL_CODES = {"P", "S"}  # only open-market trades are informative


def role_weight(owner: str) -> tuple[float, str]:
    o = (owner or "").lower()
    if any(k in o for k in ("chief executive", "ceo", "president", "chairman", "chair")):
        return 3.0, "CEO/Chair/President"
    if any(k in o for k in ("chief financial", "cfo")):
        return 3.0, "CFO"
    if "officer" in o or "chief" in o or "evp" in o or "svp" in o:
        return 2.0, "Officer"
    if "director" in o:
        return 1.5, "Director"
    if "10 percent" in o or "10%" in o or "owner" in o:
        return 1.0, "10% Owner"
    return 1.0, "Other"


def normalize(row: dict) -> dict | None:
    tt = (row.get("transactionType") or "").strip()
    code = tt[:1].upper() if tt else ""
    try:
        shares = float(row.get("securitiesTransacted") or 0)
        price = float(row.get("price") or 0)
        owned = float(row.get("securitiesOwned") or 0)
        tdate = str(row.get("transactionDate") or row.get("filingDate"))[:10]
        date.fromisoformat(tdate)
    except (TypeError, ValueError):
        return None
    w, role = role_weight(row.get("typeOfOwner", ""))
    before = owned - shares if code == "P" else owned + shares if code == "S" else None
    return {
        "date": tdate,
        "filing_date": str(row.get("filingDate") or "")[:10],
        "insider": row.get("reportingName") or "?",
        "cik": row.get("reportingCik") or row.get("reportingName"),
        "role": role,
        "role_weight": w,
        "owner_type": row.get("typeOfOwner"),
        "code": code,
        "type": CODES.get(code, tt),
        "shares": shares,
        "price": price,
        "value": shares * price,
        "owned_after": owned,
        "pct_of_holdings": (shares / before * 100) if before and before > 0 else None,
        "url": row.get("url"),
    }


def find_clusters(trades: list[dict], code: str, window_days: int, min_insiders: int) -> list[dict]:
    """Groups of >= min_insiders distinct insiders trading `code` within window_days."""
    tx = sorted((t for t in trades if t["code"] == code), key=lambda t: t["date"])
    clusters, i = [], 0
    while i < len(tx):
        start = date.fromisoformat(tx[i]["date"])
        group = [
            t
            for t in tx[i:]
            if date.fromisoformat(t["date"]) <= start + timedelta(days=window_days)
        ]
        names = {t["cik"] for t in group}
        if len(names) >= min_insiders:
            clusters.append(
                {
                    "type": "BUY" if code == "P" else "SELL",
                    "start": group[0]["date"],
                    "end": group[-1]["date"],
                    "insiders": sorted({t["insider"] for t in group}),
                    "roles": sorted({t["role"] for t in group}),
                    "n_insiders": len(names),
                    "n_trades": len(group),
                    "total_value": sum(t["value"] for t in group),
                    "role_score": sum(
                        max(t["role_weight"] for t in group if t["cik"] == c) for c in names
                    ),
                }
            )
            i += len(group)
        else:
            i += 1
    return clusters


def analyze(
    trades_raw: list[dict],
    days: int = 180,
    window_days: int = 30,
    min_insiders: int = 3,
    today: date | None = None,
) -> dict:
    today = today or date.today()
    cutoff = (today - timedelta(days=days)).isoformat()
    trades = [t for t in (normalize(r) for r in trades_raw) if t and t["date"] >= cutoff]
    opens = [t for t in trades if t["code"] in SIGNAL_CODES]
    buys = [t for t in opens if t["code"] == "P"]
    sells = [t for t in opens if t["code"] == "S"]
    buy_val = sum(t["value"] for t in buys)
    sell_val = sum(t["value"] for t in sells)
    buyers = {t["cik"] for t in buys}
    sellers = {t["cik"] for t in sells}
    buy_clusters = find_clusters(trades, "P", window_days, min_insiders)
    sell_clusters = find_clusters(trades, "S", window_days, min_insiders)
    csuite_buys = [t for t in buys if t["role_weight"] >= 3]
    big_conviction = [
        t for t in buys if (t["pct_of_holdings"] or 0) >= 20 and t["value"] >= 100_000
    ]
    recent_cut = (today - timedelta(days=30)).isoformat()

    # signal score: -100..+100
    score = 0.0
    score += min(40, 12 * len(buy_clusters) + 4 * len(buyers))
    score += min(20, 10 * len(csuite_buys))
    score += min(15, 5 * len(big_conviction))
    score += 10 if any(t["date"] >= recent_cut for t in buys) else 0
    score += min(15, buy_val / 1e6 * 3)
    score -= min(30, 10 * len(sell_clusters))
    score -= min(15, sell_val / 1e7 * 3) if len(sellers) >= 3 else 0
    score -= 10 if buy_val and sell_val > 2 * buy_val and len(sellers) >= 2 else 0
    score = max(-100, min(100, score))

    if buy_clusters and score >= 50:
        signal = "STRONG_BUY_CLUSTER"
    elif buys and score >= 25:
        signal = "BULLISH"
    elif sell_clusters and not buys:
        signal = "SELL_CLUSTER"
    elif sells and not buys:
        signal = "ROUTINE_SELLING" if len(sellers) < 3 else "BROAD_SELLING"
    else:
        signal = "NEUTRAL"

    return {
        "period_days": days,
        "n_transactions": len(trades),
        "n_open_market_buys": len(buys),
        "n_open_market_sells": len(sells),
        "distinct_buyers": len(buyers),
        "distinct_sellers": len(sellers),
        "buy_value": buy_val,
        "sell_value": sell_val,
        "net_value": buy_val - sell_val,
        "buy_clusters": buy_clusters,
        "sell_clusters": sell_clusters,
        "csuite_buys": len(csuite_buys),
        "high_conviction_buys": len(big_conviction),
        "non_market_transactions": sum(1 for t in trades if t["code"] not in SIGNAL_CODES),
        "signal_score": round(score),
        "signal": signal,
        "notable_trades": sorted(opens, key=lambda t: (t["code"] != "P", -t["value"]))[:15],
    }
