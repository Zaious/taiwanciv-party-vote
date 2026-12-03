# 決策紀錄

依時間順序。每筆：日期、決定、理由或依據、被否決的選項。由維護者（專案發起人）裁決，Claude 協作整理。

## 2026-12-01

1. **起點**：要做 Karpathy usaciv 風格的臺灣地圖，以 2026 縣市長、議員選舉結果作為政黨領土。
2. **先以 threeaus/chinaciv 為底做了一版**（簡轉繁、2.5 km 網格、選舉介面草稿）。成果留在 `_archive/chinaciv-base/`（資料夾原名 taiwan-civ），歷史規劃見 `docs/PLAN_history_chinaciv-phase.md`。
3. **查到已有臺灣版**：i-am-alvin/taiwanciv（底座）、unowhat/twciv（加了 2026 選舉）、chuanyuj/twciv、lucemia/taiwanciv。
4. **不 fork unowhat/twciv**。查證：它的選舉只到鄉鎮；縣市長有分鄉鎮得票，議員只有縣市總席次；用選舉當晚計票（11/29 00:21）；疆界沒有依政黨上色。可借用的只有中選會網頁解析 `_cec_html.py` 與旗標色章 `paintMark`（MIT，需署名）。
5. **改 fork i-am-alvin/taiwanciv**（commit `431789f`），因為臺灣地形美術與管線已完成。
6. **範圍**：只做 2026 年；只做縣市長與縣市議員。被否決：里長選舉、公投、2022 比較。
7. **保留風格、拔掉所有社經資料**，只留地理底圖與選舉資料。人口暫時保留（旗標大小與執政人口需要），交通圖層是否保留待定。
8. **開票所層級的目的**：分析縣市長與議員的分裂投票。最細的面是村里（7,701 個）；開票所沒有公布服務範圍，只能畫成點。
9. **六角格太粗**：93% 的村里比一格（約 10 km²）還小，所以放大後改畫村里多邊形，全國層級保留六角格。
10. **政黨歸屬**：
    - 被否決：「抗命參選」、「背書政黨」欄位（難以定義）；R1–R4 機械規則；「藍白共推」等複合類別（無法窮舉）。
    - 採用：只有兩層。第一層＝中選會推薦政黨；第二層＝陣營（單一政黨），由「共識本」決定，透過 PR 維護。
    - 聯盟只在使用者介面裡自組，不寫回資料。
11. **共識本第一筆**：高虹安，陣營＝台灣民眾黨，狀態＝共識（維護者裁定）。
12. **待定**：共識本的合併門檻（不急，開放外部 PR 前再定）。正式數字以中選會公告（依程序 12/4 公告當選人）為準。
13. **留存備查**：Karpathy 貼文截圖、原版程式碼（暫以 pablo-mayrgundter 的匯入版代替，待與官方 zip 比對）、Liang-Bin Hsueh 的 FB 貼文。見 `docs/references/`。
14. **工作環境**：本對話的網路代理擋住中選會、NOAA、OSM、karpathy.ai。後續改由本機 Claude Code 接手資料下載。
15. **交通圖層先保留**（國道、快速公路、省道、高鐵、臺鐵、港口、機場；屬地理不屬社經）。
16. **Karpathy 原始貼文**：網址 https://x.com/karpathy/status/2125779541952246039 ；本對話抓不到（x.com 拒絕抓取，搜尋也找不到原文轉載），英文原文列為 Claude Code 的待辦。

## 2026-12-02

