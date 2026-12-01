// 2026 local elections (data/election.json, docs/DATA_CONTRACTS.md "election.json"): the party strip in the top
// bar, the mayor and council sections of the county / city panels, and the national election report.
//
// Every number here is the CEC's own count (中央選舉委員會 115 年地方公職人員選舉), aggregated by the pipeline
// (pipeline/sources/cec_2026.py). Nothing is estimated: a county without a result shows "無資料".
import { esc, int } from "../format.js";

const pct = (v, d = 1) => (v == null ? "–" : `${(v * 100).toFixed(d)}%`);

export function partyIndex(election) {
  const m = new Map();
  for (const p of election?.parties || []) m.set(p.id, p);
  return m;
}

const partyOf = (idx, id) => idx.get(id) || { id, name: id || "無黨籍", short: id || "無黨籍", color: "#8a8f98" };

export function partyChip(p, extra = "") {
  return `<span class="party-chip" style="--pc:${esc(p.color)}"><i></i>${esc(p.short || p.name)}${extra}</span>`;
}

/** A stacked horizontal bar of {party: n}, largest first; `title` per segment. */
export function seatBar(idx, counts, total, unit = "席") {
  const rows = Object.entries(counts || {}).filter(([, n]) => n > 0).sort((a, b) => b[1] - a[1]);
  const sum = total || rows.reduce((s, [, n]) => s + n, 0) || 1;
  const segs = rows.map(([id, n]) => {
    const p = partyOf(idx, id);
    return `<span class="sb-seg" style="flex:${n};background:${esc(p.color)}" title="${esc(p.name)}：${int(n)} ${unit}（${pct(n / sum)}）"></span>`;
  }).join("");
  const legend = rows.map(([id, n]) => partyChip(partyOf(idx, id), ` <b>${int(n)}</b>`)).join("");
  return `<div class="seat-bar">${segs}</div><div class="party-legend">${legend}</div>`;
}

/** The mayor race of one county: candidates as bars, the winner marked. */
export function mayorHtml(election, code) {
  const rec = election?.mayors?.[code];
  if (!rec) return `<p class="muted">沒有這個縣市的縣市長開票資料。</p>`;
  const idx = partyIndex(election);
  const cands = [...rec.candidates].sort((a, b) => b.votes - a.votes);
  const top = cands[0]?.votes || 1;
  const rows = cands.map((c) => {
    const p = partyOf(idx, c.party);
    return `<div class="cand${c.elected ? " won" : ""}">
      <div class="cand-head"><span class="cand-name">${c.elected ? "✔ " : ""}${esc(c.name)}</span>${partyChip(p)}<span class="cand-pct">${pct(c.share)}</span></div>
      <div class="cand-bar"><span style="width:${(100 * c.votes / top).toFixed(1)}%;background:${esc(p.color)}"></span></div>
      <div class="cand-votes muted">${int(c.votes)} 票</div></div>`;
  }).join("");
  const margin = cands.length > 1 ? cands[0].share - cands[1].share : null;
  const facts = [
    rec.turnout != null && `投票率 <b>${pct(rec.turnout)}</b>`,
    margin != null && `差距 <b>${(margin * 100).toFixed(1)}</b> 個百分點`,
    rec.electorate != null && `選舉人 ${int(rec.electorate)}`,
  ].filter(Boolean).join(" · ");
  return `<div class="cands">${rows}</div>${facts ? `<p class="muted el-facts">${facts}</p>` : ""}`;
}

/** The council of one county: seats by party (and votes by party when known). */
export function councilHtml(election, code) {
  const rec = election?.councils?.[code];
  if (!rec) return `<p class="muted">沒有這個縣市的議員選舉資料。</p>`;
  const idx = partyIndex(election);
  const seats = Object.fromEntries(Object.entries(rec.by_party).map(([k, v]) => [k, v.seats]));
  const majority = Math.floor(rec.seats / 2) + 1;
  const lead = Object.entries(seats).sort((a, b) => b[1] - a[1])[0];
  const lp = lead && partyOf(idx, lead[0]);
  const verdict = lead && lead[1] >= majority ? `${esc(lp.short)}單獨過半（${lead[1]} / ${rec.seats}）` : `無政黨單獨過半（過半需 ${majority} 席）`;
  const votes = Object.entries(rec.by_party).filter(([, v]) => v.votes != null).sort((a, b) => b[1].votes - a[1].votes);
  const voteRows = votes.length
    ? `<table class="el-table"><thead><tr><th>政黨</th><th>席次</th><th>得票</th><th>得票率</th></tr></thead><tbody>${votes.map(([id, v]) =>
      `<tr><td>${partyChip(partyOf(idx, id))}</td><td>${int(v.seats)}</td><td>${int(v.votes)}</td><td>${pct(v.share)}</td></tr>`).join("")}</tbody></table>`
    : "";
  return `${seatBar(idx, seats, rec.seats)}<p class="el-verdict">${verdict}</p>${voteRows}`;
}

