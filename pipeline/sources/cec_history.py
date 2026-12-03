"""Historical Taiwan local elections (2014, 2018, 2022) from the Central Election Commission (CEC).

Downloads the official CEC election database archive ``votedata.zip`` from
https://data.cec.gov.tw/選舉資料庫/votedata.zip (Government Open Data License v1.0)
and normalizes 2014 (103年), 2018 (107年), and 2022 (111年) County Magistrates / City Mayors
and County / City Councilors (T1 general, T2 lowland indigenous, T3 highland indigenous)
into the exact per-year schema used by ``cec_2026.py``.
"""

from __future__ import annotations

import csv
import io
import urllib.parse
import zipfile
from collections import defaultdict

from ..core.fetch import read_manifest
from ..core.source import Source, SourceInfo

VOTEDATA_URL = "https://data.cec.gov.tw/" + urllib.parse.quote("選舉資料庫/votedata.zip")
VOTEDATA_FILE = "votedata.zip"

YEARS = (2014, 2018, 2022)

YEAR_META = {
    2014: {
        "roc": 103,
        "date": "2014-11-29",
        "vintage": "103 年地方公職人員選舉（2014-11-29；中選會選舉資料庫 votedata.zip）",
        "base": "votedata/votedata/voteData/2014-103年地方公職人員選舉",
        "mayors": ["直轄市市長", "縣市市長"],
        "councils": [
            ("直轄市區域議員", "T1", "general"),
            ("縣市區域議員", "T1", "general"),
            ("直轄市平原議員", "T2", "lowland_indigenous"),
            ("縣市平原議員", "T2", "lowland_indigenous"),
            ("直轄市山原議員", "T3", "highland_indigenous"),
            ("縣市山原議員", "T3", "highland_indigenous"),
        ],
    },
    2018: {
        "roc": 107,
        "date": "2018-11-24",
        "vintage": "107 年地方公職人員選舉（2018-11-24；中選會選舉資料庫 votedata.zip）",
        "base": "votedata/votedata/voteData/2018-107年地方公職人員選舉",
        "mayors": ["直轄市市長", "縣市市長"],
        "councils": [
            ("直轄市區域議員", "T1", "general"),
            ("縣市區域議員", "T1", "general"),
            ("直轄市平原議員", "T2", "lowland_indigenous"),
            ("縣市平原議員", "T2", "lowland_indigenous"),
            ("直轄市山原議員", "T3", "highland_indigenous"),
            ("縣市山原議員", "T3", "highland_indigenous"),
        ],
    },
    2022: {
        "roc": 111,
        "date": "2022-11-26",
        "vintage": "111 年地方公職人員選舉（2022-11-26；中選會選舉資料庫 votedata.zip）",
        "base": "votedata/votedata/voteData/2022-111年地方公職人員選舉",
        "mayors": ["C1/prv", "C1/city"],
        "councils": [
            ("T1/prv", "T1", "general"),
            ("T1/city", "T1", "general"),
            ("T2/prv", "T2", "lowland_indigenous"),
            ("T2/city", "T2", "lowland_indigenous"),
            ("T3/prv", "T3", "highland_indigenous"),
            ("T3/city", "T3", "highland_indigenous"),
        ],
    },
}


def _clean(val: str) -> str:
    s = (val or "").strip()
    if s.startswith("'"):
        s = s[1:]
    return s.strip()


def _int(val: str) -> int | None:
    s = _clean(val).replace(",", "")
    if not s:
        return None
    return int(round(float(s)))


def _norm_party(raw: str) -> str:
    s = _clean(raw)
    if s in ("", "無", "無黨籍及未經政黨推薦"):
        return "無黨籍"
    return s


def _zip_entry_name(info: zipfile.ZipInfo) -> str:
    if info.flag_bits & 0x800:
        return info.filename
    try:
        raw = info.filename.encode("cp437")
    except UnicodeEncodeError:
        return info.filename
    try:
        return raw.decode("utf-8")
    except UnicodeDecodeError:
        return raw.decode("cp950", errors="replace")


