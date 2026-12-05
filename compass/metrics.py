"""Pure metric functions. No I/O, so every number on the page can be unit-tested."""
from datetime import datetime, timezone

QUADRANTS = ("Leading", "Weakening", "Lagging", "Improving")


def past_cap(token, horizon):
    """Market cap `horizon` ago, estimated as cap / (1 + price change). Ignores supply changes."""
    cap = token.get("market_cap") or 0
    p = token.get(f"price_change_percentage_{horizon}_in_currency")
    if p is None or p <= -99.9:
        return cap
    return cap / (1 + p / 100)


def aggregate(tokens):
    """Snapshot aggregates for a list of /coins/markets rows."""
    cap = sum(t.get("market_cap") or 0 for t in tokens)
    out = {"tokens": len(tokens), "market_cap": cap,
           "volume_24h": sum(t.get("total_volume") or 0 for t in tokens)}
    for k in ("24h", "7d", "30d"):
        pk = sum(past_cap(t, k) for t in tokens)
        out[f"past_cap_{k}"] = pk
        out[f"return_{k}"] = (cap / pk - 1) * 100 if pk else None
    ups = [t for t in tokens if (t.get("price_change_percentage_7d_in_currency") or 0) > 0]
    out["up_7d_pct"] = len(ups) / len(tokens) * 100 if tokens else None
    if tokens and cap:
        top = max(tokens, key=lambda t: t.get("market_cap") or 0)
        out["top_token"] = top["symbol"].upper()
        out["top_token_share"] = (top.get("market_cap") or 0) / cap * 100
        hhi = sum(((t.get("market_cap") or 0) / cap) ** 2 for t in tokens)
        out["effective_n"] = 1 / hhi if hhi else None
        out["turnover"] = out["volume_24h"] / cap * 100
    else:
        out.update(top_token=None, top_token_share=None, effective_n=None, turnover=None)
    return out


def to_daily(points):
    """[[ms, value], ...] -> {YYYY-MM-DD: value}, keeping the last value of each UTC day."""
    out = {}
    for ms, v in points or []:
        if v is None:
            continue
        day = datetime.fromtimestamp(ms / 1000, tz=timezone.utc).strftime("%Y-%m-%d")
        out[day] = v
    return out


def chain_index(cap_by_id, ids):
    """Chain-linked market-cap index (base 100) plus summed cap per day.

    Each day's return uses only tokens present on both days, so a token that starts trading
    mid-window does not create a jump. Returns (days, index, caps)."""
    ids = [i for i in ids if i in cap_by_id]
    days = sorted({d for i in ids for d in cap_by_id[i]})
    index, caps, prev = [], [], None
    level = 100.0
    for d in days:
        today = {i: cap_by_id[i][d] for i in ids if d in cap_by_id[i]}
        if prev is not None:
            common = [i for i in today if i in prev]
            a, b = sum(today[i] for i in common), sum(prev[i] for i in common)
            if b > 0:
                level *= a / b
        index.append(level)
        caps.append(sum(today.values()))
        prev = today
    return days, index, caps


def pct_change(series, lag):
    if len(series) <= lag or not series[-1 - lag]:
        return None
    return (series[-1] / series[-1 - lag] - 1) * 100


def sma(values, n):
    if len(values) < n:
        return None
    return sum(values[-n:]) / n


def breadth_above_sma(price_by_id, ids, n=20):
    """% of tokens whose latest price is above their own n-day average."""
    above = total = 0
    for i in ids:
        s = price_by_id.get(i)
        if not s:
            continue
        vals = [s[d] for d in sorted(s)]
        m = sma(vals, n)
        if m is None:
            continue
        total += 1
        above += vals[-1] > m
    return (above / total * 100) if total else None, total


def align(days_a, vals_a, days_b, vals_b):
    b = dict(zip(days_b, vals_b))
    return [(d, v, b[d]) for d, v in zip(days_a, vals_a) if d in b]


def rrg(sector_days, sector_idx, bench_days, bench_idx, window=20, mom=5, tail=6, step=5):
    """Relative-rotation coordinates.

    ratio    = 100 * RS / mean(RS over `window` days), where RS = 5-day mean of sector index / benchmark index
    momentum = 100 * ratio / ratio `mom` days earlier
    Returns the latest point, its quadrant and a tail of earlier points (every `step` days)."""
    rows = align(sector_days, sector_idx, bench_days, bench_idx)
    raw_rs = [a / b for _, a, b in rows if b]
    days = [d for d, _, b in rows if b]
    # 5-day smoothing so the tails show direction rather than daily noise
    rs = [sum(raw_rs[max(0, t - 4):t + 1]) / len(raw_rs[max(0, t - 4):t + 1]) for t in range(len(raw_rs))]
    ratio = [None] * len(rs)
    for t in range(window - 1, len(rs)):
        m = sum(rs[t - window + 1:t + 1]) / window
        ratio[t] = 100 * rs[t] / m
    pts = []
    for t in range(len(rs)):
        if ratio[t] is None or t - mom < 0 or ratio[t - mom] is None:
            continue
        pts.append({"day": days[t], "x": ratio[t], "y": 100 * ratio[t] / ratio[t - mom]})
    if not pts:
        return None
    last = pts[-1]
    trail = pts[::-1][::step][:tail][::-1]
    return {"x": last["x"], "y": last["y"], "quadrant": quadrant(last["x"], last["y"]), "tail": trail}


def quadrant(x, y):
    if x >= 100 and y >= 100:
        return "Leading"
    if x >= 100:
        return "Weakening"
    if y < 100:
        return "Lagging"
    return "Improving"


def signal(value, good, bad, higher_is_better=True):
    """Traffic-light rule: 'pos', 'neg' or 'neutral'."""
    if value is None:
        return "na"
    if not higher_is_better:
        value, good, bad = -value, -good, -bad
    if value >= good:
        return "pos"
    if value <= bad:
        return "neg"
    return "neutral"