/** Panel sections for a county (statePanel / cityPanel). */
export function electionSections(election, code) {
  if (!election || !code) return [];
  return [
    { title: "2026 縣市長選舉", html: mayorHtml(election, code) },
    { title: "2026 縣市議員選舉", html: councilHtml(election, code) },
  ];
}

// --- top bar -----------------------------------------------------------------------------------------------------

export function renderElectionStrip(election, onOpen) {
  const host = document.getElementById("election-strip");
  if (!host || !election) return;
  const idx = partyIndex(election);
  const tally = election.summary?.mayors || {};
  const rows = Object.entries(tally).sort((a, b) => b[1] - a[1]);
  host.innerHTML = `<button type="button" class="el-strip" aria-haspopup="dialog" aria-controls="election-report"
    title="2026 縣市長當選席次（中選會開票結果）。點選檢視選情總覽。">
    <span class="el-strip-label">縣市長</span>${rows.map(([id, n]) => {
      const p = partyOf(idx, id);
      return `<span class="el-strip-item" style="--pc:${esc(p.color)}"><i></i>${esc(p.short)} <b>${n}</b></span>`;
    }).join("")}</button>`;
  host.hidden = false;
  host.querySelector("button").onclick = onOpen;
}

// --- national report ---------------------------------------------------------------------------------------------

export function openElectionReport(election, w, { onCounty, onClose } = {}) {
  const el = document.getElementById("election-report");
  if (!el || !election) return;
  const idx = partyIndex(election);
  const counties = w.raw.states.map((s, i) => ({ ...s, i, rec: election.mayors?.[s.fips], council: election.councils?.[s.fips] }));
  const mayorTally = election.summary?.mayors || {};
  const councilTally = election.summary?.council_seats || {};
  const councilTotal = Object.values(councilTally).reduce((a, b) => a + b, 0);
  const pop = election.summary?.population_governed || {};
  const popTotal = Object.values(pop).reduce((a, b) => a + b, 0);
  const rows = counties.map((c) => {
    if (!c.rec) return `<tr><td>${esc(c.name)}</td><td colspan="4" class="muted">無資料</td></tr>`;
    const cs = [...c.rec.candidates].sort((a, b) => b.votes - a.votes);
    const win = cs[0], second = cs[1];
    const p = partyOf(idx, win.party);
    const margin = second ? (win.share - second.share) * 100 : null;
    return `<tr data-county="${c.i}" tabindex="0"><td><b>${esc(c.name)}</b></td><td>${esc(win.name)}</td><td>${partyChip(p)}</td>
      <td class="num">${pct(win.share)}</td><td class="num">${margin == null ? "同額" : `+${margin.toFixed(1)}`}</td></tr>`;
  }).join("");
  el.innerHTML = `
    <div class="er-head"><h2>🗳️ 2026 地方選舉 · 政黨版圖</h2>
      <button class="icon-btn er-close" aria-label="關閉">✕</button></div>
    <p class="muted">${esc(election.vintage || "")}。地圖上縣市的疆界色＝當選縣市長的政黨。</p>
    <section><h3>縣市長（22 席）</h3>${seatBar(idx, mayorTally, 22)}
      ${popTotal ? `<h4>執政人口</h4>${seatBar(idx, pop, popTotal, "人")}` : ""}</section>
    <section><h3>縣市議員（${int(councilTotal)} 席）</h3>${seatBar(idx, councilTally, councilTotal)}</section>
    <section><h3>各縣市長當選人</h3>
      <table class="el-table er-table"><thead><tr><th>縣市</th><th>當選人</th><th>政黨</th><th>得票率</th><th>領先</th></tr></thead><tbody>${rows}</tbody></table>
    </section>
    <p class="muted">資料：中央選舉委員會選舉資料庫／計票資訊網站（${esc((election.files || []).join("、"))}）。得票率＝候選人得票 ÷ 有效票。</p>`;
  el.hidden = false;
  const close = () => { el.hidden = true; onClose?.(); };
  el.querySelector(".er-close").onclick = close;
  el.querySelectorAll("tr[data-county]").forEach((tr) => {
    const go = () => { close(); onCounty?.(+tr.dataset.county); };
    tr.onclick = go;
    tr.onkeydown = (e) => { if (e.key === "Enter") go(); };
  });
}
