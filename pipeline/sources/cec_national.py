"""National Taiwan elections (2016, 2020, 2024): President, PR Party-List, and 73 Regional Legislators.

Reads the official Central Election Commission (CEC) archive ``votedata.zip`` already cached
by ``cec_history`` (https://data.cec.gov.tw/選舉資料庫/votedata.zip, Government Open Data License v1.0)
and normalizes 2016 (第 14 任總統 / 第 9 屆立委), 2020 (第 15 任總統 / 第 10 屆立委), and
2024 (第 16 任總統 / 第 11 屆立委) at the polling-station level.
"""

from __future__ import annotations

import zipfile
from collections import defaultdict
from pathlib import Path

from ..core.fetch import read_manifest
from ..core.paths import RAW
from ..core.source import Source, SourceInfo
from .cec_history import (
    VOTEDATA_FILE,
    VOTEDATA_URL,
    _clean,
    _int,
    _is_station_tbox,
    _norm_party,
    _norm_village,
    _parse_race_group,
    _read_csv,
    _zip_entry_name,
)

YEARS = (2016, 2020, 2024)

YEAR_META = {
    2016: {
        "date": "2016-01-16",
        "vintage": "第 14 任總統副總統及第 9 屆立法委員選舉（2016-01-16；中選會選舉資料庫 votedata.zip）",
        "base": "votedata/votedata/voteData/2016總統立委",
        "pres_suffix": "_P1",
        "pr_suffix": "_T4",
        "leg_suffix": "_T1",
    },
    2020: {
        "date": "2020-01-11",
        "vintage": "第 15 任總統副總統及第 10 屆立法委員選舉（2020-01-11；中選會選舉資料庫 votedata.zip）",
        "base": "votedata/votedata/voteData/2020總統立委",
        "pres_suffix": "",
        "pr_suffix": "",
        "leg_suffix": "",
    },
    2024: {
        "date": "2024-01-13",
        "vintage": "第 16 任總統副總統及第 11 屆立法委員選舉（2024-01-13；中選會選舉資料庫 votedata.zip）",
        "base": "votedata/votedata/voteData/2024總統立委",
        "pres_suffix": "",
        "pr_suffix": "",
        "leg_suffix": "",
    },
}


