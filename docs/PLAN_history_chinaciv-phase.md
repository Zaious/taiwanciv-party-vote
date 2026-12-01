# taiwan-civ 規劃與交接（2026-12-01）

> 給下一個工作階段（或接手的人）的完整交接。先讀「一、已經存在的專案」，那一節會影響這個 repo 要不要繼續做下去、或改成貢獻到既有專案。

## 目標

把臺灣畫成 Karpathy [usaciv](https://karpathy.ai/usaciv/)（MIT）那種文明風格的六角格地圖，再加上 **2026 九合一選舉（115 年地方公職人員選舉，2026-11-28 投票）**：

- **政黨疆域**：每個縣市的疆界色帶＝當選縣市長的政黨顏色（政黨＝文明，縣市＝城市領土）。
- **議會**：各縣市議員席次按政黨、全國議員席次總計。
- **鄉鎮透鏡**：各鄉鎮市區的縣市長得票率、藍綠差距、勝選政黨、投票率、議員各黨得票率。
- 數字一律用中選會的開票結果，不估算；沒資料就是空值，不寫 0。
- 地圖設計參考 usaciv：程式手繪地形、城市旗標、透鏡、百科（每個數字可追到出處）。

## 一、已經存在的專案（2026-12-01 查到）

做到一半才查到：**臺灣版已經有好幾個，而且其中一個已經加上 2026 選舉。**

| repo | 授權 | 狀態 | 內容 |
|---|---|---|---|
| [i-am-alvin/taiwanciv](https://github.com/i-am-alvin/taiwanciv) | MIT | 2026-11-26 建立，[線上版](https://i-am-alvin.github.io/taiwanciv/) | usaciv 一比一移植。2 km 六角格（陸地 3,548 格）、SRTM15+、ESA WorldCover、OSM 道路鐵路、44 座電廠、19 個濾鏡、42 處奇觀、城市檢視、顧問團、資料年鑑。**乾淨的臺灣底座。** |
| [unowhat/twciv](https://github.com/unowhat/twciv) | MIT | 2026-11-29，[線上版](https://unowhat.github.io/twciv/) | i-am-alvin 版的延伸：**2026 地方選舉**（橫幅政黨色章、亮框＝政黨輪替、縣市長席次、得票、與 2022 比較、議會席次、選舉顧問、選舉濾鏡：領先政黨／綠藍差距／政黨變化／投票率）、核電公投、產業資源。 |
| [chuanyuj/twciv](https://github.com/chuanyuj/twciv) | MIT | 2026-11-26 | 另一個 usaciv 移植，ETOPO1、1,247 格陸地、10 個濾鏡。 |
| [lucemia/taiwanciv](https://github.com/lucemia/taiwanciv) | 未標明 | 2026-12-01 | 以 EarthCiv 為引擎，鄉鎮市區圖層。 |

也就是說，你提的「taiwanciv（乾淨底座）＋ taiwanciv-party（選舉層）」這個切法，**實際上已經以 i-am-alvin/taiwanciv ＋ unowhat/twciv 的形式存在**，只是後者是 fork 而不是外掛。

### 待決定：這個 repo 怎麼走（由維護者決定）

1. **不另起爐灶，貢獻上游**：把「政黨疆域」（縣市疆界色＝縣市長政黨）以 PR 提給 unowhat/twciv，或把選舉層拆成 i-am-alvin/taiwanciv 可選載入的擴充（usaciv 的 app API 支援 `registerStaticLayer`／`registerOverlay`／`loadData`），讓底座保持乾淨。
2. **以 i-am-alvin/taiwanciv 為底重做 taiwanciv-party**：放棄本 repo 的 chinaciv 底，改 fork i-am-alvin（資料管線與美術都比本 repo 完整），只在上面做選舉擴充。
3. **繼續本 repo**：以 chinaciv（簡體中文版）為底轉繁體。目前進度見下節；要補齊底圖資料（人口、地形、土地覆蓋、河川、交通）工作量不小，而且和上面兩個專案高度重疊。

比較時該確認的事實（尚未查）：unowhat/twciv 有沒有把整個縣市疆界依政黨上色（README 只寫「橫幅政黨色章」）；議員資料是否到鄉鎮層級；選舉資料是否以獨立檔（`elections.json`、`election_lenses.json`）載入、能否拆成擴充。

## 二、本 repo 目前進度

底：[threeaus/chinaciv](https://github.com/threeaus/chinaciv)（MIT，usaciv 的中國版，已有中文介面與精簡後的資料契約），轉成臺灣版。

已完成：

- **繁體化介面**：`web/` 全部經 OpenCC `s2twp` 轉換；「省份」→「縣市」、標題「文明臺灣」、字型改 Noto Serif TC／Microsoft JhengHei、數字單位「兆」、`zh-TW` 格式。
- **移除中國版專屬內容**：南海諸島附圖與斷續線圖層（`web/js/render/china.js` 已刪，`main.js` 改成 `insetBox = () => null`）。
- **投影與網格**（`pipeline/core/taiwan.py`）：Albers 等積，標準緯線 22°/26°N、中央經線 121°E；框 117.95–122.20°E、21.75–26.50°N（含金門、馬祖、澎湖與對岸福建沿海作背景）；六角格半徑 **2.5 km**（約 16 km²），地圖 463×556 km。東沙、太平島不在框內。
- **22 縣市清單**：代碼、簡稱、直轄市／市／縣、縣市政府座標（城市旗標位置）。
- **資料來源**（`pipeline/sources/`）：
  - `tw_boundaries`：內政部鄉鎮市區界（npm `taiwan-atlas` 2021.9.20，TopoJSON 自行解碼 `pipeline/core/topojson.py`）。✅
  - `natural_earth`：只取對岸陸地作背景（改用 `ne_10m_admin_0_countries`，排除 TWN）。✅
  - `etopo`：已改寫成 **SRTM15+ via NOAA ERDDAP**（15 弧秒，每格約 70 點），**尚未下載**（網路被擋）。
- **世界建構**（`pipeline/build/world.py`，重寫）：陸地／縣市／鄉鎮歸屬（7 點多數決）、無格小島強制保留（9 格）、海拔與起伏分級（臺灣用的門檻）、近海／外海、土地覆蓋與河川的掛點（資料來源待寫）。目前產出 `web/data/world.json`：**2,273 格臺灣陸地**、22 縣市都有格。地形還是平的（等 SRTM15+）。
- **選舉前端**（`web/js/ui/election.js`，已接上 `main.js`、縣市面板、城市面板、上方列）：
  - 上方列「縣市長」政黨席次條，點開「選情總覽」：縣市長 22 席、執政人口、議員總席次、各縣市當選人與領先幅度。
  - 縣市／城市面板：候選人得票長條、投票率、領先差距；議會席次條、是否單獨過半、各黨得票表。
  - `web/js/world.js`：有 `election.json` 時，縣市疆界色帶改成當選縣市長的政黨色（`w.stateParty` 也記下政黨 id）。
  - CSS 在 `web/css/style.css` 末段。
  - **這些都還沒有真資料可以測**，契約見下。

驗證方式：`cd web && python3 -m http.server 8765`，目前只有 `world.json`，`cities.json` 與 `nation.json` 必須先由 builder 產生才會開得起來（測試用的假檔已刪除，避免假人口進 repo）。

## 三、待辦（若選擇繼續本 repo）

依序：

1. **網路**：這次工作階段的代理擋住 cec.gov.tw、NOAA、ris.gov.tw 等（設定改成「所有網站」後只對新工作階段生效）。新工作階段先跑：
   `curl -s -o /dev/null -w "%{http_code}" https://vote.cec.gov.tw/`
2. **地形**：`python3 -m pipeline fetch etopo && python3 -m pipeline process etopo && python3 -m pipeline build world --force`，再截圖調 `classify_relief` 門檻（中央山脈要是高山、花東縱谷與蘭陽平原要是平原）。
3. **中選會資料 `pipeline/sources/cec_2026.py`**：
   - 來源：`https://vote.cec.gov.tw/home/assets/all.zip`（首頁「媒體下載」，投開票所層級）；選舉資料庫 `https://db.cec.gov.tw/`。先看 zip 的檔案結構再寫解析。
   - 需要：縣市長（22 縣市各候選人得票、當選註記、選舉人數、投票數、有效票）；縣市議員（各選區、各候選人得票、政黨、當選）；兩者都要彙整到鄉鎮市區（368）。
   - 政黨 id 與顏色固定在一個表（國民黨、民進黨、民眾黨、時代力量、台灣基進、無黨籍、其他），顏色避開海洋藍：國民黨用偏紫的藍，免得和海面混在一起，畫出來再調。
4. **`election.json`**（建議契約，前端已照此寫）：
   ```jsonc
   {
     "version": 1, "vintage": "115 年地方公職人員選舉（2026-11-28）", "sources": ["cec_2026"], "files": ["all.zip"],
     "parties": [{"id": "kmt", "name": "中國國民黨", "short": "國民黨", "color": "#…"}],
     "mayors": {"63000": {"candidates": [{"name": "…", "party": "kmt", "votes": 0, "share": 0.0, "elected": true}],
                          "electorate": 0, "ballots": 0, "valid": 0, "turnout": 0.0}},
     "councils": {"63000": {"seats": 61, "by_party": {"kmt": {"seats": 0, "votes": 0, "share": 0.0}}}},
     "summary": {"mayors": {"kmt": 0}, "council_seats": {"kmt": 0}, "population_governed": {"kmt": 0}}
   }
   ```
   `share` 是 0..1、分母為有效票；`population_governed` 需要人口資料。
5. **選舉透鏡 `lenses.json`**（鄉鎮市區 → 六角格，用 `_world.county_samples` 加權）：縣市長勝選政黨（類別）、國民黨得票率、民進黨得票率、藍綠差距（發散色階）、投票率、議員各黨得票率。前端 `main.js` 已改成會讀 `lenses.json`。
6. **`cities.json` / `states.json` / `nation.json` builder**：22 個城市＝縣市政府所在地，`footprint` 取該縣市的城鎮格；人口取內政部戶政司（`www.ris.gov.tw` 開放資料 API，或 data.gov.tw）。產出（糧食、生產、金幣…）要找全 22 縣市同口徑的資料，找不到就整項留空，不要用其他口徑湊。
7. **旗標**：城市旗標上方的 badge tab（`state.cityBadges`）放「政黨＋當選人」；政黨輪替加亮框（unowhat 版有類似做法，可參考）。
8. **土地覆蓋、河川、交通、奇觀**：分別從 MODIS（GIBS）或 ESA WorldCover、OSM（Overpass）、Wikidata 取。這部分 i-am-alvin/taiwanciv 都已做好，可直接參考其 `pipeline/sources/`（MIT）。
9. **百科與說明**：`web/js/ui/pedia.js`、`web/js/app/help.js`、`web/js/app/share.js` 裡仍有中國版文字（審圖說明、國家統計局等），要改寫成臺灣版並列出中選會與內政部來源。`index.html` 的 meta 也還寫「中國」。
10. **清理**：`pipeline/check.py`、`pipeline/build/{catalog,locate,yields}.py`、`pipeline/sources/_resource_util.py` 仍是 chinaciv 原版，要嘛改寫要嘛刪掉；`docs/DATA_CONTRACTS.md` 也還是中國版契約。
11. **檢查**：開票數字逐縣市對中選會網站；截圖看各縮放層級；手機版。

## 四、已知的設計決定

- 六角格 2.5 km：比 i-am-alvin 版（2 km）粗、比 chuanyuj 版（ETOPO1，1,247 格）細。若改成貢獻上游，就沿用對方的 2 km。
- 陸地判定：7 個採樣點至少 4 點在縣市界內。澎湖、綠島、蘭嶼這類窄小島嶼格數會偏少（截圖看起來澎湖只剩幾格），可考慮把臺灣側門檻降到 3 點。
- 政黨色上疆界色帶而不是整格填色：底下的地形仍看得到；整格填色交給「勝選政黨」透鏡。
- 選舉資料不併進 `world.json`，獨立成 `election.json`，前端有就上色、沒有就退回縣市配色。這樣底圖和選舉層可以分開。

## 授權

程式碼 MIT（保留 usaciv／chinaciv 的版權聲明，見 `LICENSE`）。資料依各來源授權：內政部界線為政府資料開放授權條款第 1 版；Natural Earth 公有領域；中選會資料依其網站「資料開放宣告」。

## 五、2026-12-01 決定（維護者）

- 範圍：**只做 2026 年**，只做**縣市長與縣市議員**（不做里長、公投、2022 比較）。
- 保留 usaciv 的整體風格，**拔掉所有社經資料**（產出、社經濾鏡、顧問團、市民、資源、貿易），只留地理底圖（地形、河川、海岸）和選舉資料。
- 開票所層級的目的：分析**縣市長與議員的分裂投票**。最細的面是村里（7,701 個，taiwan-atlas 2021 版，需對 2026 村里名）；開票所本身是點。
- 不 fork unowhat/twciv。查過它比 i-am-alvin 多的選舉部分：只到鄉鎮、只有縣市長分鄉鎮得票、議員只有縣市總席次、用的是選舉當晚計票（11/29 00:21）、疆界沒有依政黨上色。可借用（MIT，需署名）：`pipeline/sources/_cec_html.py`（中選會計票網站的頁面解析；區域碼＝縣市5＋選區2＋鄉鎮3＋村里3＋投開票所4）、旗標政黨色章 `paintMark`。
- 底座候選：i-am-alvin/taiwanciv（臺灣地形美術已完成），拔掉社經部分。
- 分裂投票的限制要寫進百科：議員是複數選區單記非讓渡投票，開票所彙總只能看「同一所內縣市長政黨得票率 − 該黨議員得票率」，屬區位推論，不是個人層級的分票（美國有 cast vote records 才能做個人層級）。
- 正式數字以中選會 12/4 公告當選名單後的資料為準。

## 六、改道：以 i-am-alvin/taiwanciv 為底（2026-12-01）

本 repo 原本以 chinaciv 為底，已改為 fork [i-am-alvin/taiwanciv](https://github.com/i-am-alvin/taiwanciv)（MIT，臺灣地形美術與管線已完成）。本 repo 目前的成果中，要帶過去的是：

- `docs/METHODOLOGY.md`、`consensus/camps_2026.yaml`（方法論與共識本）
- `web/js/ui/election.js` 與 `style.css` 末段的選舉樣式（上方列席次條、選情總覽、縣市面板的候選人與議會區塊）
- `world.js` 依當選政黨給疆界上色的邏輯（`stateColor` 被 `election.json` 覆寫）
- `docs/PLAN.md` 本身

chinaciv 底的其餘部分（`pipeline/build/world.py`、`core/taiwan.py` 的 2.5 km 網格等）不再使用，留作紀錄。

### 從 i-am-alvin 版保留

- 地理底圖：`srtm15`（地形）、`worldcover`（土地覆蓋）、`tw_boundaries`、`tw_rivers`、`natural_earth`；builder `world`。
- 縣市與城市外殼：`states`、`cities`（22 個縣市政府所在地當旗標，拿掉產出欄位）。
- 交通圖層（`osm_taiwan`、`infrastructure`）：屬地理而非社經，**是否保留待定**。
- 渲染、相機、搜尋、分享、網址狀態、百科框架。

### 從 i-am-alvin 版拔掉（社經）

- 來源：所得、勞動、職業、房價、普查、學生、大學、寺廟、災害、土石流、電信、行動網速、台電、貨運、國家公園、古蹟等全部社經來源。
- builder：`yields`、`citizens`、`districts`、`trade`、`disasters`、`resources`、`wonders`、`growth`，以及 `lenses`／`counties` 裡的社經欄位。
- 前端：上方列產出、產出報告、顧問團（`ext/advisors`）、城市檢視的市民與城區、資源圖層、貿易路線。
- 拔除時要逐一確認前端對這些檔案的依賴（缺檔是否以 null 處理），不能只刪資料。

### 新增（選舉）

- 來源 `cec_2026`：中選會正式結果（媒體下載 `all.zip`，必要時參考 unowhat 的 `_cec_html.py`，MIT 需署名），縣市長與縣市議員，到**投開票所**層級，經區域碼對到村里。
- 村里界（taiwan-atlas `villages-10t.json`，7,701 個；需核對 2026 村里名）。
- 資料檔：`election.json`（縣市層級）、`election_towns.json`（鄉鎮）、`election_villages.json`（村里，放大後才載入）、`stations.json`（開票所點）。
- 陣營：讀 `consensus/camps_2026.yaml`，前端提供「嚴格版／陣營版」切換與使用者自組聯盟（不寫回資料）。

### 選舉視覺參考

- 全國：疆界色帶＝當選縣市長政黨（文明風格），旗標加政黨色章（參考 unowhat 的 `paintMark`）。
- 紐時「極詳細地圖」：選區依勝選者上色，差距越大顏色越深；其被批評的「面積誤導」（人少的大面積區塊看起來像壓倒性勝利）要處理，例如以票數決定旗標或泡泡大小，深淺只在放大後的村里層使用。
- NBC 的左右對照：左邊勝選者、右邊變化。用於分裂投票：左邊縣市長、右邊議員，或直接畫兩者的差。
- 雙變量配色（Esri 範例，2×2）：縣市長得票 × 同黨（或同陣營、同聯盟）議員得票，四格分別代表兩者都強、只有縣市長強、只有議員強、兩者都弱。
- Yale 分票視覺化用的是選票紀錄（cast vote records），屬個人層級；臺灣沒有這種資料，只能做區位層級，百科中要明講這個差別。

### 網路

本工作階段的代理擋住 cec.gov.tw、NOAA、OSM 等（設定改為「所有網站」只對新工作階段生效）；GitHub、npm、PyPI 可用。資料下載需在新的工作階段，或在本機直接執行。
