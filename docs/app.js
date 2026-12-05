/* Solana Sector Compass - static front end. No framework, no build step. */
(async function () {
  "use strict";
  const $ = (s) => document.querySelector(s);
  const esc = (s) => String(s).replace(/[&<>"]/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;" }[c]));
  const pct = (x, d = 1) => (x == null ? "n/a" : (x >= 0 ? "+" : "") + x.toFixed(d) + "%");
  const pts = (x) => (x == null ? "n/a" : (x >= 0 ? "+" : "") + x.toFixed(2) + " pts");
  const cls = (x) => (x == null ? "" : x >= 0 ? "up" : "dn");
  const usd = (x) => { if (x == null) return "n/a"; for (const [v, s] of [[1e9, "B"], [1e6, "M"], [1e3, "K"]]) if (Math.abs(x) >= v) return "$" + (x / v).toFixed(1) + s; return "$" + x.toFixed(x < 1 ? 4 : 0); };
  const COLORS = ["#7c9cff", "#14f195", "#f5b94a", "#ff6b9e", "#5ad1ff", "#b48cff", "#ff8a5c"];
  const WHY = {
    rotation: "30-day change in share of the benchmark. Share removes the market-wide move.",
    momentum: "Relative rotation quadrant. Leading/Improving = +1, Weakening = 0, Lagging = -1.",
    breadth: "% of constituents above their 20-day average. >=60% = +1, <=30% = -1.",
    narrative: "Solana sector vs the same category on all chains over 24h (>=+1 pt = +1), or a token trending on Coingecko.",
    concentration: "Effective number of tokens (1/HHI). >=4 = +1, <=2 = -1: a one-token sector is not a sector.",
  };
  const tip = $("#tip");
  const showTip = (e, html) => { tip.innerHTML = html; tip.style.opacity = 1; const x = Math.min(e.clientX + 14, innerWidth - 300); tip.style.left = x + "px"; tip.style.top = e.clientY + 14 + "px"; };
  const hideTip = () => (tip.style.opacity = 0);

  let d, note;
  try {
    [d, note] = await Promise.all(["data/latest.json", "data/note.json"].map((u) => fetch(u, { cache: "no-store" }).then((r) => { if (!r.ok) throw new Error(u + " " + r.status); return r.json(); })));
  } catch (e) {
    $("#fresh").textContent = "snapshot unavailable"; $("#fresh").className = "pill stale";
    $("#note-body").innerHTML = "<li class='err'>Could not load the snapshot (" + esc(e.message) + "). Run <code>python -m compass.build</code>.</li>";
    return;
  }
  const S = d.sectors;
  const color = {}; S.forEach((s, i) => (color[s.name] = COLORS[i % COLORS.length]));
  const sw = (n) => `<span class="sw" style="background:${color[n]}"></span>`;

  // freshness
  const ageH = (Date.now() - Date.parse(d.generated_at)) / 36e5;
  const fresh = $("#fresh");
  fresh.textContent = (ageH < 36 ? "Fresh · " : "Stale · ") + (ageH < 1 ? Math.round(ageH * 60) + " min ago" : ageH < 48 ? Math.round(ageH) + " h ago" : Math.round(ageH / 24) + " days ago");
  fresh.className = "pill " + (ageH < 36 ? "ok" : "stale");
  fresh.title = "Snapshot " + d.generated_at;

  // KPIs
  const lead = S.filter((s) => s.rrg && s.rrg.quadrant === "Leading").map((s) => s.name);
  const best = [...S].sort((a, b) => b.score - a.score)[0];
  $("#kpis").innerHTML = [
    ["Tracked tokens", d.universe.tokens, d.multichain_left_out + " multi-chain left out"],
    ["Tracked market cap", usd(d.universe.market_cap), "Solana-only"],
    ["Set, 7 days", `<span class="${cls(d.universe.return_7d)}">${pct(d.universe.return_7d)}</span>`, "30d " + pct(d.universe.return_30d)],
    ["SOL, 7 days", d.solana ? `<span class="${cls(d.solana.chg_7d)}">${pct(d.solana.chg_7d)}</span>` : "n/a", d.solana ? "$" + d.solana.price.toFixed(2) : ""],
    (() => { const q = ["Leading", "Improving", "Weakening", "Lagging"].map((k) => [k, S.filter((s) => s.rrg && s.rrg.quadrant === k).length]).filter((x) => x[1]);
      return ["Rotation now", q.length ? q[0][1] + " " + q[0][0].toLowerCase() : "n/a", q.slice(1).map((x) => x[1] + " " + x[0].toLowerCase()).join(" · ")]; })(),
    ["Best signal score", esc(best.name), (best.score >= 0 ? "+" : "") + best.score + " of 5"],
  ].map(([k, v, s]) => `<div class="kpi"><small>${k}</small><b>${v}</b><span>${s}</span></div>`).join("");

  // note
  $("#note-body").innerHTML = note.items.map((i) => `<li><span class="k">${esc(i.kind)}</span>${esc(i.text)}${i.why ? `<span class="w">Why it matters: ${esc(i.why)}</span>` : ""}</li>`).join("");

  // signal board
  const sig = (v) => `<span class="dot ${v}">${{ pos: "+1", neg: "−1", neutral: "0", na: "n/a" }[v]}</span>`;
  const cols = ["rotation", "momentum", "breadth", "narrative", "concentration"];
  $("#board").innerHTML = `<thead><tr><th>Sector</th>${cols.map((c) => `<th title="${esc(WHY[c])}">${c[0].toUpperCase() + c.slice(1)}</th>`).join("")}<th title="Sum of the five signals">Score</th></tr></thead><tbody>` +
    [...S].sort((a, b) => b.score - a.score).map((s) => {
      const detail = { rotation: pts(s.share_shift_30d), momentum: s.rrg ? s.rrg.quadrant : "n/a", breadth: s.breadth_sma20 == null ? "n/a" : s.breadth_sma20.toFixed(0) + "% above 20d",
        narrative: s.trending_hits.length ? "trending: " + s.trending_hits.join(", ") : s.global ? pts(s.global.gap_24h) + " vs all chains" : "n/a", concentration: s.effective_n == null ? "n/a" : s.effective_n.toFixed(1) + " eff. tokens" };
      return `<tr><td>${sw(s.name)}<b>${esc(s.name)}</b></td>${cols.map((c) => `<td title="${esc(detail[c])}">${sig(s.signals[c])}<div class="hint">${esc(detail[c])}</div></td>`).join("")}<td class="score ${s.score > 0 ? "up" : s.score < 0 ? "dn" : ""}">${s.score > 0 ? "+" : ""}${s.score}</td></tr>`;
    }).join("") + "</tbody>";

  // RRG scatter
  (function () {
    const P = S.filter((s) => s.rrg);
    const W = 560, H = 440, m = { l: 30, r: 16, t: 16, b: 30 };
    const all = P.flatMap((s) => [s.rrg, ...s.rrg.tail]);
    const span = (k) => Math.max(2, ...all.map((p) => Math.abs(p[k] - 100))) * 1.15;
    const sx = span("x"), sy = span("y");
    const X = (v) => m.l + ((v - (100 - sx)) / (2 * sx)) * (W - m.l - m.r);
    const Y = (v) => H - m.b - ((v - (100 - sy)) / (2 * sy)) * (H - m.t - m.b);
    let g = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Relative rotation graph">`;
    const q = [["Improving", m.l, m.t, "rgba(124,156,255,.06)", "#7c9cff"], ["Leading", X(100), m.t, "rgba(47,211,154,.06)", "#2fd39a"], ["Lagging", m.l, Y(100), "rgba(255,107,120,.06)", "#ff6b78"], ["Weakening", X(100), Y(100), "rgba(245,185,74,.06)", "#f5b94a"]];
    for (const [n, x, y, f, c] of q) { g += `<rect x="${x}" y="${y}" width="${X(100) - m.l}" height="${Y(100) - m.t}" fill="${f}"/><text x="${x + 8}" y="${y + 18}" class="q" style="fill:${c}">${n}</text>`; }
    g += `<line x1="${X(100)}" x2="${X(100)}" y1="${m.t}" y2="${H - m.b}" stroke="#2a3542"/><line y1="${Y(100)}" y2="${Y(100)}" x1="${m.l}" x2="${W - m.r}" stroke="#2a3542"/>`;
    g += `<text x="${W - m.r}" y="${H - 8}" text-anchor="end">relative strength →</text><text x="12" y="${m.t + 4}" transform="rotate(-90 12 ${m.t + 4})" text-anchor="end">momentum →</text>`;
    const dots = []; let lbl = "";
    for (const s of P) {
      const pts_ = [...s.rrg.tail, s.rrg].map((p) => [X(p.x), Y(p.y)]);
      // smooth tail (Catmull-Rom -> cubic Bezier), fading towards the past
      for (let i = 0; i < pts_.length - 1; i++) {
        const p0 = pts_[Math.max(0, i - 1)], p1 = pts_[i], p2 = pts_[i + 1], p3 = pts_[Math.min(pts_.length - 1, i + 2)];
        const c1 = [p1[0] + (p2[0] - p0[0]) / 6, p1[1] + (p2[1] - p0[1]) / 6], c2 = [p2[0] - (p3[0] - p1[0]) / 6, p2[1] - (p3[1] - p1[1]) / 6];
        const op = 0.15 + (0.6 * (i + 1)) / (pts_.length - 1);
        g += `<path d="M${p1} C${c1} ${c2} ${p2}" fill="none" stroke="${color[s.name]}" stroke-width="2.2" stroke-opacity="${op.toFixed(2)}" stroke-linecap="round"/>`;
      }
      pts_.slice(0, -1).forEach((p, i) => (g += `<circle cx="${p[0]}" cy="${p[1]}" r="2.6" fill="${color[s.name]}" fill-opacity="${(0.25 + (0.5 * i) / pts_.length).toFixed(2)}"/>`));
      const [lx, ly] = pts_[pts_.length - 1];
      dots.push({ s, lx, ly });
    }
    // label placement: first candidate box that hits no other dot or label and stays inside the plot
    const boxes = [];
    const hits = (b) => boxes.some((o) => b.x < o.x + o.w && b.x + b.w > o.x && b.y < o.y + o.h && b.y + b.h > o.y) ||
      dots.some((dd) => dd.lx > b.x - 7 && dd.lx < b.x + b.w + 7 && dd.ly > b.y - 7 && dd.ly < b.y + b.h + 7);
    for (const { s, lx, ly } of dots) {
      const tw = s.name.length * 6.9 + 4;
      const cands = [[lx + 11, ly - 7, "start"], [lx - 11 - tw, ly - 7, "end"], [lx - tw / 2, ly - 25, "mid"], [lx - tw / 2, ly + 11, "mid"],
        [lx + 11, ly - 21, "start"], [lx + 11, ly + 7, "start"], [lx - 11 - tw, ly - 21, "end"], [lx - 11 - tw, ly + 7, "end"]];
      let pick = cands.find(([x, y]) => x > m.l && x + tw < W - m.r && y > m.t && y + 14 < H - m.b && !hits({ x, y, w: tw, h: 14 })) || cands[0];
      boxes.push({ x: pick[0], y: pick[1], w: tw, h: 14 });
      g += `<circle class="hot" data-n="${esc(s.name)}" cx="${lx}" cy="${ly}" r="7" fill="${color[s.name]}" stroke="#0a0d12" stroke-width="2"/>`;
      lbl += `<text x="${pick[0] + 2}" y="${pick[1] + 11}" class="lbl" style="paint-order:stroke;stroke:#121821;stroke-width:3px">${esc(s.name)}</text>`;
    }
    $("#rrg").innerHTML = g + lbl + "</svg>";
    $("#rrg").querySelectorAll(".hot").forEach((c) => {
      const s = S.find((x) => x.name === c.dataset.n);
      c.addEventListener("mousemove", (e) => showTip(e, `<b>${esc(s.name)}</b> · ${s.rrg.quadrant}<br>RS ratio ${s.rrg.x.toFixed(2)} · momentum ${s.rrg.y.toFixed(2)}<br>Index 30d ${pct(s.ret_30d_idx)} vs benchmark ${pct(d.benchmark.ret_30d)}`));
      c.addEventListener("mouseleave", hideTip);
    });
  })();

  // share bars
  const maxShare = Math.max(...S.flatMap((s) => [s.share, s.share_7d_ago_est, s.share_30d_ago_est]));
  $("#shares").innerHTML = S.map((s) => {
    const w = (v) => Math.max(1, (v / maxShare) * 100).toFixed(1) + "%";
    return `<div class="shrow"><div class="shname">${sw(s.name)}${esc(s.name)}</div><div class="bar3">
      <div class="b" style="width:${w(s.share)};background:${color[s.name]}"></div><div class="b" style="width:${w(s.share_7d_ago_est)};background:${color[s.name]};opacity:.45"></div><div class="b" style="width:${w(s.share_30d_ago_est)};background:${color[s.name]};opacity:.2"></div></div>
      <div class="shnum"><b>${s.share.toFixed(1)}%</b><span class="${cls(s.share - s.share_30d_ago_est)}">${pts(s.share - s.share_30d_ago_est)} 30d</span></div></div>`;
  }).join("") + `<p class="hint">Bars: now · 7 days ago · 30 days ago (estimated from price change). Shares can add to more than 100% because a token can be in two sectors.</p>`;

  // line chart
  const hidden = new Set();
  function lines(kind) {
    const W = 1100, H = 380, m = { l: 46, r: 150, t: 14, b: 30 };
    const series = S.map((s) => ({ name: s.name, days: s.history.days, v: s.history[kind] })).filter((x) => x.days.length);
    if (kind === "index") series.push({ name: "Benchmark", days: d.benchmark.days, v: d.benchmark.index, bench: true });
    const days = [...new Set(series.flatMap((x) => x.days))].sort();
    if (!days.length) { $("#lines").innerHTML = "<p class='muted'>No history yet.</p>"; return; }
    const vis = series.filter((x) => !hidden.has(x.name));
    const vals = vis.flatMap((x) => x.v.filter((v) => v != null));
    let lo = Math.min(...vals), hi = Math.max(...vals); const pad = (hi - lo) * 0.08 || 1; lo -= pad; hi += pad;
    const X = (dd) => m.l + (days.indexOf(dd) / (days.length - 1)) * (W - m.l - m.r);
    const Y = (v) => H - m.b - ((v - lo) / (hi - lo)) * (H - m.t - m.b);
    let g = `<svg viewBox="0 0 ${W} ${H}" role="img" aria-label="Sector ${kind} chart">`;
    for (let i = 0; i <= 4; i++) { const v = lo + ((hi - lo) * i) / 4; g += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(v)}" y2="${Y(v)}" stroke="#1f2833"/><text x="${m.l - 8}" y="${Y(v) + 4}" text-anchor="end">${kind === "share" ? v.toFixed(0) + "%" : v.toFixed(0)}</text>`; }
    [0, Math.floor(days.length / 3), Math.floor((2 * days.length) / 3), days.length - 1].forEach((i) => (g += `<text x="${X(days[i])}" y="${H - 8}" text-anchor="middle">${days[i].slice(5)}</text>`));
    const ends = [];
    for (const sr of vis) {
      const p = sr.days.map((dd, i) => (sr.v[i] == null ? null : [X(dd), Y(sr.v[i])])).filter(Boolean);
      const c = sr.bench ? "#8f9bab" : color[sr.name];
      g += `<polyline points="${p.map((q) => q.map((n) => n.toFixed(1)).join(",")).join(" ")}" fill="none" stroke="${c}" stroke-width="${sr.bench ? 1.6 : 2.2}" ${sr.bench ? 'stroke-dasharray="5 4"' : ""} stroke-linejoin="round"/>`;
      const l = p[p.length - 1]; ends.push({ x: l[0], y: l[1], c, n: sr.name, v: sr.v[sr.v.length - 1] });
    }
    ends.sort((a, b) => a.y - b.y);
    for (let i = 1; i < ends.length; i++) if (ends[i].y - ends[i - 1].y < 15) ends[i].y = ends[i - 1].y + 15;
    for (const e of ends) g += `<text x="${e.x + 8}" y="${e.y + 4}" style="fill:${e.c};font-weight:600">${esc(e.n.split(" ")[0])} ${kind === "share" ? e.v.toFixed(1) + "%" : e.v.toFixed(0)}</text>`;
    g += `<line id="cross" x1="0" x2="0" y1="${m.t}" y2="${H - m.b}" stroke="#5d6878" stroke-dasharray="3 3" opacity="0"/><rect id="hit" x="${m.l}" y="${m.t}" width="${W - m.l - m.r}" height="${H - m.t - m.b}" fill="transparent"/>`;
    $("#lines").innerHTML = g + "</svg>";
    const svg = $("#lines svg"), cross = svg.querySelector("#cross");
    svg.querySelector("#hit").addEventListener("mousemove", (e) => {
      const r = svg.getBoundingClientRect(); const x = ((e.clientX - r.left) / r.width) * W;
      const i = Math.max(0, Math.min(days.length - 1, Math.round(((x - m.l) / (W - m.l - m.r)) * (days.length - 1)))); const dd = days[i];
      cross.setAttribute("x1", X(dd)); cross.setAttribute("x2", X(dd)); cross.setAttribute("opacity", 1);
      const rows = vis.map((sr) => { const k = sr.days.indexOf(dd); return k < 0 || sr.v[k] == null ? null : [sr, sr.v[k]]; }).filter(Boolean).sort((a, b) => b[1] - a[1]);
      showTip(e, `<b>${dd}</b><br>` + rows.map(([sr, v]) => `<span class="sw" style="background:${sr.bench ? "#8f9bab" : color[sr.name]}"></span>${esc(sr.name)}: ${kind === "share" ? v.toFixed(1) + "%" : v.toFixed(1)}`).join("<br>"));
    });
    svg.querySelector("#hit").addEventListener("mouseleave", () => { cross.setAttribute("opacity", 0); hideTip(); });
    $("#legend").innerHTML = series.map((sr) => `<button data-n="${esc(sr.name)}" class="${hidden.has(sr.name) ? "off" : ""}"><span class="sw" style="background:${sr.bench ? "#8f9bab" : color[sr.name]}"></span>${esc(sr.name)}</button>`).join("");
    $("#legend").querySelectorAll("button").forEach((b) => (b.onclick = () => { hidden.has(b.dataset.n) ? hidden.delete(b.dataset.n) : hidden.add(b.dataset.n); lines(kind); }));
  }
  let kind = "index"; lines(kind);
  $("#trend-tabs").querySelectorAll("button").forEach((b) => (b.onclick = () => { $("#trend-tabs .on").classList.remove("on"); b.classList.add("on"); kind = b.dataset.k; lines(kind); }));

  // breadth / concentration / narrative table
  $("#care").innerHTML = `<thead><tr><th>Sector</th><th title="Tokens in the sector">Tokens</th><th>Market cap</th><th title="Share of constituents above their 20-day average">Above 20d avg</th><th title="Share of tokens up over 7 days">Up 7d</th><th title="1 / Herfindahl index">Eff. tokens</th><th>Largest token</th><th title="Solana sector 24h minus the all-chain Coingecko category">vs all-chain 24h</th><th title="24h volume / market cap">Turnover</th><th title="Constituents with history and their share of sector cap">History coverage</th></tr></thead><tbody>` +
    S.map((s) => `<tr><td>${sw(s.name)}${esc(s.name)}</td><td>${s.tokens}</td><td>${usd(s.market_cap)}</td>
      <td class="${s.breadth_sma20 >= 60 ? "up" : s.breadth_sma20 <= 30 ? "dn" : ""}">${s.breadth_sma20 == null ? "n/a" : s.breadth_sma20.toFixed(0) + "%"}</td>
      <td>${s.up_7d_pct == null ? "n/a" : s.up_7d_pct.toFixed(0) + "%"}</td>
      <td class="${s.effective_n <= 2 ? "dn" : s.effective_n >= 4 ? "up" : ""}">${s.effective_n == null ? "n/a" : s.effective_n.toFixed(1)}</td>
      <td>${esc(s.top_token)} · ${s.top_token_share.toFixed(0)}%</td>
      <td class="${cls(s.global && s.global.gap_24h)}">${s.global ? pts(s.global.gap_24h) : "n/a"}</td>
      <td>${s.turnover == null ? "n/a" : s.turnover.toFixed(1) + "%"}</td>
      <td>${s.constituents} · ${s.coverage.toFixed(0)}%</td></tr>`).join("") + "</tbody>";

  // top tokens
  $("#top-body").innerHTML = S.map((s) => `<div class="sec"><h3>${sw(s.name)}${esc(s.name)}</h3>${s.top.map((t) => `<div class="tk"><a href="https://solscan.io/token/${esc(t.mint)}" target="_blank" rel="noopener" style="color:${color[s.name]}">${esc(t.symbol)}</a><span>${usd(t.market_cap)} · <b class="${cls(t.chg_7d)}">${pct(t.chg_7d)}</b> 7d</span></div>`).join("")}</div>`).join("");

  // sources
  const api = d.api || {};
  $("#apiinfo").textContent = `snapshot ${d.generated_at.replace("T", " ").replace("+00:00", " UTC")} · ${(api.calls || 0) + (api.cache_hits || 0)} API requests (${api.cache_hits || 0} from cache) · ${api.keyed ? "keyed" : "public API"}`;
  $("#sources").innerHTML = Object.entries(d.sources || {}).map(([k, v]) => `<span class="src ${v.ok ? "ok" : "bad"}" title="${esc(v.error || (v.failed && v.failed.length ? "failed: " + v.failed.join(", ") : "ok"))}">${esc(k)}${v.tokens ? " · " + v.tokens + " tokens" : ""}</span>`).join("");

  // wallet check (read-only)
  const PROGRAMS = ["TokenkegQfeZyiNwAJbNbGKPFXCWuBvf9Ss623VQ5DA", "TokenzQdBNbLqP5VEhdkAS6EPFLC1PHnBqCXEpPxuEb"];
  const isAddr = (a) => /^[1-9A-HJ-NP-Za-km-z]{32,44}$/.test(a);
  async function rpc(url, method, params) {
    const r = await fetch(url, { method: "POST", headers: { "content-type": "application/json" }, body: JSON.stringify({ jsonrpc: "2.0", id: 1, method, params }) });
    if (!r.ok && r.status !== 200) throw new Error("RPC HTTP " + r.status);
    const j = await r.json(); if (j.error) throw new Error(j.error.message || "RPC error"); return j.result;
  }
  async function analyse(addr) {
    const out = $("#wallet-out");
    if (!isAddr(addr)) { out.innerHTML = "<p class='err'>That does not look like a Solana address.</p>"; return; }
    out.innerHTML = "<p class='muted'>Reading token accounts…</p>";
    try {
      const url = $("#rpc").value.trim(); const held = new Map();
      for (const prog of PROGRAMS) {
        const res = await rpc(url, "getTokenAccountsByOwner", [addr, { programId: prog }, { encoding: "jsonParsed" }]);
        for (const a of res.value) { const i = a.account.data.parsed.info; const amt = i.tokenAmount.uiAmount || 0; if (amt > 0) held.set(i.mint, (held.get(i.mint) || 0) + amt); }
      }
      const by = {}; let tracked = 0, other = 0, n = 0;
      for (const [mint, amt] of held) { const t = d.tokens[mint]; if (!t) { other++; continue; } n++; const v = amt * t.p; tracked += v; for (const s of t.sec) by[s] = (by[s] || 0) + v; }
      const rows = Object.entries(by).sort((a, b) => b[1] - a[1]);
      out.innerHTML = `<p>${held.size} token accounts with a balance · <b>${n}</b> in the tracked set (${usd(tracked)}) · ${other} outside it (SOL, stablecoins, excluded or unlisted tokens).</p>` +
        (rows.length ? rows.map(([s, v]) => `<div class="wl"><div class="shname">${sw(s)}${esc(s)}</div><div><div class="b" style="width:${((v / rows[0][1]) * 100).toFixed(1)}%;background:${color[s]}"></div></div><div class="shnum">${usd(v)} · ${((v / tracked) * 100).toFixed(0)}%</div></div>`).join("") + "<p class='hint'>A token in several sectors counts in each. Prices from this snapshot.</p>" : "<p class='muted'>No tracked tokens in this wallet.</p>");
    } catch (e) { out.innerHTML = "<p class='err'>" + esc(e.message) + ". The public RPC often rate-limits browsers; paste your own RPC URL above.</p>"; }
  }
  $("#go").onclick = () => analyse($("#addr").value.trim());
  $("#addr").addEventListener("keydown", (e) => e.key === "Enter" && analyse($("#addr").value.trim()));
  $("#connect").onclick = async () => {
    const p = (window.phantom && window.phantom.solana) || window.solana;
    if (!p) { $("#wallet-out").innerHTML = "<p class='err'>No Solana wallet found in this browser. Paste an address instead.</p>"; return; }
    try { const r = await p.connect(); const a = r.publicKey.toString(); $("#addr").value = a; analyse(a); } catch (e) { $("#wallet-out").innerHTML = "<p class='err'>Connection cancelled.</p>"; }
  };
})();
