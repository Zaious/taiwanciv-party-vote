# 參考資料留存（2026-12-01 建立）

本專案的源頭與觸發點，留存備查。

## Andrej Karpathy 的貼文

- 網址：https://x.com/karpathy/status/2125779541952246039（取自下方 Liang-Bin Hsueh 貼文中的連結；2026-12-01 嘗試抓取，x.com 拒絕抓取，網路搜尋也找不到原文轉載）
- 發文時間：2026/11/26 上午 10:31（截圖上的顯示時間，臺灣時區）
- 截圖：`karpathy-usaciv-post-1.png`、`karpathy-usaciv-post-2.png`（維護者於 2026-12-01 13:03 截圖；X 介面顯示為 Grok 翻譯的中文，非原文；當時 326 萬次查看）
- 貼文提到的作品：https://karpathy.ai/usaciv/，原始碼連結在站內「?」。
- **待辦**：本工作階段的網路連不到 x.com 與 karpathy.ai，英文原文和官方原始碼 zip 都還沒存。Claude Code 接手時請：
  1. 下載 `https://karpathy.ai/usaciv/usaciv-source.zip` 到 `docs/references/archive/`，記下下載日期與 sha256。
  2. 與下面的 pablo 匯入版比對內容是否一致，把結果寫在這裡。
  3. 存一份貼文英文原文（文字即可）到 `karpathy-post.txt`。

## Karpathy 原版程式碼（第三方匯入，暫代）

- `archive/usaciv-karpathy-original_via-pablo-e31238b.zip`（不進 git，見 .gitignore）
- 來源：[pablo-mayrgundter/usaciv](https://github.com/pablo-mayrgundter/usaciv) 的第一個 commit `e31238bbf8ca8baabc0af4ba0f9fc9a35a79ce3a`（2026-11-25，訊息 "initial import from https://karpathy.ai/usaciv"），以 `git archive` 匯出。
- sha256：`5c29a74f3a394c91c88ce3bb00cb358db596f84c2d179673b27c6bede645a56e`
- 這是他人匯入的版本，**尚未與 karpathy.ai 官方 zip 比對**。授權 MIT。

## 臺灣版的觸發貼文

- `liangbin-hsueh-taiwan-fb-post.jpg`：Liang-Bin Hsueh 在 Facebook 用臺灣 open data（g0v/twgeojson、Twinkle Hub）做的版本，受 Karpathy 啟發。維護者於 2026-12-01 截圖。

## 本 repo 的血緣

Karpathy usaciv（MIT）→ [i-am-alvin/taiwanciv](https://github.com/i-am-alvin/taiwanciv)（MIT，fork 自 commit `431789ffb7c17e1b48f6e52c13ee72ff6d02ca5f`，2026-11-27）→ 本 repo（taiwanciv-party-vote）。
另參考（未 fork）：[unowhat/twciv](https://github.com/unowhat/twciv)、[threeaus/chinaciv](https://github.com/threeaus/chinaciv)。