17. **定名**：專案名稱、GitHub repo、本機資料夾一律叫 `taiwanciv-party-vote`。
    - 線上 repo 為 `Zaious/taiwanciv-party-vote`，GitHub Pages 為 `https://zaious.github.io/taiwanciv-party-vote/`。
    - 本機資料夾由 `taiwan-civ` 改為 `taiwanciv-party-vote`。
    - 避開 `taiwanciv`（i-am-alvin、lucemia 已用）與 `twciv`（unowhat、chuanyuj 已用）。
    - 理由：GitHub Pages 網址在改名後不會自動轉址，要在公開前定案。
    - 已同步修改：分享卡與 canonical 網址、share.js、預告片網址、說明與百科的原始碼連結（並註明 fork 自 i-am-alvin/taiwanciv）、pyproject 與 uv.lock 名稱、打包檔名、下載 User-Agent、瀏覽器儲存鍵名、程式註解、README、CLAUDE.md。
    - git 分支仍叫 `taiwanciv-party`（這個工作環境無法安全執行 git 改名），交由 Claude Code 改為 `main`。

18. **官方原始碼比對完成**：下載 `https://karpathy.ai/usaciv/usaciv-source.zip`（sha256 `52b3b2c3…0306314`）存到 `docs/references/archive/`。去掉 `usaciv/` 資料夾前綴後，與 pablo 匯入版的 189 個檔案逐一相同。所以 pablo 版可視為官方原版，兩份都留存。細節見 `docs/references/README.md`。
    - 本機網路確認連得到 vote.cec.gov.tw（all.zip 回 200，`Last-Modified: Sat, 28 Nov 2026 16:59:18 GMT`，10,201,964 bytes）與 karpathy.ai。
19. **分支整合**：先把上一階段沒 commit 的改名修改 commit 成一筆（`e5661ea`）。本機原有的 `main` 停在上游 `431789f`，是 `taiwanciv-party` 的直接祖先，所以把 `main` 快轉到 `e5661ea`，再刪掉 `taiwanciv-party`。之後一律在 `main` 上工作。
20. **Karpathy 貼文英文原文已存**：`docs/references/karpathy-post.txt`。用 瀏覽器以未登入訪客身分開啟，等同 CLAUDE.md 允許的「用瀏覽器打開」，不是程式抓取。頁面直接顯示英文原文，從正文元素取文字原樣存檔，原文的錯字照錄；另存兩張原文截圖。第 0 項（留存補完）完成。
21. **中選會資料來源完成（`pipeline/sources/cec_2026.py`）**：
    - 整合中選會計票網站三份官方檔案：`home/assets/all.zip`（投開票所層級 .xls）、`2026-local/assets/def/tree-compiled.2026-local.min.json`（完整 17 碼官方區域代碼：縣市 5＋選區 2＋鄉鎮 3＋村里 3＋投開票所 4，以及原住民選區類別 T1 一般 / T2 平地原住民 / T3 山地原住民）、以及 22 縣市長＋221 議員選區共 243 頁結果 HTML（取得 `◎` 當選註記、應選人數、婦女保障名額、性別，並與 `all.zip` 交叉驗票）。
    - 為讀取 `.xls`，於 `pyproject.toml` 加入 `xlrd>=2.0.1`。處理 `.xls` 內 7 個造字區 PUA 字元與 7 筆單次異體字村里名後，全國 18,248 個投開票所 100% 對應官方區域碼。
    - **矛盾處理（維護者裁決：以中選會網頁為基準）**：交叉比對抓到全國唯一一處差異——臺北市中山區康樂里第 929 所於 `all.zip`（11/29 00:59）誤把蔣萬安 353 票登於蕭文乾名下，中選會網頁已更正。程式於 `fetch` 階段自動定位並快取差異投開票所網頁，於 `process` 離線套用並記於 `corrections`，達成 100% 校對一致。
    - 縣市長與議員各自保留原始選舉人數與投票數（不調整、各用各的分母），因選民可能只投其中一項且選舉人名冊略有差異。
    - 產出 `data/interim/cec_2026.json`（12.03 MB）：22 縣市長（國民黨 11、民進黨 10、無黨籍 1）、918 席議員（221 選區：一般 161、平地原住民 23、山地原住民 37）。候選人識別碼格式定案為 `{縣市5}-{TC|T1|T2|T3}-{選區2}-{號次}`（例如高虹安 `10018-TC-00-1`）。待中選會 12/4 公告正式當選人名單後重抓比對。
