"""Collect Coingecko data, compute the snapshot, write docs/data/*. Entry point: python -m compass.build"""
import json, os, re, sys, tempfile
from datetime import datetime, timezone
from pathlib import Path

from . import __version__, config, metrics, report
from .client import ApiError, Client

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "docs" / "data"


# ---------------------------------------------------------------- collection (network)
def collect(client, s):
    raw, sources = {}, {}

    def step(name, fn, required=True):
        try:
            raw[name] = fn()
            sources[name] = {"ok": True}
        except ApiError as e:
            sources[name] = {"ok": False, "error": str(e)}
            if required:
                raise
            raw[name] = None

    step("coins_list", lambda: client.get("/coins/list", {"include_platform": "true"}))
    step("ecosystem", lambda: client.markets(config.ECOSYSTEM_CATEGORY))
    step("excluded", lambda: {c: [r["id"] for r in client.markets(c)] for c in config.EXCLUDED})
    step("stable", lambda: [r["id"] for r in client.markets(config.STABLE_CATEGORY)])
    step("sector_members", lambda: {n: sorted({r["id"] for c in cats for r in client.markets(c)})
                                    for n, cats in config.SECTORS.items()})
    step("categories", lambda: client.get("/coins/categories"), required=False)
    step("trending", lambda: client.get("/search/trending"), required=False)

    # history: top-N constituents per sector, picked from the snapshot universe
    universe, members, _ = select_universe(raw, s)
    by_id = {c["id"]: c for c in universe}
    constituents = set()
    for ids in members.values():
        constituents |= set(sorted(ids, key=lambda i: -(by_id[i]["market_cap"] or 0))[:s.constituents_per_sector])
    charts, failed = {}, []
    for cid in sorted(constituents):
        try:
            charts[cid] = client.get(f"/coins/{cid}/market_chart",
                                     {"vs_currency": "usd", "days": s.history_days, "interval": "daily"})
        except ApiError as e:
            failed.append(cid)
    raw["charts"] = charts
    sources["market_chart"] = {"ok": not failed, "tokens": len(charts), "failed": failed}
    raw["sources"] = sources
    return raw


# ---------------------------------------------------------------- selection + computation (pure)
def select_universe(raw, s):
    mint, chains = {}, {}
    for c in raw["coins_list"]:
        pl = {k: v for k, v in (c.get("platforms") or {}).items() if k and v}
        if pl.get("solana"):
            mint[c["id"]] = pl["solana"]
            chains[c["id"]] = len(pl)
    eco = [c for c in raw["ecosystem"] if c["id"] in mint and (c.get("market_cap") or 0) > 0]
    eco_ids = {c["id"] for c in eco}
    removed = {i for ids in raw["excluded"].values() for i in ids} & eco_ids
    screen = re.compile("|".join(config.EXCLUDED_PATTERNS), re.I)
    removed |= {c["id"] for c in eco if screen.search(c["id"].replace("-", " ") + " " + (c.get("name") or ""))}
    stable = set(raw["stable"]) & eco_ids
    multichain = {i for i in eco_ids if chains[i] > 1}
    universe = [c for c in eco if c["id"] not in removed | stable | config.BASE_IDS | config.EXCLUDED_IDS
                and not (s.solana_only and c["id"] in multichain)]
    uni_ids = {c["id"] for c in universe}
    members = {n: set(ids) & uni_ids for n, ids in raw["sector_members"].items()}
    meta = {"mint": mint, "removed": len(removed | (config.EXCLUDED_IDS & eco_ids)),
            "multichain_left_out": len(multichain - removed - stable) if s.solana_only else 0,
            "eco": eco}
    return universe, members, meta


