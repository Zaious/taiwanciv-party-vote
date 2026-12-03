// Zoom-triggered village polygon layer (data/villages.json + data/election_villages.json).
// Loaded lazily once the user zooms past VILLAGE_MIN_RPX so initial page load pays zero cost.
import { css, mix, parseHex, rampColor } from "../color.js";
import { esc, int } from "../format.js";
import { lensScale } from "../world.js";
import { partyIndex, partyChip, nominationStatus } from "../ui/election.js";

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
  let geom = null;       // data/villages.json (shared across all years)
  let activeYear = 2026;
  let ev = null;         // active year's villages/{year}.json
  let prevEv = null;     // previous year's villages/{prevYear}.json (for swing)
  const evCache = new Map(); // year -> Promise | parsed json
  let multiByVill = null; // Map(villCode -> multi_village_station record)
  let geomPromise = null;
  let failed = false;

  function fetchYearEv(year) {
    if (evCache.has(year)) return Promise.resolve(evCache.get(year));
    const url = `data/villages/${year}.json`;
    const p = fetch(url)
      .then((r) => (r.ok ? r.json() : (year === 2026 ? fetch("data/election_villages.json").then((r2) => (r2.ok ? r2.json() : null)) : null)))
      .then((data) => {
        if (data) evCache.set(year, data);
        else evCache.delete(year);
        return data;
      })
      .catch(() => { evCache.delete(year); return null; });
    evCache.set(year, p);
    return p;
  }

  function applyEv(data) {
    ev = data;
    multiByVill = new Map();
    for (const st of data?.multi_village_stations || []) {
      for (const vc of st.villages || []) multiByVill.set(vc, st);
    }
  }

  function ensureLoaded(onReady, year = activeYear, prevYear = null) {
    activeYear = year;
    const needGeom = !geom && !geomPromise;
    if (needGeom) {
      geomPromise = fetch("data/villages.json")
        .then((r) => (r.ok ? r.json() : null))
        .then((g) => { if (g) geom = g; else failed = true; return g; })
        .catch((err) => { console.warn("villages geom load failed:", err); failed = true; return null; });
    }
    const cachedCur = evCache.get(year);
    const curReady = cachedCur && typeof cachedCur.then !== "function";
    const cachedPrev = prevYear ? evCache.get(prevYear) : null;
    const prevReady = !prevYear || (cachedPrev && typeof cachedPrev.then !== "function");
    if (geom && curReady && prevReady) {
      if (ev !== cachedCur) applyEv(cachedCur);
      prevEv = prevYear ? cachedPrev : null;
      return true;
    }
    if (failed) return false;
    Promise.all([
      geom ? Promise.resolve(geom) : geomPromise,
      fetchYearEv(year),
      prevYear ? fetchYearEv(prevYear) : Promise.resolve(null),
    ]).then(([g, cur, prv]) => {
      if (!g || !cur) return;
      if (activeYear !== year) return;
      applyEv(cur);
      prevEv = prv || null;
      onReady?.();
    });
    return false;
  }

  function setYear(year, onReady, prevYear = null) {
    activeYear = year;
    const cachedCur = evCache.get(year);
    const curReady = cachedCur && typeof cachedCur.then !== "function";
    if (curReady) applyEv(cachedCur);
    const cachedPrev = prevYear ? evCache.get(prevYear) : null;
    prevEv = (cachedPrev && typeof cachedPrev.then !== "function") ? cachedPrev : null;
    if (geom) ensureLoaded(onReady, year, prevYear);
  }

  function ready() {
    return !!(geom && ev);
  }

  function shadeByMargin(hexColor, margin) {
    const k = 0.36 + 0.64 * Math.min(1, Math.max(0, margin / 0.35));
    return css(mix([228, 224, 212], parseHex(hexColor), k));
  }

  function fillForVillage(v, rec, { lens, partyColor, campMode, allySet, campMayorMap, stops, scaleFn, rawElection }) {
    if (!lens || !rec) return NO_DATA_FILL;
    const id = lens.id;
    if (id === "mayor_winner" || id === "mayor_margin") {
      const m = rec.m;
      if (!m || !m.valid) return NO_DATA_FILL;
      const sorted = foldCounts(m.by_party, { county: v.c, isMayor: true, campMode, allySet, campMayorMap });
      if (!sorted.length || sorted[0][1] <= 0) return NO_DATA_FILL;
      const margin = (sorted[0][1] - (sorted[1]?.[1] || 0)) / m.valid;
      if (id === "mayor_winner") {
        const pid = sorted[0][0];
        const baseHex = pid === "ally" ? ALLY_COLOR : pid === "disputed" ? DISPUTED_COLOR : (partyColor.get(pid) || "#8b78b8");
        return shadeByMargin(baseHex, margin);
      }
      return css(rampColor(stops, scaleFn(margin)));
    }
    if (id === "mayor_turnout") {
      const m = rec.m;
      if (!m || !m.electorate) return NO_DATA_FILL;
      return css(rampColor(stops, scaleFn(m.ballots / m.electorate)));
    }
    if (id === "pr_winner") {
      const pr = rec.pr;
      if (!pr || !pr.valid) return NO_DATA_FILL;
      const sorted = foldCounts(pr.by_party, { county: v.c, isMayor: false, campMode, allySet, campMayorMap });
      if (!sorted.length || sorted[0][1] <= 0) return NO_DATA_FILL;
      const margin = (sorted[0][1] - (sorted[1]?.[1] || 0)) / pr.valid;
      const pid = sorted[0][0];
      const baseHex = pid === "ally" ? ALLY_COLOR : (partyColor.get(pid) || "#8b78b8");
      return shadeByMargin(baseHex, margin);
    }
    if (id === "pr_third_share") {
      const pr = rec.pr;
      if (!pr || !pr.valid) return NO_DATA_FILL;
      const bp = pr.by_party || {};
      const vSum = Object.entries(bp).reduce((s, [pid, n]) => (pid === "kmt" || pid === "dpp" ? s : s + n), 0);
      return css(rampColor(stops, scaleFn(vSum / pr.valid)));
    }
    if (id === "council_winner") {
      const c = rec.c;
      if (!c || !c.valid) return NO_DATA_FILL;
      const sorted = foldCounts(c.by_party, { county: v.c, isMayor: false, campMode, allySet, campMayorMap });
      if (!sorted.length || sorted[0][1] <= 0) return NO_DATA_FILL;
      const margin = (sorted[0][1] - (sorted[1]?.[1] || 0)) / c.valid;
      const pid = sorted[0][0];
      const baseHex = pid === "ally" ? ALLY_COLOR : (partyColor.get(pid) || "#8b78b8");
      return shadeByMargin(baseHex, margin);
    }
    if (id === "council_dist_winner") {
      const dkey = rawElection?.council_districts?.[`${v.c}${v.d}`];
      const ds = dkey && rawElection?.council_district_stats?.[dkey];
      const src = ds ? (campMode && ds.cc ? ds.cc : ds.c) : rec.c?.by_party;
      const valid = ds ? ds.valid : (rec.c?.valid || 0);
      if (!src || !valid) return NO_DATA_FILL;
      const sorted = foldCounts(src, { county: v.c, isMayor: false, campMode, allySet, campMayorMap });
      if (!sorted.length || sorted[0][1] <= 0) return NO_DATA_FILL;
      const margin = (sorted[0][1] - (sorted[1]?.[1] || 0)) / valid;
      const pid = sorted[0][0];
      const baseHex = pid === "ally" ? ALLY_COLOR : (partyColor.get(pid) || "#8b78b8");
      return shadeByMargin(baseHex, margin);
    }
    if (id === "council_turnout") {
      const c = rec.c;
      if (!c || !c.electorate) return NO_DATA_FILL;
      return css(rampColor(stops, scaleFn(c.ballots / c.electorate)));
    }
    if (id === "council_ind_share" || id === "council_third_share") {
      const c = rec.c;
      if (!c || !c.valid) return NO_DATA_FILL;
      const bp = c.by_party || {};
      const vSum = id === "council_ind_share"
        ? (bp.ind || 0)
        : Object.entries(bp).reduce((s, [pid, n]) => (pid === "kmt" || pid === "dpp" || pid === "ind" ? s : s + n), 0);
      return css(rampColor(stops, scaleFn(vSum / c.valid)));
    }
    if (id === "split_bivar") {
      const isNat = rawElection?.kind === "national";
      const m = rec.m, c = isNat ? rec.pr : rec.c;
      if (!m || !c || !m.valid || !c.valid) return NO_DATA_FILL;
      const ms = foldCounts(m.by_party, { county: v.c, isMayor: true, campMode, allySet, campMayorMap });
      const cs = foldCounts(c.by_party, { county: v.c, isMayor: false, campMode, allySet, campMayorMap });
      if (!ms.length || !cs.length) return NO_DATA_FILL;
      const kmtKey = allySet.size >= 2 && allySet.has("kmt") ? "ally" : "kmt";
      const dppKey = allySet.size >= 2 && allySet.has("dpp") ? "ally" : "dpp";
      const mw = ms[0][0], cw = cs[0][0];
      const idx = mw === kmtKey ? (cw === kmtKey ? 0 : 1) : mw === dppKey ? (cw === dppKey ? 3 : 2) : 4;
      return lens.categories?.[idx]?.color || NO_DATA_FILL;
    }
    if (id === "split_kmt" || id === "split_dpp" || id === "split_tpp" || id === "split_leg_kmt" || id === "split_leg_dpp") {
      const isNat = rawElection?.kind === "national";
      const usePr = isNat && (id === "split_kmt" || id === "split_dpp" || id === "split_tpp");
      const m = rec.m, c = usePr ? rec.pr : rec.c;
      if (!m || !c || !m.valid || !c.valid) return NO_DATA_FILL;
      const basePid = (id === "split_kmt" || id === "split_leg_kmt") ? "kmt" : id === "split_tpp" ? "tpp" : "dpp";
      const key = allySet.size >= 2 && allySet.has(basePid) ? "ally" : basePid;
      const mMap = new Map(foldCounts(m.by_party, { county: v.c, isMayor: true, campMode, allySet, campMayorMap }));
      const cMap = new Map(foldCounts(c.by_party, { county: v.c, isMayor: false, campMode, allySet, campMayorMap }));
      const diffPp = (((mMap.get(key) || 0) / m.valid) - ((cMap.get(key) || 0) / c.valid)) * 100;
      return css(rampColor(stops, scaleFn(diffPp)));
    }
    if (id === "swing_mayor_flip" || id === "swing_kmt" || id === "swing_dpp") {
      const m = rec.m;
      const pm = prevEv?.villages?.[v.id]?.m;
      if (!m || !pm || !m.valid || !pm.valid) return NO_DATA_FILL;
      if (id === "swing_mayor_flip") {
        const curW = Object.entries(m.by_party || {}).sort((a, b) => b[1] - a[1])[0]?.[0];
        const prevW = Object.entries(pm.by_party || {}).sort((a, b) => b[1] - a[1])[0]?.[0];
        if (!curW || !prevW) return NO_DATA_FILL;
        const cats = lens.categories || [];
        let cat = 4;
        if (prevW === "kmt" && curW === "dpp") cat = 0;
        else if (prevW === "dpp" && curW === "kmt") cat = 1;
        else if (prevW === "kmt" && curW === "kmt") cat = 2;
        else if (prevW === "dpp" && curW === "dpp") cat = 3;
        return cats[cat]?.color || "#c084fc";
      }
      const pid = id === "swing_kmt" ? "kmt" : "dpp";
      const diffPp = ((m.by_party?.[pid] || 0) / m.valid - (pm.by_party?.[pid] || 0) / pm.valid) * 100;
      return css(rampColor(stops, scaleFn(diffPp)));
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
      let path = v._path;
      if (!path) {
        path = new Path2D();
        for (const ring of v.rings) {
          path.moveTo(ring[0], ring[1]);
          for (let k = 2; k < ring.length; k += 2) path.lineTo(ring[k], ring[k + 1]);
          path.closePath();
        }
        v._path = path;
      }
      if (lens) {
        ctx.globalAlpha = fillAlpha;
        ctx.fillStyle = fillForVillage(v, evMap[v.id], {
          lens, partyColor, campMode, allySet, campMayorMap, stops, scaleFn, rawElection,
        });
        ctx.fill(path, "evenodd");
      }
      ctx.globalAlpha = 1;
      ctx.strokeStyle = lens ? "rgba(15,12,8,.38)" : "rgba(255,244,218,.26)";
      ctx.lineWidth = strokeW;
      ctx.stroke(path);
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

    const isNat = rawElection?.kind === "national";
    let body = "";
    if (rec) {
      if (isNat) {
        body = fmtRace("總統", rec.m, true)
          + fmtRace("不分區政黨票", rec.pr, false)
          + fmtRace("區域立委", rec.c, false);
      } else {
        body = fmtRace("縣市長", rec.m, true) + fmtRace("議員", rec.c, false);
      }
    } else if (multi) {
      body = `<div class="tt-note muted">跨多村里共設投開票所（第 ${esc(multi.station)} 所），中選會未公布單村拆票，故不拆分估算。</div>`;
    } else {
      body = `<div class="tt-note muted">2021 圖資村里代碼在 ${activeYear} 中選會名冊無對應（可能已裁併或改碼）。</div>`;
    }
    return `<div class="tt-title">${esc(v.county)} ${esc(v.town)} ${esc(v.name)}</div>
      <div class="tt-sub muted">村里代碼 ${esc(v.id)} · ${campMode ? "陣營版" : "嚴格版"}</div>${body}`;
  }

  function openPanel(panelEl, v, { viewElection, rawElection, campMode = false, alliance = [], onCounty, onClose } = {}) {
    if (!panelEl || !v || !ev) return;
    const rec = ev.villages[v.id];
    const multi = !rec ? multiByVill?.get(v.id) : null;
    const isNat = rawElection?.kind === "national";
    const idx = partyIndex(viewElection || rawElection);
    const allySet = alliance.length >= 2 ? new Set(alliance) : new Set();
    const campMayorMap = campMode ? buildCampMayorMap(rawElection) : null;
    const pct = (n, d) => (d > 0 ? `${((n / d) * 100).toFixed(1)}%` : "–");
    const signedPp = (d) => (d == null ? "–" : `${d >= 0 ? "+" : ""}${(d * 100).toFixed(1)}`);
    const pOf = (pid) => idx.get(pid) || { id: pid, short: pid, name: pid, color: "#8b78b8" };

    const foldMap = (counts, isMayor) => new Map(foldCounts(counts, {
      county: v.c, isMayor, campMode, allySet, campMayorMap,
    }));

    const modeTag = [
      campMode ? "陣營版" : "嚴格版",
      allySet.size >= 2 ? `聯盟：${alliance.map((id) => pOf(id).short).join("＋")}` : null,
    ].filter(Boolean).join(" · ");

    const mLabel = isNat ? "總統" : "縣市長";
    const sLabel = isNat ? "政黨票" : "議員";
    const mShort = isNat ? "總" : "長";
    const sShort = isNat ? "政" : "議";

    let bodyHtml = "";
    if (rec) {
      const mMap = foldMap(rec.m?.by_party, true);
      const sSrc = isNat ? rec.pr : rec.c;
      const cMap = foldMap(sSrc?.by_party, false);
      const legMap = isNat ? foldMap(rec.c?.by_party, false) : null;
      const mv = rec.m?.valid || 0;
      const cv = sSrc?.valid || 0;
      const legv = isNat ? (rec.c?.valid || 0) : 0;
      const allPids = [...new Set([...mMap.keys(), ...cMap.keys(), ...(legMap ? legMap.keys() : [])])]
        .sort((a, b) => ((mMap.get(b) || 0) + (cMap.get(b) || 0)) - ((mMap.get(a) || 0) + (cMap.get(a) || 0)));

      // Village-level comparison table
      const geoid8 = `${v.c}${v.d}`;
      const nomNotes = [];
      const sumRows = allPids.map((pid) => {
        const ms = mv > 0 ? (mMap.get(pid) || 0) / mv : null;
        const cs = cv > 0 ? (cMap.get(pid) || 0) / cv : null;
        const diff = ms != null && cs != null ? ms - cs : null;
        const cls = diff == null ? "" : diff > 0.005 ? "pos" : diff < -0.005 ? "neg" : "";
        const nw = !isNat && (pid === "kmt" || pid === "dpp" || pid === "tpp") ? nominationStatus(rawElection, geoid8, pid) : null;
        if (nw && (ms || 0) > 0.05) nomNotes.push(`${pOf(pid).short}：${nw.text}`);
        const warnMark = nw ? ` <span class="nom-warn" title="${esc(nw.text)}">⚠</span>` : "";
        const legCol = isNat ? `<td class="num">${pct(legMap.get(pid) || 0, legv)}</td>` : "";
        return `<tr>
          <td>${partyChip(pOf(pid))}${warnMark}</td>
          <td class="num">${pct(mMap.get(pid) || 0, mv)}</td>
          <td class="num">${pct(cMap.get(pid) || 0, cv)}</td>
          <td class="num vp-diff ${cls}">${signedPp(diff)}</td>
          ${legCol}
        </tr>`;
      }).join("");

      // Per-station split-ticket breakdown (top 2 parties of this village shown side-by-side per station)
      const focusPids = allPids.slice(0, 2);
      const stList = rec.s || [];
      const stHeader = focusPids.map((pid) => `<th class="num">${esc(pOf(pid).short)}<br><small>${mShort}／${sShort}／差</small></th>`).join("");
      const stRows = stList.map((st) => {
        const sm = foldMap(st.m, true);
        const sc = foldMap(isNat ? st.pr : st.c, false);
        const stSv = isNat ? (st.prv || 0) : (st.cv || 0);
        const cols = focusPids.map((pid) => {
          const ms = st.mv > 0 ? (sm.get(pid) || 0) / st.mv : null;
          const cs = stSv > 0 ? (sc.get(pid) || 0) / stSv : null;
          const diff = ms != null && cs != null ? ms - cs : null;
          const cls = diff == null ? "" : diff > 0.005 ? "pos" : diff < -0.005 ? "neg" : "";
          return `<td class="num">${pct(sm.get(pid) || 0, st.mv)} / ${pct(sc.get(pid) || 0, stSv)}<br><span class="vp-diff ${cls}">${signedPp(diff)} pp</span></td>`;
        }).join("");
        return `<tr><td><b>#${esc(st.no)}</b><br><small class="muted">${int(st.mv)} / ${int(stSv)}票</small></td>${cols}</tr>`;
      }).join("");

      const turnM = rec.m?.electorate ? `${mLabel}投票率 <b>${pct(rec.m.ballots, rec.m.electorate)}</b>（有效票 ${int(mv)}）` : "";
      const turnC = sSrc?.electorate ? `${sLabel}投票率 <b>${pct(sSrc.ballots, sSrc.electorate)}</b>（有效票 ${int(cv)}）` : "";
      bodyHtml = `
        <section class="cp-sec">
          <h3>村里彙總：${mLabel} vs ${sLabel}（差值＝${mLabel} − ${sLabel}，百分點）</h3>
          <table class="el-table vp-table">
            <thead><tr><th>政黨</th><th class="num">${mLabel}</th><th class="num">${sLabel}</th><th class="num">差 (pp)</th>${isNat ? `<th class="num">區域立委</th>` : ""}</tr></thead>
            <tbody>${sumRows}</tbody>
          </table>
          <p class="muted el-facts">${[turnM, turnC].filter(Boolean).join(" · ")}</p>
          ${nomNotes.length ? `<p class="nom-banner">⚠ 提名提醒：${nomNotes.map(esc).join("；")}</p>` : ""}
        </section>
        <section class="cp-sec">
          <h3>各投開票所分票明細（共 ${stList.length} 所）</h3>
          ${stList.length ? `<table class="el-table vp-st-table">
            <thead><tr><th>所別<br><small>有效票 ${mShort}/${sShort}</small></th>${stHeader}</tr></thead>
            <tbody>${stRows}</tbody>
          </table>` : `<p class="muted">無單所資料。</p>`}
          <p class="muted vp-caveat">註：投開票所彙總屬於區位推論，非個人層級分票${isNat ? "；總統與政黨票皆為全國單一選區，無提名不足雜訊。" : "；若某政黨在該議員選區未提名或提名不足，差值會被拉大。"}</p>
        </section>`;
    } else if (multi) {
      const mMap = foldMap(multi.m?.by_party, true);
      const sSrc = isNat ? multi.pr : multi.c;
      const cMap = foldMap(sSrc?.by_party, false);
      const mv = multi.m?.valid || 0;
      const cv = sSrc?.valid || 0;
      const allPids = [...new Set([...mMap.keys(), ...cMap.keys()])];
      const rows = allPids.map((pid) => `<tr>
        <td>${partyChip(pOf(pid))}</td>
        <td class="num">${int(mMap.get(pid) || 0)} (${pct(mMap.get(pid) || 0, mv)})</td>
        <td class="num">${int(cMap.get(pid) || 0)} (${pct(cMap.get(pid) || 0, cv)})</td>
      </tr>`).join("");
      bodyHtml = `<section class="cp-sec">
        <h3>跨多村里共設投開票所（第 ${esc(multi.station)} 所）</h3>
        <p class="muted">中選會將多個村里合併於同一所計票（代碼：${multi.villages.map((x) => `<code>${esc(x)}</code>`).join("、")}），本專案不拆分估算，以下為該所合併得票：</p>
        <table class="el-table"><thead><tr><th>政黨</th><th class="num">${mLabel}</th><th class="num">${sLabel}</th></tr></thead><tbody>${rows}</tbody></table>
      </section>`;
    } else {
      bodyHtml = `<section class="cp-sec"><p class="muted">此 2021 圖資村里代碼（<code>${esc(v.id)}</code>）在 ${activeYear} 中選會名冊中無對應（可能於該屆與 2021 年間裁併或改碼），不估算補值。</p></section>`;
    }

    panelEl.innerHTML = `
      <div class="cp-head">
        <div>
          <div class="cp-kicker">${esc(v.county)} · ${esc(v.town)} · <code>${esc(v.id)}</code></div>
          <h2>${esc(v.name)}</h2>
          <div class="cp-sub muted">${esc(modeTag)} · <button type="button" class="link-btn vp-back-county">查看${esc(v.county)}總覽 →</button></div>
        </div>
        <button class="icon-btn cp-close" aria-label="關閉村里面板">✕</button>
      </div>
      <div class="cp-body">${bodyHtml}</div>`;
    panelEl.hidden = false;
    panelEl.querySelector(".cp-close").onclick = () => onClose?.();
    const backBtn = panelEl.querySelector(".vp-back-county");
    if (backBtn) backBtn.onclick = () => onCounty?.();
  }

  return { ensureLoaded, setYear, ready, draw, hit, tooltipHtml, openPanel };
}
