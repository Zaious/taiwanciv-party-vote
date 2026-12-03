import { esc } from "../format.js";
import { icon, glyph } from "./icon.js";
import { statDefs, fmtStat } from "./yieldReport.js";

// The national stats are buttons: each opens its report (ui/yieldReport.js, wired in main.js).
export function renderTopbar(nation) {
  const items = statDefs(nation).map((d) => {
    const ic = d.yield ? glyph(d.yield, 17) : icon(d.iconId, d.emoji, { size: 17 });
    const value = fmtStat(d, d.value);
    const tip = `${d.name}：${d.description} 點擊查看報告。`;
    return `<button type="button" class="yield" data-report="${esc(d.key)}" aria-expanded="false" aria-haspopup="dialog" aria-controls="yield-report"
      title="${esc(tip)}" aria-label="${esc(d.name)}：${esc(value)}。開啟報告">
      <span class="ico" style="color:${esc(d.color)}">${ic}</span><span style="color:${esc(d.color)}">${esc(value)}</span><span class="caret" aria-hidden="true"></span></button>`;
  });
  const el = document.getElementById("yields");
  el.innerHTML = items.join("");
  // When the bar is too narrow for every yield, the row scrolls on its own (search and buttons always fit);
  // a fade on the right edge shows there is more.
  const check = () => el.classList.toggle("clipped", el.scrollWidth > el.clientWidth + 1);
  if (typeof ResizeObserver === "function") new ResizeObserver(check).observe(el);
  check();
  watchBarOverflow(document.getElementById("topbar"));
  document.getElementById("turn").innerHTML = `回合 <b>${esc(nation.year ?? "")}</b>`;
}

export function updateTurn(rawElection, nation) {
  const el = document.getElementById("turn");
  if (!el || !rawElection) return;
  const yr = rawElection.year ?? "";
  const kindLabel = rawElection.kind === "national" ? "總統與立委" : "九合一地方";
  const electorate = rawElection.electorate_total || Object.values(rawElection.mayors || {}).reduce((s, m) => s + (m.electorate || 0), 0);
  const popYear = rawElection.population_year || nation?.year || 2025;
  const popTotal = rawElection.population_total || nation?.nation?.population || 0;
  const elStr = electorate ? ` · 選舉人數 ${electorate.toLocaleString("zh-TW")}` : "";
  el.innerHTML = `回合 <b>${esc(yr)}</b> · ${kindLabel}`;
  el.title = `${rawElection.vintage || `${yr} ${kindLabel}`}${elStr}`;

  // Sync topbar population pill with the selected election year's electorate (with total registered population in tooltip)
  const popBtn = document.querySelector('#yields button[data-report="population"]');
  if (popBtn && (electorate || popTotal)) {
    const valSpan = popBtn.querySelectorAll("span")[1];
    const shown = electorate || popTotal;
    const fmt = `${Math.round(shown / 1e4).toLocaleString("zh-TW")}萬`;
    if (valSpan) valSpan.textContent = fmt;
    const shareStr = electorate && popTotal ? `（占總人口 ${((electorate / popTotal) * 100).toFixed(1)}%）` : "";
    const tip = `${yr} 選舉人數：${electorate.toLocaleString("zh-TW")} 人${popTotal ? ` / ${popYear} 年底戶籍總人口：${popTotal.toLocaleString("zh-TW")} 人${shareStr}` : ""}。點擊查看各縣市明細。`;
    popBtn.title = tip;
    popBtn.setAttribute("aria-label", tip);
  }
}

// Phones scroll the whole bar sideways. Mark which ends have more to show (.more-l / .more-r) so CSS can fade
// them: without a cue the yields look cut off after the second or third value.
function watchBarOverflow(bar) {
  if (!bar || bar.dataset.overflowWatch) return;
  bar.dataset.overflowWatch = "1";
  let raf = 0;
  const update = () => {
    raf = 0;
    const max = bar.scrollWidth - bar.clientWidth;
    bar.classList.toggle("more-l", max > 1 && bar.scrollLeft > 1);
    bar.classList.toggle("more-r", max > 1 && bar.scrollLeft < max - 1);
  };
  const queue = () => { if (!raf) raf = requestAnimationFrame(update); };
  bar.addEventListener("scroll", queue, { passive: true });
  addEventListener("resize", queue);
  if (typeof ResizeObserver === "function") {
    const ro = new ResizeObserver(queue);
    ro.observe(bar);
    for (const child of bar.children) ro.observe(child);
  }
  // Extensions add top-bar buttons later.
  if (typeof MutationObserver === "function") new MutationObserver(queue).observe(bar, { childList: true, subtree: true });
  queue();
}
