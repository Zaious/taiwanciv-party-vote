"""One-off (2026-12-01): turn i-am-alvin/taiwanciv's built web/data into the election-only base.

The fork was taken without raw/interim data (those are re-downloaded by the pipeline and this session had no
network to the publishers), so the socio-economic fields are removed from the already-built JSON here instead
of by rebuilding. Once the slim cities/states builders exist (see docs/PLAN.md), rebuild with the pipeline and
delete this script.

Kept: world.json (terrain, land cover, rivers, counties, townships), infrastructure.json (roads/rail/ports/airports,
geography; keep-or-drop still undecided), cities/states/nation reduced to identity, position and population.
"""
import json
from pathlib import Path

WEB = Path(__file__).resolve().parents[1] / "web" / "data"
DROP_FILES = ["citizens", "counties", "disasters", "districts", "lenses", "resources", "trade", "wonders"]
CITY_KEEP = ["id", "name", "full", "name_en", "seat", "states", "metro", "capital", "x", "y", "cell", "population",
             "counties", "footprint"]
STATE_KEEP = ["fips", "abbr", "name", "name_en", "population", "label"]


def main():
    for name in DROP_FILES:
        p = WEB / f"{name}.json"
        if p.exists():
            p.unlink()
            print("removed", p.name)
    cities = json.loads((WEB / "cities.json").read_text())
    cities = [{k: c.get(k) for k in CITY_KEEP if k in c} | {"yields": {}} for c in cities]
    (WEB / "cities.json").write_text(json.dumps(cities, ensure_ascii=False, separators=(",", ":")))
    states = json.loads((WEB / "states.json").read_text())
    states = [{k: s.get(k) for k in STATE_KEEP if k in s} for s in states]
    (WEB / "states.json").write_text(json.dumps(states, ensure_ascii=False, separators=(",", ":")))
    nation = json.loads((WEB / "nation.json").read_text())
    n = nation.get("nation", {})
    nation = {"vintage": "戶籍人口 2025 年底", "year": 2026, "currency": nation.get("currency"),
              "country": nation.get("country"), "nation": {"population": n.get("population"), "yields": {}},
              "yields": [], "industries": {}}
    (WEB / "nation.json").write_text(json.dumps(nation, ensure_ascii=False, separators=(",", ":")))
    print("slimmed cities.json, states.json, nation.json")


if __name__ == "__main__":
    main()
