"""Small synthetic Coingecko-shaped payloads for offline tests."""
DAY = 86_400_000
T0 = 1_790_000_000_000


def row(cid, sym, cap, c24=0.0, c7=0.0, c30=0.0, vol=1.0, price=1.0):
    return {"id": cid, "symbol": sym, "name": sym.title(), "market_cap": cap, "total_volume": vol, "current_price": price,
            "price_change_percentage_24h_in_currency": c24, "price_change_percentage_7d_in_currency": c7,
            "price_change_percentage_30d_in_currency": c30}


def chart(start_cap, growth, days=60, start_day=0):
    caps = [[T0 + (start_day + d) * DAY, start_cap * (1 + growth) ** d] for d in range(days - start_day)]
    return {"market_caps": caps, "prices": [[t, v / 1000] for t, v in caps], "total_volumes": []}


def accelerating(start_cap, days=60):
    caps, v = [], start_cap
    for d in range(days):
        v *= 1.01 if d < 40 else 1.03
        caps.append([T0 + d * DAY, v])
    return {"market_caps": caps, "prices": [[t, v / 1000] for t, v in caps], "total_volumes": []}


def raw():
    return {
        "coins_list": [
            {"id": "alpha", "platforms": {"solana": "AlphaMint"}},
            {"id": "beta", "platforms": {"solana": "BetaMint"}},
            {"id": "gamma", "platforms": {"solana": "GammaMint"}},
            {"id": "multi", "platforms": {"solana": "MultiMint", "ethereum": "0x1"}},
            {"id": "memey", "platforms": {"solana": "MemeMint"}},
            {"id": "usdx", "platforms": {"solana": "UsdMint"}},
            {"id": "solana", "platforms": {"": ""}},
        ],
        "ecosystem": [row("alpha", "alp", 600, 1, 10, 20), row("beta", "bet", 300, -1, -5, -10),
                      row("gamma", "gam", 100, 2, 0, 5), row("multi", "mul", 5000, 0, 0, 0),
                      row("memey", "mem", 900, 50, 90, 200), row("usdx", "usd", 1000)],
        "excluded": {"solana-meme-coins": ["memey"]},
        "stable": ["usdx"],
        "sector_members": {"AI & agents": ["alpha", "gamma", "multi", "memey"], "DePIN": ["beta"]},
        "categories": [{"id": "artificial-intelligence", "name": "AI", "market_cap_change_24h": -2.0},
                       {"id": "depin", "name": "DePIN", "market_cap_change_24h": 0.5}],
        "trending": {"coins": [{"item": {"id": "gamma"}}], "categories": [{"name": "AI"}]},
        "charts": {"alpha": accelerating(400), "beta": chart(400, -0.005), "gamma": chart(50, 0.02, start_day=20)},
        "sources": {},
    }
