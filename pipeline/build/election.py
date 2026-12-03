"""2026 election outputs: county summary (election.json), township hex lenses (lenses.json),
and village-level results (election_villages.json).

All numbers come directly from the Central Election Commission (cec_2026 interim) with zero
estimation. Multi-village polling stations (where CEC publishes one combined count for 2+
villages, e.g. Lienchiang) are never split across villages: they are recorded separately under
``multi_village_stations`` in ``election_villages.json``.
"""

from __future__ import annotations

import json
import re
from collections import Counter, defaultdict
from datetime import date, datetime
from pathlib import Path

import yaml

from ..core.paths import ROOT
from ..core.store import load_interim, load_interim_payload, write_web
from .growth import Growth

REQUIRES = ["_world", "cec_2026", "cec_history", "cec_national", "ris_population"]
PRODUCES = [
    "election_years.json",
    "election.json",
    "lenses.json",
    "election_villages.json",
]
YEARS = (2014, 2016, 2018, 2020, 2022, 2024, 2026)
NATIONAL_YEARS = {2016, 2020, 2024}
DEFAULT_YEAR = 2026
CONSENSUS_REPO_BASE = "https://github.com/Zaious/taiwanciv-party-vote/blob/main/consensus"
CONSENSUS_PR_URL = "https://github.com/Zaious/taiwanciv-party-vote/pulls"

# Curated party registry (official CEC party name -> id, short label, map color).
# Colors are chosen to stand out from terrain greens and ocean blues (#1b4266 / #2d6d97).
KNOWN_PARTIES: list[tuple[str, str, str, str]] = [
    ("中國國民黨", "kmt", "國民黨", "#3b78ff"),
    ("民主進步黨", "dpp", "民進黨", "#2bb673"),
    ("台灣民眾黨", "tpp", "民眾黨", "#22c1c3"),
    ("無黨籍", "ind", "無黨籍", "#9ea5b0"),
    ("時代力量", "npp", "時力", "#f0b429"),
    ("親民黨", "pfp", "親民黨", "#f07c2e"),
    ("勞動黨", "labor", "勞動黨", "#e05252"),
    ("新黨", "np", "新黨", "#e6cf45"),
    ("社會民主黨", "sdp", "社民黨", "#d9468f"),
    ("台聯黨", "tsu", "台聯", "#b8864b"),
    ("台灣基進", "tsp", "基進", "#c96b3b"),
    ("台灣綠黨", "green", "綠黨", "#7cc45b"),
    ("小民參政歐巴桑聯盟", "obasan", "小歐盟", "#e884a0"),
]
PARTY_BY_NAME = {name: (pid, short, color) for name, pid, short, color in KNOWN_PARTIES}
MINOR_PARTY_COLOR = "#8b78b8"


def _party_id(name: str, extra_parties: dict[str, dict]) -> str:
    if name in PARTY_BY_NAME:
        return PARTY_BY_NAME[name][0]
    if name not in extra_parties:
        pid = f"p{len(extra_parties) + 1:02d}"
        extra_parties[name] = {"id": pid, "name": name, "short": name, "color": MINOR_PARTY_COLOR}
    return extra_parties[name]["id"]


def _ratio(num: int | None, den: int | None) -> float | None:
    if num is None or den is None or den <= 0:
        return None
    return round(num / den, 6)


