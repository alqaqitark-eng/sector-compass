#!/usr/bin/env python3
"""Solana Sector Compass - snapshot pipeline.

Pulls Coingecko API data, keeps only tokens that have a native Solana mint,
removes sectors that are out of scope by design (see EXCLUDED), groups the rest
into sectors and writes data/latest.json + appends to data/history.json.

Standard library only.  Works without a key (public API, slow pacing) and with a
key (set COINGECKO_API_KEY and COINGECKO_PLAN=demo|pro).
"""
import json, os, sys, time, hashlib, urllib.request, urllib.error, urllib.parse, datetime, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
DATA = ROOT / "data"

KEY = os.environ.get("COINGECKO_API_KEY", "").strip()
PLAN = os.environ.get("COINGECKO_PLAN", "demo").strip().lower()   # demo | pro (Analyst/Lite/Pro keys are "pro")
BASE = "https://pro-api.coingecko.com/api/v3" if (KEY and PLAN == "pro") else "https://api.coingecko.com/api/v3"
HEADER = {"x-cg-pro-api-key": KEY} if (KEY and PLAN == "pro") else ({"x-cg-demo-api-key": KEY} if KEY else {})
PAUSE = float(os.environ.get("CG_PAUSE", "0.25" if KEY else "6"))
MAX_PAGES = int(os.environ.get("CG_MAX_PAGES", "4"))
CACHE = ROOT / ".cache"; CACHE_TTL = int(os.environ.get("CG_CACHE_TTL", "21600"))   # seconds; set 0 to disable
# Default view = tokens whose ONLY listed platform is Solana. Multi-chain tokens (LINK, INJ, APE...) keep most
# of their supply elsewhere, so their global market cap would overstate Solana. Set SOLANA_ONLY=0 to include them.
SOLANA_ONLY = os.environ.get("SOLANA_ONLY", "1") != "0"
# Individual tokens removed after review: meme launchpad token, and two tokens whose model is lending/yield-staking
EXCLUDED_IDS = {"pump-fun", "credible-finance", "access-protocol"}

# sector name -> Coingecko category ids (a token may sit in several sectors)
SECTORS = {
    "AI & agents":     ["artificial-intelligence", "ai-agents", "ai-applications"],
    "DePIN":           ["depin"],
    "Payments":        ["payment-solutions"],
    "Gaming":          ["gaming", "on-chain-gaming"],
    "Infrastructure":  ["infrastructure", "oracle", "privacy"],
    "Social & creators": ["socialfi", "decentralized-social-media-desoc"],
}
# Out of scope BY DESIGN: interest/yield/lending, wagering and prediction markets,
# leveraged derivatives, insurance, liquid staking and meme tokens. Tokens in these
# categories are removed from the universe, so no number on the page covers them.
EXCLUDED = [
    "gambling", "prediction-markets", "prediction-market-tools", "lending-borrowing",
    "liquid-staking", "liquid-staking-tokens", "liquid-staking-governance-tokens",
    "yield-aggregator", "yield-farming", "yield-optimizer", "yield-bearing-tokens",
    "yield-bearing-stablecoins", "yield-tokenization", "yield-tokenization-product",
    "fixed-interest", "decentralized-derivatives", "decentralized-perpetuals",
    "decentralized-options", "leveraged-token", "insurance", "midas-liquid-yield-tokens",
    "solana-meme-coins", "ai-meme-coins", "pump-fun", "pump-fun-creator",
    # tokenized equities/funds, treasuries, credit and deposits: interest-bearing or unscreened securities
    "tokenized-stock", "tokenized-pre-ipo-stocks", "xstocks-ecosystem", "prestocks-ecosystem", "openstock-ecosystem",
    "tokenized-exchange-traded-funds-etfs", "tokenized-exchange-traded-product-etps", "tokenized-closed-end-funds-cefs",
    "tokenized-treasuries", "tokenized-t-bills", "tokenized-money-market-fund-mmfs", "tokenized-credit",
    "tokenized-private-credit", "tokenized-bank-deposit", "tokenized-non-us-government-securities",
    "us-treasury-backed-stablecoin", "trading-card-rwa-platform", "yield-bearing-stablecoins",
]
STABLE = "stablecoins"   # reported as the "cash layer", never counted as a sector
CHANGE = "24h,7d,30d"


