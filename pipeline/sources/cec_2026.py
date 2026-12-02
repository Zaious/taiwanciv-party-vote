"""2026 Taiwan local elections (115 年地方公職人員選舉) from the Central Election Commission (CEC).

Covers County Magistrates / City Mayors (縣市長) and County / City Councilors (縣市議員,
including lowland and highland indigenous constituencies) at the polling-station level.

Combines three official artifacts from https://vote.cec.gov.tw/:
  1. ``home/assets/all.zip`` — polling-station vote spreadsheets (縣表 3-1 & 3-2, BIFF8 .xls)
  2. ``2026-local/assets/def/tree-compiled.2026-local.min.json`` — official area codes
     (county 5 + constituency 2 + township 3 + village 3) and indigenous constituency types
     (T1 general, T2 lowland indigenous 平地原住民, T3 highland indigenous 山地原住民)
  3. ``2026-local/zh-TW/{TC,T1,T2,T3}/{c}{y}0000000000.html`` — seat counts (應選人數),
     women's quota (婦女應當選名額), candidate sex, and elected flags (◎), also used to
     cross-check candidate vote totals against the polling-station sums in ``all.zip``.
"""

from __future__ import annotations

import json
import re
import zipfile
from html.parser import HTMLParser
from pathlib import Path

import xlrd

from ..core.fetch import read_manifest
from ..core.source import Source, SourceInfo

BASE_URL = "https://vote.cec.gov.tw"
ALL_ZIP_URL = f"{BASE_URL}/home/assets/all.zip"
TREE_URL = f"{BASE_URL}/2026-local/assets/def/tree-compiled.2026-local.min.json"
HTML_BASE_URL = f"{BASE_URL}/2026-local/zh-TW"

ALL_ZIP_FILE = "all.zip"
TREE_FILE = "tree-compiled.2026-local.min.json"

# Rare characters encoded in the Private Use Area (PUA) inside CEC's legacy .xls exports,
# mapped to the exact Unicode characters used in CEC's own tree-compiled.2026-local.min.json.
XLS_PUA_MAP = str.maketrans({
    "\ue000": "\U00026c21",  # 𦰡 (𦰡拔里)
    "\ue001": "\U00025562",  # 𥕢 (石𥕢里)
    "\ue006": "\U000fb56f",  # 塭 variant used in CEC tree (公塭里 / 塭南里)
    "\ue007": "\U0002f85a",  # 売 (龜売里)
    "\ue008": "磘",          # 瓦磘、磚磘、硘磘、灰磘
    "\ue012": "\U0002f8eb",  # 檨 (檨林里)
    "\ue02d": "廍",          # 廍子、下廍、寶廍、頂廍、廍下、三廍、糖廍、廍後、新廍、蔗廍、南廍、寮廍
})

# 7 variant-character village names that appear once each in CEC indigenous-district .xls continuation rows,
# mapped to the exact spelling in CEC's own tree-compiled.2026-local.min.json.
VILLAGE_VARIANT_MAP = {
    ("10009", "180", "箔子村"): "萡子村",
    ("10009", "180", "箔東村"): "萡東村",
    ("10009", "040", "公館里"): "公舘里",
    ("10010", "090", "下楫村"): "下揖村",
    ("10010", "110", "豐稠村"): "豊稠村",
    ("10013", "190", "崎峰村"): "崎峯村",
    ("67000", "140", "檨林里"): "\U0002f8eb林里",
}

INHERIT_TO_KIND = {
    None: ("T1", "general"),
    "rbd0": ("T2", "lowland_indigenous"),
    "sbd0": ("T3", "highland_indigenous"),
}

SEATS_RE = re.compile(r"應選人數[:：]\s*(\d+)")
WOMEN_RE = re.compile(r"婦女應當選名額[:：]\s*(\d+)")
DIST_NUM_RE = re.compile(r"第(\d+)選舉區")


def _norm_party(raw: str) -> str:
    s = raw.strip()
    if s in ("", "無", "無黨籍及未經政黨推薦"):
        return "無黨籍"
    return s


def _parse_int(val) -> int | None:
    if val is None:
        return None
    if isinstance(val, (int, float)):
        return int(round(val))
    s = str(val).replace(",", "").strip()
    if not s:
        return None
    return int(round(float(s)))