def compute(raw, s, now=None, api=None):
    now = now or datetime.now(timezone.utc).replace(microsecond=0)
    universe, members, meta = select_universe(raw, s)
    by_id = {c["id"]: c for c in universe}
    uni = metrics.aggregate(universe)

    # completed UTC days only: the API's last point is intraday and not comparable with daily closes
    today = now.strftime("%Y-%m-%d")
    def daily(points):
        return {k: v for k, v in metrics.to_daily(points).items() if k < today}
    caps = {i: daily(ch.get("market_caps")) for i, ch in raw.get("charts", {}).items()}
    prices = {i: daily(ch.get("prices")) for i, ch in raw.get("charts", {}).items()}
    bench_ids = sorted(caps)
    b_days, b_idx, b_caps = metrics.chain_index(caps, bench_ids)
    b_capmap = dict(zip(b_days, b_caps))

    cats = {c["id"]: c for c in (raw.get("categories") or [])}
    trending_ids = [c["item"]["id"] for c in (raw.get("trending") or {}).get("coins", [])]
    trending_cats = [c.get("name") for c in (raw.get("trending") or {}).get("categories", [])]

    sectors = []
    for name, ids in members.items():
        if not ids:
            continue
        toks = [by_id[i] for i in ids]
        a = metrics.aggregate(toks)
        a["name"] = name
        a["share"] = a["market_cap"] / uni["market_cap"] * 100
        for k in ("7d", "30d"):
            a[f"share_{k}_ago_est"] = a[f"past_cap_{k}"] / uni[f"past_cap_{k}"] * 100
            a[f"excess_{k}"] = None if a[f"return_{k}"] is None else a[f"return_{k}"] - uni[f"return_{k}"]
        cons = [i for i in sorted(ids, key=lambda i: -by_id[i]["market_cap"]) if i in caps][:s.constituents_per_sector]
        a["constituents"] = len(cons)
        a["coverage"] = sum(by_id[i]["market_cap"] for i in cons) / a["market_cap"] * 100 if a["market_cap"] else 0
        d, idx, cp = metrics.chain_index(caps, cons)
        a["history"] = {"days": d, "index": [round(v, 3) for v in idx],
                        "share": [round(c / b_capmap[x] * 100, 3) if b_capmap.get(x) else None for x, c in zip(d, cp)]}
        sh = [v for v in a["history"]["share"] if v is not None]
        a["ret_7d_idx"], a["ret_30d_idx"], a["ret_90d_idx"] = (metrics.pct_change(idx, 7), metrics.pct_change(idx, 30), metrics.pct_change(idx, 90))
        a["share_shift_7d"] = sh[-1] - sh[-8] if len(sh) > 7 else None
        a["share_shift_30d"] = sh[-1] - sh[-31] if len(sh) > 30 else None
        a["rrg"] = metrics.rrg(d, idx, b_days, b_idx)
        a["breadth_sma20"], a["breadth_n"] = metrics.breadth_above_sma(prices, cons, 20)
        g = cats.get(config.GLOBAL_BENCHMARK.get(name))
        a["global"] = None if not g else {"category": g["name"], "change_24h": g.get("market_cap_change_24h"),
                                          "gap_24h": None if g.get("market_cap_change_24h") is None or a["return_24h"] is None
                                          else a["return_24h"] - g["market_cap_change_24h"]}
        a["trending_hits"] = [by_id[i]["symbol"].upper() for i in trending_ids if i in ids]
        a["signals"] = {
            "rotation": metrics.signal(a["share_shift_30d"], 0.5, -0.5),
            "momentum": {"Leading": "pos", "Improving": "pos", "Weakening": "neutral", "Lagging": "neg"}.get((a["rrg"] or {}).get("quadrant"), "na"),
            "breadth": metrics.signal(a["breadth_sma20"], 60, 30),
            "narrative": "pos" if a["trending_hits"] else metrics.signal((a["global"] or {}).get("gap_24h"), 1.0, -1.0),
            "concentration": metrics.signal(a["effective_n"], 4, 2),
        }
        a["score"] = sum(1 if v == "pos" else -1 if v == "neg" else 0 for v in a["signals"].values())
        a["top"] = [{"id": t["id"], "symbol": t["symbol"].upper(), "name": t["name"], "mint": meta["mint"][t["id"]],
                     "market_cap": t["market_cap"], "price": t["current_price"],
                     "chg_7d": t.get("price_change_percentage_7d_in_currency"),
                     "chg_30d": t.get("price_change_percentage_30d_in_currency"),
                     "volume_24h": t.get("total_volume")}
                    for t in sorted(toks, key=lambda t: -t["market_cap"])[:6]]
        sectors.append(a)
    sectors.sort(key=lambda x: -x["share"])

    sol = next((c for c in raw["ecosystem"] if c["id"] == "solana"), None)
    return {
        "schema": 2, "version": __version__,
        "generated_at": now.isoformat(),
        "view": "Solana-only tokens (single listed platform)" if s.solana_only else "all tokens with a Solana mint",
        "api": api or {},
        "sources": raw.get("sources", {}),
        "universe": uni,
        "benchmark": {"days": b_days, "index": [round(v, 3) for v in b_idx], "tokens": len(bench_ids),
                      "ret_7d": metrics.pct_change(b_idx, 7), "ret_30d": metrics.pct_change(b_idx, 30),
                      "ret_90d": metrics.pct_change(b_idx, 90)},
        "solana": None if not sol else {"price": sol["current_price"], "chg_24h": sol.get("price_change_percentage_24h_in_currency"),
                                         "chg_7d": sol.get("price_change_percentage_7d_in_currency"),
                                         "chg_30d": sol.get("price_change_percentage_30d_in_currency")},
        "trending": {"coins": trending_ids, "categories": trending_cats},
        "excluded_categories": config.EXCLUDED,
        "excluded_token_count": meta["removed"],
        "multichain_left_out": meta["multichain_left_out"],
        "sectors": sectors,
        "tokens": {meta["mint"][c["id"]]: {"id": c["id"], "s": c["symbol"].upper(), "p": c["current_price"],
                                           "sec": [n for n, ids in members.items() if c["id"] in ids]}
                   for c in universe},
    }


