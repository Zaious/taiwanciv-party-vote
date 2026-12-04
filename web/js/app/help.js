// Keyboard & mouse cheat-sheet.
import { icon } from "../ui/icon.js";

const isMac = /Mac|iPhone|iPad/.test(navigator.platform || navigator.userAgent || "");
const MOD = isMac ? "⌘" : "Ctrl";
const SOURCE_URL = "https://github.com/Zaious/taiwanciv-party-vote";
const UPSTREAM_URL = "https://karpathy.ai/usaciv/"; // the original this site is ported from

const ROWS = [
  ["移動與縮放", [
    [["拖曳", "←↑→↓", "WASD"], "平移地圖"],
    [["滾輪", "+", "–"], "放大與縮小（放大後自動顯示村里多邊形）"],
    [["雙擊"], "放大該處"],
    [["雙指"], "捏合縮放、拖曳平移（觸控）"],
    [["小地圖"], "點擊或拖曳以快速跳轉"],
  ]],
  ["探索與面板", [
    [["點擊縣市"], "開啟縣市長與議會選情面板"],
    [["點擊村里"], "放大至村里後點擊，查看各投開票所分票明細"],
    [["上方政黨條"], "開啟全國縣市長與議員席次總覽"],
    [["/", `${MOD} K`], "搜尋縣市與鄉鎮市區"],
    [["L", "Shift L"], "下一個／上一個選舉濾鏡"],
    [["圖例"], "滑鼠移到色階上或拖曳，只顯示該區間"],
  ]],
  ["選舉檢視工具", [
    [["2014–2026"], "頂排下方懸浮時間軸切換七屆選舉（4 屆九合一＋3 屆總統／政黨票／立委，同步 #year=）"],
    [["透視地形"], "半透明疊加 Civ 地形／實心政黨色切換"],
    [["左右對照"], "右圖可任選同屆不同票（議員／政黨票／區域立委）或任意另一屆年份（支援地方 vs 總統對照）"],
    [["票數氣泡"], "以圓面積對比 368 鄉鎮有效票數，抵消面積誤導"],
    [["分票散佈圖"], "45° 對照 368 鄉鎮得票率（地方：市長 vs 議員；中央：總統 vs 政黨票），點選直飛"],
    [["嚴格版／陣營版"], "切換中選會推薦政黨與分年共識本陣營，或自組聯盟"],
  ]],
  ["視窗", [
    [["?"], "開啟本說明"],
    [["Esc"], "依序關閉說明、搜尋、散佈圖、資料年鑑與面板"],
  ]],
];

export function initHelp() {
  const modal = document.getElementById("help");
  if (!modal) return { open() {}, close() {}, get isOpen() { return false; } };
  const card = modal.querySelector(".help-card");
  let restore = null;
  card.innerHTML = `
    <button class="icon-btn help-close" data-close aria-label="關閉說明">${icon("close", "✕", { size: 13 })}</button>
    <h2 id="help-title">${icon("help", "?", { size: 22 })}<span>操作說明</span></h2>
    <div class="help-cols">${ROWS.map(([title, rows]) => `
      <section><h3>${title}</h3>${rows.map(([keys, what]) => `
        <div class="help-row"><span class="keys">${keys.map((k) => `<kbd>${k}</kbd>`).join("")}</span><span>${what}</span></div>`).join("")}
      </section>`).join("")}</div>
    <p class="help-foot">所有選舉票數皆取自中央選舉委員會公開資料，詳見<b>資料年鑑</b>的方法論、分裂投票限制與資料來源。
      網址列的連結隨時保存目前畫面（濾鏡、陣營／聯盟、左右對照與視角）。<br>
      編年史記工作室 <a href="https://studio.chroniclecore.com" target="_blank" rel="noopener">ChronicleCore Studio</a> 出品，作者 Zaious。MIT 授權，<a href="${SOURCE_URL}" target="_blank" rel="noopener">原始碼在 GitHub</a>；歡迎到 <a href="https://portaly.cc/chroniclecore" target="_blank" rel="noopener">Portaly</a> 支持作者（贊助不解鎖功能）。<br>
      獨立專案，未獲中央選舉委員會、任何政黨或候選人贊助或背書；fork 自 <a href="https://github.com/i-am-alvin/taiwanciv" target="_blank" rel="noopener">i-am-alvin/taiwanciv</a>，改編自 Andrej Karpathy 的 <a href="${UPSTREAM_URL}" target="_blank" rel="noopener">usaciv</a>（MIT 授權）。</p>`;

  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restore && document.contains(restore)) restore.focus();
    restore = null;
  };
  modal.addEventListener("click", (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  });
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    e.preventDefault(); // keep the focus inside the card: the close button and the links in the footer
    const stops = [...card.querySelectorAll("[data-close], a[href]")];
    const k = stops.indexOf(document.activeElement);
    stops[(k + (e.shiftKey ? -1 : 1) + stops.length) % stops.length]?.focus();
  });

  return {
    open() {
      if (!modal.hidden) return;
      restore = document.activeElement;
      modal.hidden = false;
      card.querySelector("[data-close]").focus();
    },
    close,
    toggle() { modal.hidden ? this.open() : close(); },
    get isOpen() { return !modal.hidden; },
  };
}