def _zip_entry_name(info: zipfile.ZipInfo) -> str:
    if info.flag_bits & 0x800:
        return info.filename
    return info.filename.encode("cp437").decode("utf-8")


class _ResultTableParser(HTMLParser):
    """Extract candidate rows from CEC's zh-TW/{TC,T1,T2,T3}/*.html result tables."""

    def __init__(self) -> None:
        super().__init__()
        self._in_tbody = False
        self._in_tr = False
        self._in_td = False
        self._cur_row: list[str] = []
        self._cur_cell: list[str] = []
        self.rows: list[list[str]] = []

    def handle_starttag(self, tag: str, attrs) -> None:
        if tag == "tbody":
            self._in_tbody = True
        elif self._in_tbody and tag == "tr":
            self._in_tr = True
            self._cur_row = []
        elif self._in_tr and tag == "td":
            self._in_td = True
            self._cur_cell = []

    def handle_endtag(self, tag: str) -> None:
        if tag == "tbody":
            self._in_tbody = False
        elif tag == "tr" and self._in_tr:
            self._in_tr = False
            if self._cur_row:
                self.rows.append(self._cur_row)
        elif tag == "td" and self._in_td:
            self._in_td = False
            self._cur_row.append("".join(self._cur_cell).strip())

    def handle_data(self, data: str) -> None:
        if self._in_td:
            self._cur_cell.append(data)


def _parse_html_result(html_text: str) -> dict:
    seats_m = SEATS_RE.search(html_text)
    women_m = WOMEN_RE.search(html_text)
    parser = _ResultTableParser()
    parser.feed(html_text)
    candidates = []
    for row in parser.rows:
        if len(row) < 7:
            continue
        mark, no_s, name, sex, votes_s, _pct_s, party = row[:7]
        candidates.append({
            "no": int(no_s),
            "name": name.strip(),
            "sex": sex.strip() or None,
            "party": _norm_party(party),
            "votes": _parse_int(votes_s),
            "elected": "◎" in mark,
        })
    return {
        "seats": int(seats_m.group(1)) if seats_m else None,
        "women_quota": int(women_m.group(1)) if women_m else None,
        "candidates": candidates,
    }


def _parse_tree(tree: dict) -> dict:
    """Expand CEC's compiled navigation tree into counties, towns, villages, and council districts."""
    counties: dict[str, dict] = {}
    towns: dict[str, dict] = {}
    villages: dict[str, dict] = {}
    town_by_name: dict[tuple[str, str], str] = {}
    vill_by_name: dict[tuple[str, str, str], str] = {}
    council_districts: dict[str, list[dict]] = {}

    for cid in tree["_AREAROOT"]["next"]:
        cn = tree[cid]
        c = (cn.get("serial") or {}).get("c")
        if not c:
            continue
        counties[c] = {"name": cn["zh"], "en": cn.get("en")}
        for tid in cn.get("next") or []:
            tn = tree[tid]
            d_code, t_zh, t_en, v_ids = tn[1], tn[2], tn[3], tn[4]
            towns[f"{c}{d_code}"] = {"county": c, "d": d_code, "name": t_zh, "en": t_en}
            town_by_name[(c, t_zh)] = d_code
            for vid in v_ids or []:
                vn = tree[vid]
                v_code, v_zh, v_en = vn[1], vn[2], vn[3]
                villages[f"{c}{d_code}{v_code}"] = {
                    "county": c, "d": d_code, "v": v_code, "name": v_zh, "en": v_en,
                }
                vill_by_name[(c, d_code, v_zh)] = v_code

        dists = []
        for ov in cn.get("overrides") or []:
            if ov.get("conditions") == {"ancestors": ["qbd0"]}:
                for yid in ov["mutations"]["next"]:
                    yn = tree[yid]
                    if isinstance(yn, list):
                        shape = yn[0]
                        num, y_code = int(yn[1]), yn[2]
                        inh = yn[3] if shape == 4 else None
                        t_ids = yn[4] if shape == 4 else yn[3]
                    else:
                        num = int(yn["num"])
                        y_code = yn["serial"]["y"]
                        inh = yn.get("inherit")
                        t_ids = yn.get("next") or []
                    prefix, kind = INHERIT_TO_KIND[inh]
                    d_codes = [tree[t][1] for t in (t_ids or [])]
                    dists.append({
                        "num": num,
                        "y": y_code,
                        "prefix": prefix,
                        "kind": kind,
                        "towns": d_codes,
                    })
        council_districts[c] = sorted(dists, key=lambda x: x["num"])

    return {
        "counties": counties,
        "towns": towns,
        "villages": villages,
        "town_by_name": town_by_name,
        "vill_by_name": vill_by_name,
        "council_districts": council_districts,
    }


