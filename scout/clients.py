"""Data clients: CoinGecko / GeckoTerminal + Solana RPC.

CoinGecko is the core data source:
- GeckoTerminal (CoinGecko's DEX aggregator) trending/new Solana pools,
  pool OHLCV-style stats, token info — free API, optional key.
- CoinGecko REST trending search + Solana-ecosystem markets when a
  COINGECKO_API_KEY is provided (Analyst/demo keys supported).

Every fetch falls back to bundled sample data so the demo always runs.
"""
from __future__ import annotations

import json
import os
import urllib.request
from pathlib import Path

GT_BASE = "https://api.geckoterminal.com/api/v2"
CG_BASE = "https://api.coingecko.com/api/v3"
SOLANA_RPC = os.environ.get("SOLANA_RPC_URL", "https://api.mainnet-beta.solana.com")
SAMPLE = Path(__file__).resolve().parent.parent / "data" / "sample_pools.json"


def _get_json(url: str, headers: dict | None = None, timeout: float = 12.0):
    req = urllib.request.Request(url, headers={"Accept": "application/json",
                                                "User-Agent": "longtail-scout/1.0",
                                                **(headers or {})})
    with urllib.request.urlopen(req, timeout=timeout) as resp:
        return json.loads(resp.read().decode())


def _cg_headers() -> dict:
    key = os.environ.get("COINGECKO_API_KEY", "").strip()
    return {"x-cg-demo-api-key": key} if key else {}


def fetch_solana_pools(kind: str = "trending", pages: int = 2) -> tuple[list[dict], str]:
    """Return (pools, source). kind: 'trending' | 'new'."""
    endpoint = "trending_pools" if kind == "trending" else "new_pools"
    pools: list[dict] = []
    try:
        for page in range(1, pages + 1):
            data = _get_json(f"{GT_BASE}/networks/solana/{endpoint}?page={page}")
            pools.extend(data.get("data", []))
        if pools:
            return pools, "geckoterminal-live"
    except Exception:
        pass
    sample = json.loads(SAMPLE.read_text())
    return sample["data"], "bundled-sample"


def fetch_coingecko_trending() -> list[dict]:
    """CoinGecko trending search (needs key on most tiers; [] without)."""
    if not os.environ.get("COINGECKO_API_KEY"):
        return []
    try:
        data = _get_json(f"{CG_BASE}/search/trending", _cg_headers())
        return [c["item"] for c in data.get("coins", [])]
    except Exception:
        return []


def solana_rpc(method: str, params: list) -> dict | None:
    body = json.dumps({"jsonrpc": "2.0", "id": 1, "method": method,
                       "params": params}).encode()
    req = urllib.request.Request(SOLANA_RPC, data=body,
                                 headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=12) as resp:
            return json.loads(resp.read().decode()).get("result")
    except Exception:
        return None


def verify_mint(mint: str) -> dict:
    """On-chain verification of a Solana mint via public RPC."""
    info = solana_rpc("getAccountInfo", [mint, {"encoding": "jsonParsed"}])
    supply = solana_rpc("getTokenSupply", [mint])
    slot = solana_rpc("getSlot", [])
    exists = bool(info and info.get("value"))
    parsed = {}
    if exists:
        parsed = (info["value"].get("data", {}).get("parsed", {})
                  .get("info", {}))
    return {
        "mint": mint,
        "exists_on_chain": exists,
        "owner_program": info["value"].get("owner") if exists else None,
        "decimals": parsed.get("decimals"),
        "mint_authority": parsed.get("mintAuthority"),
        "freeze_authority": parsed.get("freezeAuthority"),
        "supply_ui": ((supply or {}).get("value") or {}).get("uiAmountString"),
        "checked_at_slot": slot,
    }
