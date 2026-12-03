// Zoom-triggered village polygon layer (data/villages.json + data/election_villages.json).
// Loaded lazily once the user zooms past VILLAGE_MIN_RPX so initial page load pays zero cost.
import { css, parseHex, rampColor } from "../color.js";
import { esc, int } from "../format.js";
import { lensScale } from "../world.js";
import { partyIndex, partyChip } from "../ui/election.js";

export const VILLAGE_MIN_RPX = 14;

const NO_DATA_FILL = "#55534d";
const ALLY_COLOR = "#3898e8";
const DISPUTED_COLOR = "#d97706";

function pointInRing(x, y, ring) {
  let inside = false;
  for (let i = 0, j = ring.length - 2; i < ring.length; j = i, i += 2) {
    const xi = ring[i], yi = ring[i + 1];
    const xj = ring[j], yj = ring[j + 1];
    if ((yi > y) !== (yj > y) && x < ((xj - xi) * (y - yi)) / (yj - yi) + xi) inside = !inside;
  }
  return inside;
}

function foldCounts(counts, { county, isMayor, campMode, allySet, campMayorMap }) {
  if (!counts) return [];
  const out = new Map();
  for (const [pid, v] of Object.entries(counts)) {
    let k = pid;
    // In camp mode, remap consensus-listed mayor candidates whose party differs (e.g. 新竹市 ind -> tpp)
    if (campMode && isMayor && campMayorMap?.has(county)) {
      const remap = campMayorMap.get(county);
      if (remap.has(pid)) k = remap.get(pid);
    }
    if (allySet.size >= 2 && allySet.has(k)) k = "ally";
    out.set(k, (out.get(k) || 0) + v);
  }
  return [...out.entries()].sort((a, b) => b[1] - a[1]);
}

function buildCampMayorMap(rawElection) {
  // county -> Map(strict_party_id -> camp_party_id) for unambiguous consensus entries
  const map = new Map();
  for (const [county, rec] of Object.entries(rawElection?.mayors || {})) {
    for (const c of rec.candidates || []) {
      if (c.camp_status === "共識" && c.camp && c.camp !== c.party) {
        if (!map.has(county)) map.set(county, new Map());
        map.get(county).set(c.party, c.camp);
      } else if (c.camp_status === "爭議") {
        if (!map.has(county)) map.set(county, new Map());
        map.get(county).set(c.party, "disputed");
      }
    }
  }
  return map;
}