def _parse_xls_sheet(
    sheet: xlrd.sheet.Sheet,
    county: str,
    y_code: str,
    town_by_name: dict[tuple[str, str], str],
    vill_by_name: dict[tuple[str, str, str], str],
) -> tuple[list[dict], list[dict], dict]:
    """Parse one CEC 縣表 3-1 or 3-2 worksheet into (candidates, stations, totals)."""
    # Find summary column indices from row 1 headers (A..G)
    col_idx: dict[str, int] = {}
    for col in range(3, sheet.ncols):
        hdr = str(sheet.cell_value(1, col)).strip()
        if hdr:
            key = hdr.split("\n")[0].strip()
            if key in ("A", "B", "C", "D", "E", "F", "G"):
                col_idx[key] = col
    for k in ("A", "B", "C", "D", "E", "F", "G"):
        if k not in col_idx:
            raise ValueError(f"{county} [{sheet.name}]: missing summary column {k}")

    # Candidate headers from row 2: "號次\n姓名\n推薦政黨"
    cand_cols: list[int] = []
    candidates: list[dict] = []
    for col in range(3, col_idx["A"]):
        raw = str(sheet.cell_value(2, col)).strip()
        if not raw:
            continue
        parts = [p.strip() for p in raw.split("\n")]
        if len(parts) != 3:
            raise ValueError(f"{county} [{sheet.name}] col {col}: unexpected candidate header {raw!r}")
        cand_cols.append(col)
        candidates.append({
            "no": int(parts[0]),
            "name": parts[1].translate(XLS_PUA_MAP),
            "party": _norm_party(parts[2]),
        })

    # Station rows starting at row 5
    town_name: str | None = None
    raw_stations: list[dict] = []
    for r in range(5, sheet.nrows):
        a = str(sheet.cell_value(r, 0)).strip()
        b = str(sheet.cell_value(r, 1)).strip()
        s_no = str(sheet.cell_value(r, 2)).strip()
        if a and not b and not s_no:
            town_name = a
            continue
        if s_no:
            if not town_name:
                raise ValueError(f"{county} [{sheet.name}] row {r}: station before township header")
            votes = [_parse_int(sheet.cell_value(r, col)) for col in cand_cols]
            raw_stations.append({
                "town": town_name,
                "vill_str": b,
                "station_raw": s_no,
                "votes": votes,
                "valid": _parse_int(sheet.cell_value(r, col_idx["A"])),
                "invalid": _parse_int(sheet.cell_value(r, col_idx["B"])),
                "ballots": _parse_int(sheet.cell_value(r, col_idx["C"])),
                "unvoted": _parse_int(sheet.cell_value(r, col_idx["D"])),
                "issued": _parse_int(sheet.cell_value(r, col_idx["E"])),
                "remaining": _parse_int(sheet.cell_value(r, col_idx["F"])),
                "electorate": _parse_int(sheet.cell_value(r, col_idx["G"])),
            })
        elif b and not a and raw_stations:
            # Multi-village continuation row (e.g. Lienchiang)
            raw_stations[-1]["vill_str"] += b

    stations: list[dict] = []
    tot_votes = [0] * len(candidates)
    tot_fields = {k: 0 for k in ("valid", "invalid", "ballots", "unvoted", "issued", "remaining", "electorate")}

    for st in raw_stations:
        d_code = town_by_name.get((county, st["town"]))
        if not d_code:
            raise ValueError(f"{county} [{sheet.name}]: unmatched township {st['town']!r}")
        v_names = [x.strip().translate(XLS_PUA_MAP) for x in st["vill_str"].split("、") if x.strip()]
        v_codes: list[str] = []
        for vn in v_names:
            vn = VILLAGE_VARIANT_MAP.get((county, d_code, vn), vn)
            vc = vill_by_name.get((county, d_code, vn))
            if not vc:
                raise ValueError(f"{county} {st['town']}({d_code}) [{sheet.name}]: unmatched village {vn!r}")
            v_codes.append(vc)
        b_code = st["station_raw"].zfill(4)
        v_for_code = v_codes[0] if len(v_codes) == 1 else "000"
        area_code = f"{county}{y_code}{d_code}{v_for_code}{b_code}"

        for i, v in enumerate(st["votes"]):
            if v is not None:
                tot_votes[i] += v
        for k in tot_fields:
            if st[k] is not None:
                tot_fields[k] += st[k]

        stations.append({
            "code": area_code,
            "station": b_code,
            "d": d_code,
            "villages": v_codes,
            "votes": st["votes"],
            "valid": st["valid"],
            "invalid": st["invalid"],
            "ballots": st["ballots"],
            "electorate": st["electorate"],
        })

    for cand, v in zip(candidates, tot_votes):
        cand["votes"] = v

    return candidates, stations, tot_fields