22. **瘦身管線、重建 `web/data` 與清理測試（待辦第 2 項完成）**：
    - `pipeline/build/cities.py` 與 `states.py` 移除對 `dgbas_labor`、`ics_census`、`mof_county_income` 與 `yields.py` 的依賴，只保留身分、位置、人口、`footprint`、`label`；刪除上述三個社經來源與 `pipeline/build/yields.py`。
    - 刪除 `pipeline/sources/osm_taiwan.py` 中的 `OsmTwPower`（`osm_tw_power`，電廠屬社經）；並讓 `tw_rivers.py` 共用 `osm_taiwan.py` 的多 Overpass 鏡像輪詢（避免單一站台逾時）。
    - 更新 `catalog.py` / `catalog_zh.py`（移除已刪來源、加入 `cec_2026`），完整抓取底圖與交通原始檔並從頭重建 `web/data/`（`world.json`、`cities.json`、`states.json`、`nation.json`、`infrastructure.json`、`sources.json`），隨後刪除過渡用的 `scripts/strip_socioeconomic.py`。
    - 刪除 `tests_us/`，調整 `pipeline/check.py` 與 `tests/test_check.py`、`test_builders.py` 對齊瘦身後的選舉專用格式，並補 `tests/__init__.py` 讓 `uv run python -m unittest`（64 項測試）與 `uv run python -m pipeline check`（12 pass, 0 fail）全數通過。
23. **選舉資料產出 `pipeline/build/election.py`（待辦第 3 項完成）**：
    - 產出三份正式資料檔並通過 `pipeline check`（20 pass, 0 fail）與 64 項單元測試：
      - `web/data/election.json`（24 kB）：22 縣市長、918 席議員、26 政黨（顏色避開地形綠與海洋藍 `#1b4266` / `#2d6d97`，國民黨用 `#3b78ff`、民進黨 `#2bb673`、民眾黨 `#22c1c3`、無黨籍 `#9ea5b0`），以及執政人口彙總。
      - `web/data/lenses.json`（565 kB）：5 個鄉鎮層級六角格濾鏡（縣市長最高票政黨、縣市長領先差距、縣市長投票率、議員最高票政黨、議員投票率），368 鄉鎮 100% 對應（3,548 個臺灣六角格 0.0% 缺值）；前端 `lenses.js` 預設快捷列同步改為這三項縣市長濾鏡。
      - `web/data/election_villages.json`（1,862 kB）：7,763 個單一村里（11 碼官方村里代碼）之縣市長與議員分黨得票；全國 7 個跨多村里共設之投開票所不拆分估算，另列於 `multi_village_stations`。
    - **`stations.json`（投開票所點位）查證回報**：中選會與 22 縣市選委會僅以各縣市分散之 PDF／ODS 文字表公告 115 年投開票所地址，未於 `cec.gov.tw` 或 `data.gov.tw` 公開全國統一之結構化清單或經緯度座標。依規則先回報維護者，不自行估算或偽造座標，待確認是否要採「各縣市表單＋門牌地理編碼」路線再行處理。
24. **視覺收斂與聚焦選舉（取代第 15 條部分決定）**：
    - **交通圖層**：移除公路與鐵路（避免線條干擾選舉版圖），**保留機場與港口**作為預設顯示的地標建築。
    - **濾鏡疊色開關（「透視地形」）**：選舉濾鏡預設以半透明疊加在 Civ 地形與山體陰影上（保留地形紋理與立體感），點關後切為實心純色（URL 參數 `#solid=1`）；進場預設視角改為「縣市長最高票政黨（透視地形開）」，想看純地形一鍵切回。
    - **強化縣市邊界＋議員選區子分界**：加粗縣市邊界（深色外框＋暖金內線），並在縣市內以細虛線標出一般議員選區（`T1`）子分界（全國 368 鄉鎮中 365 個與一般選區一對一，僅竹北與新竹市東／北區 3 處待村里圖層補齊內部切線）。順手修正上方列總人口右緣微裁切問題。
