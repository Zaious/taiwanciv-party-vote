// 2026 local elections (data/election.json, docs/METHODOLOGY.md):
// - Layer 1 (嚴格版): official CEC registered party only
// - Layer 2 (陣營版): applies consensus/camps_2026.yaml (status="共識" -> camp; status="爭議" -> disputed)
// - User alliance (自組聯盟): client-side only, stored in URL hash (#ally=...), never written to data files.
import { esc, int } from "../format.js";

const pct = (v, d = 1) => (v == null ? "–" : `${(v * 100).toFixed(d)}%`);

const DISPUTED_PARTY = { id: "disputed", name: "陣營爭議", short: "爭議", color: "#d97706" };
const ALLY_COLOR = "#3898e8";
const ALLY_CANDIDATE_IDS = ["kmt", "dpp", "tpp", "ind", "npp"];

export function partyIndex(election) {
  const m = new Map();
  for (const p of election?.parties || []) m.set(p.id, p);
  return m;
}

const partyOf = (idx, id) => idx.get(id) || { id, name: id || "無黨籍", short: id || "無黨籍", color: "#8a8f98" };

export function partyChip(p, extra = "") {
  return `<span class="party-chip" style="--pc:${esc(p.color)}"><i></i>${esc(p.short || p.name)}${extra}</span>`;
}

/** Map a candidate's party id under {campMode, allianceSet}. */
function mapPartyId(strictId, campId, campStatus, campMode, allySet) {
  let pid = strictId;
  if (campMode && campStatus === "共識" && campId) pid = campId;
  else if (campMode && campStatus === "爭議") pid = "disputed";
  if (allySet.size >= 2 && allySet.has(pid)) return "ally";
  return pid;
}

/** Build the active client-side election view from raw election.json + {campMode, alliance, states}. */
export function resolveElection(raw, { campMode = false, alliance = [], states = null } = {}) {
  if (!raw) return null;
  const baseIdx = partyIndex(raw);
  const allyList = [...new Set((alliance || []).filter((id) => baseIdx.has(id)))];
  const allySet = allyList.length >= 2 ? new Set(allyList) : new Set();

  const parties = [...(raw.parties || []), DISPUTED_PARTY];
  if (allySet.size >= 2) {
    const shorts = allyList.map((id) => partyOf(baseIdx, id).short);
    const names = allyList.map((id) => partyOf(baseIdx, id).name);
    parties.unshift({ id: "ally", name: names.join("＋"), short: shorts.join("＋"), color: ALLY_COLOR });
  }

  const rawPopMap = raw.population_by_county || null;
  const popByFips = new Map(
    rawPopMap
      ? Object.entries(rawPopMap)
      : (states || []).map((s) => [s.fips, s.population || 0])
  );
  const mayors = {};
  const summaryMayors = {};
  const summaryPop = {};

  for (const [fips, rec] of Object.entries(raw.mayors || {})) {
    const cands = rec.candidates.map((c) => ({
      ...c,
      strict_party: c.party,
      party: mapPartyId(c.party, c.camp, c.camp_status, campMode, allySet),
    }));
    const win = cands.find((c) => c.elected);
    if (win) {
      summaryMayors[win.party] = (summaryMayors[win.party] || 0) + 1;
      const pop = popByFips.get(fips);
      if (pop) summaryPop[win.party] = (summaryPop[win.party] || 0) + Math.round(pop);
    }
    mayors[fips] = { ...rec, candidates: cands };
  }

  const councils = {};
  const summaryCouncil = {};
  for (const [fips, rec] of Object.entries(raw.councils || {})) {
    const src = campMode && rec.by_camp ? rec.by_camp : rec.by_party;
    const merged = {};
    for (const [pid, v] of Object.entries(src || {})) {
      const mpid = allySet.size >= 2 && allySet.has(pid) ? "ally" : pid;
      if (!merged[mpid]) merged[mpid] = { seats: 0, votes: 0, share: 0 };
      merged[mpid].seats += v.seats || 0;
      merged[mpid].votes += v.votes || 0;
    }
    const valid = rec.valid || 0;
    for (const [pid, v] of Object.entries(merged)) {
      v.share = valid > 0 ? v.votes / valid : null;
      if (v.seats > 0) summaryCouncil[pid] = (summaryCouncil[pid] || 0) + v.seats;
    }
    councils[fips] = { ...rec, by_party: merged };
  }

  return {
    ...raw,
    parties,
    mayors,
    councils,
    summary: {
      mayors: summaryMayors,
      council_seats: summaryCouncil,
      population_governed: Object.keys(summaryPop).length ? summaryPop : raw.summary?.population_governed || {},
    },
    _mode: { campMode, alliance: allyList },
  };
}

/** Check whether a party is unnominated or under-nominated in a township's general (T1) council district. */
export function nominationStatus(rawElection, geoid, pid) {
  const nom = rawElection?.council_nomination?.[geoid];
  if (!nom || !pid) return null;
  const n = nom.n?.[pid] || 0;
  const seats = nom.seats || 0;
  if (n === 0) return { level: "none", n, seats, text: "該議員選區未提名（分票差會失真）" };
  if (n === 1 && seats >= 4) return { level: "low", n, seats, text: `該議員選區僅提名 1 席／應選 ${seats} 席（分票差可能偏高）` };
  return null;
}

