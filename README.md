# 臺灣文明地圖 ✕ 選舉編年史（taiwanciv-party-vote）

以 4X 策略遊戲六角格地圖呈現 **2014–2026 共七屆臺灣大型選舉**——四屆九合一地方選舉（2014、2018、2022、2026：22 縣市長、縣市議員選區）與三屆總統暨立法委員選舉（2016、2020、2024：總統副總統、34 席不分區政黨票、73 席區域立委），涵蓋 368 鄉鎮市區、7,700+ 村里與各投開票所的政黨版圖、分裂投票與跨屆板塊消長視覺化地圖。

- **七屆懸浮時間軸與跨屆消長（2014 地方 · 2016 總統 · 2018 地方 · 2020 總統 · 2022 地方 · 2024 總統 · 2026 地方）**：頂排下方懸浮時間軸即時切換（`#year=`，按需延遲載入）、任選跨年左右對照（含「地方 vs 中央」跨類型對照與結構差異提醒）與同類跨屆消長（Swing）濾鏡。
- **純選舉與地理人口資料**：所有社經指標（產出、所得、產業、房價、電廠等）已徹底移除；保留地形、地表覆蓋、河川、人口與機場／港口地標。
- **中選會資料、零估算**：2014–2024 取自中選會選舉資料庫官方歸檔 `votedata.zip`、2026 取自 `vote.cec.gov.tw`；無資料記為 `null` 不補 0；跨村里共用投開票所獨立保留不任意拆票。
- **兩層政黨歸屬**：第一層「嚴格版」（預設，100% 依中選會推薦政黨）與第二層「陣營版」（分年公開共識本 `consensus/camps_{year}.yaml`，採該次投票日以前「依當時」證據原則、絕不程式自動推論），另提供僅存於網址列的「自組聯盟」（`#ally=…`）。方法論詳見 [docs/METHODOLOGY.md](docs/METHODOLOGY.md)。

## 主要功能

- **多尺度地圖（六角格 → 村里 → 投開票所明細）**
  - 臺灣本島與澎湖以 Albers 等積投影切為 `89×139` 六角格（每格對角約 2 公里）；金門縣（含烏坵）與連江縣以 **1:1 原比例跳接**至西北外海並標示「位置示意」。
  - 放大後自動延遲載入並切換為 7,701 個村里多邊形（7,675 個與 2026 中選會代碼完全相符）；點擊任一村里即可於側欄檢視該村里底下各投開票所的縣市長 vs 議員分票明細表。
- **政黨 × 領先強度色差與 11 項選舉濾鏡**
  - 支援縣市長（`mayor_winner`）、鄉鎮議員（`council_winner`）與 161 個一般議員選區（`council_dist_winner`）之政黨色相 × 領先差距深淺著色，以及無黨籍／第三勢力議員得票率、投票率、領先差距與「透視地形／實心色」開關。
- **分裂投票視覺化工具組**
  - **2×2 雙變量結構**（`split_bivar`）與 **政黨分票差**（`split_kmt`、`split_dpp`，縣市長得票率 − 議員得票率，單位 pp），針對議員未提名或大選區單人提名區以斜線網紋與 `⚠` 標示提醒。
  - **左右對照（`#compare=1`）**：同步縮放平移的雙圖視窗（左：縣市長政黨強度；右：一般議員選區政黨強度）。
  - **票數氣泡（`#bubbles=1`）**：在 368 鄉鎮市區重心疊加面積與有效票數成正比的政黨氣泡，抵消山區大面積造成的視覺誤導。
  - **分票散佈圖**：全臺 368 鄉鎮市區 45° 互動散佈圖，點擊圓點即可直飛該鄉鎮村里視角。
- **網址狀態分享與圖卡下載**：網址列完整保存目前濾鏡、透視／實心、左右對照、票數氣泡、嚴格版／陣營版、自組聯盟與視角，並可一鍵下載 1600×900 PNG 分享圖卡。

## 資料與判讀限制

- **區位推論（Ecological Inference）**：臺灣採無記名投票，沒有個人層級的選票紀錄；投開票所與村里加總呈現的是區域總得票率的淨差值，不能直接推論個別選民的分裂投票比例。
- **議員提名不足效果**：縣市議員採複數選區單記非讓渡投票制（SNTV），政黨未提名或提名不足會自然拉低議員得票率，使分票差偏高；請留意地圖斜線與散佈圖虛線外框警示。
- **村里界線年份差異**：村里多邊形底圖採 `taiwan-atlas@2021.9.20`（內政部 2021 界線），26 個 2021 獨有與 106 個 2026 新設村里詳見 [docs/data/villages_2021_vs_2026.md](docs/data/villages_2021_vs_2026.md)。
- **中選會資料版本**：目前採用 2026-11-29 計票版 `all.zip` 並以中選會開票網頁為基準自動校對（修正臺北市中山區第 929 所 353 票誤植），待 2026-12-04 中選會正式公告當選名單後重抓複核。

## 本機執行與開發

```bash
# 啟動本機預覽伺服器（預設瀏覽 http://127.0.0.1:8765/）
uv run python -m http.server 8765 --directory web

# 重建地圖與選舉資料、執行資料契約檢查與單元測試
uv run python -m pipeline build world cities states election villages infrastructure
uv run python -m pipeline check
uv run python -m unittest
```

## 文件索引

- [docs/METHODOLOGY.md](docs/METHODOLOGY.md)：兩層政黨歸屬與陣營共識本方法論
- [docs/PLAN.md](docs/PLAN.md)：現況、架構與待辦清單
- [docs/DECISIONS.md](docs/DECISIONS.md)：專案完整決策紀錄
- [docs/DATA_CONTRACTS.md](docs/DATA_CONTRACTS.md)：前端與資料管線的 JSON 規格契約
- [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md)：上游 `i-am-alvin/taiwanciv` 完整管線說明

## 出品與支持

- 編年史記工作室 [ChronicleCore Studio](https://studio.chroniclecore.com) 出品，作者 Zaious。
- 正式網站：[taiwanciv-party-vote.chroniclecore.com](https://taiwanciv-party-vote.chroniclecore.com/)
- 本專案免費且開源（MIT 授權，[原始碼在 GitHub](https://github.com/Zaious/taiwanciv-party-vote)）。如果這張地圖對你有幫助，歡迎到 [Portaly](https://portaly.cc/chroniclecore) 支持作者；贊助不會解鎖任何功能。
- 本專案為獨立作品，與中央選舉委員會、任何政黨或候選人皆無關聯，亦未獲得其認可或贊助。

## 原作與署名

- 源自 Andrej Karpathy 的 [usaciv](https://karpathy.ai/usaciv/)（MIT 授權）。
- 直接 fork 自 [i-am-alvin/taiwanciv](https://github.com/i-am-alvin/taiwanciv)（MIT 授權），保留其臺灣地形、美術與管線設計。
- 參考資料與原作貼文留存見 [docs/references/](docs/references/)。
- 本專案程式碼採 MIT 授權（見 [LICENSE](LICENSE)，保留上游版權聲明）；各類公開資料依原始發布機關授權條款使用（詳見網站內「資料年鑑 → 資料來源」）。