def _parse_national_single(
    zf: zipfile.ZipFile,
    name_map: dict[str, zipfile.ZipInfo],
    folder: str,
    suffix: str,
    prefix: str,
    *,
    is_pres: bool,
    areas_counties: dict[str, str],
    areas_towns: dict[str, dict],
    areas_villages: dict[str, dict],
) -> tuple[list[dict], dict[str, dict], dict[str, int]]:
    """Parse nationwide Presidential or PR Party-List election folder.

    Returns:
      - national_candidates: list of ticket dicts with nationwide vote totals
      - by_county: {county5: {seats, candidates, totals, stations}}
      - pr_seats_by_party_name: {party_name: seats} (non-empty for PR)
    """
    parties: dict[str, str] = {}
    for row in _read_csv(zf, name_map, f"{folder}/elpaty.csv"):
        if len(row) >= 2:
            parties[_clean(row[0])] = _norm_party(row[1])

    for row in _read_csv(zf, name_map, f"{folder}/elbase{suffix}.csv"):
        if len(row) < 6:
            continue
        prv, city, area, dept, li, name = (_clean(x) for x in row[:6])
        c = prv + city
        if c == "00000":
            continue
        if dept == "000" and li == "0000" and area == "00":
            areas_counties.setdefault(c, name)
        elif dept != "000" and li == "0000":
            areas_towns.setdefault(f"{c}{dept}", {"c": c, "d": dept, "name": name})
        elif dept != "000" and li != "0000" and li.isdigit():
            v3 = li[1:] if len(li) == 4 and li[0] == "0" else li[-3:].zfill(3)
            areas_villages.setdefault(f"{c}{dept}{v3}", {"c": c, "d": dept, "v": v3, "name": name})

    # Candidates (skip vice-president rows where col[15] == "Y")
    vices: dict[int, str] = {}
    base_cands: list[dict] = []
    for row in _read_csv(zf, name_map, f"{folder}/elcand{suffix}.csv"):
        if len(row) < 15:
            continue
        no = _int(row[5])
        if no is None:
            continue
        is_vice = len(row) >= 16 and _clean(row[15]).upper() == "Y"
        if is_pres and is_vice:
            vices[no] = _clean(row[6])
            continue
        pcode = _clean(row[7])
        pname = parties.get(pcode, _norm_party(row[6]) if not is_pres else "無黨籍")
        sex_code = _clean(row[8])
        sex = "男" if sex_code == "1" else "女" if sex_code == "2" else ""
        elected = _clean(row[14]) == "*"
        base_cands.append({
            "id": f"00000-{prefix}-00-{no}",
            "no": no,
            "name": _clean(row[6]),
            "vice": "",
            "sex": sex,
            "party": pname,
            "votes": 0,
            "elected": elected,
        })
    base_cands.sort(key=lambda x: x["no"])
    if is_pres:
        for cand in base_cands:
            if cand["no"] in vices:
                cand["vice"] = vices[cand["no"]]

    # Official PR 34-seat allocation from elretks*.csv
    pr_seats_by_party: dict[str, int] = {}
    if not is_pres:
        retks_path = f"{folder}/elretks{suffix}.csv"
        if retks_path in name_map:
            for row in _read_csv(zf, name_map, retks_path):
                if len(row) >= 5:
                    pcode = _clean(row[0])
                    seats = _int(row[4]) or 0
                    pname = parties.get(pcode)
                    if pname and seats > 0:
                        pr_seats_by_party[pname] = seats

    # Polling-station profiles
    prof_by_st: dict[tuple[str, str, str, str], dict] = {}
    for row in _read_csv(zf, name_map, f"{folder}/elprof{suffix}.csv"):
        if len(row) < 10:
            continue
        prv, city, _area, dept, li = (_clean(x) for x in row[:5])
        tbox = _is_station_tbox(row[5])
        if tbox is None or dept == "000":
            continue
        c = prv + city
        if c == "00000":
            continue
        prof_by_st[(c, dept, li, tbox)] = {
            "valid": _int(row[6]),
            "invalid": _int(row[7]),
            "ballots": _int(row[8]),
            "electorate": _int(row[9]),
        }

    # Polling-station votes
    votes_by_st: dict[tuple[str, str, str, str], dict[int, int]] = defaultdict(dict)
    for row in _read_csv(zf, name_map, f"{folder}/elctks{suffix}.csv"):
        if len(row) < 8:
            continue
        prv, city, _area, dept, li = (_clean(x) for x in row[:5])
        tbox = _is_station_tbox(row[5])
        if tbox is None or dept == "000":
            continue
        c = prv + city
        if c == "00000":
            continue
        no = _int(row[6])
        v = _int(row[7])
        if no is not None and v is not None:
            votes_by_st[(c, dept, li, tbox)][no] = v

    by_county_stations: dict[str, list[dict]] = defaultdict(list)
    by_county_totals: dict[str, dict] = defaultdict(
        lambda: {"valid": 0, "invalid": 0, "ballots": 0, "electorate": 0}
    )
    by_county_votes: dict[str, list[int]] = defaultdict(lambda: [0] * len(base_cands))

    for st_key in sorted(set(prof_by_st.keys()) | set(votes_by_st.keys())):
        c, dept, li, tbox = st_key
        prof = prof_by_st.get(st_key, {})
        vmap = votes_by_st.get(st_key, {})
        v_list = [vmap.get(cand["no"]) for cand in base_cands]
        cv = by_county_votes[c]
        for i, (cand, vv) in enumerate(zip(base_cands, v_list)):
            if vv is not None:
                cand["votes"] += vv
                cv[i] += vv

        v_codes = _norm_village(li)
        v_for_code = v_codes[0] if len(v_codes) == 1 else "000"
        valid = prof.get("valid")
        invalid = prof.get("invalid")
        ballots = prof.get("ballots")
        electorate = prof.get("electorate")
        tots = by_county_totals[c]
        if valid is not None:
            tots["valid"] += valid
        if invalid is not None:
            tots["invalid"] += invalid
        if ballots is not None:
            tots["ballots"] += ballots
        if electorate is not None:
            tots["electorate"] += electorate

        by_county_stations[c].append({
            "code": f"{c}00{dept}{v_for_code}{tbox}",
            "station": tbox,
            "d": dept,
            "villages": v_codes,
            "votes": v_list,
            "valid": valid,
            "invalid": invalid,
            "ballots": ballots,
            "electorate": electorate,
        })

    by_county: dict[str, dict] = {}
    for c in sorted(by_county_stations.keys()):
        cv = by_county_votes[c]
        max_v = max(cv) if cv else -1
        cands_c = []
        for i, cand in enumerate(base_cands):
            rec = dict(cand)
            rec["votes"] = cv[i]
            # County-level top ticket marked as elected for county border coloring
            rec["elected"] = (cv[i] == max_v and max_v > 0) if is_pres else False
            cands_c.append(rec)
        by_county[c] = {
            "seats": 1 if is_pres else 0,
            "candidates": cands_c,
            "totals": by_county_totals[c],
            "stations": by_county_stations[c],
        }

    return base_cands, by_county, pr_seats_by_party


