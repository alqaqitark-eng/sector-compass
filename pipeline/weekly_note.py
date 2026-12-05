#!/usr/bin/env python3
"""Turns data/latest.json into a short plain-English note (data/note.json + data/note.md).
Every sentence is built from a number in the snapshot - no free-text generation, nothing invented."""
import json, pathlib
ROOT = pathlib.Path(__file__).resolve().parent.parent
d = json.loads((ROOT / "data" / "latest.json").read_text())
S = d["sectors"]; U = d["universe"]

def pct(x): return f"{x:+.1f}%"
def usd(x):
    for v, s in ((1e9, "B"), (1e6, "M"), (1e3, "K")):
        if abs(x) >= v: return f"${x/v:.1f}{s}"
    return f"${x:.0f}"

lines = []
sol = d.get("solana")
head = f"The {U['tokens']} Solana-only tokens we track are worth {usd(U['market_cap'])} together and moved {pct(U['return_7d'])} over 7 days ({pct(U['return_30d'])} over 30 days)."
if sol and sol.get("chg_7d") is not None:
    head += f" SOL itself moved {pct(sol['chg_7d'])} over 7 days."
lines.append(head)

ranked = sorted([s for s in S if s["excess_7d"] is not None], key=lambda s: -s["excess_7d"])
if ranked:
    b, w = ranked[0], ranked[-1]
    lines.append(f"Strongest sector this week: {b['name']}, {pct(b['return_7d'])} against {pct(U['return_7d'])} for the whole set ({b['excess_7d']:+.1f} points ahead). Its share of the set went from {b['share_7d_ago']:.1f}% to {b['share']:.1f}%.")
    lines.append(f"Weakest sector: {w['name']}, {pct(w['return_7d'])} ({w['excess_7d']:+.1f} points behind). Its share went from {w['share_7d_ago']:.1f}% to {w['share']:.1f}%.")
gain = max(S, key=lambda s: s["share_shift_30d"]); lose = min(S, key=lambda s: s["share_shift_30d"])
lines.append(f"Over 30 days the biggest share gain is {gain['name']} ({gain['share_shift_30d']:+.1f} points) and the biggest loss is {lose['name']} ({lose['share_shift_30d']:+.1f} points).")
conc = [s for s in S if s["top_token_share"] and s["top_token_share"] >= 60]
if conc:
    lines.append("Concentration warning: " + "; ".join(f"{s['name']} is {s['top_token_share']:.0f}% one token ({s['top_token']})" for s in conc) + ". A sector number driven by one token says little about the sector.")
thin = [s for s in S if s["breadth_7d"] is not None and s["breadth_7d"] < 20]
if thin:
    lines.append("Breadth: in " + ", ".join(s["name"] for s in thin) + f" fewer than 1 in 5 tokens rose over the week, so the move is a broad sell-off, not one weak name.")
lines.append("Method: sector return is market-cap weighted. Past cap = today's cap / (1 + price change), which ignores supply changes. Data: Coingecko API.")

out = {"generated_at": d["generated_at"], "paragraphs": lines}
(ROOT / "data" / "note.json").write_text(json.dumps(out, indent=1))
(ROOT / "data" / "note.md").write_text("\n\n".join(lines) + "\n")
print("\n\n".join(lines))
