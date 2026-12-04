# 貢獻指南

Issue 與 Pull Request 用中文或英文都可以。

## 歡迎什麼

- **資料錯誤**：某個縣市、年份、村里或投開票所的數字與中選會不符。請附中選會的對照來源（網址或檔名）。
- **陣營共識本的條目**：修改 `consensus/camps_{年份}.yaml`。每一筆陣營歸屬都要附**該次投票日以前**的公開來源（新聞或官方聲明）；程式不會自動推斷任何人的陣營。合併門檻還沒訂。
- **程式修正**：地圖、資料管線與介面的錯誤修正。

## 不收什麼

- **社經資料**（產出、所得、產業、房價、人口結構等）：本專案只放選舉資料，以及人口與地理底圖。
- **估算或補值的數字**：沒有資料就是 `null`，不寫 0，也不用推估值補上。
- **沒有來源的事實**：不論是誰寫的、用什麼工具寫的，每個事實都要附來源。

## PR 前要過的檢查

每次推送與 PR，GitHub Actions 會跑這四項（[`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)）；在本機可以先跑：

```bash
for f in $(find web/js -name '*.js'); do cp "$f" /tmp/check.mjs && node --check /tmp/check.mjs || echo "語法錯誤：$f"; done
node scripts/ci_check_json.mjs web/data
python3 -c "import sys, yaml; [yaml.safe_load(open(f, encoding='utf-8')) for f in sys.argv[1:]]" consensus/*.yaml
uv run --with pytest pytest -q
```

改了地圖或介面時，請用 `uv run python -m http.server 8765 --directory web` 在瀏覽器裡看過畫面；CI 只檢查語法與格式，不會發現畫面錯誤。

## AI 輔助的貢獻

- 可以用 AI 工具。實質使用 AI 產生內容時，請在 PR 說明寫出來；commit 可以加 `Assisted-by: {工具}` 標記。
- 你要能解釋 PR 裡的每一行，並為它負責。
- `Signed-off-by` 必須由你本人加上，不得讓 AI 工具代簽或自動加上。
- AI 輔助內容的權利聲明由貢獻者承擔。
- 資料類的貢獻：每個事實都要附來源，不論是誰寫的。

---

# Contributing

Issues and pull requests are welcome in Chinese or English.

## Welcome

- **Data errors**: a number for a county, year, village or polling station that does not match the Central Election Commission. Please include the CEC source you compared against (URL or file name).
- **Camp entries**: edits to `consensus/camps_{year}.yaml`. Each camp assignment needs a public source (news or an official statement) from **before that election day**; the code never infers anyone's camp. The merge threshold is not set yet.
- **Code fixes**: bugs in the map, the data pipeline and the interface.

## Not accepted

- **Socio-economic data** (output, income, industry, housing prices, demographics): this project holds election data only, plus population and geography for the base map.
- **Estimated or filled-in numbers**: missing data stays `null`, never 0 or an estimate.
- **Facts without a source**: whoever wrote them and with whatever tool, every fact needs a source.

## Checks before a PR

GitHub Actions runs these four checks on every push and PR ([`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)). To run them locally:

```bash
for f in $(find web/js -name '*.js'); do cp "$f" /tmp/check.mjs && node --check /tmp/check.mjs || echo "syntax error: $f"; done
node scripts/ci_check_json.mjs web/data
python3 -c "import sys, yaml; [yaml.safe_load(open(f, encoding='utf-8')) for f in sys.argv[1:]]" consensus/*.yaml
uv run --with pytest pytest -q
```

If you change the map or the interface, look at it in a browser with `uv run python -m http.server 8765 --directory web`; CI checks syntax and formats only, and does not catch a wrong picture.

## AI-assisted contributions

- You may use AI tools. When AI produced a substantial part of a change, say so in the PR description; commits may carry an `Assisted-by: {tool}` trailer.
- You must be able to explain every line of the PR and answer for it.
- `Signed-off-by` must be added by you, never by an AI tool on your behalf or automatically.
- The contributor is responsible for the rights in AI-assisted content.
- For data contributions, every fact needs a source, whoever wrote it.
