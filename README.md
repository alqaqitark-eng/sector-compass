# Solana Sector Compass

**Which Solana sectors are gaining market share, and is the move real or one token?**
Sector Compass is a daily snapshot and a small static web app. It shows the market-cap share of six Solana sectors now, 7 days ago and 30 days ago, relative strength against the whole set, breadth and concentration warnings, and a plain-English note written only from the numbers on the page. A wallet check shows the sector mix of any Solana address.

Built for the **Long Tail** hackathon (Coingecko API x Superteam), track **Analytics, Data & Media**. Everything here was written after 1 Dec 2026; this is a new project.

## Why it is useful
Sector charts usually show one number per sector. The questions people actually ask are different: *Is AI taking share from DePIN? Is a sector up because everything in it is up, or because one token is?* Sector Compass answers those with three extra columns next to every sector: share shift in points, breadth (how many tokens rose) and the biggest token's share of the sector. The weekly note flags the cases where a headline number is driven by a single token.

## How Coingecko API is used
Coingecko is the only market data source; the page cannot render without it.

| Endpoint | Use |
|---|---|
| `GET /coins/list?include_platform=true` | Finds which coins have a native Solana mint (`platforms.solana`). Only those enter the set; the mint powers Solscan links and wallet matching. |
| `GET /coins/markets?category=solana-ecosystem&price_change_percentage=24h,7d,30d` | The universe: price, market cap, volume and 24h/7d/30d change. |
| `GET /coins/markets?category=<sector category>` | Sector membership: `artificial-intelligence`, `ai-agents`, `ai-applications`, `depin`, `payment-solutions`, `gaming`, `on-chain-gaming`, `infrastructure`, `oracle`, `privacy`, `socialfi`, `decentralized-social-media-desoc`. |
| `GET /coins/markets?category=<excluded category>` and `stablecoins` | Finds tokens to remove (see Scope) and the stablecoin "cash layer". |

Derived numbers: sector share, market-cap weighted return, excess return against the set, breadth, concentration, volume-to-cap. The estimate of past market cap is `cap / (1 + price change)`, documented on the page; `data/history.json` accumulates real daily records so the estimate is replaced by a measured value as days pass.
Attribution: the page footer links "Data provided by CoinGecko" to coingecko.com/en/api.

## How Solana is used
- The universe is Solana-native: a token needs a Solana mint address in Coingecko's platform data. Each token links to Solscan by mint.
- **Wallet check:** the page calls `getTokenAccountsByOwner` (SPL Token and Token-2022) over a Solana JSON-RPC endpoint for a pasted address, or for the address returned by `window.solana.connect()` (Phantom or any compatible wallet). It matches mints against the snapshot and prices them with the snapshot's Coingecko prices. Read-only: nothing is signed, no transaction is created, no backend is involved.
- The public RPC (`api.mainnet-beta.solana.com`) rate-limits browsers; paste your own RPC URL in the "RPC endpoint" box if it answers 403/429.

## Scope and what is left out on purpose
**Solana-only view.** A token must list Solana as its *only* platform in `/coins/list?include_platform=true`. Multi-chain tokens (LINK, INJ, APE and similar) keep most of their supply on other chains, so their global market cap would overstate Solana. `SOLANA_ONLY=0` includes them.

The pipeline removes tokens in Coingecko categories for interest/yield and lending products, liquid staking, tokenized stocks, funds, treasuries and credit, wagering and prediction markets, leveraged derivatives, insurance, meme tokens and meme launchpads (`EXCLUDED` in `pipeline/fetch_snapshot.py`). SOL, wrapped SOL and stablecoins are not counted as sectors. No number on the page includes them. This is a deliberate editorial choice: the app tracks productive sectors, not speculation or interest products.

## Run it
```bash
git clone <this repo> && cd sector-compass
cp .env.example .env          # add your Coingecko key; without one it runs slowly on the public API
./pipeline/build_site.sh      # fetch -> data/latest.json, history.json, note.json -> web/data
python3 -m http.server -d web 8080   # open http://localhost:8080
```
Python 3.9+ and nothing else (standard library). The web app is plain HTML/CSS/JS with no build step.
Without a key a full run takes about 10 minutes (the public API allows few calls per minute; responses are cached in `.cache/` for 6 hours). With a key the pause between calls drops to 0.25 s.
A GitHub Actions workflow (`.github/workflows/daily.yml`, untested until the repo is pushed) refreshes the snapshot daily; add `COINGECKO_API_KEY` as a repository secret.

## Files
```
pipeline/fetch_snapshot.py   Coingecko -> data/latest.json + data/history.json
pipeline/weekly_note.py      numbers -> data/note.json (every sentence built from a field in latest.json)
pipeline/build_site.sh       both steps + copy into web/data
web/                         static page (index.html, app.js, style.css)
data/                        latest snapshot, history, note
```

## Screenshots
![Sector shares](screenshots/shares.png)
![Relative strength and care table](screenshots/strength.png)
![Care table](screenshots/care.png)

## Limits
- Past market cap is an estimate until `history.json` has real days; supply changes are ignored in that estimate.
- Sector membership is Coingecko's classification; a token in two sectors counts in both.
- Not financial advice.

MIT licensed.