class Cec2026(Source):
    info = SourceInfo(
        id="cec_2026",
        title="2026 Taiwan local elections: mayors and councilors by polling station (115 年地方公職人員選舉)",
        publisher="Central Election Commission (中央選舉委員會)",
        homepage="https://vote.cec.gov.tw/",
        license="Government Open Data License v1.0",
        description=(
            "Polling-station vote counts, electorate, turnout, official area codes, and elected flags "
            "for all 22 county magistrates / city mayors and 221 county / city council constituencies "
            "(including lowland and highland indigenous constituencies) in the 2026-11-28 Taiwan local elections."
        ),
        used_for=[
            "County mayor and council election results (election.json)",
            "Township hex lenses and village-level split-ticket voting",
        ],
    )

    def fetch(self, force: bool = False) -> None:
        self.download(ALL_ZIP_URL, ALL_ZIP_FILE, force=force, expect_binary=True)
        self.download(TREE_URL, TREE_FILE, force=force)

        tree = json.loads((self.raw_dir / TREE_FILE).read_text(encoding="utf-8"))
        geo = _parse_tree(tree)

        # Fetch 22 mayor result HTML pages + 221 council constituency result HTML pages
        for c in sorted(geo["counties"]):
            rel = f"html/TC/{c}000000000000.html"
            url = f"{HTML_BASE_URL}/TC/{c}000000000000.html"
            self.download(url, rel, force=force)
            for dist in geo["council_districts"][c]:
                pref, y = dist["prefix"], dist["y"]
                rel_d = f"html/{pref}/{c}{y}0000000000.html"
                url_d = f"{HTML_BASE_URL}/{pref}/{c}{y}0000000000.html"
                self.download(url_d, rel_d, force=force)

        # If any race's all.zip totals disagree with the live CEC HTML (e.g. post-election-night
        # correction on vote.cec.gov.tw not yet reflected in all.zip), locate and cache the
        # differing polling station HTML page(s) so process() can reconcile offline.
        self._fetch_discrepant_stations(geo, force=force)

    def _fetch_discrepant_stations(self, geo: dict, *, force: bool = False) -> None:
        with zipfile.ZipFile(self.raw_dir / ALL_ZIP_FILE) as zf:
            xls_entries = _index_xls_entries(zf)[0]
            for c in sorted(geo["counties"]):
                # Check mayor race
                wb = xlrd.open_workbook(file_contents=zf.read(xls_entries[(c, "3-1")]))
                xls_cands, stations, _ = _parse_xls_sheet(
                    wb.sheet_by_index(0), c, "00", geo["town_by_name"], geo["vill_by_name"],
                )
                html_res = _parse_html_result(
                    (self.raw_dir / f"html/TC/{c}000000000000.html").read_text(encoding="utf-8")
                )
                self._narrow_race_discrepancy(c, "TC", "00", xls_cands, html_res["candidates"], stations, force=force)

                # Check council races
                wb_c = xlrd.open_workbook(file_contents=zf.read(xls_entries[(c, "3-2")]))
                dist_meta = {d["num"]: d for d in geo["council_districts"][c]}
                for sh in wb_c.sheets():
                    m_num = DIST_NUM_RE.search(sh.name)
                    if not m_num:
                        continue
                    meta = dist_meta[int(m_num.group(1))]
                    y, pref = meta["y"], meta["prefix"]
                    xls_dc, d_st, _ = _parse_xls_sheet(sh, c, y, geo["town_by_name"], geo["vill_by_name"])
                    d_html = _parse_html_result(
                        (self.raw_dir / f"html/{pref}/{c}{y}0000000000.html").read_text(encoding="utf-8")
                    )
                    self._narrow_race_discrepancy(c, pref, y, xls_dc, d_html["candidates"], d_st, force=force)

    def _narrow_race_discrepancy(
        self,
        county: str,
        prefix: str,
        y_code: str,
        xls_cands: list[dict],
        html_cands: list[dict],
        stations: list[dict],
        *,
        force: bool = False,
    ) -> None:
        html_by_no = {h["no"]: h["votes"] for h in html_cands}
        diffs = [xc["votes"] - (html_by_no.get(xc["no"]) or 0) for xc in xls_cands]
        if not any(diffs):
            return
        print(f"    ! {county}-{prefix}-{y_code}: all.zip vs CEC web mismatch {diffs}; locating station(s)…")
        by_town: dict[str, list[dict]] = {}
        for st in stations:
            by_town.setdefault(st["d"], []).append(st)

        for d_code, t_stations in sorted(by_town.items()):
            t_rel = f"html/{prefix}/{county}{y_code}{d_code}0000000.html"
            self.download(f"{HTML_BASE_URL}/{prefix}/{county}{y_code}{d_code}0000000.html", t_rel, force=force)
            t_html = _parse_html_result((self.raw_dir / t_rel).read_text(encoding="utf-8"))
            t_html_by_no = {h["no"]: h["votes"] for h in t_html["candidates"]}
            t_xls = [sum((st["votes"][i] or 0) for st in t_stations) for i in range(len(xls_cands))]
            t_diffs = [t_xls[i] - (t_html_by_no.get(xc["no"]) or 0) for i, xc in enumerate(xls_cands)]
            if not any(t_diffs):
                continue
            # Prioritize stations that could account for an over-counted candidate, then fall back to all in town
            over_idxs = [i for i, dv in enumerate(t_diffs) if dv > 0]
            likely = [st for st in t_stations if any((st["votes"][i] or 0) >= t_diffs[i] for i in over_idxs)]
            rest = [st for st in t_stations if st not in likely]
            rem = list(t_diffs)
            for st in likely + rest:
                if not any(rem):
                    break
                b = st["station"]
                s_rel = f"html/{prefix}/{county}{y_code}{d_code}000{b}.html"
                self.download(f"{HTML_BASE_URL}/{prefix}/{county}{y_code}{d_code}000{b}.html", s_rel, force=force)
                s_html = _parse_html_result((self.raw_dir / s_rel).read_text(encoding="utf-8"))
                s_by_no = {h["no"]: h["votes"] for h in s_html["candidates"]}
                for i, xc in enumerate(xls_cands):
                    hv = s_by_no.get(xc["no"])
                    if hv is not None and st["votes"][i] != hv:
                        rem[i] -= (st["votes"][i] or 0) - hv

    def process(self) -> dict:
        tree = json.loads((self.raw_dir / TREE_FILE).read_text(encoding="utf-8"))
        geo = _parse_tree(tree)
        manifest = read_manifest(self.id)

        mayors: dict[str, dict] = {}
        councils: dict[str, dict] = {}
        mismatches: list[str] = []
        corrections: list[dict] = []

        with zipfile.ZipFile(self.raw_dir / ALL_ZIP_FILE) as zf:
            xls_entries, latest_entry_dt = _index_xls_entries(zf)

            for c in sorted(geo["counties"]):
                # --- Mayor (縣表 3-1 + TC HTML) ---
                m_info = xls_entries[(c, "3-1")]
                wb = xlrd.open_workbook(file_contents=zf.read(m_info))
                xls_cands, stations, totals = _parse_xls_sheet(
                    wb.sheet_by_index(0), c, "00", geo["town_by_name"], geo["vill_by_name"],
                )
                _apply_cached_station_corrections(
                    self.raw_dir, c, "TC", "00", xls_cands, stations, totals, corrections,
                )
                html_path = self.raw_dir / f"html/TC/{c}000000000000.html"
                html_res = _parse_html_result(html_path.read_text(encoding="utf-8"))
                merged_cands = _merge_candidates(
                    c, "TC", "00", xls_cands, html_res["candidates"], mismatches,
                )
                mayors[c] = {
                    "seats": html_res["seats"],
                    "candidates": merged_cands,
                    "totals": totals,
                    "stations": stations,
                }

                # --- Councilors (縣表 3-2 + T1/T2/T3 HTML) ---
                c_info = xls_entries[(c, "3-2")]
                wb_c = xlrd.open_workbook(file_contents=zf.read(c_info))
                dist_meta_by_num = {d["num"]: d for d in geo["council_districts"][c]}
                districts_out: dict[str, dict] = {}
                for sh in wb_c.sheets():
                    m_num = DIST_NUM_RE.search(sh.name)
                    if not m_num:
                        raise ValueError(f"{c}: unexpected council sheet name {sh.name!r}")
                    num = int(m_num.group(1))
                    meta = dist_meta_by_num[num]
                    y, pref, kind = meta["y"], meta["prefix"], meta["kind"]

                    xls_dcands, d_stations, d_totals = _parse_xls_sheet(
                        sh, c, y, geo["town_by_name"], geo["vill_by_name"],
                    )
                    _apply_cached_station_corrections(
                        self.raw_dir, c, pref, y, xls_dcands, d_stations, d_totals, corrections,
                    )
                    d_html_path = self.raw_dir / f"html/{pref}/{c}{y}0000000000.html"
                    d_html_res = _parse_html_result(d_html_path.read_text(encoding="utf-8"))
                    merged_dcands = _merge_candidates(
                        c, pref, y, xls_dcands, d_html_res["candidates"], mismatches,
                    )
                    districts_out[y] = {
                        "y": y,
                        "prefix": pref,
                        "kind": kind,
                        "name": sh.name,
                        "seats": d_html_res["seats"],
                        "women_quota": d_html_res["women_quota"],
                        "towns": meta["towns"],
                        "candidates": merged_dcands,
                        "totals": d_totals,
                        "stations": d_stations,
                    }
                councils[c] = {
                    "seats": sum(d["seats"] or 0 for d in districts_out.values()),
                    "districts": districts_out,
                }

        if mismatches:
            sample = "\n  ".join(mismatches[:10])
            raise ValueError(f"CEC HTML vs all.zip mismatches ({len(mismatches)}):\n  {sample}")

        latest_str = (
            f"{latest_entry_dt[0]:04d}-{latest_entry_dt[1]:02d}-{latest_entry_dt[2]:02d} "
            f"{latest_entry_dt[3]:02d}:{latest_entry_dt[4]:02d}:{latest_entry_dt[5]:02d}"
            if latest_entry_dt else None
        )
        retrieved = (manifest.get(ALL_ZIP_FILE) or {}).get("retrieved")
        n_mayor_stations = sum(len(m["stations"]) for m in mayors.values())
        n_council_dists = sum(len(x["districts"]) for x in councils.values())
        n_elected_mayors = sum(1 for m in mayors.values() for cand in m["candidates"] if cand["elected"])
        n_elected_councilors = sum(
            1 for x in councils.values() for d in x["districts"].values() for cand in d["candidates"] if cand["elected"]
        )
        print(
            f"    22 counties, {n_mayor_stations} polling stations, {n_council_dists} council districts; "
            f"elected: {n_elected_mayors} mayors, {n_elected_councilors} councilors; "
            f"CEC web corrections applied: {len(corrections)} (100% reconciled)"
        )

        return {
            "vintage": f"115 年地方公職人員選舉（2026-11-28；all.zip 最新表單 {latest_str}，以中選會網頁為基準校對）",
            "retrieved": retrieved,
            "zip_latest_entry": latest_str,
            "_files": [ALL_ZIP_FILE, TREE_FILE],
            "corrections": corrections,
            "areas": {
                "counties": geo["counties"],
                "towns": geo["towns"],
                "villages": geo["villages"],
            },
            "mayors": mayors,
            "councils": councils,
        }