def _read_csv(zf: zipfile.ZipFile, name_map: dict[str, zipfile.ZipInfo], path: str) -> list[list[str]]:
    info = name_map.get(path)
    if info is None:
        raise FileNotFoundError(f"Missing {path!r} inside {VOTEDATA_FILE}")
    raw = zf.read(info).decode("utf-8-sig", errors="replace")
    return [row for row in csv.reader(io.StringIO(raw)) if row]


def _is_station_tbox(raw_tbox: str) -> str | None:
    s = _clean(raw_tbox)
    if not s or not s.isdigit():
        return None
    n = int(s)
    if n <= 0:
        return None
    return str(n).zfill(4)


def _norm_village(raw_li: str) -> list[str]:
    """Convert 4-char CEC village code to 3-digit village code list.

    Multi-village station markers (e.g. '0A01', '0000', non-numeric) return []
    so downstream builders treat them as multi-village stations without splitting votes.
    """
    s = _clean(raw_li)
    if not s or s == "0000" or not s.isdigit():
        return []
    if len(s) == 4 and s[0] == "0":
        return [s[1:]]
    return [s[-3:].zfill(3)]


def _parse_race_group(
    zf: zipfile.ZipFile,
    name_map: dict[str, zipfile.ZipInfo],
    folder: str,
    prefix: str,
    kind: str,
    is_mayor: bool,
    areas_counties: dict[str, str],
    areas_towns: dict[str, dict],
    areas_villages: dict[str, dict],
) -> dict[tuple[str, str], dict]:
    """Parse one CEC race folder (elbase, elpaty, elcand, elprof, elctks).

    Returns {(county5, y2): race_dict}.
    """
    # 1. Parties
    parties: dict[str, str] = {}
    for row in _read_csv(zf, name_map, f"{folder}/elpaty.csv"):
        if len(row) >= 2:
            parties[_clean(row[0])] = _norm_party(row[1])

    # 2. Administrative names (counties, towns, villages)
    dist_names: dict[tuple[str, str], str] = {}
    for row in _read_csv(zf, name_map, f"{folder}/elbase.csv"):
        if len(row) < 6:
            continue
        prv, city, area, dept, li, name = (_clean(x) for x in row[:6])
        c = prv + city
        if c == "00000":
            continue
        if dept == "000" and li == "0000":
            if area == "00":
                areas_counties.setdefault(c, name)
            else:
                dist_names[(c, area.zfill(2))] = name
        elif dept != "000" and li == "0000":
            areas_towns.setdefault(f"{c}{dept}", {"c": c, "d": dept, "name": name})
        elif dept != "000" and li != "0000" and li.isdigit():
            v3 = li[1:] if len(li) == 4 and li[0] == "0" else li[-3:].zfill(3)
            areas_villages.setdefault(f"{c}{dept}{v3}", {"c": c, "d": dept, "v": v3, "name": name})

    # 3. Candidates grouped by (c, y)
    cands_by_race: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for row in _read_csv(zf, name_map, f"{folder}/elcand.csv"):
        if len(row) < 15:
            continue
        prv, city, area = _clean(row[0]), _clean(row[1]), _clean(row[2])
        c = prv + city
        if c == "00000":
            continue
        y = "00" if is_mayor else area.zfill(2)
        no = _int(row[5])
        if no is None:
            continue
        pcode = _clean(row[7])
        sex_code = _clean(row[8])
        sex = "男" if sex_code == "1" else "女" if sex_code == "2" else ""
        elected = _clean(row[14]) == "*"
        cands_by_race[(c, y)].append({
            "id": f"{c}-{prefix}-{y}-{no}",
            "no": no,
            "name": _clean(row[6]),
            "sex": sex,
            "party": parties.get(pcode, "無黨籍"),
            "votes": 0,
            "elected": elected,
        })

    for key in cands_by_race:
        cands_by_race[key].sort(key=lambda x: x["no"])

    # 4. Polling-station profiles (elprof.csv)
    prof_by_st: dict[tuple[str, str, str, str, str], dict] = {}
    for row in _read_csv(zf, name_map, f"{folder}/elprof.csv"):
        if len(row) < 10:
            continue
        prv, city, area, dept, li = (_clean(x) for x in row[:5])
        tbox = _is_station_tbox(row[5])
        if tbox is None or dept == "000":
            continue
        c = prv + city
        if c == "00000":
            continue
        y = "00" if is_mayor else area.zfill(2)
        prof_by_st[(c, y, dept, li, tbox)] = {
            "valid": _int(row[6]),
            "invalid": _int(row[7]),
            "ballots": _int(row[8]),
            "electorate": _int(row[9]),
        }

    # 5. Polling-station candidate votes (elctks.csv)
    votes_by_st: dict[tuple[str, str, str, str, str], dict[int, int]] = defaultdict(dict)
    for row in _read_csv(zf, name_map, f"{folder}/elctks.csv"):
        if len(row) < 8:
            continue
        prv, city, area, dept, li = (_clean(x) for x in row[:5])
        tbox = _is_station_tbox(row[5])
        if tbox is None or dept == "000":
            continue
        c = prv + city
        if c == "00000":
            continue
        y = "00" if is_mayor else area.zfill(2)
        no = _int(row[6])
        v = _int(row[7])
        if no is not None and v is not None:
            votes_by_st[(c, y, dept, li, tbox)][no] = v

    # Assemble races
    stations_by_race: dict[tuple[str, str], list[dict]] = defaultdict(list)
    towns_by_race: dict[tuple[str, str], set[str]] = defaultdict(set)
    totals_by_race: dict[tuple[str, str], dict] = defaultdict(
        lambda: {"valid": 0, "invalid": 0, "ballots": 0, "electorate": 0}
    )

    all_st_keys = sorted(set(prof_by_st.keys()) | set(votes_by_st.keys()))
    for st_key in all_st_keys:
        c, y, dept, li, tbox = st_key
        cands = cands_by_race.get((c, y))
        if not cands:
            continue
        prof = prof_by_st.get(st_key, {})
        vmap = votes_by_st.get(st_key, {})
        v_list = [vmap.get(cand["no"]) for cand in cands]
        for cand, vv in zip(cands, v_list):
            if vv is not None:
                cand["votes"] += vv

        v_codes = _norm_village(li)
        v_for_code = v_codes[0] if len(v_codes) == 1 else "000"
        valid = prof.get("valid")
        invalid = prof.get("invalid")
        ballots = prof.get("ballots")
        electorate = prof.get("electorate")
        tots = totals_by_race[(c, y)]
        if valid is not None:
            tots["valid"] += valid
        if invalid is not None:
            tots["invalid"] += invalid
        if ballots is not None:
            tots["ballots"] += ballots
        if electorate is not None:
            tots["electorate"] += electorate

        towns_by_race[(c, y)].add(dept)
        stations_by_race[(c, y)].append({
            "code": f"{c}{y}{dept}{v_for_code}{tbox}",
            "station": tbox,
            "d": dept,
            "villages": v_codes,
            "votes": v_list,
            "valid": valid,
            "invalid": invalid,
            "ballots": ballots,
            "electorate": electorate,
        })

    out: dict[tuple[str, str], dict] = {}
    for (c, y), cands in sorted(cands_by_race.items()):
        seats = sum(1 for cand in cands if cand["elected"])
        out[(c, y)] = {
            "y": y,
            "prefix": prefix,
            "kind": kind,
            "name": dist_names.get((c, y), f"第{int(y)}選舉區" if y != "00" else ""),
            "seats": seats,
            "women_quota": None,
            "towns": sorted(towns_by_race.get((c, y), set())),
            "candidates": cands,
            "totals": totals_by_race[(c, y)],
            "stations": stations_by_race.get((c, y), []),
        }
    return out