25. **陣營共識本、嚴格版／陣營版切換與網址自組聯盟（待辦第 4 項完成）**：
    - `consensus/camps_2026.yaml` 高虹安 `id` 正式更新為 `10018-TC-00-1`；`pyproject.toml` 加入 `pyyaml>=6.0`，`pipeline/build/election.py` 讀取共識本並輸出至 `web/data/election.json`（程式不自動推斷任何人的陣營），同時附帶 368 鄉鎮分黨票數供前端即時切換計算。
    - 前端新增：上方列「嚴格版／陣營版」一鍵切換（`#mode=camp`）、「共識本」專屬面板（說明建立理由、列出目前名單與可點開證據連結＋異議紀錄、附 GitHub PR 修改教學），以及選情總覽內的「自組聯盟」勾選器（例：國民黨＋民眾黨，僅存於網址 `#ally=kmt,tpp`，不寫回任何資料檔）。切換時縣市疆界色、席次條、縣市面板與鄉鎮六角格濾鏡同步更新。
26. **村里圖層與 2021 vs 2026 村里代碼核對（待辦第 5 項完成）**：
    - `pipeline/sources/tw_boundaries.py` 補抓 `taiwan-atlas@2021.9.20/villages-10t.json`（7,701 個村里多邊形），核對 2026 中選會 7,781 個村里代碼：
      - **7,675 / 7,701（99.66%）** 11 碼村里代碼完全相符（其中 7,657 個有單村開票結果、18 個屬跨多村共設投開票所不拆分估算）。
      - **26 個**僅存在 2021 圖資（2021–2026 間裁併或改碼，地圖標示無資料不估算），**106 個**僅存在 2026 中選會（新設或拆里，待未來有 2026 村里圖資再補）。完整清單記於 `docs/data/villages_2021_vs_2026.md`。
    - 新增 `pipeline/build/villages.py` 產出投影至地圖座標系的 `web/data/villages.json`（4.8 MB，延遲載入不影響進場速度）。
    - 新增 `web/js/render/villages.js` 並接入 `map.js`、`main.js`：放大至 `Rpx >= 14` 時自動載入並從鄉鎮六角格切換為村里多邊形，同步支援「透視地形／實心色」、「嚴格版／陣營版」、自組聯盟、五項選舉濾鏡與村里懸停詳細票數；邊界層級為「村里細界 < 議員選區虛線 < 加粗縣市界」。
27. **不製作 `stations.json` 座標點位，改以「點擊村里側欄投開票所分票明細表」呈現（維護者裁決）**：
    - 理由：中選會未公開全國投開票所座標，各縣市 PDF/ODS 地址表地理編碼成本高且精準度無法保證；本專案已具 7,657 個村里多邊形（平均每村里僅 2.3 所），同校常疊設多所且無服務範圍，在地圖灑點反而干擾畫面。
    - 改由 `election_villages.json` 內附每個村里底下各投開票所的縣市長與議員分黨票數（3.9 MB，放大才延遲載入）；使用者放大至村里模式點擊任一村里，即在右側面板列出村里彙總（縣市長 vs 議員差值）與各投開票所分票明細表（同步支援嚴格版／陣營版與自組聯盟）。
28. **效能修正：Civ 地形美術預烘焙成單張底圖快取，小格子與村里只做分色疊加不重畫圖**：
    - 原因：先前在選舉濾鏡「透視地形」開啟時，每次縮放或平移都會對數千個 2 km 小六角格重複執行 `drawTerrainGlyphs()`（重算並繪製上萬張樹林／山脈／丘陵 sprite），導致縮放嚴重卡頓。
    - 解法：`map.js` 新增 `getTerrainBackdrop(w)`，以原本 Civ 比例（`Rpx = 10.5`）一次性將全臺地形與森林／山脈美術烘焙至單張離屏 Canvas（約 2213×2788）；之後任何縮放、平移、切換濾鏡／陣營／聯盟或切入村里模式，底層皆以單次 `drawImage`（<1 ms）貼圖，小六角格與村里多邊形只畫半透明／實心分色（村里多邊形同步快取 `Path2D`），不再逐格重畫地形圖示。
