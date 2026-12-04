<!-- readme-standard: 2.1.3; type: C; has: none; brands: CEC -->
# taiwanciv-party-vote

**繁體中文** · [English](README.en.md)

**一張地圖看七屆選舉，放大到村里**

Independent map of Taiwan elections from 2014 to 2026, on a strategy-game hex grid down to each village.
七屆臺灣選舉的策略遊戲風格政黨版圖，從縣市放大到村里與投開票所

**[打開線上地圖](https://taiwanciv-party-vote.chroniclecore.com/)** · [資料與來源](#資料與來源) · [引用](#引用)

![網站畫面：臺南市楠西區放大到村里層級，右側面板列出灣丘里縣市長與議員各政黨的得票率、差值與投開票所明細](docs/media/hero-village-split.png)
*臺南市楠西區灣丘里，2026 年縣市長與議員的分票表；右側黃框是「國民黨在該議員選區未提名」的提醒。網站截圖，資料為中選會 2026-11-29 計票版。*

這張地圖把中央選舉委員會公開的開票結果，依投開票所加總到村里、鄉鎮市區與縣市，畫在策略遊戲風格的六角格地圖上。你可以逐屆比較同一個地方的政黨版圖、同一天縣市長與議員（或總統與不分區政黨票）的得票差，以及跨屆的消長，每個數字都能回溯到中選會的檔案。它不是中選會的網站；地圖呈現的是區域的總得票，不代表任何個別選民怎麼投票。

> **狀態：2026-12-04 · 網頁版（桌機瀏覽器；手機只在模擬器測過）· 2026 年資料仍是 11/29 計票版，尚未依 12/4 當選人公告複核**

## 它做什麼

- **一眼看出每個地方誰贏、贏多少。** 「最高票政黨」濾鏡用政黨色相標出勝方，顏色深淺代表領先差距。
- **從縣市一路看到投開票所。** 放大後，六角格換成村里多邊形；點一個村里，右側列出底下每個投開票所的得票。
- **看出同一天的分票。** 縣市長與議員、總統與不分區政黨票的得票差，有雙變量配色、分票差濾鏡、左右對照雙圖與鄉鎮散佈圖四種看法；議員提名不足的選區另外標示。
- **比較跨屆的消長。** 時間軸在 2014–2026 七屆之間切換；同類選舉之間有消長（swing）濾鏡，也能任選兩屆左右對照。
- **用自己的政黨分法檢查。** 預設依中選會登記的推薦政黨（嚴格版）；也能切到公開共識本的陣營版，或在網址裡自組聯盟。
- **分享你看到的畫面。** 網址保存年份、濾鏡、視角與聯盟設定；也能下載 PNG 圖卡。

## 開始使用

1. 打開[線上地圖](https://taiwanciv-party-vote.chroniclecore.com/)，不需要帳號。
2. 在上方時間軸選一屆選舉，在下方濾鏡列選要看的指標。
3. 用滑鼠滾輪或雙指放大；到村里層級後點一個村里。

你會看到右側面板列出那個村里的各政黨得票率、分票差，以及每個投開票所的明細。

## 資料與判讀限制

- **區位推論**：投票是秘密的，沒有個人層級的選票紀錄。投開票所與村里加總呈現的是區域總得票的差值，不能拿來推論個別選民分票的比例。
- **議員提名不足**：縣市議員採複數選區單記非讓渡投票制（SNTV）。政黨在選區未提名或提名不足時，議員得票率會偏低、分票差會偏高；地圖斜線與散佈圖的虛線外框會標出這些選區。
- **村里界線年份**：村里多邊形用內政部 2021 年界線（`taiwan-atlas@2021.9.20`，7,701 個村里）；與 2026 年中選會代碼對不上的村里列在 [docs/data/villages_2021_vs_2026.md](docs/data/villages_2021_vs_2026.md)。
- **2026 年資料版本**：採用 2026-11-29 計票版 `all.zip`，並以中選會開票網頁為基準自動校對（修正臺北市中山區第 929 所 353 票的差異）。中選會 2026-12-04 公告當選人名單後會重新取得並複核。

## 說明文件

- [docs/METHODOLOGY.md](docs/METHODOLOGY.md)：兩層政黨歸屬與陣營共識本的方法
- [docs/DECISIONS.md](docs/DECISIONS.md)：設計與資料處理的決策紀錄
- [docs/PLAN.md](docs/PLAN.md)：現況與 `election.json` 格式
- [docs/DATA_CONTRACTS.md](docs/DATA_CONTRACTS.md)：資料管線與前端之間的 JSON 規格（英文）
- [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md)：上游 i-am-alvin/taiwanciv 的管線說明（英文）

## 資料與來源

- **選舉**：中央選舉委員會。2014–2024 年取自選舉資料庫的 `votedata.zip`，2026 年取自 `vote.cec.gov.tw` 的 `all.zip` 與開票網頁。
- **人口**：內政部戶政司，各鄉鎮市區年底人口。
- **界線**：內政部國土測繪中心的縣市、鄉鎮市區與村里界線，由 [taiwan-atlas](https://github.com/dkaoster/taiwan-atlas) 封裝。
- **地形與地表**：SRTM15+（Scripps Institution of Oceanography）、ESA WorldCover 2021、Natural Earth、OpenStreetMap 的河川與交通地標、交通部民用航空局與臺灣港務公司的統計。

這個 repo 的 `web/data/` 含處理後的 JSON；原始下載檔不在 repo 裡，由 `pipeline/` 重新下載與重建。

各來源的條款：

- 中央選舉委員會、內政部、交通部民用航空局、臺灣港務公司：[政府資料開放授權條款－第 1 版](https://data.gov.tw/license)。
- OpenStreetMap：[開放資料庫授權條款（ODbL）1.0](https://opendatacommons.org/licenses/odbl/1-0/)，© OpenStreetMap contributors。
- ESA WorldCover：[CC BY 4.0](https://creativecommons.org/licenses/by/4.0/)，© ESA WorldCover project 2021，含經 ESA WorldCover consortium 處理的修改版 Copernicus Sentinel 資料（2021）。
- SRTM15+ 與 Natural Earth：來源標示為公眾領域；SRTM15+ 請引用 Tozer et al. 2019。

完整清單與各來源的取得時間，見網站「資料年鑑 → 資料來源」，或 [`web/data/sources.json`](web/data/sources.json)。

## 隱私

網站不需要帳號，自己也不設 cookie；它會在你的瀏覽器裡（localStorage）記住最近用過的濾鏡，這筆資料不會送出。

網站用 [Cloudflare Web Analytics](https://www.cloudflare.com/web-analytics/) 計算頁面瀏覽次數與訪客的大致來源（國家、從哪個網站連過來）。開啟網頁時，瀏覽器會從 `static.cloudflareinsights.com` 載入它的程式，並把這次瀏覽的資料送到 Cloudflare。依 Cloudflare 的[說明](https://developers.cloudflare.com/web-analytics/data-metrics/core-web-vitals/)，它不使用 cookie 或 localStorage 收集數據（2026-12-04 查核）。除此之外，網站沒有其他分析或廣告程式。

## 從原始碼建置

需要 Python 3.11 以上與 [uv](https://docs.astral.sh/uv/)。

啟動本機預覽伺服器，然後打開 `http://127.0.0.1:8765/`：

```bash
uv run python -m http.server 8765 --directory web
```

重建地圖與選舉資料，並跑資料檢查：

```bash
uv run python -m pipeline build world cities states election villages infrastructure
uv run python -m pipeline check
```

每次推送到 `main`，GitHub Actions 會先檢查前端 JS 語法、`web/data` 的 JSON 與 `consensus/` 的 YAML，通過後佈署網站（[`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)）。

## 貢獻與尋求協助

- **發現資料錯誤或卡住了**：開一個 [Issue](https://github.com/Zaious/taiwanciv-party-vote/issues)（需要 GitHub 帳號），寫出縣市、年份與你看到的數字，最好附上中選會的對照來源。
- **Pull Request**：歡迎修正程式與資料處理，做法與 PR 前要過的檢查見 [CONTRIBUTING.md](CONTRIBUTING.md)。
- **陣營共識本的條目**：每一筆陣營歸屬都要附投票日以前的公開來源，以 PR 修改 `consensus/camps_{年份}.yaml`；合併門檻還沒訂。

**這是怎麼做的。** 這個專案做什麼、主張什麼由我決定，網站每次更新由我負責。在上游之上新增的程式與文件，大部分由 AI agent 撰寫。地圖上的票數由資料管線直接讀取中選會的檔案算出；2026 年資料另以中選會開票網頁自動校對。

## 引用

repo 根目錄有 [`CITATION.cff`](CITATION.cff)；GitHub 頁面右側的 **Cite this repository** 提供 APA 與 BibTeX 格式。引用選舉數字時，請一併引用中央選舉委員會的原始資料。

## 致謝

- [usaciv](https://karpathy.ai/usaciv/)：Andrej Karpathy 的美國版地圖，本專案的源頭（MIT 授權）。
- [i-am-alvin/taiwanciv](https://github.com/i-am-alvin/taiwanciv)：臺灣版的地形、美術與資料管線，本專案從這裡 fork（MIT 授權）。
- [chuanyuj/twciv](https://github.com/chuanyuj/twciv)：部分繁體中文用詞改編自這裡（MIT 授權）。
- 葛如鈞（[@dAAAb](https://github.com/dAAAb)）：讓 CI 跑管線單元測試，並更新專案描述。

## 資料、商標與聲明

獨立專案，未獲中央選舉委員會、任何政黨或候選人贊助或背書。

此處提及的商標、名稱與標誌屬各自權利人所有。政黨與候選人名稱出現在這裡，只為說明本專案所涉的對象。

選舉資料取自中央選舉委員會的公開檔案，取得方式與條款見[資料與來源](#資料與來源)。本授權不涵蓋這些資料。

## 贊助

本專案免費：沒有廣告、沒有付費功能，也不需要帳號。如果它幫你省了時間，可以到 [Portaly](https://portaly.cc/chroniclecore) 支持我。贊助不會解鎖任何功能，每個人用到的功能都一樣。網站的「資料年鑑」與 **?** 說明視窗也連到同一個頁面。

## 授權

[MIT License](LICENSE)（`MIT`）。著作權人：Andrej Karpathy、Zaious（2026）。

本授權涵蓋這個 repo 裡的程式碼與原創文字。選舉、人口、界線與地形等資料，以及政黨與候選人的名稱不在其中；各資料依[資料與來源](#資料與來源)所列的條款使用。

---

Made by [Zaious](https://zaious.dev/) at [ChronicleCore Studio](https://studio.chroniclecore.com) 編年史記工作室.