# ---------------------------------------------------------------- output
def write_atomic(path: Path, text: str):
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(dir=path.parent, prefix=".tmp-")
    with os.fdopen(fd, "w") as f:
        f.write(text)
    os.replace(tmp, path)


def write_outputs(snap, out=OUT):
    write_atomic(out / "latest.json", json.dumps(snap, separators=(",", ":")))
    note = report.note(snap)
    write_atomic(out / "note.json", json.dumps(note, indent=1))
    write_atomic(out / "report.md", report.markdown(snap, note))
    hp = out / "history.json"
    hist = json.loads(hp.read_text()) if hp.exists() else []
    day = snap["generated_at"][:10]
    hist = [h for h in hist if h["t"][:10] != day]
    hist.append({"t": snap["generated_at"], "universe_cap": snap["universe"]["market_cap"],
                 "sectors": {x["name"]: {"cap": x["market_cap"], "share": x["share"], "score": x["score"]} for x in snap["sectors"]}})
    write_atomic(hp, json.dumps(hist[-400:], separators=(",", ":")))


def main(argv=None):
    s = config.Settings()
    client = Client(s, ROOT / ".cache")
    print(f"sector-compass {__version__} | {s.base_url} | key: {'yes' if s.api_key else 'no (public API, slow)'}")
    try:
        raw = collect(client, s)
    except ApiError as e:
        print(f"collection failed: {e}. Previous snapshot left untouched.", file=sys.stderr)
        return 1
    snap = compute(raw, s, api={"base": s.base_url, "keyed": bool(s.api_key), "calls": client.calls,
                                "cache_hits": client.cache_hits})
    write_outputs(snap)
    print(f"wrote {OUT} | sectors {len(snap['sectors'])} | tokens {snap['universe']['tokens']} | "
          f"history tokens {snap['benchmark']['tokens']} | calls {client.calls} (+{client.cache_hits} cached)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