29. **鏡頭邊界與電腦版預設進場視角**：
    - 修正 `camera.js` 的 `clamp()` 與 `main.js` 的 `updateMinScale()`：拖曳不得拉出地圖四邊以外的真空區；縮放極限鎖定在 `min(cam.w / world.width, cam.h / world.height)`（最遠只能縮到一邊貼邊、不會上下左右同時露出真空區）。
    - 電腦寬螢幕預設進場改為滿版 `cover` 比例（上下左右皆無真空區），置中於北臺灣（臺北一帶）；使用者仍可縮小看全臺或點左下小地圖瞬移。同步修正村里懸停／點擊座標轉換 `cam.toWorld` 的筆誤。
30. **分裂投票視覺完成（待辦第 6 項）**：
    - `pipeline/build/election.py` 於 `election.json` 輸出 `council_nomination`（各鄉鎮所屬一般議員選區之應選席次與各政黨實際提名人數），並於 `lenses.json` 新增「分裂投票」群組三項濾鏡（鄉鎮六角格 0% 缺值，且於放大後同步支援 7,657 村里多邊形與嚴格版／陣營版／自組聯盟即時重算）：
      - `split_bivar`：**2×2 雙變量結構**（市長藍×議員藍、分裂：市長藍×議員非藍、分裂：市長綠×議員非綠、市長綠×議員綠、其他／無黨）。
      - `split_kmt`、`split_dpp`：**政黨分票差（縣市長得票率 − 議員得票率，單位 pp）**。
    - **提名不足／未提名標示**：在 `split_kmt` / `split_dpp` 濾鏡下，凡該黨於一般議員選區未提名（0 人）或於應選 ≥ 4 席大選區僅提名 1 人者，地圖上加繪斜線網紋（`drawNominationHatch`），村里側欄同步顯示 `⚠` 與提名提醒橫幅。
    - **左右對照同步雙圖**：濾鏡列新增「左右對照」開關（`#compare=1`），左圖顯示縣市長最高票政黨、右圖顯示縣市議員最高票政黨，兩側共用同一鏡頭同步平移縮放，並同步支援透視地形、陣營／聯盟與放大村里切換。
31. **政黨 × 領先強度色差與議員選區版圖（進階視覺 1/4）**：
    - `mayor_winner`、`council_winner` 與新增的 `council_dist_winner`（按 161 個一般議員選區 `T1` 彙總）升級為「色相＝最高票政黨、深淺＝領先差距強度（0% 淺色激戰 → ≥35 pp 濃郁鐵票）」，同時支援鄉鎮六角格、放大後的村里多邊形、嚴格版／陣營版／自組聯盟；「左右對照」右圖改用 `council_dist_winner`，與左圖縣市長強度直接比對。
32. **無黨籍與第三勢力議員得票率濾鏡（進階視覺 2/4）**：
    - `pipeline/build/election.py` 新增 `council_ind_share`（無黨籍議員得票率）與 `council_third_share`（非藍綠非無黨籍之第三勢力政黨合計得票率），支援鄉鎮六角格（0% 缺值）與放大後的村里多邊形。
33. **票數加權氣泡圖開關（進階視覺 3/4）**：
    - 濾鏡列新增「票數氣泡」開關（`#bubbles=1`），於全臺 368 個鄉鎮市區重心疊加圓面積與有效票數成正比的政黨氣泡（大圓在底、小圓在上），同步隨縣市長／議員濾鏡與嚴格版／陣營版／自組聯盟切換，抵消山區大面積造成的視覺誤導。
34. **分裂投票 45° 散佈圖視窗（進階視覺 4/4）**：
    - 濾鏡列新增「分票散佈圖」按鈕，開啟互動式 SVG 45° 散佈圖視窗（橫軸＝該黨縣市長得票率、縱軸＝該黨議員得票率、點面積 ∝ 有效票數），涵蓋全臺 368 個鄉鎮市區，支援切換政黨／聯盟頁籤、嚴格版／陣營版同步重算、未提名／單人提名區虛線外框警示、懸停明細讀數與點擊圓點或前四名分票鄉鎮直接飛至該鄉鎮村里視角。
