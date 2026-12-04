// The Almanac (資料年鑑): what every number means, methodology, limitations, and exact data sources.
// Page ids stay English (main.js may open pages by id); `title` is what the reader sees.
// Sources and vintages are read from the data files rather than hardcoded.
import { resolveTables } from "../terrain.js";
import { esc } from "../format.js";
import { icon, glyph } from "./icon.js";
import { useSources } from "./infoPanel.js";

const COVER_ICON = { forest_deciduous: "l-forest", forest_evergreen: "l-forest", forest_mixed: "l-forest", cropland: "l-farmland", pasture: "l-farmland", urban: "l-developed" };
const SCALE_NAME = { log: "對數", linear: "線性" };
const SOURCE_URL = "https://github.com/Zaious/taiwanciv-party-vote";
const UPSTREAM_URL = "https://karpathy.ai/usaciv/";
const DEFAULT_PAGE = "About this map";
const num = (v) => (Number.isFinite(v) ? v.toLocaleString("zh-TW") : "–");

export function initPedia(data) {
  const modal = document.getElementById("pedia");
  const card = modal.querySelector(".modal-card");
  const nav = document.getElementById("pedia-nav");
  const body = document.getElementById("pedia-body");
  const srcName = (id) => data.sources?.find((s) => s.id === id)?.title || id || "";
  useSources(data.sources);
  let restoreFocus = null;

  const h2 = (ic, fb, text) => `<h2>${icon(ic, fb, { size: 24 })}<span>${esc(text)}</span></h2>`;
  // world.json grid units are map units, not km: projection.scale = map units per km (docs/PORTING.md).
  const hexKm = () => {
    const scale = data.world.projection?.scale > 0 ? data.world.projection.scale : 1;
    return +((data.world.grid.radius * 2) / scale).toFixed(1);
  };
  const stateCount = () => (data.states?.length || data.world.states?.length || 0);
  const cecSource = () => (data.sources || []).find((s) => s.id === "cec_2026");

  const renderLensMeta = (l) => {
    if (l.format === "category" && Array.isArray(l.categories) && l.categories.length) {
      const chips = l.categories
        .map((c) => `<span style="display:inline-flex;align-items:center;gap:4px;margin-right:8px"><span class="swatch" style="background:${esc(c.color || "#888")}"></span>${esc(c.name || c.id || "")}</span>`)
        .join("");
      return `<div style="margin-top:4px;line-height:1.6">${chips}</div><span class="muted">類別濾鏡${l.source ? " · " + esc(srcName(l.source)) : ""}</span>`;
    }
    return `<i class="le-ramp" style="background:linear-gradient(90deg, ${(l.ramp || []).map(esc).join(",")})"></i>
      <span class="muted">${Array.isArray(l.domain) ? `色階：${esc(SCALE_NAME[l.scale] || l.scale || "")}，${num(l.domain[0])}–${num(l.domain[1])} ${esc(l.unit || "")}` : esc(l.unit || "")}${
        l.higher_is === "good" ? " · 越高越好" : l.higher_is === "bad" ? " · 越高越差" : ""}${l.source ? " · " + esc(srcName(l.source)) : ""}</span>`;
  };

  const pages = [
    { id: "About this map", title: "關於本地圖", html: () => `
      ${h2("pedia", "📖", "關於本地圖")}
      <p><b>臺灣文明地圖 ✕ 選舉編年史（taiwanciv-party-vote）</b>以 4X 策略遊戲的六角格畫法，完整呈現 <b>2014–2026 共七屆臺灣大型選舉</b>：四屆九合一地方公職人員選舉（2014、2018、2022、2026：22 縣市長與縣市議員）與三屆總統暨立法委員選舉（2016、2020、2024：總統副總統、34 席不分區政黨票、73 席區域立委）。
      本站只收錄選舉與地理人口資料，不夾雜社經產出指標；地圖上每一個地塊、每一筆票數都來自公開官方資料，完整清單見「資料來源」。</p>
      <h4>收錄範圍與尺度</h4>
      <p>臺灣本島與澎湖以臺灣為中心的 Albers 等積投影展開，切成 ${data.world.grid.cols}×${data.world.grid.rows}
      個六角格，每格對角約 ${hexKm()} 公里；金門縣（含烏坵）與連江縣則以 <b>1:1 原比例跳接</b>至西北方外海並加框標示「位置示意」，讓全臺本島居中呈現且不扭曲地塊尺規。
      面積小於單格門檻的獨立離島鄉鎮（北竿、莒光、東引、烏坵、小琉球、西嶼、七美）於六角格層保底保留 1 格以便全臺視角檢視與互動，放大後則切換回真實比例的 7,701 個村里多邊形。
      每個六角格歸屬於所在的縣市（共 ${stateCount() || 22} 個）與鄉鎮市區（368 個）；
      點擊任一村里即可查看該村里底下各投開票所的縣市長 vs 議員分票明細。
      東沙群島與南沙群島在地圖範圍之外。</p>
      <p>地圖上保留機場與港口作為預設地標建築，並省略公路與鐵路線條以避免干擾選區與政黨版圖判讀。</p>
      <h4>操作方式</h4>
      <p>拖曳或按方向鍵／WASD 平移 · 滾輪、+/– 或雙擊縮放 · 點擊縣市開啟選情面板 · 放大至村里後點擊查看各投開票所明細 ·
      / 或 ⌘K 搜尋 · L 切換濾鏡 · ? 查看操作說明 · Esc 關閉視窗。</p>
      <p>網址列隨時保存目前畫面狀態（濾鏡、透視／實心、左右對照、票數氣泡、嚴格版／陣營版、自組聯盟與視角）；按「分享」可複製連結或下載 1600×900 圖片。</p>
      <h4>出品、支持與原始碼</h4>
      <p>編年史記工作室 <a href="https://studio.chroniclecore.com" target="_blank" rel="noopener">ChronicleCore Studio</a> 出品，作者 Zaious。
      MIT 授權，<a href="${SOURCE_URL}" target="_blank" rel="noopener">原始碼在 GitHub</a>。</p>
      <p>本站免費且開源。如果這張地圖對你有幫助，歡迎到 <a href="https://portaly.cc/chroniclecore" target="_blank" rel="noopener">Portaly</a> 支持作者；贊助不會解鎖任何功能。</p>
      <p>本站不需要帳號，自己也不設 cookie；以 <a href="https://www.cloudflare.com/web-analytics/" target="_blank" rel="noopener">Cloudflare Web Analytics</a> 計算頁面瀏覽次數（Cloudflare 說明它不使用 cookie）。最近用過的濾鏡只記在你的瀏覽器裡，不會送出。</p>
      <p class="muted">獨立專案，未獲中央選舉委員會、任何政黨或候選人贊助或背書。
      地圖引擎 fork 自 <a href="https://github.com/i-am-alvin/taiwanciv" target="_blank" rel="noopener">i-am-alvin/taiwanciv</a>（MIT 授權），
      源自 Andrej Karpathy 的 <a href="${UPSTREAM_URL}" target="_blank" rel="noopener">usaciv</a>（MIT 授權）。</p>` },

    { id: "Methodology", title: "方法論與陣營", html: () => `
      ${h2("pedia", "⚖️", "方法論與陣營")}
      <p>政黨歸屬採取<b>兩層分離</b>設計，避免將主觀政治判斷混入原始計票資料：</p>
      <h4>第一層：嚴格版（預設）</h4>
      <p>100% 依中央選舉委員會公告之「推薦政黨」欄位歸類。凡無政黨推薦（包含實際上與特定政黨結盟、曾任黨職或獲禮讓但以無黨籍登記參選者），一律歸為「無黨籍」。</p>
      <h4>第二層：陣營版（分年共識本，依「當時」原則）</h4>
      <p>切換上方列「陣營版」（網址 <code>#mode=camp</code>）後，系統會套用當年度的共識本
      （<code>consensus/camps_2014.yaml</code> 至 <code>camps_2026.yaml</code>），將社會已有明確共識的無黨籍候選人歸入對應陣營（例如 2026 新竹市長高虹安歸入台灣民眾黨陣營）。</p>
      <p>共識本採嚴格規範：<b>絕不以程式自動推論</b>，每一筆歸類皆須附<b>該次投票日以前（依當時）</b>的公開新聞或官方聲明來源，並經 Pull Request 公開審查後始得收錄，不以事後發展回頭改寫歷史；點擊上方列「共識本」按鈕即可檢視當屆名單。</p>
      <h4>使用者自組聯盟</h4>
      <p>若您想觀察特定政黨組合（例如藍白合、泛綠等），可在「共識本／自組聯盟」視窗勾選多個政黨合併計票。
      自組聯盟只保存在您的瀏覽器網址列（<code>#ally=…</code>）供即時比較與分享，絕不寫回專案資料檔。</p>
      <h4>零估算與跨村里投開票所</h4>
      <p>中選會未提供之數據一律留空（<code>null</code>），不補 0、不做任何推估。
      全國共有 7 個投開票所（涉及 18 個村里，主要位於連江縣）由多個村里共用同一所投票；本站保留於 <code>multi_village_stations</code> 獨立標註，不任意拆票分攤至個別村里。</p>
      <h4>投開票所座標說明</h4>
      <p>中選會未釋出全國統一之投開票所經緯度座標，且都會區多數投開票所落於同一個約 2 公里的六角格內，額外地理編碼點位並無判讀效益。
      因此本站不繪製估計點位，改以「放大至村里 → 點擊村里開啟側欄」的方式，完整列出該村里底下每個投開票所的縣市長與議員分票明細表。</p>` },

    { id: "Split-ticket", title: "分裂投票與限制", html: () => `
      ${h2("layers", "🔀", "分裂投票與限制")}
      <p>地方選舉同時選出單一席次的「縣市長」與複數選區的「縣市議員」，兩張選票之間的落差能反映地方派系、人脈與政黨認同的結構差異。本站提供四種閱讀工具：</p>
      <ul>
        <li><b>2×2 雙變量與政黨分票差濾鏡</b>：<code>split_bivar</code> 呈現市長藍／綠與議員藍／綠／非藍綠的組合；<code>split_kmt</code>、<code>split_dpp</code> 計算同一政黨（或陣營／聯盟）的「縣市長得票率 − 議員得票率」（單位：百分點 pp）。</li>
        <li><b>左右對照（<code>#compare=1</code>）</b>：左圖顯示縣市長政黨與領先強度，右圖顯示 161 個一般議員選區（<code>T1</code>）的政黨與領先強度，雙圖同步縮放與平移。</li>
        <li><b>票數氣泡（<code>#bubbles=1</code>）</b>：在 368 個鄉鎮市區重心疊加面積與有效票數成正比的政黨圓點，抵消山區鄉鎮面積過大造成的視覺誤導。</li>
        <li><b>分票散佈圖</b>：以 45° 對角線對照全臺 368 個鄉鎮市區的縣市長 vs 議員得票率，點面積正比於有效票數，點擊圓點即可飛至該鄉鎮村里視角。</li>
      </ul>
      <h4>方法限制（判讀時請注意）</h4>
      <p><b>1. 區位推論（Ecological Inference），並非個人分票：</b>
      臺灣採無記名投票，沒有個人層級的選票紀錄（ballot-level record）。投開票所與村里加總呈現的是「該區域內兩張選票總得票率的淨差值」，
      不能直接推論個別選民實際的分裂投票比例（往來抵銷的個人分票在加總後不會顯現）。</p>
      <p><b>2. 議員未提名或提名不足的結構誤差：</b>
      縣市議員採複數選區單記非讓渡投票制（SNTV）。若某政黨在特定一般議員選區未提名（0 人），或在應選 4 席以上的大選區僅提名 1 人，該黨在當地的議員得票率必然偏低，導致「市長 − 議員」分票差出現偏高的正值。
      本站於這類選區加繪<b>斜線網紋</b>並在散佈圖以虛線外框與 <code>⚠</code> 標示提醒，避免誤判為單純的選民分裂投票。</p>
      <p><b>3. 跨類型對照（地方選舉 vs 總統大選）之結構差異：</b>
      透過左右對照同時檢視「縣市長」與「總統」兩次不同類型的選舉時，請留意兩者投票率（總統大選通常高於地方選舉）、返鄉投票意願、年輕與中間選民動員結構，以及候選人個人效應皆有明顯差異；兩者票差反映的是「地方執政板塊與全國大選投票傾向的結構落差」，而非單一時間點的選民翻盤。</p>
      <p><b>4. 總統與政黨票同日分票：</b>
      2016、2020、2024 年總統大選與不分區政黨票皆為全國單一選區、同日投票，不存在複數選區提名不足雜訊，因此「總統 − 政黨票」是最乾淨的同日分裂投票指標；區域立委（73 選區）則仍須留意個別選區各政黨有無提名（本站於未提名選區同樣加繪斜線網紋提醒）。</p>
      <p><b>5. 村里界線年份差異：</b>
      村里多邊形底圖採內政部 2021 年界線（<code>taiwan-atlas@2021.9.20</code>，共 7,701 村里），與 2026 年中選會 7,781 個村里代碼有 7,675 個完全相符。
      其餘 26 個 2021 獨有（整併或更名）與 106 個 2026 新設村里尚未有對應多邊形，詳見版本庫 <code>docs/data/villages_2021_vs_2026.md</code>；其票數仍完整計入所屬鄉鎮與縣市合計。</p>` },

    { id: "Lenses", title: "濾鏡", html: () => `
      ${h2("layers", "▤", "濾鏡")}
      <p>濾鏡以單一選舉指標替地圖上色${data.lenses.vintage ? `（${esc(data.lenses.vintage)}）` : ""}。
      縮小檢視時依 368 個鄉鎮市區著色於六角格；放大後自動切換為 7,675 個已對齊之村里多邊形。
      政黨勝選類濾鏡（縣市長、鄉鎮議員、一般議員選區）以<b>色相代表最高票政黨、深淺代表領先差距強度</b>（0 pp 淺色激戰至 ≥35 pp 濃郁鐵票）。</p>
      <p>把游標移到圖例上或在上面拖曳，地圖會只高亮顯示該區間；開啟「透視地形」可在政黨版圖下透出山脈、河川與地表覆蓋。</p>
      ${data.lenses.lenses?.length ? "" : `<p class="muted">這一版資料沒有濾鏡。</p>`}
      ${(data.lenses.groups?.length ? data.lenses.groups : [{ id: null, name: "" }]).map((g) => {
        const ls = (data.lenses.lenses || []).filter((l) => !g.id || l.group === g.id);
        if (!ls.length) return "";
        return `${g.name ? `<h3 class="grp">${icon(`g-${g.id}`, "", { size: 16 })} ${esc(g.name)}</h3>` : ""}${ls.map((l) => `
          <div class="lens-entry"><div class="le-ic">${glyph(l, 26)}</div><div>
          <h4>${esc(l.name)}</h4><p>${esc(l.description || "")}<br>
          ${renderLensMeta(l)}</p></div></div>`).join("")}`;
      }).join("")}` },

    { id: "States", title: "縣市與村里", html: () => `
      ${h2("terrain", "🗺️", "縣市與村里")}
      <p>地圖上共有 ${stateCount() || 22} 個縣市。每個縣市的疆界色帶代表當選縣市長的政黨（隨嚴格版／陣營版與自組聯盟切換），
      虛線子分界標示各縣市的 161 個一般議員選區（<code>T1</code>）。</p>
      <p>點擊任一縣市橫幅或六角格，會開啟該縣市的選情面板，列出縣市長各候選人得票數與得票率、縣市議會各政黨席次與總得票占比，以及人口規模。</p>
      <p>放大地圖至村里層級後，游標懸停可即時檢視該村里的縣市長與議員前幾名政黨得票；點擊村里則在右側面板列出該村里底下各投開票所的縣市長 vs 議員分票明細表。</p>` },

    { id: "Terrain", title: "地形", html: () => {
      const t = data.w?.tables || resolveTables(data.world.tables);
      const hasCover = Array.isArray(data.world.cover);
      const row = (x) => `<tr><td class="nm">${x.color ? `<span class="swatch" style="background:${esc(x.color)}"></span>` : ""}${
        COVER_ICON[x.key] ? icon(COVER_ICON[x.key], "", { size: 15 }) + " " : ""}<b>${esc(x.name)}</b></td><td>${esc(x.rule || "")}</td></tr>`;
      return `
      ${h2("terrain", "🗺️", "地形")}
      <p>每個六角格取格內高程取樣的平均值。起伏的分級看這些取樣的平均高程與粗糙度（標準差）；
      陰影來自與相鄰六角格的高程差，光從西北方打來。</p>
      <h4>${icon("l-forest", "🌲", { size: 16 })} 地表覆蓋</h4>
      ${hasCover
        ? `<p>每個六角格的底色是它最主要的地表覆蓋類別，也就是格內陸地取樣中占比最大的一類。
           小圖示表現混合的情形：樹木的多寡隨森林占比增減，田畦、蘆葦、灌叢與草叢則分別標示農地、濕地、灌叢地與草地。</p>
           <table>${t.cover.filter((x) => x.id > 0).map(row).join("")}</table>`
        : `<p class="muted">這一版資料還沒有地表覆蓋圖層，陸地依高程上色。</p>`}
      <h4>地勢起伏</h4>
      <table>${t.relief.map(row).join("")}</table>
      <h4>${icon("r-hydro", "💧", { size: 16 })} 水域</h4>
      <table>${t.water.filter((x) => x.id > 0).map(row).join("")}</table>
      <h4>境外</h4>
      <p class="muted">地圖範圍內的境外陸地（例如金門、馬祖鄰近的對岸沿海）罩著一層薄霧：只作為背景，沒有細部資料。</p>`;
    } },

    { id: "Sources", title: "資料來源", html: () => {
      const cec = cecSource();
      return `
      ${h2("pedia", "📖", "資料來源")}
      <p><b>中選會選舉資料版本說明：</b>${esc(cec?.vintage || "115 年地方公職人員選舉（2026-11-28）")}。
      計票檔 <code>all.zip</code> 經與中選會開票結果網頁逐區比對校核（已依中選會網頁修正臺北市中山區第 929 投開票所 353 票誤植差異），
      並將於中選會 2026-12-04 正式公告當選名單後重新擷取複核。</p>
      ${data.sources?.length ? "" : `<p class="muted">這一版資料沒有 sources.json。</p>`}
      ${(data.sources || []).map((s) => `
        <h4>${esc(s.title || s.id || "")}</h4>
        <p>${esc(s.description || "")}<br>
        <span class="muted">${[s.publisher, s.license, s.vintage].filter(Boolean).map(esc).join(" · ")}${
          s.homepage ? ` · <a href="${esc(s.homepage)}" target="_blank" rel="noopener">官方網站</a>` : ""}</span></p>
        <table>${(s.files || []).map((f) => `<tr><td><code>${esc(f.url || "")}</code></td><td class="muted" style="white-space:nowrap">${esc((f.retrieved || "").slice(0, 10))}<br>${((f.bytes || 0) / 1e6).toFixed(1)} MB</td></tr>`).join("")}</table>`).join("")}
      <p class="muted">編年史記工作室 <a href="https://studio.chroniclecore.com" target="_blank" rel="noopener">ChronicleCore Studio</a> 出品，作者 Zaious。
      MIT 授權，<a href="${SOURCE_URL}" target="_blank" rel="noopener">原始碼在 GitHub</a>；歡迎到 <a href="https://portaly.cc/chroniclecore" target="_blank" rel="noopener">Portaly</a> 支持作者。
      地圖引擎改編自 <a href="https://github.com/i-am-alvin/taiwanciv" target="_blank" rel="noopener">i-am-alvin/taiwanciv</a> 與 Andrej Karpathy 的 <a href="${UPSTREAM_URL}" target="_blank" rel="noopener">usaciv</a>（MIT 授權）。</p>` ;
    } },
  ];
  const pageById = new Map(pages.map((p) => [p.id, p]));
  // A caller may pass the id or the Chinese title; legacy "Yields" falls back to Methodology.
  const resolve = (name) => pageById.get(name) || (name === "Yields" ? pageById.get("Methodology") : null) || pages.find((p) => p.title === name) || pageById.get(DEFAULT_PAGE);

  const show = (name) => {
    const page = resolve(name);
    body.innerHTML = page.html();
    body.scrollTop = 0;
    nav.querySelectorAll("button").forEach((b) => {
      const on = b.dataset.page === page.id;
      b.classList.toggle("active", on);
      b.setAttribute("aria-current", on ? "page" : "false");
    });
  };
  nav.innerHTML = `<div class="hd">資料年鑑</div>` + pages.map((p) => `<button data-page="${esc(p.id)}">${esc(p.title)}</button>`).join("");
  nav.onclick = (e) => {
    const b = e.target.closest("button[data-page]");
    if (b) show(b.dataset.page);
  };
  const close = () => {
    if (modal.hidden) return;
    modal.hidden = true;
    if (restoreFocus && document.contains(restoreFocus)) restoreFocus.focus();
    restoreFocus = null;
  };
  modal.onclick = (e) => {
    if (e.target === modal || e.target.closest("[data-close]")) close();
  };
  // Keep Tab inside the dialog.
  modal.addEventListener("keydown", (e) => {
    if (e.key !== "Tab") return;
    const f = [...card.querySelectorAll("button, a[href], [tabindex]:not([tabindex='-1'])")].filter((x) => x.offsetParent);
    if (!f.length) return;
    const first = f[0], last = f[f.length - 1];
    if (e.shiftKey && document.activeElement === first) { e.preventDefault(); last.focus(); }
    else if (!e.shiftKey && document.activeElement === last) { e.preventDefault(); first.focus(); }
  });

  return {
    open(page = DEFAULT_PAGE) {
      if (modal.hidden) restoreFocus = document.activeElement;
      show(page);
      modal.hidden = false;
      (nav.querySelector("button.active") || card.querySelector("[data-close]"))?.focus();
    },
    close,
    get isOpen() {
      return !modal.hidden;
    },
  };
}
