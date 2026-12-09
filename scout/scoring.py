"""Explainable rule-based scoring for long-tail Solana pools.

Score 0-100 from five named factors. Every factor returns its points
AND a human-readable reason, so a user (or judge) can audit exactly
why a token ranked where it did. Risk flags subtract and are listed.
"""
from __future__ import annotations

import math
from datetime import datetime, timezone


def _f(v, default=0.0) -> float:
    try:
        return float(v)
    except (TypeError, ValueError):
        return default


def normalize_pool(raw: dict) -> dict:
    a = raw.get("attributes", {})
    rel = raw.get("relationships", {})
    base_id = (rel.get("base_token", {}).get("data", {}) or {}).get("id", "")
    mint = base_id.split("_", 1)[1] if "_" in base_id else base_id
    tx = a.get("transactions", {}).get("h24", {})
    return {
        "name": a.get("name", "?"),
        "pool_address": a.get("address", ""),
        "mint": mint,
        "price_usd": _f(a.get("base_token_price_usd")),
        "fdv_usd": _f(a.get("fdv_usd")),
        "market_cap_usd": _f(a.get("market_cap_usd")),
        "reserve_usd": _f(a.get("reserve_in_usd")),
        "volume_h24_usd": _f(a.get("volume_usd", {}).get("h24")),
        "price_change_h1": _f(a.get("price_change_percentage", {}).get("h1")),
        "price_change_h6": _f(a.get("price_change_percentage", {}).get("h6")),
        "price_change_h24": _f(a.get("price_change_percentage", {}).get("h24")),
        "buys_h24": int(tx.get("buys", 0) or 0),
        "sells_h24": int(tx.get("sells", 0) or 0),
        "buyers_h24": int(tx.get("buyers", 0) or 0),
        "sellers_h24": int(tx.get("sellers", 0) or 0),
        "pool_created_at": a.get("pool_created_at"),
    }


def _age_hours(created: str | None) -> float | None:
    if not created:
        return None
    try:
        dt = datetime.fromisoformat(created.replace("Z", "+00:00"))
        return max(0.0, (datetime.now(timezone.utc) - dt).total_seconds() / 3600)
    except ValueError:
        return None


def score_pool(p: dict) -> dict:
    factors, flags = [], []

    # 1. Liquidity depth (0-25): log scale, $1k→0, $1M→25
    liq = p["reserve_usd"]
    pts = 25 * min(1.0, max(0.0, (math.log10(max(liq, 1)) - 3) / 3))
    factors.append(("Liquidity depth", round(pts, 1), 25,
                    f"${liq:,.0f} reserve in pool"))
    if liq < 5_000:
        flags.append("Very thin liquidity (<$5k) — exit risk")

    # 2. Volume conviction (0-25): 24h volume / liquidity turnover
    turn = p["volume_h24_usd"] / liq if liq else 0
    pts = 25 * min(1.0, turn / 2.0)
    factors.append(("Volume conviction", round(pts, 1), 25,
                    f"${p['volume_h24_usd']:,.0f} 24h volume = {turn:.2f}× liquidity"))

    # 3. Momentum quality (0-20): steady > parabolic. Peak at +20..80% 24h.
    ch = p["price_change_h24"]
    if ch <= 0:
        pts = max(0.0, 8 + ch / 10)
    elif ch <= 80:
        pts = 8 + 12 * (ch / 80)
    else:
        pts = max(4.0, 20 - (ch - 80) / 25)
    factors.append(("Momentum quality", round(pts, 1), 20,
                    f"{ch:+.1f}% 24h, {p['price_change_h1']:+.1f}% 1h"))
    if ch > 300:
        flags.append("Parabolic move (>+300% 24h) — chase risk")
    if p["price_change_h1"] < -25:
        flags.append("Sharp 1h drop (<-25%) — possible dump")

    # 4. Trader breadth (0-15): unique buyers, buy/sell balance
    buyers = p["buyers_h24"]
    pts = 10 * min(1.0, math.log10(max(buyers, 1)) / 3)
    total_tx = p["buys_h24"] + p["sells_h24"]
    buy_ratio = p["buys_h24"] / total_tx if total_tx else 0.5
    pts += 5 * buy_ratio
    factors.append(("Trader breadth", round(pts, 1), 15,
                    f"{buyers} unique buyers, {buy_ratio:.0%} buys"))
    if buyers and buyers < 20:
        flags.append("Few unique buyers (<20) — concentration risk")

    # 5. Long-tail fit (0-15): the sweet spot this agent hunts —
    #    small enough to be undiscovered, big enough to be real.
    fdv = p["fdv_usd"] or p["market_cap_usd"]
    if 50_000 <= fdv <= 5_000_000:
        pts = 15.0
    elif fdv < 50_000:
        pts = 15 * max(0.0, fdv / 50_000)
        flags.append("Micro FDV (<$50k) — rug/manipulation risk")
    else:
        pts = max(0.0, 15 - math.log10(fdv / 5_000_000) * 10)
    age = _age_hours(p["pool_created_at"])
    age_txt = f", pool age {age:.0f}h" if age is not None else ""
    factors.append(("Long-tail fit", round(pts, 1), 15,
                    f"FDV ${fdv:,.0f}{age_txt}"))
    if age is not None and age < 2:
        flags.append("Brand-new pool (<2h) — unproven")

    total = sum(f[1] for f in factors) - 4 * len(flags)
    total = round(max(0.0, min(100.0, total)), 1)
    verdict = ("🟢 Research-worthy" if total >= 65 else
               "🟡 Watchlist" if total >= 45 else "🔴 Skip")
    return {"score": total, "verdict": verdict,
            "factors": [{"name": n, "points": pts, "max": mx, "reason": r}
                        for n, pts, mx, r in factors],
            "risk_flags": flags}


def rank_pools(raw_pools: list[dict], top: int = 20) -> list[dict]:
    ranked = []
    for raw in raw_pools:
        p = normalize_pool(raw)
        if not p["mint"]:
            continue
        ranked.append({**p, **score_pool(p)})
    ranked.sort(key=lambda x: x["score"], reverse=True)
    return ranked[:top]