def get(path, params=None, tries=6):
    url = BASE + path + ("?" + urllib.parse.urlencode(params) if params else "")
    cf = CACHE / (hashlib.sha1(url.encode()).hexdigest() + ".json")
    if CACHE_TTL and cf.exists() and time.time() - cf.stat().st_mtime < CACHE_TTL:
        return json.loads(cf.read_text())
    wait = 20
    for i in range(tries):
        req = urllib.request.Request(url, headers={"accept": "application/json", "user-agent": "sector-compass/1.0", **HEADER})
        try:
            with urllib.request.urlopen(req, timeout=60) as r:
                body = json.load(r)
            if CACHE_TTL:
                CACHE.mkdir(exist_ok=True); cf.write_text(json.dumps(body))
            time.sleep(PAUSE)
            return body
        except urllib.error.HTTPError as e:
            if e.code in (429, 500, 502, 503, 504):
                print(f"  HTTP {e.code} on {path}, waiting {wait}s", file=sys.stderr)
                time.sleep(wait); wait = min(wait * 2, 120); continue
            raise
        except (urllib.error.URLError, TimeoutError):
            time.sleep(wait)
    raise RuntimeError("giving up on " + url)


def markets(category):
    out = []
    for page in range(1, MAX_PAGES + 1):
        rows = get("/coins/markets", {"vs_currency": "usd", "category": category, "order": "market_cap_desc",
                                       "per_page": 250, "page": page, "price_change_percentage": CHANGE})
        out += rows
        if len(rows) < 250:
            break
    return out


