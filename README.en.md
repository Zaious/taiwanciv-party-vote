<!-- readme-standard: 2.1.3; type: C; has: none; brands: CEC -->
# taiwanciv-party-vote

[繁體中文](README.md) · **English**

**Seven Taiwan elections on one map, down to each village.**

Independent map of Taiwan elections from 2014 to 2026, on a strategy-game hex grid down to each village.
七屆臺灣選舉的策略遊戲風格政黨版圖，從縣市放大到村里與投開票所

**[Open the map](https://taiwanciv-party-vote.chroniclecore.com/)** · [Data and sources](#data-and-sources) · [Cite](#cite)

![The site zoomed to village level in Nanxi District, Tainan; the side panel lists Wanqiu Village's mayoral and council vote shares by party, the differences, and each polling station](docs/media/hero-village-split.png)
*Wanqiu Village, Nanxi District, Tainan: the 2026 mayor-versus-council split table. The yellow box warns that the KMT nominated no council candidate in this district. Screenshot of the site; data from the Central Election Commission count of 2026-11-29. The interface is in Traditional Chinese.*

The map takes the results the Central Election Commission (CEC) publishes for each polling station and adds them up to villages, townships and counties, drawn on a hex map in the style of a strategy game. You can compare one place across elections, the gap between two ballots cast on the same day (mayor and council, or president and party list), and the swing between elections. Every number traces back to a CEC file. It is not the CEC's site, and the colours show totals for an area, not how any one voter voted.

> **Status: 2026-12-04 · web (desktop browsers; phones tested only in an emulator) · 2026 data is the 29 November count, not yet checked against the 4 December official announcement**

## What it does

- **See who won each place, and by how much.** The top-party lens colours each area by the winning party; the shade shows the margin.
- **Go from a county down to a polling station.** Zoomed in, the hexes turn into village outlines; click a village and the side panel lists every polling station in it.
- **Spot split tickets on the same day.** The gap between mayor and council, or president and party list, shows as a two-variable colour scheme, a split lens, a side-by-side map and a township scatter plot; council districts where a party nominated too few candidates are marked.
- **Compare elections.** A timeline switches between the seven elections from 2014 to 2026, with a swing lens between elections of the same kind and a side-by-side view of any two.
- **Check with your own grouping of parties.** The default follows the party each candidate registered with the CEC (strict mode); you can switch to camps from a public consensus file, or build an alliance in the URL.
- **Share what you see.** The URL keeps the year, lens, view and alliance; you can also download a PNG card.

## Getting started

1. Open [the map](https://taiwanciv-party-vote.chroniclecore.com/). There is no account.
2. Pick an election on the timeline at the top and a lens in the bar at the bottom.
3. Zoom in with the mouse wheel or two fingers; at village level, click a village.

The side panel shows that village's vote shares by party, the split, and each polling station.

## Reading the map

- **Ecological inference.** The vote is secret, so there are no records of individual ballots. Totals for polling stations and villages show the difference between area totals; they cannot tell you what share of voters split their ticket.
- **Too few council nominations.** Council seats use the single non-transferable vote in multi-member districts. Where a party nominated nobody or too few, its council share is low and the split looks large; hatching on the map and dashed outlines in the scatter plot mark these districts.
- **Village boundaries.** Village outlines are the Ministry of the Interior's 2021 boundaries (`taiwan-atlas@2021.9.20`, 7,701 villages); villages whose codes do not match the CEC's 2026 codes are listed in [docs/data/villages_2021_vs_2026.md](docs/data/villages_2021_vs_2026.md) (in Traditional Chinese).
- **2026 data.** The site uses the `all.zip` of 29 November 2026, checked automatically against the CEC results pages (this fixed a 353-vote difference at polling station 929 in Zhongshan District, Taipei). It will be fetched and checked again after the CEC announces the elected candidates on 4 December 2026.

## Documentation

- [docs/METHODOLOGY.md](docs/METHODOLOGY.md): how parties and camps are assigned (in Traditional Chinese)
- [docs/DECISIONS.md](docs/DECISIONS.md): design and data decisions (in Traditional Chinese)
- [docs/PLAN.md](docs/PLAN.md): current state and the `election.json` format (in Traditional Chinese)
- [docs/DATA_CONTRACTS.md](docs/DATA_CONTRACTS.md): the JSON formats between the pipeline and the site
- [docs/UPSTREAM_README.md](docs/UPSTREAM_README.md): the pipeline guide from upstream i-am-alvin/taiwanciv

## Data and sources

- **Elections**: Central Election Commission. 2014–2024 from the election database `votedata.zip`; 2026 from `all.zip` and the results pages on `vote.cec.gov.tw`.
- **Population**: Department of Household Registration, Ministry of the Interior: year-end population by township.
- **Boundaries**: county, township and village boundaries from the National Land Surveying and Mapping Center, Ministry of the Interior, packaged by [taiwan-atlas](https://github.com/dkaoster/taiwan-atlas).
- **Terrain and land cover**: SRTM15+ (Scripps Institution of Oceanography), ESA WorldCover 2021, Natural Earth, rivers and landmarks from OpenStreetMap, and statistics from the Civil Aeronautics Administration and Taiwan International Ports Corporation.

`web/data/` in this repository holds the processed JSON. The raw downloads are not in the repository; `pipeline/` downloads them again and rebuilds the data.

Terms for each source:

- Central Election Commission, Ministry of the Interior, Civil Aeronautics Administration, Taiwan International Ports Corporation: [Open Government Data License, version 1.0](https://data.gov.tw/license).
- OpenStreetMap: [Open Database License (ODbL) 1.0](https://opendatacommons.org/licenses/odbl/1-0/), © OpenStreetMap contributors.
- ESA WorldCover: [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/), © ESA WorldCover project 2021, containing modified Copernicus Sentinel data (2021) processed by the ESA WorldCover consortium.
- SRTM15+ and Natural Earth: marked as public domain by their sources; cite Tozer et al. 2019 for SRTM15+.

The full list, with when each source was fetched, is in the site's data almanac (資料年鑑 → 資料來源) and in [`web/data/sources.json`](web/data/sources.json).

## Privacy

The site needs no account and sets no cookies of its own; it keeps the lenses you used recently in your browser (localStorage), and that never leaves your browser.

The site uses [Cloudflare Web Analytics](https://www.cloudflare.com/web-analytics/) to count page views and where visitors roughly come from (country, referring site). When you open the page, your browser loads its script from `static.cloudflareinsights.com` and sends data about the visit to Cloudflare. Cloudflare [says](https://developers.cloudflare.com/web-analytics/data-metrics/core-web-vitals/) it does not use cookies or localStorage to collect the data (checked 2026-12-04). There is no other analytics or ad code on the site.

## Build from source

You need Python 3.11 or later and [uv](https://docs.astral.sh/uv/).

Start a local preview server, then open `http://127.0.0.1:8765/`:

```bash
uv run python -m http.server 8765 --directory web
```

Rebuild the map and election data, and run the data checks:

```bash
uv run python -m pipeline build world cities states election villages infrastructure
uv run python -m pipeline check
```

On every push to `main`, GitHub Actions checks the front-end JavaScript syntax, the JSON in `web/data` and the YAML in `consensus/`, then deploys the site ([`.github/workflows/deploy.yml`](.github/workflows/deploy.yml)).

## Contributing and getting help

- **Found a data error, or stuck**: open an [issue](https://github.com/Zaious/taiwanciv-party-vote/issues) (needs a GitHub account) with the county, the year and the number you saw, ideally with the matching CEC source.
- **Pull requests**: fixes to the code and the data processing are welcome; see [CONTRIBUTING.md](CONTRIBUTING.md) for how, and the checks a PR has to pass.
- **Camp entries**: every camp assignment needs a public source from before election day; propose it as a PR to `consensus/camps_{year}.yaml`. The merge threshold is not set yet.

**How this was made.** I decide what this project does and what it claims, and I answer for every update to the site. AI agents wrote most of the code and documentation added on top of upstream. The vote counts on the map are computed by the data pipeline straight from the CEC files; the 2026 data is also checked automatically against the CEC results pages.

## Cite

[`CITATION.cff`](CITATION.cff) is at the root of the repository; **Cite this repository** on the GitHub page gives APA and BibTeX. When you cite election figures, cite the Central Election Commission's original data as well.

## Acknowledgements

- [usaciv](https://karpathy.ai/usaciv/): Andrej Karpathy's map of the United States, where this project started (MIT).
- [i-am-alvin/taiwanciv](https://github.com/i-am-alvin/taiwanciv): the Taiwan terrain, art and data pipeline this project is forked from (MIT).
- [chuanyuj/twciv](https://github.com/chuanyuj/twciv): some of the Traditional Chinese wording is adapted from it (MIT).
- Ju Chun Ko ([@dAAAb](https://github.com/dAAAb)): added the pipeline unit tests to CI and updated the project description.

## Data, trademarks and disclaimers

Independent project. Not sponsored or endorsed by the Central Election Commission, any political party or any candidate.

Trademarks, names and logos mentioned here belong to their respective owners. Party and candidate names appear only to say what this project relates to.

The election data comes from the Central Election Commission's public files; see [Data and sources](#data-and-sources) for how it is fetched and its terms. The licence below does not cover that data.

## Sponsor

This project is free: no ads, no paid features, no account. If it saved you time, you can support me on [Portaly](https://portaly.cc/chroniclecore). It unlocks nothing, and every feature is the same for everyone. The site's data almanac and **?** help window link to the same page.

## Licence

[MIT License](LICENSE) (`MIT`). Copyright holders: Andrej Karpathy and Zaious (2026).

This licence covers the code and the original text in this repository. The election, population, boundary and terrain data, and the names of parties and candidates, are not part of it; each dataset is used under the terms listed in [Data and sources](#data-and-sources).

---

Made by [Zaious](https://zaious.dev/) at [ChronicleCore Studio](https://studio.chroniclecore.com) 編年史記工作室.