CHIAYI_2022_FOLDER = "votedata/votedata/2022年_嘉義市長重行選舉"


def _parse_2022_chiayi_mayor(
    zf: zipfile.ZipFile,
    name_map: dict[str, zipfile.ZipInfo],
    areas_towns: dict[str, dict],
    areas_villages: dict[str, dict],
) -> dict:
    """Parse 2022-12-18 Chiayi City (10020) rescheduled mayoral election from votedata.zip."""
    c = "10020"
    town_by_name = {v["name"]: v["d"] for v in areas_towns.values() if v["c"] == c}
    vill_by_name = {(v["d"], v["name"]): v["v"] for v in areas_villages.values() if v["c"] == c}

    cands: list[dict] = []
    cand_rows = _read_csv(zf, name_map, f"{CHIAYI_2022_FOLDER}/cand.csv")
    for row in cand_rows[1:]:
        if len(row) < 3:
            continue
        no = _int(row[0])
        if no is None:
            continue
        cands.append({
            "id": f"{c}-TC-00-{no}",
            "no": no,
            "name": _clean(row[1]),
            "sex": "",
            "party": _norm_party(row[2]),
            "votes": 0,
            "elected": False,
        })
    cands.sort(key=lambda x: x["no"])
    n_cands = len(cands)

    stations: list[dict] = []
    totals = {"valid": 0, "invalid": 0, "ballots": 0, "electorate": 0}
    prof_rows = _read_csv(zf, name_map, f"{CHIAYI_2022_FOLDER}/prof.csv")
    for row in prof_rows[1:]:
        if len(row) < 3 + n_cands + 7:
            continue
        town_name = _clean(row[0])
        vill_name = _clean(row[1])
        tbox = _is_station_tbox(row[2])
        if not town_name or not vill_name or tbox is None:
            continue
        d = town_by_name.get(town_name)
        if not d:
            raise ValueError(f"2022 Chiayi mayor: unmatched town {town_name!r}")
        v3 = vill_by_name.get((d, vill_name))
        v_codes = [v3] if v3 else []
        v_for_code = v3 or "000"

        v_list = [_int(row[3 + i]) for i in range(n_cands)]
        for cand, vv in zip(cands, v_list):
            if vv is not None:
                cand["votes"] += vv

        base_idx = 3 + n_cands
        valid = _int(row[base_idx])
        invalid = _int(row[base_idx + 1])
        ballots = _int(row[base_idx + 2])
        electorate = _int(row[base_idx + 6])
        if valid is not None:
            totals["valid"] += valid
        if invalid is not None:
            totals["invalid"] += invalid
        if ballots is not None:
            totals["ballots"] += ballots
        if electorate is not None:
            totals["electorate"] += electorate

        stations.append({
            "code": f"{c}00{d}{v_for_code}{tbox}",
            "station": tbox,
            "d": d,
            "villages": v_codes,
            "votes": v_list,
            "valid": valid,
            "invalid": invalid,
            "ballots": ballots,
            "electorate": electorate,
        })

    if cands:
        top = max(cands, key=lambda x: x["votes"])
        top["elected"] = True

    return {
        "seats": 1,
        "candidates": cands,
        "totals": totals,
        "stations": stations,
    }


