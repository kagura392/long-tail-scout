# 🔭 LongTail Scout

**An explainable AI research agent for Solana's long tail.**

Thousands of Solana tokens launch every week. The hard part isn't finding
them — it's telling a real, tradeable long-tail opportunity from a rug,
a wash-traded ghost pool, or a parabolic top. LongTail Scout ingests live
CoinGecko DEX data, scores every pool with a transparent rule-based
engine, verifies mints on-chain via Solana RPC, and explains — factor by
factor — exactly why each token ranked where it did.

No black-box LLM verdicts. Every point is auditable.

![demo](docs/demo.png)

## What it does

1. **Discovers** trending and brand-new Solana DEX pools from
   CoinGecko's GeckoTerminal API (40 pools per scan).
2. **Scores 0–100** across five named factors:
   | Factor | Max | Signal |
   |---|---|---|
   | Liquidity depth | 25 | Pool reserve (log scale) — can you exit? |
   | Volume conviction | 25 | 24h volume ÷ liquidity turnover |
   | Momentum quality | 20 | Steady climb beats parabolic spike |
   | Trader breadth | 15 | Unique buyers + buy/sell balance |
   | Long-tail fit | 15 | FDV sweet spot: undiscovered but real |
3. **Flags risks** explicitly: thin liquidity, micro FDV, few unique
   buyers, parabolic moves, sharp 1h dumps, brand-new pools.
4. **Verifies on-chain**: one click checks the mint on Solana mainnet —
   supply, decimals, and whether mint/freeze authorities are revoked.
5. **Connects your wallet**: Phantom connect + sign-message session proof
   (no transaction, no funds move).
6. **Reports**: generates a Telegram-ready Markdown research report.

## How CoinGecko API is used

CoinGecko data is the core of the product, not an add-on:

- **GeckoTerminal API** (`api.geckoterminal.com/api/v2`, CoinGecko's DEX
  aggregator): `GET /networks/solana/trending_pools` and
  `GET /networks/solana/new_pools` supply every pool the agent scores —
  price, FDV, reserve/liquidity, 24h volume, price-change windows
  (1h/6h/24h), transaction and unique-trader counts, pool creation time.
  All five scoring factors are computed from these fields.
- **CoinGecko REST API** (`api.coingecko.com/api/v3`): with a
  `COINGECKO_API_KEY` set, `GET /search/trending` adds CoinGecko's
  trending-search signal (`/api/trending` endpoint).
- Attribution: "Data by CoinGecko" is shown in the UI footer and in
  every generated report, per CoinGecko attribution guidelines.
- Resilience: if the API is unreachable, the agent falls back to a
  bundled snapshot of real GeckoTerminal data so the demo never breaks.

## Solana integration

- **On-chain mint verification** via Solana mainnet JSON-RPC
  (`getAccountInfo`, `getTokenSupply`, `getSlot`).
- **Phantom wallet connect + `signMessage`** for session ownership proof.

## Run it

Zero dependencies — Python 3.10+ standard library only.

```bash
git clone <repo>
cd long-tail-agent
cp .env.example .env        # optional: add COINGECKO_API_KEY
python3 app.py              # → http://localhost:8000
```

Run tests:

```bash
python3 -m unittest discover -s tests -v
```

## Project layout

```
app.py              demo web server (stdlib http.server)
scout/clients.py    CoinGecko/GeckoTerminal + Solana RPC clients
scout/scoring.py    explainable scoring engine
scout/report.py     Telegram-style report builder
static/index.html   web UI (factor bars, wallet connect, verify)
data/               bundled real-data snapshot for offline demo
tests/              unit tests
```

## Roadmap

- CoinGecko Analyst key: category momentum + on-chain token info enrichment
- Holder-concentration check via Solana RPC `getTokenLargestAccounts`
- Scheduled Telegram delivery of the daily report
- Watchlist persistence per connected wallet

## Disclaimer

Research tool only. Scores are heuristic signals, not financial advice.
Long-tail tokens are extremely risky; always do your own research.

*Data by [CoinGecko](https://www.coingecko.com). Built for the Superteam
Long Tail Hackathon — AI Agents track.*