def _index_xls_entries(zf: zipfile.ZipFile) -> tuple[dict[tuple[str, str], zipfile.ZipInfo], tuple | None]:
    xls_entries: dict[tuple[str, str], zipfile.ZipInfo] = {}
    latest_entry_dt = None
    for info in zf.infolist():
        if info.is_dir():
            continue
        name = _zip_entry_name(info)
        if "/計票/" not in name or not name.endswith(".xls"):
            continue
        parts = name.split("/")
        c = parts[2][:5]
        fname = parts[-1]
        if fname.startswith("縣表3-1-"):
            xls_entries[(c, "3-1")] = info
        elif fname.startswith("縣表3-2-"):
            xls_entries[(c, "3-2")] = info
        if latest_entry_dt is None or info.date_time > latest_entry_dt:
            latest_entry_dt = info.date_time
    return xls_entries, latest_entry_dt


def _apply_cached_station_corrections(
    raw_dir: Path,
    county: str,
    prefix: str,
    y_code: str,
    xls_cands: list[dict],
    stations: list[dict],
    totals: dict,
    corrections: list[dict],
) -> None:
    """Apply any cached CEC station HTML pages that supersede all.zip values."""
    pref_dir = raw_dir / "html" / prefix
    if not pref_dir.exists():
        return
    st_by_key = {(st["d"], st["station"]): st for st in stations}
    for p in sorted(pref_dir.glob(f"{county}{y_code}*.html")):
        stem = p.stem  # 17 digits: c(5) + y(2) + d(3) + v(3) + b(4)
        if len(stem) != 17:
            continue
        d_code, b_code = stem[7:10], stem[13:17]
        if b_code == "0000":
            continue
        st = st_by_key.get((d_code, b_code))
        if not st:
            continue
        s_html = _parse_html_result(p.read_text(encoding="utf-8"))
        s_by_no = {h["no"]: h["votes"] for h in s_html["candidates"]}
        changes = []
        for i, xc in enumerate(xls_cands):
            hv = s_by_no.get(xc["no"])
            if hv is not None and st["votes"][i] != hv:
                old_v = st["votes"][i] or 0
                st["votes"][i] = hv
                xc["votes"] += hv - old_v
                changes.append({"no": xc["no"], "name": xc["name"], "xls": old_v, "cec_web": hv})
        if changes:
            new_valid = sum(v or 0 for v in st["votes"])
            if st["valid"] is not None and new_valid != st["valid"]:
                totals["valid"] += new_valid - st["valid"]
                st["valid"] = new_valid
            corrections.append({
                "race": f"{county}-{prefix}-{y_code}",
                "station_code": st["code"],
                "d": d_code,
                "station": b_code,
                "source_html": f"html/{prefix}/{p.name}",
                "changes": changes,
            })


