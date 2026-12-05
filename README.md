<div align="center">

# Solana Sector Compass

**Where is money rotating on Solana, and is the move real?**

Daily sector rotation, momentum, breadth, narrative and concentration signals for Solana-only tokens, built on Coingecko API.

[**Live demo**](https://alqaqitark-eng.github.io/sector-compass/) · [Today's Markdown report](docs/data/report.md) · [Snapshot JSON](docs/data/latest.json) · [Demo video](https://alqaqitark-eng.github.io/sector-compass/media/sector-compass-demo.mp4)

[![ci](https://github.com/alqaqitark-eng/sector-compass/actions/workflows/ci.yml/badge.svg)](https://github.com/alqaqitark-eng/sector-compass/actions/workflows/ci.yml)
[![daily snapshot](https://github.com/alqaqitark-eng/sector-compass/actions/workflows/daily.yml/badge.svg)](https://github.com/alqaqitark-eng/sector-compass/actions/workflows/daily.yml)
![python](https://img.shields.io/badge/python-3.9%2B%20stdlib%20only-3776ab)
![license](https://img.shields.io/badge/license-MIT-green)

<img src="screenshots/hero.gif" alt="Sector Compass walkthrough" width="900">

</div>

Built for **Long Tail** (Coingecko API x Superteam), track **Analytics, Data & Media**. New project, all code written from 1 Dec 2026.

## Judge it in 60 seconds
1. Open the [live demo](https://alqaqitark-eng.github.io/sector-compass/). The badge top-right shows how fresh the snapshot is.
2. Read **Today's read**: five sentences, each filled from a number on the page, each with a one-line *why it matters*.
3. Look at the **Signal board**: six sectors × five signals (rotation, momentum, breadth, narrative, concentration), +1/0/−1, summed into a score. Hover a header for the rule.
4. The **Relative rotation** chart shows which sectors lead, weaken, lag or improve against the Solana benchmark, with 30-day tails.
5. Run it yourself: `make test` (offline, 18 tests) and `make build && make serve` (works without a key).

## The problem
Sector dashboards show one number per sector: market cap and a percentage change. That hides the three things people actually need before they act on a "sector is pumping" headline:
- **Is it rotation or just the market?** Everything falls together in a sell-off; what matters is who *loses less* and is gaining share.
- **Is the turn starting or ending?** Returns tell you what happened. Momentum of relative strength tells you what is changing.
- **Is it a sector or one token?** Many Solana "sectors" are one or two tokens. A sector number driven by one token is a token number with a sector label.

## The solution
| Signal | What it measures | Why it matters | Rule (+1 / −1) |
|---|---|---|---|
| **Rotation** | 30-day change in a sector's share of the benchmark, from real daily market caps | Removes the market-wide move | ≥ +0.5 pts / ≤ −0.5 pts |
| **Momentum** | Relative-rotation quadrant: RS ratio vs its 20-day mean, and its 5-day change | Catches turns early (Improving → Leading) | Leading or Improving / Lagging |
| **Breadth** | % of constituents above their 20-day average price | Broad moves last longer than one-token moves | ≥ 60% / ≤ 30% |
| **Narrative** | Solana sector 24h vs the same Coingecko category on all chains, plus `/search/trending` hits | Separates a Solana-specific story from a global narrative | ≥ +1 pt or trending / ≤ −1 pt |
| **Concentration** | Effective number of tokens = 1 / Herfindahl index | Flags sectors that are really one token | ≥ 4 / ≤ 2 |

The note generator (`compass/report.py`) writes the daily read from these fields only; nothing is free text, so nothing can be invented.

## Architecture
```mermaid
flowchart LR
  subgraph CG[Coingecko API]
    L["/coins/list?include_platform=true"]
    M["/coins/markets?category=…"]
    C["/coins/categories"]
    T["/search/trending"]
    H["/coins/{id}/market_chart"]
  end
  subgraph PY[compass · Python stdlib]
    CL[client.py<br/>disk cache · pacing · retry/backoff]
    B[build.py<br/>scope rules · universe · sectors]
    MX[metrics.py<br/>pure functions, unit-tested]
    R[report.py<br/>note + Markdown]
  end
  subgraph OUT[docs/data · GitHub Pages]
    J[latest.json]
    N[note.json]
    MD[report.md]
    HI[history.json]
  end
  CG --> CL --> B --> MX --> R
  B --> J
  R --> N & MD
  B --> HI
  J & N --> UI[docs/ static app<br/>SVG charts · wallet check]
  RPC[(Solana JSON-RPC<br/>getTokenAccountsByOwner)] --> UI
  GA[GitHub Actions<br/>daily cron] -. runs .-> B
```

- **Static first.** The site is plain HTML/CSS/JS in `docs/` with no build step; GitHub Pages serves it. `docs/data` is refreshed daily by `scripts/refresh.sh` on an always-on host and by a GitHub Actions job (used when a key is set; on the keyless API shared runners are often rate-limited, so the job stops after a 20-minute budget and keeps the last good snapshot rather than publishing partial data). The page shows the snapshot age, so a stale read is never shown as fresh.
- **Failure-safe.** Outputs are written atomically. If a required source fails the previous snapshot stays live; optional sources (categories, trending, single charts) degrade to `n/a` and are listed in `sources` on the page.
- **Polite to the API.** Responses are cached on disk (6 h), calls are paced (0.25 s with a key, 6 s without), and 429/5xx are retried with exponential backoff.

## How Coingecko API is used
| Endpoint | Purpose |
|---|---|
| `GET /coins/list?include_platform=true` | Solana mint for every coin; the Solana-only filter (Solana is the only listed platform). |
| `GET /coins/markets?category=solana-ecosystem&price_change_percentage=24h,7d,30d` | Universe: price, market cap, volume, 24h/7d/30d change. |
| `GET /coins/markets?category=<sector>` | Sector membership: `artificial-intelligence`, `ai-agents`, `ai-applications`, `depin`, `payment-solutions`, `gaming`, `on-chain-gaming`, `infrastructure`, `oracle`, `privacy`, `socialfi`, `decentralized-social-media-desoc`. |
| `GET /coins/markets?category=<excluded>` and `stablecoins` | Tokens removed by the scope rules. |
| `GET /coins/{id}/market_chart?days=120&interval=daily` | Daily market caps and prices of each sector's top constituents: chain-linked sector indices, share history, relative rotation, breadth. |
| `GET /coins/categories` | All-chain category 24h change for the narrative comparison. |
| `GET /search/trending` | Attention signal: tracked tokens currently trending. |

Coingecko attribution ("Data provided by CoinGecko") is in the page footer and in every report. Works with the public API, a Demo key or a Pro/Analyst key (`COINGECKO_PLAN=pro`).

## How Solana is used
- **Solana-native universe.** A token qualifies only if Coingecko lists a Solana mint and no other platform. Every token links to Solscan by mint.
- **Wallet check.** Paste an address or connect a wallet (`window.solana.connect()`, Phantom-compatible). The page calls Solana JSON-RPC `getTokenAccountsByOwner` for SPL Token and Token-2022, matches mints to the snapshot and shows the wallet's sector mix, priced with Coingecko data. Read-only: no signature, no transaction, no backend. A custom RPC URL can be set because the public endpoint rate-limits browsers.

## Scope: what is left out on purpose
Before any number is computed, the pipeline removes tokens in Coingecko categories for interest/yield and lending, liquid staking, tokenized stocks, funds, treasuries and credit, wagering and prediction markets, leveraged derivatives, insurance, meme tokens and meme launchpads (`EXCLUDED` and `EXCLUDED_IDS` in `compass/config.py`). A second name screen (`EXCLUDED_PATTERNS`) catches receipts Coingecko has not categorised yet: staked and restaked SOL, perp-LP and lending receipts, yield-strategy tokens, prize-savings, and bridged or wrapped copies of other chains' assets, which are not Solana projects. SOL, wrapped SOL and stablecoins are not sectors. The app tracks productive sectors; it has no trading, lending or yield features.

## Run it
```bash
git clone https://github.com/alqaqitark-eng/sector-compass && cd sector-compass
make test                    # 18 offline tests, no network, no key
cp .env.example .env         # optional: add a Coingecko key, then: set -a; . ./.env; set +a
make build                   # writes docs/data/{latest.json,note.json,report.md,history.json}
make serve                   # http://localhost:8080
```
Python 3.9+ standard library only. Without a key a cold build takes roughly 15 minutes because of public-API pacing; cached rebuilds take seconds. With a key, set `CG_PAUSE` lower if your plan allows. `CG_BUDGET=<seconds>` caps total run time; `scripts/refresh.sh` pulls, builds, tests and pushes only on success.

## Project layout
```
compass/config.py    sectors, scope rules, settings from env
compass/client.py    HTTP client: cache, pacing, retry, call accounting
compass/build.py     collect -> compute -> write (atomic)
compass/metrics.py   pure metric functions (aggregate, chain index, RRG, breadth, signals)
compass/report.py    daily read + Markdown report
docs/                static site served by GitHub Pages (+ docs/data snapshot)
tests/               unittest suite with synthetic Coingecko-shaped fixtures
scripts/refresh.sh   daily refresh: build → test → push only if green
.github/workflows/   ci.yml (tests, JS check, schema) · daily.yml (refresh snapshot)
```

## Demo video
[Watch the 2:21 walkthrough](https://alqaqitark-eng.github.io/sector-compass/media/sector-compass-demo.mp4) (1080p, on-screen captions, no audio). File: `docs/media/sector-compass-demo.mp4`.

## Screenshots
| Signal board | Relative rotation | Sector trend |
|---|---|---|
| ![board](screenshots/board.png) | ![rrg](screenshots/rotation.png) | ![trend](screenshots/trend.png) |

## Limits
- History uses each sector's top constituents (coverage is shown per sector), not every token.
- "7/30 days ago" share bars are estimated from price change; rotation and momentum use real daily caps.
- Sector membership is Coingecko's classification. Not financial advice.

## Roadmap
- [ ] Weekly X thread and newsletter generated from `report.md`.
- [ ] Onchain liquidity per sector from Coingecko onchain endpoints (`/onchain/networks/solana/tokens/multi`) with a key.
- [ ] Embeddable sector widgets (`<iframe>` per sector) for writers.
- [ ] Alerts when a sector changes quadrant (RSS / Telegram).
- [ ] Longer history (365 days) and per-sector backfill beyond top constituents.

MIT licensed. Data provided by CoinGecko.