export function createVillageLayer() {
  let geom = null;       // data/villages.json
  let ev = null;         // data/election_villages.json
  let multiByVill = null; // Map(villCode -> multi_village_station record)
  let loading = null;
  let failed = false;

  function ensureLoaded(onReady) {
    if (geom && ev) return true;
    if (failed || loading) return false;
    loading = Promise.all([
      fetch("data/villages.json").then((r) => (r.ok ? r.json() : null)),
      fetch("data/election_villages.json").then((r) => (r.ok ? r.json() : null)),
    ]).then(([g, e]) => {
      if (!g || !e) { failed = true; return; }
      geom = g;
      ev = e;
      multiByVill = new Map();
      for (const st of e.multi_village_stations || []) {
        for (const vc of st.villages || []) multiByVill.set(vc, st);
      }
      onReady?.();
    }).catch((err) => {
      console.warn("villages layer load failed:", err);
      failed = true;
    });
    return false;
  }

  function ready() {
    return !!(geom && ev);
  }

  function fillForVillage(v, rec, { lens, partyColor, campMode, allySet, campMayorMap, stops, scaleFn }) {
    if (!lens || !rec) return NO_DATA_FILL;
    const id = lens.id;
    if (id === "mayor_winner" || id === "mayor_margin") {
      const m = rec.m;
      if (!m || !m.valid) return NO_DATA_FILL;
      const sorted = foldCounts(m.by_party, { county: v.c, isMayor: true, campMode, allySet, campMayorMap });
      if (!sorted.length || sorted[0][1] <= 0) return NO_DATA_FILL;
      if (id === "mayor_winner") {
        const pid = sorted[0][0];
        if (pid === "ally") return ALLY_COLOR;
        if (pid === "disputed") return DISPUTED_COLOR;
        return partyColor.get(pid) || "#8b78b8";
      }
      const margin = (sorted[0][1] - (sorted[1]?.[1] || 0)) / m.valid;
      return css(rampColor(stops, scaleFn(margin)));
    }
    if (id === "mayor_turnout") {
      const m = rec.m;
      if (!m || !m.electorate) return NO_DATA_FILL;
      return css(rampColor(stops, scaleFn(m.ballots / m.electorate)));
    }
    if (id === "council_winner") {
      const c = rec.c;
      if (!c || !c.valid) return NO_DATA_FILL;
      const sorted = foldCounts(c.by_party, { county: v.c, isMayor: false, campMode, allySet, campMayorMap });
      if (!sorted.length || sorted[0][1] <= 0) return NO_DATA_FILL;
      const pid = sorted[0][0];
      if (pid === "ally") return ALLY_COLOR;
      return partyColor.get(pid) || "#8b78b8";
    }
    if (id === "council_turnout") {
      const c = rec.c;
      if (!c || !c.electorate) return NO_DATA_FILL;
      return css(rampColor(stops, scaleFn(c.ballots / c.electorate)));
    }
    return NO_DATA_FILL;
  }

  function draw(ctx, vp, { lens, lensBlend = true, campMode = false, alliance = [], rawElection = null }) {
    if (!geom || !ev) return;
    const { x0, y0, x1, y1, s } = vp;
    const vs = geom.villages;
    const evMap = ev.villages;
    const allySet = alliance.length >= 2 ? new Set(alliance) : new Set();
    const partyColor = new Map((rawElection?.parties || []).map((p) => [p.id, p.color]));
    const campMayorMap = campMode ? buildCampMayorMap(rawElection) : null;
    const stops = lens?.ramp ? lens.ramp.map(parseHex) : null;
    const scaleFn = lens ? lensScale(lens) : null;

    ctx.save();
    ctx.lineJoin = "round";
    const strokeW = Math.max(0.55, Math.min(1.2, s * 0.04)) / s;
    const fillAlpha = lens ? (lensBlend ? 0.62 : 0.96) : 0;

    for (let i = 0; i < vs.length; i++) {
      const v = vs[i];
      const b = v.bbox;
      if (b[2] < x0 || b[0] > x1 || b[3] < y0 || b[1] > y1) continue;
      ctx.beginPath();
      for (const ring of v.rings) {
        ctx.moveTo(ring[0], ring[1]);
        for (let k = 2; k < ring.length; k += 2) ctx.lineTo(ring[k], ring[k + 1]);
        ctx.closePath();
      }
      if (lens) {
        ctx.globalAlpha = fillAlpha;
        ctx.fillStyle = fillForVillage(v, evMap[v.id], {
          lens, partyColor, campMode, allySet, campMayorMap, stops, scaleFn,
        });
        ctx.fill("evenodd");
      }
      ctx.globalAlpha = 1;
      ctx.strokeStyle = lens ? "rgba(15,12,8,.38)" : "rgba(255,244,218,.26)";
      ctx.lineWidth = strokeW;
      ctx.stroke();
    }
    ctx.restore();
  }

  function hit(wx, wy) {
    if (!geom) return null;
    const vs = geom.villages;
    for (let i = 0; i < vs.length; i++) {
      const v = vs[i];
      const b = v.bbox;
      if (wx < b[0] || wx > b[2] || wy < b[1] || wy > b[3]) continue;
      let inside = false;
      for (const ring of v.rings) {
        if (pointInRing(wx, wy, ring)) inside = !inside;
      }
      if (inside) return v;
    }
    return null;
  }

  function tooltipHtml(v, { viewElection, rawElection, campMode = false, alliance = [] }) {
    if (!v || !ev) return "";
    const rec = ev.villages[v.id];
    const multi = !rec ? multiByVill?.get(v.id) : null;
    const idx = partyIndex(viewElection || rawElection);
    const allySet = alliance.length >= 2 ? new Set(alliance) : new Set();
    const campMayorMap = campMode ? buildCampMayorMap(rawElection) : null;
    const pct = (n, d) => (d > 0 ? `${((n / d) * 100).toFixed(1)}%` : "–");

    const fmtRace = (label, r, isMayor) => {
      if (!r || !r.valid) return `<div class="tt-row muted">${label}：無資料</div>`;
      const sorted = foldCounts(r.by_party, { county: v.c, isMayor, campMode, allySet, campMayorMap });
      const top = sorted.slice(0, 3).map(([pid, votes]) => {
        const p = idx.get(pid) || { id: pid, short: pid, name: pid, color: "#8b78b8" };
        return `<div class="tt-vrow">${partyChip(p)}<span>${int(votes)} 票 (${pct(votes, r.valid)})</span></div>`;
      }).join("");
      const turn = r.electorate > 0 ? ` · 投票率 ${pct(r.ballots, r.electorate)}` : "";
      return `<div class="tt-vsec"><div class="tt-vhead">${label}（有效票 ${int(r.valid)}${turn}）</div>${top}</div>`;
    };

    let body = "";
    if (rec) {
      body = fmtRace("縣市長", rec.m, true) + fmtRace("議員", rec.c, false);
    } else if (multi) {
      body = `<div class="tt-note muted">跨多村里共設投開票所（第 ${esc(multi.station)} 所），中選會未公布單村拆票，故不拆分估算。</div>`;
    } else {
      body = `<div class="tt-note muted">2021 圖資村里代碼在 2026 中選會名冊無對應（可能已裁併或改碼）。</div>`;
    }
    return `<div class="tt-title">${esc(v.county)} ${esc(v.town)} ${esc(v.name)}</div>
      <div class="tt-sub muted">村里代碼 ${esc(v.id)} · ${campMode ? "陣營版" : "嚴格版"}</div>${body}`;
  }

  return { ensureLoaded, ready, draw, hit, tooltipHtml };
}
