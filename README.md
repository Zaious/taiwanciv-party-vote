# taiwanciv-party-vote（施工中）

用 2026 年臺灣地方選舉（縣市長、縣市議員）的中選會開票結果，畫成文明風格的政黨版圖：縣市疆界依當選縣市長的政黨上色，放大到村里與投開票所，分析縣市長與議員之間的分裂投票。

- 只放選舉資料，沒有社經資料（產出、所得、產業等已全部拔除）。
- 政黨歸屬分兩層：中選會登記的推薦政黨（客觀），以及以 PR 維護的「陣營共識本」（主觀、公開可檢驗）。見 [docs/METHODOLOGY.md](docs/METHODOLOGY.md)。
- 目前進度、待辦與決策紀錄：[docs/PLAN.md](docs/PLAN.md)、[docs/DECISIONS.md](docs/DECISIONS.md)。

```bash
python3 -m http.server 8765 --directory web    # 開啟 http://127.0.0.1:8765/
```

## 原作與署名

- Andrej Karpathy 的 [usaciv](https://karpathy.ai/usaciv/)（MIT）。
- 直接 fork 自 [i-am-alvin/taiwanciv](https://github.com/i-am-alvin/taiwanciv)（MIT），保留其臺灣地形、美術與管線；上游 README 存於 [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md)。
- 參考資料與原始貼文留存：[docs/references/](docs/references/)。
- 程式碼 MIT（見 LICENSE，保留上游版權聲明）。資料依各來源授權。
