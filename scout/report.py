"""Telegram-style research report generation (Markdown)."""
from __future__ import annotations

from datetime import datetime, timezone


def build_report(ranked: list[dict], source: str, top: int = 5) -> str:
    now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
    lines = [f"🔭 *LongTail Scout — Solana long-tail report*",
             f"_{now} · data: CoinGecko/GeckoTerminal ({source})_", ""]
    for i, t in enumerate(ranked[:top], 1):
        lines.append(f"*{i}. {t['name']}* — {t['score']}/100 {t['verdict']}")
        lines.append(f"FDV ${t['fdv_usd']:,.0f} · Liq ${t['reserve_usd']:,.0f} · "
                     f"Vol24h ${t['volume_h24_usd']:,.0f} · {t['price_change_h24']:+.1f}% 24h")
        for f in t["factors"]:
            lines.append(f"  • {f['name']} {f['points']}/{f['max']} — {f['reason']}")
        for flag in t["risk_flags"]:
            lines.append(f"  ⚠️ {flag}")
        lines.append(f"  mint: `{t['mint']}`")
        lines.append("")
    lines.append("_Rule-based, explainable scoring — not financial advice. "
                 "Data by CoinGecko._")
    return "\n".join(lines)