def _json_safe(obj):
    if isinstance(obj, (date, datetime)):
        return obj.isoformat()
    if isinstance(obj, dict):
        return {k: _json_safe(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [_json_safe(v) for v in obj]
    return obj


def _load_consensus(year: int, extra_parties: dict[str, dict]) -> tuple[list[dict], dict[str, dict]]:
    """Read consensus/camps_{year}.yaml. Never infers camps; only returns explicit entries."""
    cpath = ROOT / "consensus" / f"camps_{year}.yaml"
    if not cpath.exists():
        return [], {}
    raw = yaml.safe_load(cpath.read_text(encoding="utf-8")) or {}
    entries_out: list[dict] = []
    by_id: dict[str, dict] = {}
    for item in raw.get("entries") or []:
        if not isinstance(item, dict) or not item.get("id"):
            continue
        clean = _json_safe(dict(item))
        camp_name = (clean.get("camp") or "").strip()
        camp_pid = _party_id(camp_name, extra_parties) if camp_name else None
        clean["camp_id"] = camp_pid
        entries_out.append(clean)
        by_id[str(clean["id"])] = clean
    return entries_out, by_id


def _camp_party_for(cand_id: str, strict_pid: str, camp_by_id: dict[str, dict]) -> str:
    """Resolve a candidate's camp party id strictly from consensus/camps_{year}.yaml."""
    entry = camp_by_id.get(cand_id)
    if not entry:
        return strict_pid
    status = entry.get("status")
    if status == "共識" and entry.get("camp_id"):
        return entry["camp_id"]
    if status == "爭議":
        return "disputed"
    return strict_pid


def _build_county_election(
    year: int,
    cec_payload: dict,
    ris: dict,
    source_id: str,
    prev_year: int | None = None,
) -> tuple[dict, dict[str, dict], dict[str, dict]]:
    cec = cec_payload["data"]
    kind = "national" if year in NATIONAL_YEARS else "local"
    growth = Growth(ris)
    pop_year = min(year, 2025)
    pop_by_county: dict[str, int] = dict((ris.get("counties_by_year") or {}).get(str(pop_year)) or {})
    pop_total: int | None = (ris.get("nation_by_year") or {}).get(str(pop_year))
    extra_parties: dict[str, dict] = {}
    used_party_ids: set[str] = set()
    consensus_entries, camp_by_id = _load_consensus(year, extra_parties)
    for e in consensus_entries:
        if e.get("camp_id"):
            used_party_ids.add(e["camp_id"])

    mayors_out: dict[str, dict] = {}
    councils_out: dict[str, dict] = {}
    council_districts_map: dict[str, str] = {}
    summary_mayors: Counter[str] = Counter()
    summary_council: Counter[str] = Counter()
    summary_pop: Counter[str] = Counter()

    for county in sorted(cec["mayors"]):
        m = cec["mayors"][county]
        tot = m["totals"]
        valid = tot["valid"]
        cands_out = []
        winner_party = None
        for c in m["candidates"]:
            pid = _party_id(c["party"], extra_parties)
            used_party_ids.add(pid)
            rec = {
                "id": c["id"],
                "no": c["no"],
                "name": c["name"],
                "party": pid,
                "votes": c["votes"],
                "share": _ratio(c["votes"], valid),
                "elected": bool(c["elected"]),
            }
            if c["id"] in camp_by_id:
                ce = camp_by_id[c["id"]]
                rec["camp"] = ce["camp_id"]
                rec["camp_status"] = ce.get("status")
            cands_out.append(rec)
            if c["elected"]:
                winner_party = pid
        if winner_party is not None:
            summary_mayors[winner_party] += 1
            pop = pop_by_county.get(county) if county in pop_by_county else growth.population(county)
            if pop is not None:
                summary_pop[winner_party] += int(round(pop))
        mayors_out[county] = {
            "candidates": cands_out,
            "electorate": tot["electorate"],
            "ballots": tot["ballots"],
            "valid": valid,
            "turnout": _ratio(tot["ballots"], tot["electorate"]),
        }

    # General council constituency (T1) sub-borders, nomination counts, and per-district party totals
    town_t1: dict[str, list[str]] = defaultdict(list)
    town_nom: dict[str, dict] = defaultdict(lambda: {"seats": 0, "n": Counter()})
    dist_stats_out: dict[str, dict] = {}
    for county in sorted(cec["councils"]):
        co = cec["councils"][county]
        by_party_seats: Counter[str] = Counter()
        by_party_votes: Counter[str] = Counter()
        by_camp_seats: Counter[str] = Counter()
        by_camp_votes: Counter[str] = Counter()
        tot_valid = 0
        tot_ballots = 0
        tot_electorate = 0
        has_camp_diff = False
        for y, dist in co["districts"].items():
            is_gen = dist.get("kind") == "general"
            d_by_p: Counter[str] = Counter()
            d_by_c: Counter[str] = Counter()
            if is_gen:
                for d_code in dist.get("towns") or []:
                    geoid = f"{county}{d_code}"
                    town_t1[geoid].append(y)
                    town_nom[geoid]["seats"] += dist.get("seats") or 0
            dtot = dist["totals"]
            tot_valid += dtot["valid"] or 0
            tot_ballots += dtot["ballots"] or 0
            tot_electorate += dtot["electorate"] or 0
            for c in dist["candidates"]:
                pid = _party_id(c["party"], extra_parties)
                cpid = _camp_party_for(c["id"], pid, camp_by_id)
                if is_gen:
                    d_by_p[pid] += c["votes"] or 0
                    d_by_c[cpid] += c["votes"] or 0
                    for d_code in dist.get("towns") or []:
                        town_nom[f"{county}{d_code}"]["n"][pid] += 1
                if cpid != pid:
                    has_camp_diff = True
                used_party_ids.add(pid)
                by_party_votes[pid] += c["votes"] or 0
                by_camp_votes[cpid] += c["votes"] or 0
                if c["elected"]:
                    by_party_seats[pid] += 1
                    by_camp_seats[cpid] += 1
                    summary_council[pid] += 1
            if is_gen:
                dkey = f"{county}-{y}"
                drec: dict = {
                    "name": dist.get("name"),
                    "seats": dist.get("seats"),
                    "valid": dtot["valid"] or 0,
                    "c": dict(d_by_p),
                }
                if d_by_c != d_by_p:
                    drec["cc"] = dict(d_by_c)
                dist_stats_out[dkey] = drec
        by_party = {
            pid: {
                "seats": by_party_seats[pid],
                "votes": by_party_votes[pid],
                "share": _ratio(by_party_votes[pid], tot_valid),
            }
            for pid in sorted(by_party_votes, key=lambda k: (-by_party_seats[k], -by_party_votes[k]))
        }
        c_rec = {
            "seats": co["seats"],
            "by_party": by_party,
            "electorate": tot_electorate,
            "ballots": tot_ballots,
            "valid": tot_valid,
            "turnout": _ratio(tot_ballots, tot_electorate),
        }
        if has_camp_diff:
            c_rec["by_camp"] = {
                pid: {
                    "seats": by_camp_seats[pid],
                    "votes": by_camp_votes[pid],
                    "share": _ratio(by_camp_votes[pid], tot_valid),
                }
                for pid in sorted(by_camp_votes, key=lambda k: (-by_camp_seats[k], -by_camp_votes[k]))
            }
        councils_out[county] = c_rec

    for geoid, ys in sorted(town_t1.items()):
        county, d_code = geoid[:5], geoid[5:]
        council_districts_map[geoid] = f"{county}-{ys[0]}" if len(ys) == 1 else f"{county}-split-{d_code}"

    # Compact 368-township vote table so the frontend can recompute lenses live for camp mode & alliances
    townships_out: dict[str, dict] = {}
    m_town_s: dict[str, Counter[str]] = defaultdict(Counter)
    m_town_c: dict[str, Counter[str]] = defaultdict(Counter)
    m_town_v: Counter[str] = Counter()
    c_town_s: dict[str, Counter[str]] = defaultdict(Counter)
    c_town_c: dict[str, Counter[str]] = defaultdict(Counter)
    c_town_v: Counter[str] = Counter()
    pr_town_s: dict[str, Counter[str]] = defaultdict(Counter)
    pr_town_v: Counter[str] = Counter()

    for county, m in cec["mayors"].items():
        s_pids = [_party_id(c["party"], extra_parties) for c in m["candidates"]]
        c_pids = [_camp_party_for(c["id"], sp, camp_by_id) for c, sp in zip(m["candidates"], s_pids)]
        for st in m["stations"]:
            g = f"{county}{st['d']}"
            m_town_v[g] += st["valid"] or 0
            for sp, cp, v in zip(s_pids, c_pids, st["votes"]):
                if v:
                    m_town_s[g][sp] += v
                    m_town_c[g][cp] += v

    for county, co in cec["councils"].items():
        for dist in co["districts"].values():
            s_pids = [_party_id(c["party"], extra_parties) for c in dist["candidates"]]
            c_pids = [_camp_party_for(c["id"], sp, camp_by_id) for c, sp in zip(dist["candidates"], s_pids)]
            for st in dist["stations"]:
                g = f"{county}{st['d']}"
                c_town_v[g] += st["valid"] or 0
                for sp, cp, v in zip(s_pids, c_pids, st["votes"]):
                    if v:
                        c_town_s[g][sp] += v
                        c_town_c[g][cp] += v

    pr_out = None
    nat_pres_out = None
    if kind == "national":
        # National presidential summary
        nat_cands = cec.get("national_president") or []
        nat_valid = sum(m["totals"]["valid"] or 0 for m in cec["mayors"].values())
        nat_ballots = sum(m["totals"]["ballots"] or 0 for m in cec["mayors"].values())
        nat_electorate = sum(m["totals"]["electorate"] or 0 for m in cec["mayors"].values())
        nat_pres_out = {
            "valid": nat_valid,
            "ballots": nat_ballots,
            "electorate": nat_electorate,
            "turnout": _ratio(nat_ballots, nat_electorate),
            "candidates": [
                {
                    "id": c["id"],
                    "no": c["no"],
                    "name": c["name"],
                    "vice": c.get("vice") or "",
                    "party": _party_id(c["party"], extra_parties),
                    "votes": c["votes"],
                    "share": _ratio(c["votes"], nat_valid),
                    "elected": bool(c["elected"]),
                }
                for c in sorted(nat_cands, key=lambda x: -x["votes"])
            ],
        }
        # PR party-list totals + by-county + by-township
        pr_seats_map = cec.get("pr_seats") or {}
        pr_by_county_raw = cec.get("pr") or {}
        pr_nat_votes: Counter[str] = Counter()
        pr_nat_seats: Counter[str] = Counter()
        pr_nat_valid = 0
        pr_nat_ballots = 0
        pr_nat_electorate = 0
        pr_by_county_out: dict[str, dict] = {}
        for pname, seats in pr_seats_map.items():
            pid = _party_id(pname, extra_parties)
            used_party_ids.add(pid)
            pr_nat_seats[pid] += seats
        for county, pm in sorted(pr_by_county_raw.items()):
            s_pids = [_party_id(c["party"], extra_parties) for c in pm["candidates"]]
            for pid in s_pids:
                used_party_ids.add(pid)
            ptot = pm["totals"]
            pvalid = ptot["valid"] or 0
            pr_nat_valid += pvalid
            pr_nat_ballots += ptot["ballots"] or 0
            pr_nat_electorate += ptot["electorate"] or 0
            c_by_p: Counter[str] = Counter()
            for c, pid in zip(pm["candidates"], s_pids):
                if c["votes"]:
                    c_by_p[pid] += c["votes"]
                    pr_nat_votes[pid] += c["votes"]
            pr_by_county_out[county] = {
                "valid": pvalid,
                "ballots": ptot["ballots"] or 0,
                "electorate": ptot["electorate"] or 0,
                "turnout": _ratio(ptot["ballots"], ptot["electorate"]),
                "by_party": {
                    pid: {"votes": v, "share": _ratio(v, pvalid)}
                    for pid, v in c_by_p.most_common()
                },
            }
            for st in pm["stations"]:
                g = f"{county}{st['d']}"
                pr_town_v[g] += st["valid"] or 0
                for pid, v in zip(s_pids, st["votes"]):
                    if v:
                        pr_town_s[g][pid] += v
        pr_out = {
            "seats": sum(pr_nat_seats.values()),
            "valid": pr_nat_valid,
            "ballots": pr_nat_ballots,
            "electorate": pr_nat_electorate,
            "turnout": _ratio(pr_nat_ballots, pr_nat_electorate),
            "by_party": {
                pid: {
                    "seats": pr_nat_seats.get(pid, 0),
                    "votes": pr_nat_votes[pid],
                    "share": _ratio(pr_nat_votes[pid], pr_nat_valid),
                }
                for pid in sorted(pr_nat_votes, key=lambda k: (-pr_nat_seats.get(k, 0), -pr_nat_votes[k]))
            },
            "by_county": pr_by_county_out,
        }
        # Attach per-district elected winner summary for regional legislators in county panel
        for county, co in cec["councils"].items():
            d_list = []
            for y, dist in sorted(co["districts"].items()):
                d_valid = dist["totals"]["valid"] or 0
                sorted_c = sorted(dist["candidates"], key=lambda x: -(x["votes"] or 0))
                winner = next((x for x in sorted_c if x["elected"]), sorted_c[0] if sorted_c else None)
                runner = next((x for x in sorted_c if x is not winner), None)
                if winner:
                    d_list.append({
                        "y": y,
                        "name": dist.get("name") or f"第{int(y)}選舉區",
                        "winner": {
                            "name": winner["name"],
                            "party": _party_id(winner["party"], extra_parties),
                            "votes": winner["votes"],
                            "share": _ratio(winner["votes"], d_valid),
                        },
                        "runner": {
                            "name": runner["name"],
                            "party": _party_id(runner["party"], extra_parties),
                            "votes": runner["votes"],
                            "share": _ratio(runner["votes"], d_valid),
                        } if runner else None,
                    })
            if county in councils_out:
                councils_out[county]["districts_detail"] = d_list

    for g in sorted(set(m_town_s) | set(c_town_s) | set(pr_town_s)):
        trec: dict = {
            "m": dict(m_town_s[g]),
            "mv": m_town_v[g],
            "c": dict(c_town_s[g]),
            "cv": c_town_v[g],
        }
        if kind == "national":
            trec["pr"] = dict(pr_town_s[g])
            trec["prv"] = pr_town_v[g]
        if m_town_c[g] != m_town_s[g]:
            trec["mc"] = dict(m_town_c[g])
        if c_town_c[g] != c_town_s[g]:
            trec["cc"] = dict(c_town_c[g])
        townships_out[g] = trec

    parties = [
        {"id": pid, "name": name, "short": short, "color": color}
        for name, pid, short, color in KNOWN_PARTIES
        if pid in used_party_ids
    ] + list(extra_parties.values())

    council_nomination_map = {
        geoid: {"seats": rec["seats"], "n": dict(rec["n"])}
        for geoid, rec in sorted(town_nom.items())
    }

    electorate_total = sum((m.get("electorate") or 0) for m in mayors_out.values())
    election_doc = {
        "version": 1,
        "year": year,
        "kind": kind,
        "prev_year": prev_year,
        "date": cec.get("date") or ("2026-11-28" if year == 2026 else None),
        "vintage": cec_payload.get("vintage"),
        "retrieved": cec.get("retrieved"),
        "sources": [source_id],
        "files": cec_payload.get("files") or [],
        "population_year": pop_year,
        "population_total": pop_total,
        "population_by_county": pop_by_county,
        "electorate_total": electorate_total,
        "parties": parties,
        "mayors": mayors_out,
        "councils": councils_out,
        "council_districts": council_districts_map,
        "council_district_stats": dist_stats_out,
        "council_nomination": council_nomination_map,
        "townships": townships_out,
        "consensus": {
            "file": f"consensus/camps_{year}.yaml",
            "repo_url": f"{CONSENSUS_REPO_BASE}/camps_{year}.yaml",
            "pr_url": CONSENSUS_PR_URL,
            "entries": consensus_entries,
        },
        "summary": {
            "mayors": dict(summary_mayors.most_common()),
            "council_seats": dict(summary_council.most_common()),
            "population_governed": dict(summary_pop.most_common()),
        },
    }
    if nat_pres_out is not None:
        election_doc["national_president"] = nat_pres_out
    if pr_out is not None:
        election_doc["pr"] = pr_out
    return election_doc, extra_parties, camp_by_id


def _build_township_lenses(
    year: int,
    world: dict,
    cec_payload: dict,
    extra_parties: dict[str, dict],
    election_doc: dict,
    source_id: str,
    prev_election_doc: dict | None = None,
) -> dict:
    cec = cec_payload["data"]
    # Aggregate mayor & council votes by 8-digit township geoid (c + d)
    m_town: dict[str, dict] = defaultdict(lambda: {"by_party": Counter(), "valid": 0, "ballots": 0, "electorate": 0})
    c_town: dict[str, dict] = defaultdict(lambda: {"by_party": Counter(), "valid": 0, "ballots": 0, "electorate": 0})

    for county, m in cec["mayors"].items():
        pids = [_party_id(c["party"], extra_parties) for c in m["candidates"]]
        for st in m["stations"]:
            geoid = f"{county}{st['d']}"
            rec = m_town[geoid]
            rec["valid"] += st["valid"] or 0
            rec["ballots"] += st["ballots"] or 0
            rec["electorate"] += st["electorate"] or 0
            for pid, v in zip(pids, st["votes"]):
                if v:
                    rec["by_party"][pid] += v

    for county, co in cec["councils"].items():
        for dist in co["districts"].values():
            pids = [_party_id(c["party"], extra_parties) for c in dist["candidates"]]
            for st in dist["stations"]:
                geoid = f"{county}{st['d']}"
                rec = c_town[geoid]
                rec["valid"] += st["valid"] or 0
                rec["ballots"] += st["ballots"] or 0
                rec["electorate"] += st["electorate"] or 0
                for pid, v in zip(pids, st["votes"]):
                    if v:
                        rec["by_party"][pid] += v

    kind = election_doc.get("kind") or ("national" if year in NATIONAL_YEARS else "local")
    is_nat = kind == "national"
    pr_town: dict[str, dict] = defaultdict(lambda: {"by_party": Counter(), "valid": 0, "ballots": 0, "electorate": 0})
    if is_nat:
        for county, pm in (cec.get("pr") or {}).items():
            pids = [_party_id(c["party"], extra_parties) for c in pm["candidates"]]
            for st in pm["stations"]:
                geoid = f"{county}{st['d']}"
                rec = pr_town[geoid]
                rec["valid"] += st["valid"] or 0
                rec["ballots"] += st["ballots"] or 0
                rec["electorate"] += st["electorate"] or 0
                for pid, v in zip(pids, st["votes"]):
                    if v:
                        rec["by_party"][pid] += v

    # Map township stats onto hex cells via world["county"] (index into world["counties"])
    owner = world["owner"]
    cell_county = world["county"]
    geoids = world["counties"]
    n = len(owner)

    # Categories for winner lenses: major parties present + "other"
    cat_order = [
        ("kmt", "國民黨", "#3b78ff"),
        ("dpp", "民進黨", "#2bb673"),
        ("tpp", "民眾黨", "#22c1c3"),
        ("ind", "無黨籍", "#9ea5b0"),
        ("other", "其他政黨", "#8b78b8"),
    ]
    cat_idx = {cid: i for i, (cid, _, _) in enumerate(cat_order)}
    categories = [{"id": cid, "name": label, "color": color} for cid, label, color in cat_order]
    cat_ramp = [c["color"] for c in categories]

    def _winner_cat(by_party: Counter[str]) -> int | None:
        if not by_party:
            return None
        top_pid, top_v = by_party.most_common(1)[0]
        if top_v <= 0:
            return None
        return cat_idx.get(top_pid, cat_idx["other"])

    def _margin(by_party: Counter[str], valid: int) -> float | None:
        if valid <= 0 or not by_party:
            return None
        top2 = by_party.most_common(2)
        if len(top2) == 1:
            return 1.0
        return round((top2[0][1] - top2[1][1]) / valid, 4)

    bivar_cats = (
        [
            {"id": "kmt_both", "name": "一致：總統藍 × 政黨藍", "color": "#2f6df6"},
            {"id": "split_kmt_m", "name": "分裂：總統藍 × 政黨非藍", "color": "#e08e36"},
            {"id": "split_dpp_m", "name": "分裂：總統綠 × 政黨非綠", "color": "#b554c7"},
            {"id": "dpp_both", "name": "一致：總統綠 × 政黨綠", "color": "#2bb673"},
            {"id": "other", "name": "其他／第三勢力主導", "color": "#8c94a0"},
        ]
        if is_nat
        else [
            {"id": "kmt_both", "name": "一致：市長藍 × 議員藍", "color": "#2f6df6"},
            {"id": "split_kmt_m", "name": "分裂：市長藍 × 議員非藍", "color": "#e08e36"},
            {"id": "split_dpp_m", "name": "分裂：市長綠 × 議員非綠", "color": "#b554c7"},
            {"id": "dpp_both", "name": "一致：市長綠 × 議員綠", "color": "#2bb673"},
            {"id": "other", "name": "其他／無黨主導", "color": "#8c94a0"},
        ]
    )
    bivar_ramp = [c["color"] for c in bivar_cats]

    def _split_pp(mr: dict | None, cr: dict | None, pid: str) -> float | None:
        if not mr or not cr or mr["valid"] <= 0 or cr["valid"] <= 0:
            return None
        ms = mr["by_party"].get(pid, 0) / mr["valid"]
        cs = cr["by_party"].get(pid, 0) / cr["valid"]
        return round((ms - cs) * 100, 2)

    def _bivar(mr: dict | None, cr: dict | None) -> int | None:
        if not mr or not cr or not mr["by_party"] or not cr["by_party"]:
            return None
        mw = mr["by_party"].most_common(1)[0][0]
        cw = cr["by_party"].most_common(1)[0][0]
        if mw == "kmt":
            return 0 if cw == "kmt" else 1
        if mw == "dpp":
            return 3 if cw == "dpp" else 2
        return 4

    cd_map = election_doc.get("council_districts") or {}
    cd_stats = election_doc.get("council_district_stats") or {}

    v_m_win: list[int | None] = [None] * n
    v_m_margin: list[float | None] = [None] * n
    v_m_turn: list[float | None] = [None] * n
    v_c_win: list[int | None] = [None] * n
    v_cd_win: list[int | None] = [None] * n
    v_c_turn: list[float | None] = [None] * n
    v_c_ind: list[float | None] = [None] * n
    v_c_third: list[float | None] = [None] * n
    v_pr_win: list[int | None] = [None] * n
    v_pr_third: list[float | None] = [None] * n
    v_sp_kmt: list[float | None] = [None] * n
    v_sp_dpp: list[float | None] = [None] * n
    v_sp_tpp: list[float | None] = [None] * n
    v_sp_leg_kmt: list[float | None] = [None] * n
    v_sp_leg_dpp: list[float | None] = [None] * n
    v_sp_biv: list[int | None] = [None] * n
    v_sw_flip: list[int | None] = [None] * n
    v_sw_kmt: list[float | None] = [None] * n
    v_sw_dpp: list[float | None] = [None] * n

    prev_towns = (prev_election_doc or {}).get("townships") or {}
    prev_year = (prev_election_doc or {}).get("year")
    has_tpp_pres = is_nat and any(
        c.get("party") == "tpp" for c in (election_doc.get("national_president") or {}).get("candidates", [])
    )

    def _swing_flip(mr: dict | None, pr: dict | None) -> int | None:
        if not mr or not pr or not mr["by_party"] or not pr.get("m"):
            return None
        cur_w = mr["by_party"].most_common(1)[0][0]
        prev_w = max(pr["m"].items(), key=lambda kv: kv[1])[0] if pr["m"] else None
        if not prev_w:
            return None
        if prev_w == "kmt" and cur_w == "dpp":
            return 0  # 藍→綠
        if prev_w == "dpp" and cur_w == "kmt":
            return 1  # 綠→藍
        if prev_w == "kmt" and cur_w == "kmt":
            return 2  # 維持藍
        if prev_w == "dpp" and cur_w == "dpp":
            return 3  # 維持綠
        return 4  # 其他變動／無黨

    def _swing_pp(mr: dict | None, pr: dict | None, pid: str) -> float | None:
        if not mr or not pr or mr["valid"] <= 0 or (pr.get("mv") or 0) <= 0:
            return None
        cs = mr["by_party"].get(pid, 0) / mr["valid"]
        ps = (pr.get("m") or {}).get(pid, 0) / pr["mv"]
        return round((cs - ps) * 100, 2)

    for i in range(n):
        if owner[i] < 0:
            continue
        ci = cell_county[i]
        if ci < 0 or ci >= len(geoids):
            continue
        g = geoids[ci]
        mr = m_town.get(g)
        if mr:
            v_m_win[i] = _winner_cat(mr["by_party"])
            v_m_margin[i] = _margin(mr["by_party"], mr["valid"])
            v_m_turn[i] = _ratio(mr["ballots"], mr["electorate"])
        cr = c_town.get(g)
        if cr:
            v_c_win[i] = _winner_cat(cr["by_party"])
            v_c_turn[i] = _ratio(cr["ballots"], cr["electorate"])
            if cr["valid"] > 0:
                ind_v = cr["by_party"].get("ind", 0)
                third_v = sum(v for pid, v in cr["by_party"].items() if pid not in ("kmt", "dpp", "ind"))
                v_c_ind[i] = _ratio(ind_v, cr["valid"])
                v_c_third[i] = _ratio(third_v, cr["valid"])
        dkey = cd_map.get(g)
        if dkey and dkey in cd_stats:
            v_cd_win[i] = _winner_cat(Counter(cd_stats[dkey]["c"]))
        elif cr:
            v_cd_win[i] = _winner_cat(cr["by_party"])
        if is_nat:
            prr = pr_town.get(g)
            if prr:
                v_pr_win[i] = _winner_cat(prr["by_party"])
                if prr["valid"] > 0:
                    t3 = sum(v for pid, v in prr["by_party"].items() if pid not in ("kmt", "dpp", "ind"))
                    v_pr_third[i] = _ratio(t3, prr["valid"])
            v_sp_kmt[i] = _split_pp(mr, prr, "kmt")
            v_sp_dpp[i] = _split_pp(mr, prr, "dpp")
            if has_tpp_pres:
                v_sp_tpp[i] = _split_pp(mr, prr, "tpp")
            v_sp_leg_kmt[i] = _split_pp(mr, cr, "kmt")
            v_sp_leg_dpp[i] = _split_pp(mr, cr, "dpp")
            v_sp_biv[i] = _bivar(mr, prr)
        else:
            v_sp_kmt[i] = _split_pp(mr, cr, "kmt")
            v_sp_dpp[i] = _split_pp(mr, cr, "dpp")
            v_sp_biv[i] = _bivar(mr, cr)
        if prev_towns:
            pr = prev_towns.get(g)
            v_sw_flip[i] = _swing_flip(mr, pr)
            v_sw_kmt[i] = _swing_pp(mr, pr, "kmt")
            v_sw_dpp[i] = _swing_pp(mr, pr, "dpp")

    p_label = "總統" if is_nat else "縣市長"
    s_label = "區域立委" if is_nat else "議員"
    groups = [
        {"id": "mayor", "name": f"{p_label}選舉"},
        {"id": "council", "name": "政黨票與區域立委" if is_nat else "縣市議員選舉"},
        {"id": "split", "name": "同日分裂投票" if is_nat else "分裂投票"},
    ]
    lenses_list = [
        {
            "id": "mayor_winner",
            "group": "mayor",
            "name": f"{p_label}最高票政黨",
            "icon": "l-mayor",
            "emoji": "🏛️",
            "unit": "",
            "format": "category",
            "scale": "linear",
            "domain": [0, len(categories) - 1],
            "ramp": cat_ramp,
            "categories": categories,
            "note": f"依各鄉鎮市區之{p_label}候選人得票數彙總，色相＝最高票政黨、深淺＝領先強度。",
            "higher_is": "neutral",
            "source": source_id,
            "description": f"各鄉鎮市區 {year} {p_label}選舉最高票政黨（深淺代表領先差距）。",
            "values": v_m_win,
        },
        {
            "id": "mayor_margin",
            "group": "mayor",
            "name": f"{p_label}領先差距",
            "icon": "l-margin",
            "emoji": "⚖️",
            "unit": "",
            "format": "pct",
            "scale": "linear",
            "domain": [0.0, 0.5],
            "ramp": ["#2b3a4a", "#4e79a7", "#f2c14e", "#e15759"],
            "higher_is": "neutral",
            "source": source_id,
            "description": f"各鄉鎮市區 {year} {p_label}選舉第一名與第二名得票率之差（分母為該鄉鎮有效票）。",
            "values": v_m_margin,
        },
        {
            "id": "mayor_turnout",
            "group": "mayor",
            "name": f"{p_label}投票率",
            "icon": "l-turnout",
            "emoji": "🗳️",
            "unit": "",
            "format": "pct",
            "scale": "linear",
            "domain": [0.45, 0.85 if is_nat else 0.8],
            "ramp": ["#263238", "#3b6e8c", "#5ea8a7", "#c7e9b4"],
            "higher_is": "neutral",
            "source": source_id,
            "description": f"各鄉鎮市區 {year} {p_label}選舉投票率（投票數 ÷ 選舉人數）。",
            "values": v_m_turn,
        },
    ]

    if is_nat:
        lenses_list.extend([
            {
                "id": "pr_winner",
                "group": "council",
                "name": "不分區政黨票最高票政黨",
                "icon": "l-council",
                "emoji": "🎟️",
                "unit": "",
                "format": "category",
                "scale": "linear",
                "domain": [0, len(categories) - 1],
                "ramp": cat_ramp,
                "categories": categories,
                "note": "全國不分區政黨票最高票政黨（深淺代表領先強度），不受單一選區候選人與提名數影響，是最純粹的政黨支持度指標。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區 {year} 全國不分區政黨票最高票政黨與領先強度。",
                "values": v_pr_win,
            },
            {
                "id": "council_dist_winner",
                "group": "council",
                "name": "區域立委 73 選區版圖（按選區強度）",
                "icon": "l-council",
                "emoji": "🏛️",
                "unit": "",
                "format": "category",
                "scale": "linear",
                "domain": [0, len(categories) - 1],
                "ramp": cat_ramp,
                "categories": categories,
                "note": f"以 {year} 年 73 個區域立委選舉區為單元彙總，色相＝勝選政黨、深淺＝該選區領先強度。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"按 {year} 區域立委選區彙總之最高票政黨與領先強度。",
                "values": v_cd_win,
            },
            {
                "id": "council_winner",
                "group": "council",
                "name": "區域立委（按鄉鎮最高票）",
                "icon": "l-council",
                "emoji": "📜",
                "unit": "",
                "format": "category",
                "scale": "linear",
                "domain": [0, len(categories) - 1],
                "ramp": cat_ramp,
                "categories": categories,
                "note": "彙整各鄉鎮市區區域立委得票最高之政黨（深淺代表領先強度）。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區 {year} 區域立委最高票政黨。",
                "values": v_c_win,
            },
            {
                "id": "pr_third_share",
                "group": "council",
                "name": "第三勢力政黨票得票率",
                "icon": "l-council",
                "emoji": "🌀",
                "unit": "",
                "format": "pct",
                "scale": "linear",
                "domain": [0.0, 0.4],
                "ramp": ["#1a2433", "#1e6070", "#22c1c3", "#f0b429"],
                "note": "除國民黨與民進黨以外之所有政黨（民眾黨、時代力量、親民黨、台灣基進、綠黨、小歐盟等）不分區政黨票合計得票率。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區 {year} 第三勢力不分區政黨票合計得票率。",
                "values": v_pr_third,
            },
            {
                "id": "council_ind_share",
                "group": "council",
                "name": "無黨籍區域立委得票率",
                "icon": "l-council",
                "emoji": "⚪",
                "unit": "",
                "format": "pct",
                "scale": "linear",
                "domain": [0.0, 0.7],
                "ramp": ["#1e293b", "#64748b", "#cbd5e1", "#f8fafc"],
                "note": "無黨籍區域立委候選人合計得票 ÷ 該區區域立委有效票。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區 {year} 無黨籍區域立委得票率。",
                "values": v_c_ind,
            },
            {
                "id": "split_bivar",
                "group": "split",
                "name": "分裂投票 2×2（總統 × 政黨票）",
                "icon": "l-split",
                "emoji": "🔀",
                "unit": "",
                "format": "category",
                "scale": "linear",
                "domain": [0, len(bivar_cats) - 1],
                "ramp": bivar_ramp,
                "categories": bivar_cats,
                "note": "同日 2×2 雙變量對照：同時比較總統最高票與不分區政黨票最高票（無提名不足雜訊；仍屬區位推論，非個人分票）。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"{year} 總統與不分區政黨票之 2×2 雙變量分裂投票結構。",
                "values": v_sp_biv,
            },
            {
                "id": "split_kmt",
                "group": "split",
                "name": "國民黨 分票差（總統−政黨票）",
                "icon": "l-split",
                "emoji": "📊",
                "unit": "pp",
                "format": "float",
                "scale": "linear",
                "domain": [-25.0, 25.0],
                "ramp": ["#b554c7", "#52627a", "#e5e7eb", "#60a5fa", "#1d4ed8"],
                "note": "國民黨總統得票率 − 國民黨不分區政黨票得票率（百分點 pp）。正值＝總統高於政黨票、負值＝政黨票高於總統。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"{year} 國民黨總統得票率減不分區政黨票得票率（pp）。",
                "values": v_sp_kmt,
            },
            {
                "id": "split_dpp",
                "group": "split",
                "name": "民進黨 分票差（總統−政黨票）",
                "icon": "l-split",
                "emoji": "📊",
                "unit": "pp",
                "format": "float",
                "scale": "linear",
                "domain": [-25.0, 25.0],
                "ramp": ["#d97706", "#6b7280", "#e5e7eb", "#6ee7b7", "#059669"],
                "note": "民進黨總統得票率 − 民進黨不分區政黨票得票率（百分點 pp）。正值＝總統高於政黨票、負值＝政黨票高於總統。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"{year} 民進黨總統得票率減不分區政黨票得票率（pp）。",
                "values": v_sp_dpp,
            },
        ])
        if has_tpp_pres:
            lenses_list.append({
                "id": "split_tpp",
                "group": "split",
                "name": "民眾黨 分票差（總統−政黨票）",
                "icon": "l-split",
                "emoji": "📊",
                "unit": "pp",
                "format": "float",
                "scale": "linear",
                "domain": [-20.0, 20.0],
                "ramp": ["#d97706", "#6b7280", "#e5e7eb", "#5eead4", "#0d9488"],
                "note": "民眾黨總統得票率 − 民眾黨不分區政黨票得票率（百分點 pp）。正值＝總統高於政黨票、負值＝政黨票高於總統。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"{year} 民眾黨總統得票率減不分區政黨票得票率（pp）。",
                "values": v_sp_tpp,
            })
        lenses_list.extend([
            {
                "id": "split_leg_kmt",
                "group": "split",
                "name": "國民黨 分票差（總統−區域立委）",
                "icon": "l-split",
                "emoji": "📊",
                "unit": "pp",
                "format": "float",
                "scale": "linear",
                "domain": [-30.0, 30.0],
                "ramp": ["#b554c7", "#52627a", "#e5e7eb", "#60a5fa", "#1d4ed8"],
                "note": "國民黨總統得票率 − 國民黨區域立委得票率（pp）；斜線標示國民黨未提名區域立委之選區。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"{year} 國民黨總統得票率減區域立委得票率（pp）。",
                "values": v_sp_leg_kmt,
            },
            {
                "id": "split_leg_dpp",
                "group": "split",
                "name": "民進黨 分票差（總統−區域立委）",
                "icon": "l-split",
                "emoji": "📊",
                "unit": "pp",
                "format": "float",
                "scale": "linear",
                "domain": [-30.0, 30.0],
                "ramp": ["#d97706", "#6b7280", "#e5e7eb", "#6ee7b7", "#059669"],
                "note": "民進黨總統得票率 − 民進黨區域立委得票率（pp）；斜線標示民進黨未提名區域立委之選區。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"{year} 民進黨總統得票率減區域立委得票率（pp）。",
                "values": v_sp_leg_dpp,
            },
        ])
    else:
        lenses_list.extend([
            {
                "id": "council_winner",
                "group": "council",
                "name": "議員最高票政黨",
                "icon": "l-council",
                "emoji": "📜",
                "unit": "",
                "format": "category",
                "scale": "linear",
                "domain": [0, len(categories) - 1],
                "ramp": cat_ramp,
                "categories": categories,
                "note": "彙整各鄉鎮市區所有投開票所之議員候選人得票（含原住民選區），深淺代表領先強度。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區 {year} 縣市議員選舉各政黨合計最高票政黨（深淺代表領先差距）。",
                "values": v_c_win,
            },
            {
                "id": "council_dist_winner",
                "group": "council",
                "name": "議員選區版圖（按選區強度）",
                "icon": "l-council",
                "emoji": "🏛️",
                "unit": "",
                "format": "category",
                "scale": "linear",
                "domain": [0, len(categories) - 1],
                "ramp": cat_ramp,
                "categories": categories,
                "note": f"以 {year} 年一般議員選區（T1）為單元彙總各政黨得票，色相＝最高票政黨、深淺＝該選區領先強度（淺＝激戰、深＝鐵票區）。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"按 {year} 一般議員選區彙總之最高票政黨與領先強度。",
                "values": v_cd_win,
            },
            {
                "id": "council_turnout",
                "group": "council",
                "name": "議員投票率",
                "icon": "l-turnout",
                "emoji": "🗳️",
                "unit": "",
                "format": "pct",
                "scale": "linear",
                "domain": [0.45, 0.8],
                "ramp": ["#263238", "#3b6e8c", "#5ea8a7", "#c7e9b4"],
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區 {year} 縣市議員選舉投票率（投票數 ÷ 選舉人數）。",
                "values": v_c_turn,
            },
            {
                "id": "council_ind_share",
                "group": "council",
                "name": "無黨籍議員得票率",
                "icon": "l-council",
                "emoji": "⚪",
                "unit": "",
                "format": "pct",
                "scale": "linear",
                "domain": [0.0, 0.7],
                "ramp": ["#1e293b", "#64748b", "#cbd5e1", "#f8fafc"],
                "note": "無黨籍（未經政黨推薦）議員候選人合計得票 ÷ 該區議員有效票；反映地方派系與非政黨經營勢力。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區 {year} 無黨籍議員候選人合計得票率。",
                "values": v_c_ind,
            },
            {
                "id": "council_third_share",
                "group": "council",
                "name": "第三勢力議員得票率",
                "icon": "l-council",
                "emoji": "🌀",
                "unit": "",
                "format": "pct",
                "scale": "linear",
                "domain": [0.0, 0.35],
                "ramp": ["#1a2433", "#1e6070", "#22c1c3", "#f0b429"],
                "note": "除國民黨、民進黨與無黨籍以外之所有政黨（民眾黨、時代力量、親民黨、勞動黨、新黨、社民黨、台聯、基進、綠黨、小歐盟等）議員合計得票率。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區 {year} 第三勢力政黨議員候選人合計得票率。",
                "values": v_c_third,
            },
            {
                "id": "split_bivar",
                "group": "split",
                "name": "分裂投票 2×2 結構",
                "icon": "l-split",
                "emoji": "🔀",
                "unit": "",
                "format": "category",
                "scale": "linear",
                "domain": [0, len(bivar_cats) - 1],
                "ramp": bivar_ramp,
                "categories": bivar_cats,
                "note": "2×2 雙變量對照：同時比較縣市長最高票與議員最高票政黨（橘＝市長藍×議員非藍、紫＝市長綠×議員非綠）。屬區位推論，非個人分票。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"{year} 縣市長與議員最高票政黨之 2×2 雙變量結構（標示分裂投票區）。",
                "values": v_sp_biv,
            },
            {
                "id": "split_kmt",
                "group": "split",
                "name": "國民黨 分票差（長−議）",
                "icon": "l-split",
                "emoji": "📊",
                "unit": "pp",
                "format": "float",
                "scale": "linear",
                "domain": [-30.0, 30.0],
                "ramp": ["#b554c7", "#52627a", "#e5e7eb", "#60a5fa", "#1d4ed8"],
                "note": "國民黨縣市長得票率 − 國民黨議員得票率（百分點）。正值＝市長高於議員，負值＝議員高於市長；斜線標示議員未提名或單人提名區。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"{year} 國民黨在各區的縣市長得票率減議員得票率（單位：百分點 pp）。",
                "values": v_sp_kmt,
            },
            {
                "id": "split_dpp",
                "group": "split",
                "name": "民進黨 分票差（長−議）",
                "icon": "l-split",
                "emoji": "📊",
                "unit": "pp",
                "format": "float",
                "scale": "linear",
                "domain": [-30.0, 30.0],
                "ramp": ["#d97706", "#6b7280", "#e5e7eb", "#6ee7b7", "#059669"],
                "note": "民進黨縣市長得票率 − 民進黨議員得票率（百分點）。正值＝市長高於議員，負值＝議員高於市長；斜線標示議員未提名或單人提名區。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"{year} 民進黨在各區的縣市長得票率減議員得票率（單位：百分點 pp）。",
                "values": v_sp_dpp,
            },
        ])

    if prev_towns and prev_year:
        flip_cats = [
            {"id": "kmt_to_dpp", "name": "翻盤：藍 → 綠", "color": "#10b981"},
            {"id": "dpp_to_kmt", "name": "翻盤：綠 → 藍", "color": "#2563eb"},
            {"id": "hold_kmt", "name": "維持：藍", "color": "#6b8cc7"},
            {"id": "hold_dpp", "name": "維持：綠", "color": "#5da882"},
            {"id": "other_shift", "name": "其他變動／無黨", "color": "#c084fc"},
        ]
        groups.append({"id": "swing", "name": f"跨屆消長（{year} vs {prev_year}）"})
        lenses_list.extend([
            {
                "id": "swing_mayor_flip",
                "group": "swing",
                "name": f"{p_label}板塊翻盤（{prev_year}→{year}）",
                "icon": "l-split",
                "emoji": "🔄",
                "unit": "",
                "format": "category",
                "scale": "linear",
                "domain": [0, len(flip_cats) - 1],
                "ramp": [c["color"] for c in flip_cats],
                "categories": flip_cats,
                "note": f"對照 368 鄉鎮市區 {prev_year} 與 {year} {p_label}最高票政黨變化（亮綠＝藍轉綠、亮藍＝綠轉藍）。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區 {prev_year} 至 {year} {p_label}最高票政黨翻盤與維持狀況。",
                "values": v_sw_flip,
            },
            {
                "id": "swing_kmt",
                "group": "swing",
                "name": f"國民黨 {p_label}消長（{year}−{prev_year}）",
                "icon": "l-margin",
                "emoji": "📈",
                "unit": "pp",
                "format": "float",
                "scale": "linear",
                "domain": [-25.0, 25.0],
                "ramp": ["#ef4444", "#9ca3af", "#e5e7eb", "#60a5fa", "#1d4ed8"],
                "note": f"國民黨 {year} {p_label}得票率減去 {prev_year} 得票率（百分點 pp）；正值＝成長、負值＝下滑。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區國民黨{p_label}得票率跨屆變化（{year} − {prev_year}，pp）。",
                "values": v_sw_kmt,
            },
            {
                "id": "swing_dpp",
                "group": "swing",
                "name": f"民進黨 {p_label}消長（{year}−{prev_year}）",
                "icon": "l-margin",
                "emoji": "📈",
                "unit": "pp",
                "format": "float",
                "scale": "linear",
                "domain": [-25.0, 25.0],
                "ramp": ["#ef4444", "#9ca3af", "#e5e7eb", "#34d399", "#059669"],
                "note": f"民進黨 {year} {p_label}得票率減去 {prev_year} 得票率（百分點 pp）；正值＝成長、負值＝下滑。",
                "higher_is": "neutral",
                "source": source_id,
                "description": f"各鄉鎮市區民進黨{p_label}得票率跨屆變化（{year} − {prev_year}，pp）。",
                "values": v_sw_dpp,
            },
        ])

    return {
        "year": year,
        "kind": kind,
        "prev_year": prev_year,
        "vintage": cec_payload.get("vintage") or str(year),
        "groups": groups,
        "lenses": lenses_list,
    }


def _build_village_election(year: int, cec_payload: dict, extra_parties: dict[str, dict], source_id: str) -> dict:
    cec = cec_payload["data"]
    areas_v = cec["areas"]["villages"]

    villages_m: dict[str, dict] = defaultdict(lambda: {"by_party": Counter(), "valid": 0, "ballots": 0, "electorate": 0, "stations": 0})
    villages_c: dict[str, dict] = defaultdict(lambda: {"by_party": Counter(), "valid": 0, "ballots": 0, "electorate": 0})
    villages_pr: dict[str, dict] = defaultdict(lambda: {"by_party": Counter(), "valid": 0, "ballots": 0, "electorate": 0})
    # Per-village polling-station breakdown: vkey -> station_no -> {m, mv, c, cv, pr?, prv?}
    v_stations: dict[str, dict[str, dict]] = defaultdict(dict)
    multi_stations: dict[tuple[str, str], dict] = {}
    is_nat = year in NATIONAL_YEARS

    for county, m in cec["mayors"].items():
        pids = [_party_id(c["party"], extra_parties) for c in m["candidates"]]
        for st in m["stations"]:
            v_codes = st["villages"]
            by_p = Counter()
            for pid, v in zip(pids, st["votes"]):
                if v:
                    by_p[pid] += v
            if len(v_codes) == 1:
                vkey = f"{county}{st['d']}{v_codes[0]}"
                rec = villages_m[vkey]
                rec["valid"] += st["valid"] or 0
                rec["ballots"] += st["ballots"] or 0
                rec["electorate"] += st["electorate"] or 0
                rec["stations"] += 1
                rec["by_party"].update(by_p)
                v_stations[vkey][st["station"]] = {
                    "no": st["station"],
                    "mv": st["valid"] or 0,
                    "m": dict(by_p),
                    "cv": 0,
                    "c": Counter(),
                }
            else:
                key = (county, st["station"])
                multi_stations[key] = {
                    "county": county,
                    "d": st["d"],
                    "station": st["station"],
                    "villages": [f"{county}{st['d']}{vc}" for vc in v_codes],
                    "m": {
                        "valid": st["valid"],
                        "ballots": st["ballots"],
                        "electorate": st["electorate"],
                        "by_party": dict(by_p),
                    },
                    "c": {"valid": 0, "ballots": 0, "electorate": 0, "by_party": Counter()},
                }

    for county, co in cec["councils"].items():
        for dist in co["districts"].values():
            pids = [_party_id(c["party"], extra_parties) for c in dist["candidates"]]
            for st in dist["stations"]:
                v_codes = st["villages"]
                if len(v_codes) == 1:
                    vkey = f"{county}{st['d']}{v_codes[0]}"
                    rec = villages_c[vkey]
                    rec["valid"] += st["valid"] or 0
                    rec["ballots"] += st["ballots"] or 0
                    rec["electorate"] += st["electorate"] or 0
                    srec = v_stations[vkey].get(st["station"])
                    if srec is not None:
                        srec["cv"] += st["valid"] or 0
                    for pid, v in zip(pids, st["votes"]):
                        if v:
                            rec["by_party"][pid] += v
                            if srec is not None:
                                srec["c"][pid] += v
                else:
                    key = (county, st["station"])
                    if key in multi_stations:
                        crec = multi_stations[key]["c"]
                        crec["valid"] += st["valid"] or 0
                        crec["ballots"] += st["ballots"] or 0
                        crec["electorate"] += st["electorate"] or 0
                        for pid, v in zip(pids, st["votes"]):
                            if v:
                                crec["by_party"][pid] += v

    if is_nat:
        for county, pm in (cec.get("pr") or {}).items():
            pids = [_party_id(c["party"], extra_parties) for c in pm["candidates"]]
            for st in pm["stations"]:
                v_codes = st["villages"]
                if len(v_codes) == 1:
                    vkey = f"{county}{st['d']}{v_codes[0]}"
                    rec = villages_pr[vkey]
                    rec["valid"] += st["valid"] or 0
                    rec["ballots"] += st["ballots"] or 0
                    rec["electorate"] += st["electorate"] or 0
                    srec = v_stations[vkey].get(st["station"])
                    if srec is not None:
                        srec["prv"] = (srec.get("prv") or 0) + (st["valid"] or 0)
                        if "pr" not in srec:
                            srec["pr"] = Counter()
                    for pid, v in zip(pids, st["votes"]):
                        if v:
                            rec["by_party"][pid] += v
                            if srec is not None:
                                srec["pr"][pid] += v

    villages_out: dict[str, dict] = {}
    for vkey in sorted(set(villages_m) | set(villages_c) | set(villages_pr)):
        meta = areas_v.get(vkey) or {}
        mr = villages_m.get(vkey)
        cr = villages_c.get(vkey)
        prr = villages_pr.get(vkey) if is_nat else None
        st_rows = []
        for sno in sorted(v_stations.get(vkey) or {}):
            sr = v_stations[vkey][sno]
            row = {
                "no": sr["no"],
                "mv": sr["mv"],
                "m": sr["m"],
                "cv": sr["cv"],
                "c": dict(sr["c"]),
            }
            if is_nat and "pr" in sr:
                row["prv"] = sr.get("prv") or 0
                row["pr"] = dict(sr["pr"])
            st_rows.append(row)
        v_entry = {
            "name": meta.get("name"),
            "m": {
                "valid": mr["valid"],
                "ballots": mr["ballots"],
                "electorate": mr["electorate"],
                "by_party": dict(mr["by_party"]),
            } if mr else None,
            "c": {
                "valid": cr["valid"],
                "ballots": cr["ballots"],
                "electorate": cr["electorate"],
                "by_party": dict(cr["by_party"]),
            } if cr else None,
            "s": st_rows,
        }
        if is_nat:
            v_entry["pr"] = {
                "valid": prr["valid"],
                "ballots": prr["ballots"],
                "electorate": prr["electorate"],
                "by_party": dict(prr["by_party"]),
            } if prr else None
        villages_out[vkey] = v_entry

    multi_out = []
    for _, item in sorted(multi_stations.items()):
        item["c"]["by_party"] = dict(item["c"]["by_party"])
        multi_out.append(item)

    return {
        "version": 1,
        "year": year,
        "kind": "national" if is_nat else "local",
        "vintage": cec_payload.get("vintage"),
        "sources": [source_id],
        "note": "單一村里對應投開票所直接加總；跨多村里共設之投開票所不拆分估算，另列於 multi_village_stations。",
        "villages": villages_out,
        "multi_village_stations": multi_out,
    }


def build() -> None:
    world = load_interim("_world")
    cec_2026_payload = load_interim_payload("cec_2026")
    cec_hist_payload = load_interim_payload("cec_history")
    cec_nat_payload = load_interim_payload("cec_national")
    ris = load_interim("ris_population")

    hist_years = cec_hist_payload["data"]["years"]
    nat_years = cec_nat_payload["data"]["years"]
    year_inputs: list[tuple[int, dict, str]] = []
    for y in YEARS:
        if y == 2026:
            year_inputs.append((2026, cec_2026_payload, "cec_2026"))
        elif y in NATIONAL_YEARS:
            yd = nat_years[str(y)]
            payload = {
                "vintage": yd["vintage"],
                "files": cec_nat_payload.get("files") or ["votedata.zip"],
                "data": {**yd, "retrieved": cec_nat_payload["data"].get("retrieved")},
            }
            year_inputs.append((y, payload, "cec_national"))
        else:
            yd = hist_years[str(y)]
            payload = {
                "vintage": yd["vintage"],
                "files": cec_hist_payload.get("files") or ["votedata.zip"],
                "data": {**yd, "retrieved": cec_hist_payload["data"].get("retrieved")},
            }
            year_inputs.append((y, payload, "cec_history"))

    # Track previous election of the SAME kind (local->local, national->national) for Swing lenses
    prev_by_kind: dict[str, tuple[int, dict]] = {}
    years_index: list[dict] = []

    for year, payload, source_id in year_inputs:
        kind = "national" if year in NATIONAL_YEARS else "local"
        prev_year, prev_election_doc = prev_by_kind.get(kind, (None, None))

        election_doc, extra_parties, _ = _build_county_election(year, payload, ris, source_id, prev_year=prev_year)
        lenses_doc = _build_township_lenses(
            year, world, payload, extra_parties, election_doc, source_id, prev_election_doc=prev_election_doc,
        )
        villages_doc = _build_village_election(year, payload, extra_parties, source_id)

        write_web(f"elections/{year}.json", election_doc)
        write_web(f"lenses/{year}.json", lenses_doc)
        write_web(f"villages/{year}.json", villages_doc)

        if year == DEFAULT_YEAR:
            write_web("election.json", election_doc)
            write_web("lenses.json", lenses_doc)
            write_web("election_villages.json", villages_doc)

        years_index.append({
            "year": year,
            "kind": kind,
            "label": f"{year} {'總統' if kind == 'national' else '地方'}",
            "prev_year": prev_year,
            "date": election_doc.get("date"),
            "vintage": election_doc.get("vintage"),
            "summary": election_doc.get("summary"),
            "parties": len(election_doc["parties"]),
            "lenses": len(lenses_doc["lenses"]),
            "villages": len(villages_doc["villages"]),
        })
        print(
            f"    [{year} {kind}] {len(election_doc['mayors'])} counties, {len(election_doc['parties'])} parties, "
            f"{len(lenses_doc['lenses'])} lenses, {len(villages_doc['villages'])} villages"
        )
        prev_by_kind[kind] = (year, election_doc)

    write_web("election_years.json", {
        "version": 1,
        "default_year": DEFAULT_YEAR,
        "years": years_index,
    })


def check(web_dir: Path) -> list[tuple[str, str]]:
    """Validate election.json and election_villages.json when present."""
    lines: list[tuple[str, str]] = []
    p = web_dir / "election.json"
    if not p.exists():
        lines.append(("NOTE", "election.json: missing (not built yet)"))
        return lines
    doc = json.loads(p.read_text(encoding="utf-8"))
    pids = {x["id"] for x in doc.get("parties", []) if isinstance(x, dict) and "id" in x}
    mayors = doc.get("mayors") or {}
    councils = doc.get("councils") or {}
    if len(mayors) != 22 or len(councils) != 22:
        lines.append(("FAIL", f"election.json: expected 22 counties, got mayors={len(mayors)} councils={len(councils)}"))
    else:
        elected_m = sum(1 for m in mayors.values() for c in m["candidates"] if c.get("elected"))
        elected_c = sum(v["seats"] for co in councils.values() for v in co["by_party"].values())
        bad_p = [
            c["party"]
            for m in mayors.values()
            for c in m["candidates"]
            if c.get("party") not in pids
        ]
        if bad_p:
            lines.append(("FAIL", f"election.json: unknown party ids {bad_p[:5]}"))
        elif elected_m != 22:
            lines.append(("FAIL", f"election.json: expected 22 elected mayors, got {elected_m}"))
        else:
            lines.append(("PASS", f"election.json: 22 mayors, {elected_c} council seats, {len(pids)} parties"))

    vp = web_dir / "election_villages.json"
    if not vp.exists():
        lines.append(("NOTE", "election_villages.json: missing"))
    else:
        vdoc = json.loads(vp.read_text(encoding="utf-8"))
        vs = vdoc.get("villages") or {}
        bad_keys = [k for k in vs if not re.fullmatch(r"\d{11}", k)]
        if bad_keys:
            lines.append(("FAIL", f"election_villages.json: {len(bad_keys)} non-11-digit village keys"))
        else:
            lines.append((
                "PASS",
                f"election_villages.json: {len(vs)} villages, {len(vdoc.get('multi_village_stations') or [])} multi-village stations",
            ))
    return lines