def _parse_regional_legislators(
    zf: zipfile.ZipFile,
    name_map: dict[str, zipfile.ZipInfo],
    folder: str,
    suffix: str,
    areas_counties: dict[str, str],
    areas_towns: dict[str, dict],
    areas_villages: dict[str, dict],
) -> dict[str, dict]:
    """Parse 73 Regional Legislator districts into the exact councils[county] schema."""
    if not suffix:
        races = _parse_race_group(
            zf, name_map, folder, "L1", "general", False,
            areas_counties, areas_towns, areas_villages,
        )
    else:
        # 2016 uses _T1 suffixes; temporarily alias keys inside a shallow view of name_map
        aliased = dict(name_map)
        for base_name in ("elbase", "elcand", "elctks", "elprof"):
            src_key = f"{folder}/{base_name}{suffix}.csv"
            if src_key in name_map:
                aliased[f"{folder}/{base_name}.csv"] = name_map[src_key]
        races = _parse_race_group(
            zf, aliased, folder, "L1", "general", False,
            areas_counties, areas_towns, areas_villages,
        )

    councils_raw: dict[str, dict[str, dict]] = defaultdict(dict)
    for (c, y), r in races.items():
        councils_raw[c][y] = r

    out: dict[str, dict] = {}
    for c in sorted(councils_raw.keys()):
        dists = councils_raw[c]
        out[c] = {
            "seats": sum(d["seats"] or 0 for d in dists.values()),
            "districts": dict(sorted(dists.items())),
        }
    return out


class CecNational(Source):
    info = SourceInfo(
        id="cec_national",
        title="歷屆總統副總統與立法委員選舉資料庫（2016、2020、2024 年）",
        publisher="中央選舉委員會",
        homepage="https://db.cec.gov.tw/",
        license="政府資料開放授權條款－第 1 版",
        description=(
            "取自中選會選舉資料庫官方歸檔（votedata.zip），涵蓋 2016（第 14 任／第 9 屆）、"
            "2020（第 15 任／第 10 屆）、2024（第 16 任／第 11 屆）三屆總統副總統、"
            "全國不分區政黨票（含 34 席分配）與 73 個區域立法委員選舉區之投開票所層級完整計票資料。"
        ),
        used_for=[
            "2016、2020、2024 總統、政黨票與區域立委結果（elections/{year}.json）",
            "同日分裂投票（總統 vs 政黨票／區域立委）與跨類型對照（地方 vs 中央）",
        ],
    )

    def _zip_path(self) -> Path:
        # Reuse the official votedata.zip already cached by cec_history when present
        shared = RAW / "cec_history" / VOTEDATA_FILE
        if shared.exists():
            return shared
        return self.raw_dir / VOTEDATA_FILE

    def fetch(self, force: bool = False) -> None:
        if not force and (RAW / "cec_history" / VOTEDATA_FILE).exists():
            return
        self.download(VOTEDATA_URL, VOTEDATA_FILE, force=force)

    def process(self) -> dict:
        zip_path = self._zip_path()
        manifest = read_manifest("cec_history") or read_manifest(self.id)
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

                pres_nat, pres_by_county, _ = _parse_national_single(
                    zf, name_map, f"{base}/總統", meta["pres_suffix"], "P1",
                    is_pres=True,
                    areas_counties=areas_counties, areas_towns=areas_towns, areas_villages=areas_villages,
                )
                pr_nat, pr_by_county, pr_seats = _parse_national_single(
                    zf, name_map, f"{base}/不分區政黨", meta["pr_suffix"], "T4",
                    is_pres=False,
                    areas_counties=areas_counties, areas_towns=areas_towns, areas_villages=areas_villages,
                )
                leg_by_county = _parse_regional_legislators(
                    zf, name_map, f"{base}/區域立委", meta["leg_suffix"],
                    areas_counties, areas_towns, areas_villages,
                )

                n_st = sum(len(m["stations"]) for m in pres_by_county.values())
                n_dists = sum(len(x["districts"]) for x in leg_by_county.values())
                n_leg_seats = sum(x["seats"] for x in leg_by_county.values())
                n_pr_seats = sum(pr_seats.values())
                top_pres = max(pres_nat, key=lambda c: c["votes"])
                print(
                    f"    {year}: {len(pres_by_county)} counties, {n_st} stations, "
                    f"pres winner={top_pres['name']}({top_pres['votes']:,}), "
                    f"{n_dists} regional leg districts ({n_leg_seats} seats), PR={n_pr_seats} seats"
                )
                years_out[str(year)] = {
                    "year": year,
                    "kind": "national",
                    "date": meta["date"],
                    "vintage": meta["vintage"],
                    "areas": {
                        "counties": areas_counties,
                        "towns": areas_towns,
                        "villages": areas_villages,
                    },
                    "national_president": pres_nat,
                    "mayors": pres_by_county,
                    "councils": leg_by_county,
                    "national_pr": pr_nat,
                    "pr_seats": pr_seats,
                    "pr": pr_by_county,
                }

        return {
            "vintage": "第 14–16 任總統副總統及第 9–11 屆立法委員選舉（2016／2020／2024；中選會選舉資料庫 votedata.zip）",
            "retrieved": retrieved,
            "_files": [VOTEDATA_FILE],
            "years": years_out,
        }
