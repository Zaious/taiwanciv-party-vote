# 參考資料留存（2026-12-01 建立）

本專案的源頭與觸發點，留存備查。


> 2026-12-04：本節提到的截圖與貼文全文是第三方內容，只在維護者本機留存，不放進公開 repo（見 `.gitignore`）；這裡保留連結與取得紀錄。

## Andrej Karpathy 的貼文

- 網址：https://x.com/karpathy/status/2125779541952246039（取自下方 Liang-Bin Hsueh 貼文中的連結；2026-12-01 嘗試抓取，x.com 拒絕抓取，網路搜尋也找不到原文轉載）
- 發文時間：2026/11/26 上午 10:31（截圖上的顯示時間，臺灣時區）
- 截圖：`karpathy-usaciv-post-1.png`、`karpathy-usaciv-post-2.png`（維護者於 2026-12-01 13:03 截圖；X 介面顯示為 Grok 翻譯的中文，非原文；當時 326 萬次查看）
- 貼文提到的作品：https://karpathy.ai/usaciv/，原始碼連結在站內「?」。
- **英文原文**：`karpathy-post.txt`。2026-12-02 用 瀏覽器，以未登入訪客身分開啟頁面，從顯示原文（未經翻譯）的正文元素取得文字，並與截圖核對。
- 原文截圖：`karpathy-post-original-1.png`、`karpathy-post-original-2.png`（同日擷取，英文原文；當時 330.7 萬次瀏覽）

## Karpathy 原版程式碼（第三方匯入，暫代）

- `archive/usaciv-karpathy-original_via-pablo-e31238b.zip`（不進 git，見 .gitignore）
- 來源：[pablo-mayrgundter/usaciv](https://github.com/pablo-mayrgundter/usaciv) 的第一個 commit `e31238bbf8ca8baabc0af4ba0f9fc9a35a79ce3a`（2026-11-25，訊息 "initial import from https://karpathy.ai/usaciv"），以 `git archive` 匯出。
- sha256：`5c29a74f3a394c91c88ce3bb00cb358db596f84c2d179673b27c6bede645a56e`
- 這是他人匯入的版本。授權 MIT。2026-12-02 已與官方 zip 比對，內容一致（見下節）。

## Karpathy 官方原始碼 zip

- `archive/usaciv-source.zip`（不進 git）
- 來源：https://karpathy.ai/usaciv/usaciv-source.zip ，2026-12-02 16:39（臺灣時間）以 curl 下載。
- 伺服器標頭：`Last-Modified: Thu, 26 Nov 2026 02:11:51 GMT`、`Content-Length: 8008568`、`ETag: "6a117bc8eb73d3b13abfaf38c65a33bcd23402ed84f4ce2908e4a24f4a7eb6ac"`
- sha256：`52b3b2c3cf189b8ceff2376c48188db7ec88634d6a0f73ae254077ed50306314`
- **比對結果**：官方 zip 檔案都放在 `usaciv/` 資料夾下；去掉這層後，與 pablo 匯入版同為 189 個檔案，檔名完全相同，每個檔案內容的 sha256 也都相同。兩個 zip 本身的雜湊不同，只是打包方式（資料夾前綴、時間戳記、壓縮參數）不同所致。結論：pablo 匯入版＝官方原版。

## 臺灣版的觸發貼文

- `liangbin-hsueh-taiwan-fb-post.jpg`：Liang-Bin Hsueh 在 Facebook 用臺灣 open data（g0v/twgeojson、Twinkle Hub）做的版本，受 Karpathy 啟發。維護者於 2026-12-01 截圖。

## 本 repo 的血緣

Karpathy usaciv（MIT）→ [i-am-alvin/taiwanciv](https://github.com/i-am-alvin/taiwanciv)（MIT，fork 自 commit `431789ffb7c17e1b48f6e52c13ee72ff6d02ca5f`，2026-11-27）→ 本 repo（taiwanciv-party-vote）。
另參考（未 fork）：[unowhat/twciv](https://github.com/unowhat/twciv)、[threeaus/chinaciv](https://github.com/threeaus/chinaciv)。
