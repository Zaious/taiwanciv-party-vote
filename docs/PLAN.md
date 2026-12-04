# 規劃（2026-12-01 更新）

決策的來龍去脈見 [DECISIONS.md](DECISIONS.md)。

## 現況

- 已從 i-am-alvin/taiwanciv fork（git 分支 `main`；remote `upstream`）。
- 留存：karpathy.ai 官方原始碼 zip 已下載，與 pablo 匯入版內容一致；Karpathy 貼文英文原文已存（`docs/references/karpathy-post.txt`）。
- **前端已拔掉社經**：
  - 不載入顧問團、城市檢視（市民、城區）。
  - 不請求奇觀、貿易、資源、市民、城區、災害、鄉鎮統計檔。
  - 上方列只剩人口，失業率在沒有資料時隱藏。
- **中選會資料來源 `pipeline/sources/cec_2026.py` 已完成**（2026-12-02）：整合 `all.zip`、`tree-compiled.2026-local.min.json` 與 243 頁結果 HTML，以中選會網頁為基準自動校對（修正臺北市第 929 所 353 票差異），產出 `data/interim/cec_2026.json`（22 縣市長、918 議員、18,248 投開票所）。待 12/4 公告後重抓確認。
- **資料已重建（2026-12-02）**：`cities`、`states` builder 已瘦身（只保留身分、位置、人口、`footprint`、`label`），已刪除 `dgbas_labor`、`ics_census`、`mof_county_income`、`yields.py`、`osm_tw_power` 與 `scripts/strip_socioeconomic.py`，並透過管線完整重建 `web/data/`（world、cities、states、nation、infrastructure、sources）。
- **測試與驗證已清理**：刪除 `tests_us/`，`pipeline check` 與 `unittest`（64 項）全數通過。
- **2014–2026 七屆編年史（九合一＋總統／不分區政黨票／73 區域立委）已完成（2026-12-04）**：新增 `pipeline/sources/cec_national.py` 自 `votedata.zip` 解析 2016／2020／2024 總統、34 席不分區政黨票與 73 席區域立委（開票所層級）及 `consensus/camps_{2016,2020,2024}.yaml`；`election.py` 產出全部 7 屆分檔與全國大選濾鏡（含總統 vs 政黨票、總統 vs 區域立委分裂投票與 2016→2020→2024 搖擺）；前端將 7 屆時間軸移至頂排下方獨立懸浮列，左右對照右圖升級為下拉任選同屆不同票或任意其他年份（跨類型「地方 vs 總統」附結構差異警示）。
- **2014–2026 四屆九合一時間軸已完成（2026-12-03）**：`cec_history.py` 解析中選會官方 `votedata.zip`（2014／2018／2022 含嘉義市重行選舉），`election.py` 按年份分檔產出（`elections/{year}.json`、`lenses/{year}.json`、`villages/{year}.json`）並附跨屆消長（Swing）濾鏡；前端上方列支援 `2014 · 2018 · 2022 · 2026` 即時切換（`#year=`）、依當年重算議員選區虛線分界、以及「同屆市長 vs 議員／跨屆本屆 vs 上屆」左右對照。
- **金門／馬祖 1:1 原比例跳接已完成（2026-12-03）**：`MapProjection` 支援 `insets`，地圖收緊至本島＋澎湖（`89×139`、零福建沿岸），連江與金門（含烏坵）原比例置於西北方外海並加虛線示意框，同步修好桌機各解析度進場視角。
- **百科與說明已完成（2026-12-03）**：改寫 `web/js/ui/pedia.js`、`help.js`、`share.js` 與 `index.html` 摘要，清除殘留社經文案，補齊方法論、分裂投票區位推論限制、SNTV 提名不足提醒與中選會資料來源說明。
- **進階投票視覺化已完成（2026-12-03）**：
  - 政黨 × 領先強度色差（`mayor_winner`、`council_winner`、`council_dist_winner` 按 161 一般議員選區彙總，左右對照右圖同步改用 `council_dist_winner`）。
  - 無黨籍與第三勢力議員得票率濾鏡（`council_ind_share`、`council_third_share`）。
  - 票數加權氣泡圖開關（`#bubbles=1`，圓面積 ∝ 有效票數）。
  - 分裂投票 45° 散佈圖視窗（368 鄉鎮互動點選飛覽，含未提名／提名不足警示）。