/** Dynamically update township election lenses (mayor/council/split) for camp/alliance. */
export function applyElectionToLenses(lensFile, rawElection, w, { campMode = false, alliance = [] } = {}) {
  if (!lensFile?.lenses || !rawElection?.townships) return;
  const baseIdx = partyIndex(rawElection);
  const allyList = [...new Set((alliance || []).filter((id) => baseIdx.has(id)))];
  const allySet = allyList.length >= 2 ? new Set(allyList) : new Set();

  const cats = [
    ...(allySet.size >= 2 ? [{
      id: "ally",
      name: allyList.map((id) => partyOf(baseIdx, id).short).join("＋"),
      color: ALLY_COLOR,
    }] : []),
    ...["kmt", "dpp", "tpp", "ind"].filter((id) => !allySet.has(id) && (id !== "tpp" || baseIdx.has("tpp"))).map((id) => {
      const p = partyOf(baseIdx, id);
      return { id: p.id, name: p.short, color: p.color };
    }),
    ...(campMode ? [DISPUTED_PARTY] : []),
    { id: "other", name: "其他政黨", color: "#8b78b8" },
  ];
  const catIdx = new Map(cats.map((c, i) => [c.id, i]));
  const ramp = cats.map((c) => c.color);
  const otherIdx = catIdx.get("other");

  const fold = (counts) => {
    const out = new Map();
    for (const [pid, v] of Object.entries(counts || {})) {
      const k = allySet.size >= 2 && allySet.has(pid) ? "ally" : pid;
      out.set(k, (out.get(k) || 0) + v);
    }
    return [...out.entries()].sort((a, b) => b[1] - a[1]);
  };
  const foldObj = (counts) => Object.fromEntries(fold(counts));

  const { owner, county: cellCounty, counties } = w.raw;
  const n = owner.length;
  const towns = rawElection.townships;
  const isNat = rawElection.kind === "national";
  const lMayorWin = lensFile.lenses.find((l) => l.id === "mayor_winner");
  const lMayorMargin = lensFile.lenses.find((l) => l.id === "mayor_margin");
  const lPrWin = lensFile.lenses.find((l) => l.id === "pr_winner");
  const lCouncilWin = lensFile.lenses.find((l) => l.id === "council_winner");
  const lCouncilDistWin = lensFile.lenses.find((l) => l.id === "council_dist_winner");
  const lSplitBiv = lensFile.lenses.find((l) => l.id === "split_bivar");
  const lSplitKmt = lensFile.lenses.find((l) => l.id === "split_kmt");
  const lSplitDpp = lensFile.lenses.find((l) => l.id === "split_dpp");
  const lSplitTpp = lensFile.lenses.find((l) => l.id === "split_tpp");
  const lSplitLegKmt = lensFile.lenses.find((l) => l.id === "split_leg_kmt");
  const lSplitLegDpp = lensFile.lenses.find((l) => l.id === "split_leg_dpp");

  const modeLabel = [
    campMode ? "陣營版" : "嚴格版",
    allySet.size >= 2 ? `聯盟：${allyList.map((id) => partyOf(baseIdx, id).short).join("＋")}` : null,
  ].filter(Boolean).join(" · ");

  const vMW = lMayorWin ? new Array(n).fill(null) : null;
  const iMW = lMayorWin ? new Array(n).fill(null) : null;
  const vMM = lMayorMargin ? new Array(n).fill(null) : null;
  const vPW = lPrWin ? new Array(n).fill(null) : null;
  const iPW = lPrWin ? new Array(n).fill(null) : null;
  const vCW = lCouncilWin ? new Array(n).fill(null) : null;
  const iCW = lCouncilWin ? new Array(n).fill(null) : null;
  const vCDW = lCouncilDistWin ? new Array(n).fill(null) : null;
  const iCDW = lCouncilDistWin ? new Array(n).fill(null) : null;
  const vSB = lSplitBiv ? new Array(n).fill(null) : null;
  const vSK = lSplitKmt ? new Array(n).fill(null) : null;
  const vSD = lSplitDpp ? new Array(n).fill(null) : null;
  const vST = lSplitTpp ? new Array(n).fill(null) : null;
  const vSLK = lSplitLegKmt ? new Array(n).fill(null) : null;
  const vSLD = lSplitLegDpp ? new Array(n).fill(null) : null;

  const intensityOf = (margin) => 0.36 + 0.64 * Math.min(1, Math.max(0, margin / 0.35));
  const cdMap = rawElection.council_districts || {};
  const cdStats = rawElection.council_district_stats || {};

  const kmtKey = allySet.size >= 2 && allySet.has("kmt") ? "ally" : "kmt";
  const dppKey = allySet.size >= 2 && allySet.has("dpp") ? "ally" : "dpp";
  const tppKey = allySet.size >= 2 && allySet.has("tpp") ? "ally" : "tpp";

  for (let i = 0; i < n; i++) {
    if (owner[i] < 0) continue;
    const ci = cellCounty[i];
    if (ci < 0 || !counties[ci]) continue;
    const geoid = counties[ci].geoid;
    const tr = towns[geoid];
    if (!tr) continue;
    const mRaw = campMode && tr.mc ? tr.mc : tr.m;
    const cRaw = campMode && tr.cc ? tr.cc : tr.c;
    const prRaw = tr.pr || null;
    const mSorted = fold(mRaw);
    const cSorted = fold(cRaw);
    const prSorted = prRaw ? fold(prRaw) : [];
    if (mSorted.length && mSorted[0][1] > 0) {
      const mMargin = tr.mv > 0 ? (mSorted[0][1] - (mSorted[1]?.[1] || 0)) / tr.mv : 0;
      if (vMW) {
        vMW[i] = catIdx.has(mSorted[0][0]) ? catIdx.get(mSorted[0][0]) : otherIdx;
        iMW[i] = intensityOf(mMargin);
      }
      if (vMM && tr.mv > 0) vMM[i] = Math.round(mMargin * 10000) / 10000;
    }
    if (vPW && prSorted.length && prSorted[0][1] > 0) {
      const pMargin = tr.prv > 0 ? (prSorted[0][1] - (prSorted[1]?.[1] || 0)) / tr.prv : 0;
      vPW[i] = catIdx.has(prSorted[0][0]) ? catIdx.get(prSorted[0][0]) : otherIdx;
      iPW[i] = intensityOf(pMargin);
    }
    if (vCW && cSorted.length && cSorted[0][1] > 0) {
      const cMargin = tr.cv > 0 ? (cSorted[0][1] - (cSorted[1]?.[1] || 0)) / tr.cv : 0;
      vCW[i] = catIdx.has(cSorted[0][0]) ? catIdx.get(cSorted[0][0]) : otherIdx;
      iCW[i] = intensityOf(cMargin);
    }
    if (vCDW) {
      const dkey = cdMap[geoid];
      const ds = dkey && cdStats[dkey];
      const dSorted = ds ? fold(campMode && ds.cc ? ds.cc : ds.c) : cSorted;
      const dValid = ds ? ds.valid : tr.cv;
      if (dSorted.length && dSorted[0][1] > 0) {
        const dMargin = dValid > 0 ? (dSorted[0][1] - (dSorted[1]?.[1] || 0)) / dValid : 0;
        vCDW[i] = catIdx.has(dSorted[0][0]) ? catIdx.get(dSorted[0][0]) : otherIdx;
        iCDW[i] = intensityOf(dMargin);
      }
    }
    const secSorted = isNat ? prSorted : cSorted;
    const secRaw = isNat ? prRaw : cRaw;
    const secV = isNat ? tr.prv : tr.cv;
    if (vSB && mSorted.length && secSorted.length) {
      const mw = mSorted[0][0], sw = secSorted[0][0];
      if (mw === kmtKey) vSB[i] = sw === kmtKey ? 0 : 1;
      else if (mw === dppKey) vSB[i] = sw === dppKey ? 3 : 2;
      else vSB[i] = 4;
    }
    if ((vSK || vSD || vST) && tr.mv > 0 && secV > 0) {
      const mObj = foldObj(mRaw), sObj = foldObj(secRaw);
      if (vSK) vSK[i] = Math.round((((mObj[kmtKey] || 0) / tr.mv) - ((sObj[kmtKey] || 0) / secV)) * 10000) / 100;
      if (vSD) vSD[i] = Math.round((((mObj[dppKey] || 0) / tr.mv) - ((sObj[dppKey] || 0) / secV)) * 10000) / 100;
      if (vST) vST[i] = Math.round((((mObj[tppKey] || 0) / tr.mv) - ((sObj[tppKey] || 0) / secV)) * 10000) / 100;
    }
    if ((vSLK || vSLD) && tr.mv > 0 && tr.cv > 0) {
      const mObj = foldObj(mRaw), cObj = foldObj(cRaw);
      if (vSLK) vSLK[i] = Math.round((((mObj[kmtKey] || 0) / tr.mv) - ((cObj[kmtKey] || 0) / tr.cv)) * 10000) / 100;
      if (vSLD) vSLD[i] = Math.round((((mObj[dppKey] || 0) / tr.mv) - ((cObj[dppKey] || 0) / tr.cv)) * 10000) / 100;
    }
  }

  if (lMayorWin) {
    lMayorWin.categories = cats;
    lMayorWin.ramp = ramp;
    lMayorWin.domain = [0, cats.length - 1];
    lMayorWin.values = vMW;
    lMayorWin.intensity = iMW;
    lMayorWin.note = `色相＝最高票政黨、深淺＝領先差距強度（淺＝激戰、深＝鐵票，目前：${modeLabel}）。`;
  }
  if (lMayorMargin) lMayorMargin.values = vMM;
  if (lPrWin) {
    lPrWin.categories = cats;
    lPrWin.ramp = ramp;
    lPrWin.domain = [0, cats.length - 1];
    lPrWin.values = vPW;
    lPrWin.intensity = iPW;
    lPrWin.note = `全國不分區政黨票最高票政黨，深淺代表領先強度（目前：${modeLabel}）。`;
  }
  if (lCouncilWin) {
    lCouncilWin.categories = cats;
    lCouncilWin.ramp = ramp;
    lCouncilWin.domain = [0, cats.length - 1];
    lCouncilWin.values = vCW;
    lCouncilWin.intensity = iCW;
    lCouncilWin.note = `${isNat ? "區域立委" : "鄉鎮議員"}合計最高票政黨，深淺代表領先強度（目前：${modeLabel}）。`;
  }
  if (lCouncilDistWin) {
    lCouncilDistWin.categories = cats;
    lCouncilDistWin.ramp = ramp;
    lCouncilDistWin.domain = [0, cats.length - 1];
    lCouncilDistWin.values = vCDW;
    lCouncilDistWin.intensity = iCDW;
    lCouncilDistWin.note = `按 ${isNat ? "73 個區域立委選區" : "一般議員選區"}彙總，色相＝最高票政黨、深淺＝該選區領先強度（目前：${modeLabel}）。`;
  }
  if (lSplitBiv) lSplitBiv.values = vSB;
  if (lSplitKmt) lSplitKmt.values = vSK;
  if (lSplitDpp) lSplitDpp.values = vSD;
  if (lSplitTpp) lSplitTpp.values = vST;
  if (lSplitLegKmt) lSplitLegKmt.values = vSLK;
  if (lSplitLegDpp) lSplitLegDpp.values = vSLD;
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
  const campMode = !!election._mode?.campMode;
  const rows = cands.map((c) => {
    const p = partyOf(idx, c.party);
    const campNote = campMode && c.camp_status === "共識" && c.strict_party && c.strict_party !== c.party
      ? `<span class="camp-tag" title="中選會登記：${esc(partyOf(idx, c.strict_party).name)}；依陣營共識本歸屬">共識</span>` : "";
    return `<div class="cand${c.elected ? " won" : ""}">
      <div class="cand-head"><span class="cand-name">${c.elected ? "✔ " : ""}${esc(c.name)}</span>${partyChip(p)}${campNote}<span class="cand-pct">${pct(c.share)}</span></div>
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
  const distDetail = Array.isArray(rec.districts_detail) && rec.districts_detail.length
    ? `<table class="el-table" style="margin-top:8px"><thead><tr><th>選區</th><th>當選人</th><th>政黨</th><th>得票率</th></tr></thead><tbody>${rec.districts_detail.map((d) =>
      `<tr><td>${esc(d.name)}</td><td><b>${esc(d.winner.name)}</b></td><td>${partyChip(partyOf(idx, d.winner.party))}</td><td class="num">${pct(d.winner.share)}</td></tr>`
    ).join("")}</tbody></table>`
    : "";
  return `${seatBar(idx, seats, rec.seats)}<p class="el-verdict">${election.kind === "national" ? `本縣市共 ${rec.seats} 席區域立委` : verdict}</p>${distDetail}${voteRows}`;
}

function prCountyHtml(election, code) {
  const rec = election?.pr?.by_county?.[code];
  if (!rec) return `<p class="muted">沒有這個縣市的不分區政黨票資料。</p>`;
  const idx = partyIndex(election);
  const rows = Object.entries(rec.by_party || {}).sort((a, b) => b[1].votes - a[1].votes).slice(0, 8);
  const top = rows[0]?.[1]?.votes || 1;
  const bars = rows.map(([pid, v]) => {
    const p = partyOf(idx, pid);
    return `<div class="cand">
      <div class="cand-head"><span class="cand-name">${partyChip(p)}</span><span class="cand-pct">${pct(v.share)}</span></div>
      <div class="cand-bar"><span style="width:${(100 * v.votes / top).toFixed(1)}%;background:${esc(p.color)}"></span></div>
      <div class="cand-votes muted">${int(v.votes)} 票</div></div>`;
  }).join("");
  return `<div class="cands">${bars}</div><p class="muted el-facts">有效票 ${int(rec.valid)} · 投票率 <b>${pct(rec.turnout)}</b></p>`;
}

/** Panel sections for a county (statePanel / cityPanel). */
export function electionSections(election, code) {
  if (!election || !code) return [];
  const tag = election._mode?.campMode ? "（陣營版）" : "（嚴格版）";
  const yr = election.year || 2026;
  if (election.kind === "national") {
    return [
      { title: `${yr} 總統選舉${tag}`, html: mayorHtml(election, code) },
      { title: `${yr} 不分區政黨票`, html: prCountyHtml(election, code) },
      { title: `${yr} 區域立委選舉${tag}`, html: councilHtml(election, code) },
    ];
  }
  return [
    { title: `${yr} 縣市長選舉${tag}`, html: mayorHtml(election, code) },
    { title: `${yr} 縣市議員選舉${tag}`, html: councilHtml(election, code) },
  ];
}

// --- top bar -----------------------------------------------------------------------------------------------------

export function renderElectionStrip(election, { campMode = false, onOpenReport, onToggleCamp, onOpenConsensus } = {}) {
  const host = document.getElementById("election-strip");
  if (!host || !election) return;
  const idx = partyIndex(election);
  const yr = election.year || 2026;
  const isNat = election.kind === "national";
  const nEntries = election.consensus?.entries?.length || 0;
  let stripItems = "";
  if (isNat && election.national_president?.candidates?.length) {
    stripItems = election.national_president.candidates.slice(0, 3).map((c) => {
      const p = partyOf(idx, c.party);
      return `<span class="el-strip-item" style="--pc:${esc(p.color)}"><i></i>${esc(c.name.slice(0, 1))} <b>${(c.share * 100).toFixed(1)}%</b></span>`;
    }).join("");
  } else {
    const tally = election.summary?.mayors || {};
    const rows = Object.entries(tally).sort((a, b) => b[1] - a[1]);
    stripItems = rows.map(([id, n]) => {
      const p = partyOf(idx, id);
      return `<span class="el-strip-item" style="--pc:${esc(p.color)}"><i></i>${esc(p.short)} <b>${n}</b></span>`;
    }).join("");
  }
  host.innerHTML = `
    <button type="button" class="el-strip" data-act="report" aria-haspopup="dialog" aria-controls="election-report"
      title="${yr} ${isNat ? "總統全國得票率與國會席次" : "縣市長當選席次"}（中選會開票結果）。點選檢視選情總覽與自組聯盟。">
      <span class="el-strip-label">${isNat ? "總統" : "縣市長"}</span>${stripItems}</button>
    <span class="el-mode" role="group" aria-label="政黨歸屬：嚴格版或陣營版">
      <button type="button" class="el-mode-btn${!campMode ? " on" : ""}" data-mode="strict" aria-pressed="${!campMode}"
        title="嚴格版：只計中選會登記的推薦政黨${!campMode ? "（目前）" : "；點擊切換"}">嚴格版</button>
      <button type="button" class="el-mode-btn${campMode ? " on" : ""}" data-mode="camp" aria-pressed="${campMode}"
        title="陣營版：套用公開的陣營共識本${campMode ? "（目前）" : "；點擊切換"}">陣營版</button>
    </span>
    <button type="button" class="el-pill el-consensus-btn" data-act="consensus" aria-haspopup="dialog" aria-controls="consensus-modal"
      title="檢視陣營共識本名單、建立理由與 GitHub PR 修改方式">共識本${nEntries ? ` (${nEntries})` : ""}</button>`;
  host.hidden = false;
  host.querySelector('[data-act="report"]').onclick = () => onOpenReport?.();
  // Two-segment switch: only the segment that is not current changes the mode.
  host.querySelectorAll(".el-mode-btn").forEach((btn) => {
    btn.onclick = () => { if ((btn.dataset.mode === "camp") !== !!campMode) onToggleCamp?.(); };
  });
  host.querySelector('[data-act="consensus"]').onclick = () => onOpenConsensus?.();
}

// --- national report (with camp mode + URL alliance builder) -----------------------------------------------------

export function openElectionReport(election, rawElection, w, {
  campMode = false, alliance = [], onChangeMode, onChangeAlliance, onOpenConsensus, onCounty, onClose,
} = {}) {
  const el = document.getElementById("election-report");
  if (!el || !election) return;
  const idx = partyIndex(election);
  const rawIdx = partyIndex(rawElection || election);
  const allySet = new Set(alliance || []);
  const counties = w.raw.states.map((s, i) => ({ ...s, i, rec: election.mayors?.[s.fips], council: election.councils?.[s.fips] }));
  const mayorTally = election.summary?.mayors || {};
  const councilTally = election.summary?.council_seats || {};
  const councilTotal = Object.values(councilTally).reduce((a, b) => a + b, 0);
  const pop = election.summary?.population_governed || {};
  const popTotal = Object.values(pop).reduce((a, b) => a + b, 0);

  const allyOpts = ALLY_CANDIDATE_IDS.filter((id) => rawIdx.has(id)).map((id) => {
    const p = partyOf(rawIdx, id);
    const checked = allySet.has(id) ? "checked" : "";
    return `<label class="ally-opt"><input type="checkbox" value="${esc(id)}" ${checked} />${partyChip(p)}</label>`;
  }).join("");

  const rows = counties.map((c) => {
    if (!c.rec) return `<tr><td>${esc(c.name)}</td><td colspan="4" class="muted">無資料</td></tr>`;
    const cs = [...c.rec.candidates].sort((a, b) => b.votes - a.votes);
    const win = cs[0], second = cs[1];
    const p = partyOf(idx, win.party);
    const margin = second ? (win.share - second.share) * 100 : null;
    return `<tr data-county="${c.i}" tabindex="0"><td><b>${esc(c.name)}</b></td><td>${esc(win.name)}</td><td>${partyChip(p)}</td>
      <td class="num">${pct(win.share)}</td><td class="num">${margin == null ? "同額" : `+${margin.toFixed(1)}`}</td></tr>`;
  }).join("");

  const yr = election.year || 2026;
  const isNat = election.kind === "national";
  const natPres = election.national_president;
  const pr = election.pr;
  const popYear = election.population_year || 2025;
  const popTotalAll = election.population_total || popTotal;
  const electorateAll = election.electorate_total || Object.values(election.mayors || {}).reduce((s, m) => s + (m.electorate || 0), 0);
  const demoLine = [
    popTotalAll ? `${popYear} 年底戶籍人口 <b>${int(popTotalAll)}</b> 人` : null,
    electorateAll ? `${yr} 全國選舉人數 <b>${int(electorateAll)}</b> 人` : null,
  ].filter(Boolean).join(" · ");

  let sectionsHtml = "";
  if (isNat) {
    const presList = natPres ? [...(natPres.candidates || [])].sort((a, b) => b.votes - a.votes) : [];
    const presBars = presList.map((c) => {
      const p = partyOf(idx, c.party);
      const wPct = ((c.share || 0) * 100).toFixed(1);
      const viceStr = c.vice ? `／${c.vice}` : "";
      return `<div class="el-bar-row">
        <div class="el-bar-top"><span><b>${esc(c.name)}${esc(viceStr)}</b> ${partyChip(p)}${c.elected ? `<span class="el-win">當選</span>` : ""}</span>
          <span class="el-num">${int(c.votes)}（<b>${wPct}%</b>）</span></div>
        <div class="el-bar-track"><div class="el-bar-fill" style="width:${wPct}%;background:${esc(p.color)}"></div></div>
      </div>`;
    }).join("");
    const presTurn = natPres?.turnout ? `全國投票率 <b>${pct(natPres.turnout)}</b> · 有效票 ${int(natPres.valid)}` : "";
    const prSeats = pr?.seats_by_party || {};
    const prTotal = pr?.seats || Object.values(prSeats).reduce((a, b) => a + b, 0);
    const prTurn = pr?.turnout ? `政黨票投票率 <b>${pct(pr.turnout)}</b> · 門檻 5%` : "";
    sectionsHtml = `
      <section><h3>總統副總統（全國總計）</h3>${presBars}${presTurn ? `<p class="muted el-facts">${presTurn}</p>` : ""}</section>
      <section><h3>不分區立委政黨票（${int(prTotal)} 席）</h3>${seatBar(idx, prSeats, prTotal)}${prTurn ? `<p class="muted el-facts">${prTurn}</p>` : ""}</section>
      <section><h3>區域立法委員（${int(councilTotal)} 席）</h3>${seatBar(idx, councilTally, councilTotal)}</section>
      <section><h3>各縣市總統最高票</h3>
        <table class="el-table er-table"><thead><tr><th>縣市</th><th>最高票</th><th>政黨</th><th>得票率</th><th>領先</th></tr></thead><tbody>${rows}</tbody></table>
      </section>`;
  } else {
    sectionsHtml = `
      <section><h3>縣市長（22 席）</h3>${seatBar(idx, mayorTally, 22)}
        ${popTotal ? `<h4>執政人口（${popYear} 年底戶籍人口）</h4>${seatBar(idx, pop, popTotal, "人")}` : ""}</section>
      <section><h3>縣市議員（${int(councilTotal)} 席）</h3>${seatBar(idx, councilTally, councilTotal)}</section>
      <section><h3>各縣市長當選人</h3>
        <table class="el-table er-table"><thead><tr><th>縣市</th><th>當選人</th><th>政黨</th><th>得票率</th><th>領先</th></tr></thead><tbody>${rows}</tbody></table>
      </section>`;
  }

  el.innerHTML = `
    <div class="er-head"><h2>🗳️ ${yr} ${isNat ? "總統與立委選舉" : "地方選舉"} · 政黨版圖</h2>
      <button class="icon-btn er-close" aria-label="關閉">✕</button></div>
    <div class="er-controls">
      <div class="er-ctrl-row">
        <span class="er-ctrl-label">政黨口徑</span>
        <div class="seg-group" role="group" aria-label="嚴格版與陣營版切換">
          <button type="button" class="seg-btn${!campMode ? " active" : ""}" data-mode="strict">嚴格版（中選會推薦）</button>
          <button type="button" class="seg-btn${campMode ? " active" : ""}" data-mode="camp">陣營版（套用共識本）</button>
        </div>
        <button type="button" class="link-btn er-open-cons">查看共識本 →</button>
      </div>
      <div class="er-ctrl-row">
        <span class="er-ctrl-label">自組聯盟</span>
        <div class="ally-list">${allyOpts}</div>
        ${allySet.size >= 2 ? `<button type="button" class="link-btn er-clear-ally">清除聯盟</button>` : ""}
      </div>
      <p class="muted er-ctrl-hint">聯盟只存在你的畫面與網址參數（<code>#ally=…</code>），不寫回任何資料檔。勾選 2 個以上政黨即合併計算。</p>
    </div>
    <p class="muted">${esc(election.vintage || "")}。地圖上縣市的疆界色＝${isNat ? "該縣市總統最高票政黨" : "當選縣市長的政黨"}。</p>
    ${demoLine ? `<p class="el-facts">${demoLine}</p>` : ""}
    ${sectionsHtml}
    <p class="muted">資料：中央選舉委員會計票資訊網站（${esc((election.files || []).join("、"))}）。得票率＝候選人得票 ÷ 有效票。</p>`;
  el.hidden = false;
  const close = () => { el.hidden = true; onClose?.(); };
  el.querySelector(".er-close").onclick = close;
  el.querySelectorAll(".seg-btn").forEach((b) => {
    b.onclick = () => onChangeMode?.(b.dataset.mode === "camp");
  });
  el.querySelector(".er-open-cons").onclick = () => { close(); onOpenConsensus?.(); };
  el.querySelectorAll(".ally-opt input").forEach((cb) => {
    cb.onchange = () => {
      const picked = [...el.querySelectorAll(".ally-opt input:checked")].map((x) => x.value);
      onChangeAlliance?.(picked);
    };
  });
  const clearBtn = el.querySelector(".er-clear-ally");
  if (clearBtn) clearBtn.onclick = () => onChangeAlliance?.([]);
  el.querySelectorAll("tr[data-county]").forEach((tr) => {
    const go = () => { close(); onCounty?.(+tr.dataset.county); };
    tr.onclick = go;
    tr.onkeydown = (e) => { if (e.key === "Enter") go(); };
  });
}

// --- consensus book modal ----------------------------------------------------------------------------------------

export function openConsensusModal(rawElection, { onClose } = {}) {
  const host = document.getElementById("consensus-modal");
  if (!host || !rawElection) return;
  const cons = rawElection.consensus || { entries: [] };
  const entries = cons.entries || [];
  const idx = partyIndex(rawElection);

  const cards = entries.length ? entries.map((e) => {
    const campP = e.camp_id ? partyOf(idx, e.camp_id) : { name: e.camp || "未指定", short: e.camp || "未指定", color: "#8a8f98" };
    const statusCls = e.status === "共識" ? "st-ok" : e.status === "爭議" ? "st-warn" : "st-pending";
    const evList = (e.evidence || []).map((ev) =>
      `<li><a href="${esc(ev.url)}" target="_blank" rel="noopener noreferrer">${esc(ev.note || ev.url)}</a>${ev.date ? ` <span class="muted">(${esc(ev.date)})</span>` : ""}</li>`
    ).join("");
    const dissentHtml = (e.dissent || []).length
      ? `<div class="cons-sub"><b>異議紀錄：</b><ul>${e.dissent.map((d) => `<li>${esc(d.by || "")} (${esc(d.date || "")})：${esc(d.note || "")}</li>`).join("")}</ul></div>`
      : "";
    return `<div class="cons-card">
      <div class="cons-card-head">
        <b>${esc(e.name)}</b>
        <span class="muted">${esc(e.county || "")} · ${e.office === "mayor" ? "縣市長" : e.office === "leg" ? "區域立委" : "議員"} · <code>${esc(e.id)}</code></span>
        <span class="cons-status ${statusCls}">${esc(e.status || "未審")}</span>
      </div>
      <div class="cons-shift">中選會推薦：<b>${esc(e.cec_party || "無黨籍")}</b> → 陣營：${partyChip(campP)}</div>
      <p class="cons-reason">${esc(e.reason || "")}</p>
      ${evList ? `<div class="cons-sub"><b>公開證據：</b><ul class="cons-ev">${evList}</ul></div>` : ""}
      ${dissentHtml}
    </div>`;
  }).join("") : `<p class="muted">目前共識本尚無登錄條目。</p>`;

  const repoUrl = cons.repo_url || "https://github.com/Zaious/taiwanciv-party-vote/blob/main/consensus/camps_2026.yaml";
  const prUrl = cons.pr_url || "https://github.com/Zaious/taiwanciv-party-vote/pulls";

  host.innerHTML = `<div class="modal-card panel cons-dialog" role="dialog" aria-modal="true" aria-labelledby="cons-title">
    <button class="close icon-btn cons-close" aria-label="關閉陣營共識本">✕</button>
    <h2 id="cons-title">📖 陣營共識本（<code>${esc(cons.file || "consensus/camps_2026.yaml")}</code>）</h2>
    <section class="cons-sec">
      <h3>為什麼要有這份名單？</h3>
      <p>中選會登記的「推薦之政黨」是最客觀的基準，但臺灣地方選舉常有無黨籍參選人實際上隸屬特定政黨陣營（例如現任市長退黨後以無黨籍連任）。若全靠程式規則自動猜測，容易失真且不透明；若完全忽略，地圖又無法反映實際政黨版圖。</p>
      <p>因此本專案嚴格拆成兩層：<b>第一層（嚴格版）</b>只認中選會推薦政黨；<b>第二層（陣營版）</b>只登錄「陣營與推薦政黨不同」的候選人，且陣營必須是單一政黨（不設複合類別）。陣營屬主觀判斷，正當性來自<strong>理由公開、證據可點開查證、過程可被反駁</strong>。有異議者標示為「爭議」，不併入任何政黨。</p>
    </section>
    <section class="cons-sec">
      <h3>目前登錄名單（共 ${entries.length} 筆）</h3>
      ${cards}
    </section>
    <section class="cons-sec">
      <h3>怎麼新增、修改或提出異議？</h3>
      <ol class="cons-steps">
        <li>編輯 GitHub 上的 <a href="${esc(repoUrl)}" target="_blank" rel="noopener noreferrer"><code>${esc(cons.file || "consensus/camps_2026.yaml")}</code></a> 並發起 <a href="${esc(prUrl)}" target="_blank" rel="noopener noreferrer">Pull Request</a>（證據須為該屆投票日以前之公開資料）。</li>
        <li>每一筆都必須填寫：候選人 <code>id</code>（中選會識別碼）、<code>camp</code>（單一政黨名稱）、<code>reason</code>（一兩句判斷理由），以及至少一筆可公開點開的新聞或官方連結（<code>evidence</code>）。</li>
        <li>若對現有條目有不同看法，請提 PR 把觀點與反證追加進該筆的 <code>dissent</code> 陣列（異議紀錄不會被刪除），並在討論達成共識前將狀態標為「爭議」。</li>
      </ol>
    </section>
  </div>`;
  host.hidden = false;
  const close = () => { host.hidden = true; onClose?.(); };
  host.querySelector(".cons-close").onclick = close;
  host.onclick = (e) => { if (e.target === host) close(); };
}

// --- split-ticket 45° scatter plot modal (368 townships) ---------------------------------------------------------

export function openSplitScatterModal(rawElection, w, {
  campMode = false, alliance = [], initialParty = "kmt", onFlyTown, onClose,
} = {}) {
  const host = document.getElementById("scatter-modal");
  if (!host || !rawElection?.townships) return;
  const baseIdx = partyIndex(rawElection);
  const allyList = [...new Set((alliance || []).filter((id) => baseIdx.has(id)))];
  const allySet = allyList.length >= 2 ? new Set(allyList) : new Set();

  const partyChoices = [
    ...(allySet.size >= 2 ? [{
      id: "ally",
      short: allyList.map((id) => partyOf(baseIdx, id).short).join("＋"),
      color: ALLY_COLOR,
    }] : []),
    ...["kmt", "dpp", "tpp", "ind"].filter((id) => id !== "tpp" || baseIdx.has("tpp")).map((id) => {
      const p = partyOf(baseIdx, id);
      return { id: p.id, short: p.short, color: p.color };
    }),
  ];
  let focus = partyChoices.some((p) => p.id === initialParty) ? initialParty : partyChoices[0].id;

  // Compute township centroids + names from world.json
  const townMeta = new Map();
  const { grid } = w;
  const { owner, county, counties, states } = w.raw;
  const stateByFips = new Map(states.map((s) => [s.fips, s.name]));
  const sums = new Map();
  for (let i = 0; i < grid.size; i++) {
    if (owner[i] < 0) continue;
    const ci = county[i];
    if (ci < 0 || !counties[ci]) continue;
    const g = counties[ci].geoid;
    let a = sums.get(g);
    if (!a) { a = [0, 0, 0, counties[ci].name]; sums.set(g, a); }
    a[0] += grid.cx(i); a[1] += grid.cy(i); a[2] += 1;
  }
  for (const [g, [sx, sy, n, name]] of sums) {
    townMeta.set(g, { geoid: g, x: sx / n, y: sy / n, name, county: stateByFips.get(g.slice(0, 5)) || "" });
  }

  const isNat = rawElection.kind === "national";
  const xLabel = isNat ? "總統" : "縣市長";
  const yLabel = isNat ? "不分區政黨票" : "議員";
  const render = () => {
    const pObj = partyChoices.find((p) => p.id === focus) || partyChoices[0];
    const foldVal = (counts) => {
      if (!counts) return 0;
      if (focus === "ally" && allySet.size >= 2) {
        return Object.entries(counts).reduce((s, [k, v]) => (allySet.has(k) ? s + v : s), 0);
      }
      return counts[focus] || 0;
    };

    const pts = [];
    for (const [g, tr] of Object.entries(rawElection.townships)) {
      const sv = isNat ? tr.prv : tr.cv;
      if (!tr.mv || !sv) continue;
      const meta = townMeta.get(g);
      if (!meta) continue;
      const mRaw = campMode && tr.mc ? tr.mc : tr.m;
      const sRaw = isNat ? tr.pr : (campMode && tr.cc ? tr.cc : tr.c);
      const ms = foldVal(mRaw) / tr.mv;
      const cs = foldVal(sRaw) / sv;
      const nomWarn = !isNat && (focus === "kmt" || focus === "dpp" || focus === "tpp")
        ? nominationStatus(rawElection, g, focus) : null;
      pts.push({
        geoid: g, name: meta.name, county: meta.county, wx: meta.x, wy: meta.y,
        ms, cs, diff: (ms - cs) * 100, mv: tr.mv, nomWarn,
      });
    }
    pts.sort((a, b) => b.mv - a.mv);

    const W = 540, H = 370, PL = 46, PR = 18, PT = 16, PB = 38;
    const iw = W - PL - PR, ih = H - PT - PB;
    const sx = (v) => PL + Math.max(0, Math.min(1, v)) * iw;
    const sy = (v) => PT + (1 - Math.max(0, Math.min(1, v))) * ih;

    const ticks = [0, 0.25, 0.5, 0.75, 1];
    const gridSvg = ticks.map((t) => {
      const gx = sx(t).toFixed(1), gy = sy(t).toFixed(1);
      return `<line x1="${gx}" y1="${PT}" x2="${gx}" y2="${PT + ih}" class="sc-grid"/>
        <line x1="${PL}" y1="${gy}" x2="${PL + iw}" y2="${gy}" class="sc-grid"/>
        <text x="${gx}" y="${H - 18}" class="sc-tick" text-anchor="middle">${Math.round(t * 100)}%</text>
        <text x="${PL - 6}" y="${+gy + 3}" class="sc-tick" text-anchor="end">${Math.round(t * 100)}%</text>`;
    }).join("");

    const circles = pts.map((pt, idx) => {
      const r = Math.max(2.6, Math.min(12, Math.sqrt(pt.mv) * 0.022)).toFixed(1);
      const cls = pt.nomWarn ? "sc-dot sc-dot-warn" : "sc-dot";
      return `<circle cx="${sx(pt.ms).toFixed(1)}" cy="${sy(pt.cs).toFixed(1)}" r="${r}" class="${cls}"
        data-i="${idx}" fill="${esc(pObj.color)}" />`;
    }).join("");

    const validPts = pts.filter((p) => !p.nomWarn);
    const topPos = [...validPts].sort((a, b) => b.diff - a.diff).slice(0, 4);
    const topNeg = [...validPts].sort((a, b) => a.diff - b.diff).slice(0, 4);
    const pill = (p) => `<button type="button" class="sc-pill" data-g="${esc(p.geoid)}">${esc(p.county)}${esc(p.name)} <b>${p.diff >= 0 ? "+" : ""}${p.diff.toFixed(1)} pp</b></button>`;

    const tabs = partyChoices.map((p) =>
      `<button type="button" class="seg-btn${p.id === focus ? " active" : ""}" data-pid="${esc(p.id)}">${esc(p.short)}</button>`
    ).join("");

    host.innerHTML = `<div class="modal-card panel sc-dialog" role="dialog" aria-modal="true" aria-labelledby="sc-title">
      <button class="close icon-btn sc-close" aria-label="關閉散佈圖">✕</button>
      <h2 id="sc-title">📈 ${rawElection.year || 2026} 分裂投票 45° 散佈圖（${xLabel} vs ${yLabel}）</h2>
      <div class="sc-bar">
        <div class="seg-group" role="group">${tabs}</div>
        <span class="muted">${campMode ? "陣營版" : "嚴格版"} · 點大小＝有效票數${isNat ? " · 全國政黨票無提名不足雜訊" : " · 虛線外框＝議員未提名／單人提名"}</span>
      </div>
      <div class="sc-wrap">
        <svg viewBox="0 0 ${W} ${H}" class="sc-svg" role="img" aria-label="${xLabel}與${yLabel}得票率散佈圖">
          ${gridSvg}
          <line x1="${PL}" y1="${PT + ih}" x2="${PL + iw}" y2="${PT}" class="sc-diag"/>
          <text x="${PL + iw - 4}" y="${PT + 14}" class="sc-diag-lbl" text-anchor="end">y = x（無分票）</text>
          ${circles}
          <text x="${PL + iw / 2}" y="${H - 3}" class="sc-axis" text-anchor="middle">${esc(pObj.short)} ${xLabel}得票率 →</text>
          <text x="13" y="${PT + ih / 2}" class="sc-axis" text-anchor="middle" transform="rotate(-90 13 ${PT + ih / 2})">${esc(pObj.short)} ${yLabel}得票率 →</text>
        </svg>
        <div class="sc-readout muted">移到任一圓點查看數值；點擊直接飛至地圖該鄉鎮。</div>
      </div>
      <div class="sc-tops">
        <div><span class="sc-top-lbl">${xLabel}高於${yLabel}最多：</span>${topPos.map(pill).join("")}</div>
        <div><span class="sc-top-lbl">${yLabel}高於${xLabel}最多：</span>${topNeg.map(pill).join("")}</div>
      </div>
      <p class="muted sc-note">偏離對角線越遠＝分裂投票越劇烈（右下方為${xLabel}＞${yLabel}，左上方為${yLabel}＞${xLabel}）。此為鄉鎮彙總之區位推論，非個人分票。</p>
    </div>`;

    const close = () => { host.hidden = true; onClose?.(); };
    host.querySelector(".sc-close").onclick = close;
    host.onclick = (e) => { if (e.target === host) close(); };
    host.querySelectorAll(".seg-btn").forEach((b) => {
      b.onclick = () => { focus = b.dataset.pid; render(); };
    });
    const readout = host.querySelector(".sc-readout");
    host.querySelectorAll(".sc-dot").forEach((c) => {
      const pt = pts[+c.dataset.i];
      c.onmouseenter = () => {
        const wText = pt.nomWarn ? ` · ⚠ ${pt.nomWarn.text}` : "";
        readout.innerHTML = `<b>${esc(pt.county)} ${esc(pt.name)}</b>：${xLabel} <b>${(pt.ms * 100).toFixed(1)}%</b>、${yLabel} <b>${(pt.cs * 100).toFixed(1)}%</b>、差值 <b>${pt.diff >= 0 ? "+" : ""}${pt.diff.toFixed(1)} pp</b>（有效票 ${int(pt.mv)}）${esc(wText)}`;
      };
      c.onclick = () => { close(); onFlyTown?.(pt.wx, pt.wy); };
    });
    host.querySelectorAll(".sc-pill").forEach((b) => {
      const pt = pts.find((x) => x.geoid === b.dataset.g);
      if (pt) b.onclick = () => { close(); onFlyTown?.(pt.wx, pt.wy); };
    });
  };

  host.hidden = false;
  render();
}