def _merge_candidates(
    county: str,
    prefix: str,
    y_code: str,
    xls_cands: list[dict],
    html_cands: list[dict],
    mismatches: list[str],
) -> list[dict]:
    """Cross-check xls candidates against HTML result page and attach sex + elected flag."""
    by_no = {c["no"]: c for c in html_cands}
    if len(xls_cands) != len(html_cands):
        mismatches.append(f"{county}-{prefix}-{y_code}: count xls={len(xls_cands)} html={len(html_cands)}")
    out = []
    for xc in xls_cands:
        no = xc["no"]
        hc = by_no.get(no)
        if not hc:
            mismatches.append(f"{county}-{prefix}-{y_code} #{no}: missing in HTML")
            continue
        if xc["votes"] != hc["votes"]:
            mismatches.append(
                f"{county}-{prefix}-{y_code} #{no} {xc['name']}: votes xls={xc['votes']} html={hc['votes']}"
            )
        if xc["party"] != hc["party"]:
            mismatches.append(
                f"{county}-{prefix}-{y_code} #{no} {xc['name']}: party xls={xc['party']!r} html={hc['party']!r}"
            )
        # Prefer HTML's official Unicode name (avoids any PUA artifacts in .xls)
        out.append({
            "id": f"{county}-{prefix}-{y_code}-{no}",
            "no": no,
            "name": hc["name"],
            "sex": hc["sex"],
            "party": hc["party"],
            "votes": xc["votes"],
            "elected": hc["elected"],
        })
    return out