- **分裂投票視覺已完成（2026-12-03）**：新增「分裂投票」三項濾鏡（2×2 雙變量 `split_bivar`、國民黨分票差 `split_kmt`、民進黨分票差 `split_dpp`，支援鄉鎮六角格＋村里多邊形＋陣營／聯盟）、議員未提名／單人提名區斜線標示與提醒，以及同步縮放平移的「左右對照」雙圖模式（`#compare=1`）。
- **村里圖層已完成（2026-12-03）**：`tw_boundaries` 補抓 `villages-10t.json`（7,701 村里，7,675 個與 2026 中選會代碼相符；26 個 2021 獨有與 106 個 2026 新設詳見 `docs/data/villages_2021_vs_2026.md`），`pipeline/build/villages.py` 產出 `web/data/villages.json`，前端放大至 `Rpx >= 14` 時延遲載入並切換為村里多邊形與村里懸停詳情。
- **視覺收斂與陣營／聯盟已完成（2026-12-03）**：拿掉公路與鐵路（保留機場與港口為預設地標建築）、新增濾鏡「透視地形／實心色」開關並預設進場「縣市長最高票政黨（半透明疊加 Civ 地形）」、強化縣市邊界並加入一般議員選區子分界；實作「嚴格版／陣營版」切換（`#mode=camp`）、前端「陣營共識本」名單與 PR 說明面板，以及網址自組聯盟（`#ally=…`）。
- **選舉資料已產出（2026-12-03）**：`pipeline/build/election.py` 已產出 `web/data/election.json`（78 kB）、`lenses.json`（5 個鄉鎮六角格濾鏡，0% 缺值）與 `election_villages.json`（7,763 村里＋各所分票明細＋7 跨村里所），前端已可直接顯示真資料。`stations.json` 座標點位經維護者裁決不製作，改以點擊村里側欄列出各投開票所分票明細表。
- **流量統計（2026-12-04）**：已開啟 Cloudflare Web Analytics（不使用 cookie），在 Cloudflare 後台 Web Analytics 查看；README「隱私」節有說明。
- **已上線（2026-12-04）**：`https://taiwanciv-party-vote.chroniclecore.com/`（Cloudflare Workers 靜態資產）；push 到 main 經 GitHub Actions 檢查後自動佈署（DECISIONS 44）。
- **拖曳效能已修正（2026-12-03）**：平移碰到快取邊緣時，改為在第二張畫布上分段預先畫好下一塊快取再交換，拖曳中不再整片同步重畫；疆界只描可見範圍；快取畫布加上 1,200 萬像素上限（避免 iOS 放大時超過畫布上限）。詳見 DECISIONS 42。海岸線在第一次重畫後消失的問題已修正（DECISIONS 43）。
- **選舉介面已接上**：
  - `web/js/ui/election.js`：上方列縣市長席次條、選情總覽、縣市面板與城市面板的候選人與議會區塊。
  - `web/js/world.js`：有 `election.json` 時，縣市疆界色＝當選縣市長的政黨。
  - CSS 在 `web/css/style.css` 末段。
  - 已用假資料在本機測過畫面，假資料未進 repo。
- 方法論 `docs/METHODOLOGY.md`、共識本 `consensus/camps_2026.yaml`（第一筆：高虹安）。

## 待辦（依序）

1. **中選會資料 `pipeline/sources/cec_2026.py`**
   - 來源：媒體下載 `https://vote.cec.gov.tw/home/assets/all.zip`（投開票所層級）。先拆開看欄位結構。
   - 備用：unowhat/twciv 的 `pipeline/sources/_cec_html.py`（MIT，需署名）。中選會網頁的區域碼＝縣市 5 碼＋選區 2＋鄉鎮 3＋村里 3＋投開票所 4。
   - 要拿到：縣市長、縣市議員（含原住民議員選區）每個投開票所、每位候選人的得票，推薦政黨，當選註記，選舉人數，投票數，有效票數。
   - 以中選會公告的正式結果為準，並記下資料取得時間。
2. **瘦身 `cities`、`states` builder**：只保留身分、位置、人口、`footprint`，拿掉對 `dgbas_labor`、`ics_census`、`mof_county_income` 的依賴並刪掉這三個 source；重建後刪掉 `scripts/strip_socioeconomic.py`。`osm_tw_power`（電廠）也是社經，跟著刪。`tests_us/` 和社經相關測試一併清理。
3. **`pipeline/build/election.py`**，產出：
   - `election.json`：縣市層級。前端已照下方格式寫好。
   - `election_lenses.json` 或併入 `lenses.json`：鄉鎮層級的六角格濾鏡，例如勝選政黨、差距、投票率。
   - `election_villages.json`：村里層級，放大後才載入。
   - `stations.json`：投開票所點位，前提是能取得地址或座標。
4. **陣營**：讀 `consensus/camps_2026.yaml`；前端加「嚴格版／陣營版」切換，以及使用者自組聯盟（只存在網址參數，不寫回資料）。
5. **村里圖層**：taiwan-atlas `villages-10t.json`，先核對 2026 年的村里名與代碼。放大到一定程度後，從六角格換成村里多邊形。
6. **分裂投票視覺**（見下節）。
7. **百科與說明**：改寫 `web/js/ui/pedia.js`、`help.js`、`share.js` 中提到社經資料的段落；寫入方法論摘要與資料來源。
8. **共識本流程**（不急，開放外部 PR 前完成）：合併門檻（待維護者定）、PR 與 issue 範本、CI 檢查 YAML 格式。
9. **留存**：下載 karpathy.ai 官方原始碼 zip 並比對（見 `docs/references/README.md`）。

## `election.json` 格式（前端已依此實作）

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

- `share` 是 0 到 1 的比例，分母為有效票。
- 縣市代碼與 `world.json` 的 `states[].fips` 相同。
- 政黨顏色要避開海洋藍，畫出來再調。

## 視覺

- **全國**：疆界色帶＝縣市長政黨；旗標加政黨色章（參考 unowhat 的 `paintMark`）。
- **鄉鎮**：六角格濾鏡，顯示勝選政黨，顏色深淺代表差距。
- **村里**：多邊形，可切換三種配色：縣市長、議員、分裂投票。
- **分裂投票的畫法**：
  - 左右對照：參考 NBC 的「勝選者／變化」雙圖。
  - 差值：同一政黨（或陣營、聯盟）的縣市長得票率減議員得票率。
  - 2×2 雙變量配色：縣市長得票 × 議員得票。
- **面積誤導**：人少的大面積區塊會顯得勝負懸殊，紐時的選區地圖就被這樣批評過。差距深淺只在放大後使用，或以票數決定圖示大小。
- **限制**：開票所彙總只能做區位推論，不是個人層級的分票。美國 Yale 的分票視覺化用的是選票紀錄，臺灣沒有這種資料。這點要在百科明講。