class CecHistory(Source):
    info = SourceInfo(
        id="cec_history",
        title="歷屆地方公職人員選舉資料庫（2014、2018、2022 年縣市長與縣市議員）",
        publisher="中央選舉委員會",
        homepage="https://db.cec.gov.tw/",
        license="政府資料開放授權條款－第 1 版",
        description=(
            "中選會選舉資料庫官方歸檔（votedata.zip），涵蓋 2014（103 年）、2018（107 年）、"
            "2022（111 年）三屆九合一地方公職人員選舉，全國 22 縣市長與所有縣市議員選區"
            "（含平地與山地原住民選區）之投開票所層級得票數、推薦政黨、當選註記、選舉人數與投票數。"
        ),
        used_for=[
            "2014、2018、2022 歷屆選舉結果（elections/{year}.json）",
            "歷屆六角格濾鏡、村里分票與跨屆板塊消長（Swing）分析",
        ],
    )

    def fetch(self, force: bool = False) -> None:
        self.download(VOTEDATA_URL, VOTEDATA_FILE, force=force)

    def process(self) -> dict:
        zip_path = self.raw_dir / VOTEDATA_FILE
        manifest = read_manifest(self.id)
        retrieved = (manifest.get(VOTEDATA_FILE) or {}).get("retrieved")

        years_out: dict[str, dict] = {}
        with zipfile.ZipFile(zip_path) as zf:
            name_map = {_zip_entry_name(info): info for info in zf.infolist() if not info.is_dir()}

            for year in YEARS:
                meta = YEAR_META[year]
                base = meta["base"]
                areas_counties: dict[str, str] = {}
                areas_towns: dict[str, dict] = {}
                areas_villages: dict[str, dict] = {}

                mayors: dict[str, dict] = {}
                for sub in meta["mayors"]:
                    races = _parse_race_group(
                        zf, name_map, f"{base}/{sub}", "TC", "mayor", True,
                        areas_counties, areas_towns, areas_villages,
                    )
                    for (c, _y), r in races.items():
                        mayors[c] = {
                            "seats": r["seats"],
                            "candidates": r["candidates"],
                            "totals": r["totals"],
                            "stations": r["stations"],
                        }

                councils_raw: dict[str, dict[str, dict]] = defaultdict(dict)
                for sub, pref, kind in meta["councils"]:
                    races = _parse_race_group(
                        zf, name_map, f"{base}/{sub}", pref, kind, False,
                        areas_counties, areas_towns, areas_villages,
                    )
                    for (c, y), r in races.items():
                        councils_raw[c][y] = r

                # 2022 Chiayi City (10020) mayoral election was rescheduled to 2022-12-18
                if year == 2022 and "10020" not in mayors:
                    mayors["10020"] = _parse_2022_chiayi_mayor(
                        zf, name_map, areas_towns, areas_villages,
                    )

                councils: dict[str, dict] = {}
                for c in sorted(set(mayors.keys()) | set(councils_raw.keys())):
                    dists = councils_raw.get(c, {})
                    councils[c] = {
                        "seats": sum(d["seats"] or 0 for d in dists.values()),
                        "districts": dict(sorted(dists.items())),
                    }

                n_st = sum(len(m["stations"]) for m in mayors.values())
                n_dists = sum(len(x["districts"]) for x in councils.values())
                n_em = sum(1 for m in mayors.values() for cand in m["candidates"] if cand["elected"])
                n_ec = sum(
                    1 for x in councils.values() for d in x["districts"].values()
                    for cand in d["candidates"] if cand["elected"]
                )
                print(
                    f"    {year}: {len(mayors)} counties, {n_st} stations, {n_dists} council districts; "
                    f"elected: {n_em} mayors, {n_ec} councilors"
                )
                years_out[str(year)] = {
                    "year": year,
                    "date": meta["date"],
                    "vintage": meta["vintage"],
                    "areas": {
                        "counties": areas_counties,
                        "towns": areas_towns,
                        "villages": areas_villages,
                    },
                    "mayors": mayors,
                    "councils": councils,
                }

        return {
            "vintage": "103、107、111 年地方公職人員選舉（2014／2018／2022；中選會選舉資料庫 votedata.zip）",
            "retrieved": retrieved,
            "_files": [VOTEDATA_FILE],
            "years": years_out,
        }
