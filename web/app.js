(async function () {
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (x, d = 1) => (x == null ? "n/a" : (x >= 0 ? "+" : "") + x.toFixed(d) + "%");
  const cls = (x) => (x == null ? "" : x >= 0 ? "up" : "dn");
  const usd = (x) => { for (const [v, s] of [[1e9, "B"], [1e6, "M"], [1e3, "K"]]) if (Math.abs(x) >= v) return "$" + (x / v).toFixed(1) + s; return "$" + x.toFixed(0); };

  let d, note;
  try {
    d = await (await fetch("data/latest.json", { cache: "no-store" })).json();
    note = await (await fetch("data/note.json", { cache: "no-store" })).json();
  } catch (e) { $("#meta").textContent = "snapshot not found - run the pipeline"; return; }

  $("#meta").textContent = "Snapshot " + d.generated_at.replace("T", " ").replace("+00:00", " UTC") + (d.solana ? "  ·  SOL $" + d.solana.price.toFixed(2) : "");
  $("#note-body").innerHTML = note.paragraphs.map((p) => "<p>" + esc(p) + "</p>").join("");

  const S = d.sectors, maxShare = Math.max(...S.flatMap((s) => [s.share, s.share_7d_ago, s.share_30d_ago]));
  $("#shares").innerHTML =
    '<div class="legend"><span><i class="b-now"></i>now</span><span><i class="b-7"></i>7 days ago</span><span><i class="b-30"></i>30 days ago</span></div>' +
    S.map((s) => {
      const w = (v) => Math.max(1, (v / maxShare) * 100).toFixed(1) + "%";
      return `<div class="shrow"><div class="shname">${esc(s.name)}</div><div class="bars">
        <div class="bar b-now" style="width:${w(s.share)}"></div><div class="bar b-7" style="width:${w(s.share_7d_ago)}"></div><div class="bar b-30" style="width:${w(s.share_30d_ago)}"></div></div>
        <div class="shnum"><b>${s.share.toFixed(1)}%</b><br><span class="${cls(s.share_shift_7d)}">${s.share_shift_7d >= 0 ? "+" : ""}${s.share_shift_7d.toFixed(2)} pts 7d</span> · <span class="${cls(s.share_shift_30d)}">${s.share_shift_30d >= 0 ? "+" : ""}${s.share_shift_30d.toFixed(2)} 30d</span></div></div>`;
    }).join("");

  const maxEx = Math.max(10, ...S.flatMap((s) => [Math.abs(s.excess_7d || 0), Math.abs(s.excess_30d || 0)]));
  const ax = (v) => { if (v == null) return '<div class="axis"></div>'; const w = (Math.abs(v) / maxEx) * 50; const left = v >= 0 ? 50 : 50 - w;
    return `<div class="axis"><span style="left:${left}%;width:${w}%;background:var(${v >= 0 ? "--up" : "--dn"})"></span><em style="${v >= 0 ? "left:" + (50 + w + 1) : "right:" + (100 - left + 1)}%">${pct(v)}</em></div>`; };
  $("#excess").innerHTML = '<div class="exrow" style="color:var(--mut)"><div></div><div>7 days vs set (' + pct(d.universe.return_7d) + ')</div><div>30 days vs set (' + pct(d.universe.return_30d) + ')</div></div>' +
    [...S].sort((a, b) => (b.excess_7d || 0) - (a.excess_7d || 0)).map((s) => `<div class="exrow"><div class="shname">${esc(s.name)}</div>${ax(s.excess_7d)}${ax(s.excess_30d)}</div>`).join("");

  $("#care tbody").innerHTML = S.map((s) => `<tr><td>${esc(s.name)}</td><td>${s.tokens}</td><td>${usd(s.market_cap)}</td><td class="${s.breadth_7d < 20 ? "dn" : ""}">${s.breadth_7d.toFixed(0)}%</td><td class="${s.top_token_share >= 60 ? "dn" : ""}">${esc(s.top_token)} · ${s.top_token_share.toFixed(0)}%</td><td>${(s.volume_24h / s.market_cap * 100).toFixed(1)}%</td></tr>`).join("");

  $("#top-body").innerHTML = S.map((s) => `<div class="sec"><h3>${esc(s.name)}</h3>${s.top.map((t) => `<div class="tk"><a href="https://solscan.io/token/${esc(t.mint)}" target="_blank" rel="noopener">${esc(t.symbol)}</a><span>${usd(t.market_cap)} · <b class="${cls(t.chg_7d)}">${pct(t.chg_7d)}</b></span></div>`).join("")}</div>`).join("");

  // ---- wallet exposure (read-only) ----
  const TOKEN_PROGRAMS = ["TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"];
  async function rpc(url, method, params) {
    const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }) });
    const j = await r.json(); if (j.error) throw new Error(j.error.message || "RPC error"); return j.result;
  }
  async function analyse(addr) {
    const out = $("#wallet-out"); out.innerHTML = "<p class='fine'>reading token accounts…</p>";
    try {
      const url = $("#rpc").value.trim(); const held = new Map();
      for (const prog of TOKEN_PROGRAMS) {
        const res = await rpc(url, "getTokenAccountsByOwner", [addr, { programId: prog }, { encoding: "jsonParsed" }]);
        for (const a of res.value) { const i = a.account.data.parsed.info; const amt = i.tokenAmount.uiAmount || 0; if (amt > 0) held.set(i.mint, (held.get(i.mint) || 0) + amt); }
      }
      const by = {}; let tracked = 0, other = 0, n = 0;
      for (const [mint, amt] of held) { const t = d.tokens[mint]; if (!t) { other++; continue; } n++; const v = amt * t.p; tracked += v; for (const s of t.sec) by[s] = (by[s] || 0) + v; }
      const rows = Object.entries(by).sort((a, b) => b[1] - a[1]);
      out.innerHTML = `<p>${held.size} token accounts with a balance · ${n} match the tracked set (value ${usd(tracked)}) · ${other} not in the set (SOL, stablecoins, excluded or unlisted tokens).</p>` +
        (rows.length ? rows.map(([s, v]) => `<div class="wl"><div class="shname">${esc(s)}</div><div><div class="bar" style="width:${(v / rows[0][1] * 100).toFixed(1)}%"></div></div><div class="shnum">${usd(v)} · ${(v / tracked * 100).toFixed(0)}%</div></div>`).join("") + "<p class='fine'>A token in several sectors is counted in each. Prices from the snapshot above.</p>" : "<p class='fine'>No tracked tokens in this wallet.</p>");
    } catch (e) { out.innerHTML = "<p class='err'>" + esc(e.message) + " - the public RPC rate-limits browsers; paste your own RPC URL above.</p>"; }
  }
  $("#go").onclick = () => { const a = $("#addr").value.trim(); if (a) analyse(a); };
  $("#connect").onclick = async () => {
    const p = window.phantom?.solana || window.solana;
    if (!p) { $("#wallet-out").innerHTML = "<p class='err'>No Solana wallet found in this browser. Paste an address instead.</p>"; return; }
    try { const r = await p.connect(); const a = r.publicKey.toString(); $("#addr").value = a; analyse(a); } catch (e) { $("#wallet-out").innerHTML = "<p class='err'>Connection cancelled.</p>"; }
  };
})();