def main():
    print("Coingecko base:", BASE, "| key:", "yes" if KEY else "no (public, slow)")
    # 1. Which coins have a native Solana mint?
    plist = get("/coins/list", {"include_platform": "true"})
    mint, chains = {}, {}
    for c in plist:
        pl = {k: v for k, v in (c.get("platforms") or {}).items() if k and v}
        if pl.get("solana"):
            mint[c["id"]] = pl["solana"]; chains[c["id"]] = len(pl)
    print("coins with a Solana mint:", len(mint))

    # 2. Ecosystem universe
    eco = [c for c in markets("solana-ecosystem") if c["id"] in mint and (c.get("market_cap") or 0) > 0]
    print("ecosystem tokens with mint & market cap:", len(eco))
    multichain = {c["id"] for c in eco if chains[c["id"]] > 1}

    # 3. Removals
    removed = {}
    for cat in EXCLUDED:
        ids = {c["id"] for c in markets(cat)} & {c["id"] for c in eco}
        for i in ids:
            removed.setdefault(i, []).append(cat)
        print(f"  excluded {cat}: {len(ids)} Solana tokens")
    stable_ids = {c["id"] for c in markets(STABLE)} & {c["id"] for c in eco}
    base_ids = {"solana", "wrapped-solana"}
    universe = [c for c in eco if c["id"] not in removed and c["id"] not in stable_ids and c["id"] not in base_ids
                and c["id"] not in EXCLUDED_IDS and not (SOLANA_ONLY and c["id"] in multichain)]
    uni_ids = {c["id"] for c in universe}
    sol = next((c for c in eco if c["id"] == "solana"), None)

    # 4. Sectors
    sector_members = {}
    for name, cats in SECTORS.items():
        ids = set()
        for cat in cats:
            ids |= {c["id"] for c in markets(cat)}
        sector_members[name] = ids & uni_ids
        print(f"  sector {name}: {len(sector_members[name])} tokens")

    def past(c, k):
        p = c.get(f"price_change_percentage_{k}_in_currency")
        return c["market_cap"] / (1 + p / 100) if p is not None and p > -99.9 else c["market_cap"]

    by_id = {c["id"]: c for c in universe}
    def agg(ids):
        toks = [by_id[i] for i in ids]
        cap = sum(t["market_cap"] for t in toks)
        d = {"tokens": len(toks), "market_cap": cap, "volume_24h": sum(t.get("total_volume") or 0 for t in toks)}
        for k in ("24h", "7d", "30d"):
            pk = sum(past(t, k) for t in toks)
            d[f"past_cap_{k}"] = pk
            d[f"return_{k}"] = (cap / pk - 1) * 100 if pk else None
        ups = [t for t in toks if (t.get("price_change_percentage_7d_in_currency") or 0) > 0]
        d["breadth_7d"] = len(ups) / len(toks) * 100 if toks else None
        top = max(toks, key=lambda t: t["market_cap"]) if toks else None
        d["top_token"] = top["symbol"].upper() if top else None
        d["top_token_share"] = top["market_cap"] / cap * 100 if top and cap else None
        return d

    uni = agg(uni_ids)
    sectors = []
    for name, ids in sector_members.items():
        if not ids:
            continue
        a = agg(ids); a["name"] = name
        a["share"] = a["market_cap"] / uni["market_cap"] * 100
        for k in ("7d", "30d"):
            a[f"share_{k}_ago"] = a[f"past_cap_{k}"] / uni[f"past_cap_{k}"] * 100
            a[f"share_shift_{k}"] = a["share"] - a[f"share_{k}_ago"]
            a[f"excess_{k}"] = (a[f"return_{k}"] - uni[f"return_{k}"]) if a[f"return_{k}"] is not None else None
        toks = sorted((by_id[i] for i in ids), key=lambda t: -t["market_cap"])[:5]
        a["top"] = [{"id": t["id"], "symbol": t["symbol"].upper(), "name": t["name"], "mint": mint[t["id"]],
                     "market_cap": t["market_cap"], "price": t["current_price"],
                     "chg_7d": t.get("price_change_percentage_7d_in_currency"),
                     "volume_24h": t.get("total_volume")} for t in toks]
        sectors.append(a)
    sectors.sort(key=lambda s: -s["share"])

    now = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
    latest = {
        "generated_at": now,
        "source": "Coingecko API (api.coingecko.com /coins/markets, /coins/list?include_platform=true)",
        "universe": uni,
        "solana": {"price": sol["current_price"], "market_cap": sol["market_cap"],
                   "chg_24h": sol.get("price_change_percentage_24h_in_currency"),
                   "chg_7d": sol.get("price_change_percentage_7d_in_currency"),
                   "chg_30d": sol.get("price_change_percentage_30d_in_currency")} if sol else None,
        "view": "Solana-only tokens (single listed platform)" if SOLANA_ONLY else "all tokens with a Solana mint",
        "multichain_tokens_left_out": len(multichain) if SOLANA_ONLY else 0,
        "excluded_categories": EXCLUDED,
        "excluded_token_count": len(removed),
        "sectors": sectors,
        # compact price/mint table so the page can value any wallet client-side
        "tokens": {mint[c["id"]]: {"id": c["id"], "s": c["symbol"].upper(), "p": c["current_price"],
                                   "sec": [n for n, ids in sector_members.items() if c["id"] in ids]}
                   for c in universe},
    }
    DATA.mkdir(exist_ok=True)
    (DATA / "latest.json").write_text(json.dumps(latest, separators=(",", ":")))
    hp = DATA / "history.json"
    hist = json.loads(hp.read_text()) if hp.exists() else []
    hist.append({"t": now, "universe_cap": uni["market_cap"],
                 "sectors": {s["name"]: {"cap": s["market_cap"], "share": s["share"]} for s in sectors}})
    hp.write_text(json.dumps(hist[-400:], separators=(",", ":")))
    print("wrote", DATA / "latest.json", "| sectors:", len(sectors), "| tokens:", len(universe))


if __name__ == "__main__":
    main()
