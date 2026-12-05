"""Plain-English note and Markdown report. Every sentence is filled from a field of the snapshot."""

WHY = {
    "rotation": "Share separates money moving between sectors from the whole market rising or falling.",
    "momentum": "Relative rotation catches turns early: 'Improving' sectors are still behind but closing the gap.",
    "breadth": "A move carried by most tokens lasts longer than one carried by a single name.",
    "narrative": "Compares Solana's sector with the same sector on every chain, plus Coingecko trending searches.",
    "concentration": "Effective number of tokens (1/HHI). Below 2, the 'sector' is really one or two tokens.",
}


def pct(x, d=1):
    return "n/a" if x is None else f"{x:+.{d}f}%"


def pts(x):
    return "n/a" if x is None else f"{x:+.2f} pts"


def usd(x):
    for v, s in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(x) >= v:
            return f"${x / v:.1f}{s}"
    return f"${x:.0f}"


def note(snap):
    S, U, B = snap["sectors"], snap["universe"], snap["benchmark"]
    items = []
    head = (f"{U['tokens']} Solana-only tokens in six sectors, worth {usd(U['market_cap'])}. "
            f"The set moved {pct(U['return_7d'])} in 7 days and {pct(U['return_30d'])} in 30 days")
    sol = snap.get("solana")
    if sol and sol.get("chg_7d") is not None:
        head += f"; SOL moved {pct(sol['chg_7d'])} in 7 days"
    items.append({"kind": "headline", "text": head + "."})

    lead = [x for x in S if (x.get("rrg") or {}).get("quadrant") == "Leading"]
    impr = [x for x in S if (x.get("rrg") or {}).get("quadrant") == "Improving"]
    lag = [x for x in S if (x.get("rrg") or {}).get("quadrant") == "Lagging"]
    weak = [x for x in S if (x.get("rrg") or {}).get("quadrant") == "Weakening"]
    if lead or impr or lag or weak:
        parts = []
        if lead: parts.append("leading: " + ", ".join(x["name"] for x in lead))
        if impr: parts.append("improving: " + ", ".join(x["name"] for x in impr))
        if weak: parts.append("weakening: " + ", ".join(x["name"] for x in weak))
        if lag: parts.append("lagging: " + ", ".join(x["name"] for x in lag))
        items.append({"kind": "momentum", "text": "Relative rotation against the Solana benchmark: " + "; ".join(parts) + ".",
                      "why": WHY["momentum"]})

    rot = [x for x in S if x.get("share_shift_30d") is not None]
    if rot:
        g, l = max(rot, key=lambda x: x["share_shift_30d"]), min(rot, key=lambda x: x["share_shift_30d"])
        items.append({"kind": "rotation", "text": f"Over 30 days {g['name']} gained the most share ({pts(g['share_shift_30d'])}, "
                      f"index {pct(g.get('ret_30d_idx'))}) and {l['name']} lost the most ({pts(l['share_shift_30d'])}, index {pct(l.get('ret_30d_idx'))}).",
                      "why": WHY["rotation"]})

    br = [x for x in S if x.get("breadth_sma20") is not None]
    if br:
        hi, lo = max(br, key=lambda x: x["breadth_sma20"]), min(br, key=lambda x: x["breadth_sma20"])
        items.append({"kind": "breadth", "text": f"Breadth: {hi['breadth_sma20']:.0f}% of {hi['name']} constituents trade above their 20-day average, "
                      f"against {lo['breadth_sma20']:.0f}% in {lo['name']}.", "why": WHY["breadth"]})

    nar = [x for x in S if (x.get("global") or {}).get("gap_24h") is not None]
    if nar:
        best = max(nar, key=lambda x: x["global"]["gap_24h"])
        worst = min(nar, key=lambda x: x["global"]["gap_24h"])
        t = (f"Narrative: over 24h Solana's {best['name']} did {pts(best['global']['gap_24h'])} better than {best['global']['category']} on all chains; "
             f"Solana's {worst['name']} did {pts(worst['global']['gap_24h'])} against its all-chain category.")
        hits = [f"{x['name']} ({', '.join(x['trending_hits'])})" for x in S if x.get("trending_hits")]
        t += (" Trending on Coingecko now: " + "; ".join(hits) + ".") if hits else " No tracked token is in Coingecko's trending list right now."
        items.append({"kind": "narrative", "text": t, "why": WHY["narrative"]})

    conc = [x for x in S if x.get("effective_n") is not None and x["effective_n"] < 2]
    if conc:
        items.append({"kind": "concentration", "text": "Concentration: " + "; ".join(
            f"{x['name']} behaves like {x['effective_n']:.1f} tokens ({x['top_token']} is {x['top_token_share']:.0f}%)" for x in conc)
            + ". Treat these sector numbers as single-token numbers.", "why": WHY["concentration"]})

    ranked = sorted(S, key=lambda x: (-x["score"], -(x.get("share_shift_30d") or 0)))
    items.append({"kind": "board", "text": "Signal board (rotation, momentum, breadth, narrative, concentration; +1 green, -1 red): " +
                  ", ".join(f"{x['name']} {x['score']:+d}" for x in ranked) + "."})
    return {"generated_at": snap["generated_at"], "items": items,
            "paragraphs": [i["text"] for i in items]}


def markdown(snap, n):
    L = [f"# Solana Sector Compass report", "",
         f"Snapshot: {snap['generated_at']} | view: {snap['view']} | data: Coingecko API", ""]
    for i in n["items"]:
        L.append(f"- {i['text']}" + (f"  \n  _Why it matters: {i['why']}_" if i.get("why") else ""))
    L += ["", "| Sector | Share | 30d share shift | Index 30d | Quadrant | Above 20d avg | Eff. tokens | Score |",
          "|---|---|---|---|---|---|---|---|"]
    for x in snap["sectors"]:
        q = (x.get("rrg") or {}).get("quadrant", "n/a")
        b = "n/a" if x.get("breadth_sma20") is None else f"{x['breadth_sma20']:.0f}%"
        e = "n/a" if x.get("effective_n") is None else f"{x['effective_n']:.1f}"
        L.append(f"| {x['name']} | {x['share']:.1f}% | {pts(x.get('share_shift_30d'))} | {pct(x.get('ret_30d_idx'))} | {q} | {b} | {e} | {x['score']:+d} |")
    L += ["", "Method: shares use market caps from /coins/markets; history uses /coins/{id}/market_chart for the top "
          "constituents of each sector (chain-linked, base 100). Not financial advice. Data provided by CoinGecko.", ""]
    return "\n".join(L)