35. **百科、說明與分享模組改寫（待辦第 7 項）**：
    - 重寫 `web/js/ui/pedia.js`：移除社經「產出」與「資源」分頁，改設「關於本地圖」「方法論與陣營」「分裂投票與限制」「濾鏡」「縣市與村里」「地形」「資料來源」七頁，明確說明兩層政黨歸屬、零估算與跨村里投開票所、區位推論（ecological inference）非個人分票、SNTV 提名不足／未提名結構誤差、2021 vs 2026 村里界差異，以及中選會資料時間點與 12/4 複核規劃；類別濾鏡改以色塊呈現。
    - 更新 `web/js/app/help.js`、`web/js/app/share.js` 與 `web/index.html` meta 標籤：移除社經／資源／城市檢視舊文案，補齊村里點擊明細、透視地形、左右對照、票數氣泡、分票散佈圖與嚴格版／陣營版說明；分享圖卡針對類別濾鏡改繪政黨色塊圖例。
36. **金門／馬祖 1:1 原比例跳接（inset）與全解析度進場視角修正**：
    - `pipeline/core/geo.py` 的 `MapProjection` 新增 `insets` 支援（正投影自動平移、反投影自動反扣偏移以維持 SRTM15+ 與 WorldCover 原座標取樣）。
    - `pipeline/build/world.py` 將地圖外框收緊至臺灣本島＋澎湖（移除福建沿岸薄霧，網格由 `123×178` 精簡為 `89×139`），並將連江縣（`09007`）、金門縣（`09020`，烏坵鄉置於金門框右上角）以 1:1 原比例平移至西北方空海（連江在上、金門在下，與澎湖及桃竹苗海岸留出充足海距）；村里多邊形、機場與縣市資料同步對齊重建。
    - `web/js/render/map.js` 新增 `drawInsetFrames` 繪製虛線框與「連江縣（位置示意）」「金門縣（位置示意）」「烏坵（金門縣）」標示；`web/js/main.js` 修正 `homeView()` 使 `1400×900`、`1920×1080`、`1280×720` 等桌機橫向視窗滿版零黑邊，完整涵蓋西北跳接離島與北中臺灣本島。
37. **正式定名「臺灣文明地圖 ✕ 選舉編年史」並重寫 `README.md`**：
    - 全面更新 `web/index.html`（標題、OG／Twitter 卡片、上方列品牌文字）、`web/js/app/share.js`（分享圖卡標題）、`web/js/ui/pedia.js`（資料年鑑）與 `CLAUDE.md` 為「臺灣文明地圖 ✕ 選舉編年史」。
    - 重寫 `README.md`，補齊多尺度地圖、11 項濾鏡、分裂投票工具組、判讀限制、本機執行與文件索引。
38. **正式網域、SEO 與出品署名對齊（`taiwanciv-party-vote.chroniclecore.com`）**：
    - 網域與分享位址全面更新為 `https://taiwanciv-party-vote.chroniclecore.com/`（`web/index.html`、`web/js/app/share.js`、`CLAUDE.md`、`README.md`），新增 `web/robots.txt`、`web/sitemap.xml`、Schema.org `WebApplication` JSON-LD 與 `<noscript>` 摘要。
    - 出品與支持署名比照 `ownvoice.chroniclecore.com` 統一為「編年史記工作室 ChronicleCore Studio 出品，作者 Zaious、MIT 授權、Portaly 支持連結與獨立專案免責聲明」（`pedia.js`、`help.js`、`README.md`）。
    - 重新產製 1200×630 新版 `web/og-image.png`（呈現 2026 縣市長政黨版圖、金馬 1:1 跳接示意框與新版標題圖卡），並修正金門跳接框右緣深海色帶（`world.py`）。
