"""pipeline.check on a tiny synthetic v2 dataset (a 3×2 grid, election-only slim schema)."""

import copy
import json
import math
import tempfile
import unittest
from pathlib import Path

from pipeline import check

HEX_AREA = 1.5 * math.sqrt(3) * 25.0**2


def dataset():
    """Grid 3×2: cells 0, 1, 3, 4 are state 0 (counties 0/1), cell 2 is ocean, cell 5 foreign."""
    owner = [0, 0, -1, 0, 0, -2]
    world = {
        "version": 2, "grid": {"radius": 25.0, "cols": 3, "rows": 2}, "width": 120.0, "height": 60.0, "margin": 0,
        "owner": owner, "county": [0, 0, -1, 1, 1, -1], "elev": [10, 20, -50, 30, 40, 100],
        "water": [0, 0, 1, 0, 0, 0], "relief": [0, 1, 0, 0, 2, 1], "cover": [1, 7, 0, 9, 5, 0],
        "pct": {k: [50 if k == "forest" and o >= 0 else 0 for o in owner] for k in check.PCT_KEYS},
        "tables": {
            "water": [{"id": i, "name": n} for i, n in enumerate(["Land", "Ocean", "Coast", "Lake"])],
            "relief": [{"id": i, "name": n} for i, n in enumerate(["Flat", "Hills", "Mountains", "Peaks"])],
            "cover": [{"id": 0, "key": "none", "name": "None"}]
            + [{"id": i, "key": k, "name": k, "color": "#123456"} for i, k in enumerate(check.COVER_KEYS) if i],
        },
        "states": [{"fips": "63000", "abbr": "TPE", "name": "臺北市"}, {"fips": "65000", "abbr": "NWT", "name": "新北市"}],
        "counties": [{"geoid": "10002010", "name": "A Town"}, {"geoid": "10002020", "name": "B Town"}],
        "rivers": [{"name": "Big", "rank": 1, "pts": [1.0, 1.0, 50.0, 30.0]}],
    }
    cities = [
        {"id": "63000", "name": "臺北市", "full": "臺北市 Taipei", "states": ["TPE"], "metro": True, "capital": True,
         "x": 1.0, "y": 1.0, "cell": 0, "population": 1000, "counties": ["10002010"], "footprint": [0, 1], "yields": {}},
        {"id": "65000", "name": "新北市", "full": "新北市 New Taipei", "states": ["NWT"], "metro": True, "capital": False,
         "x": 40.0, "y": 40.0, "cell": 4, "population": 10, "counties": ["10002020"], "footprint": [3, 4], "yields": {}},
    ]
    states = [
        {"fips": "63000", "abbr": "TPE", "name": "臺北市", "population": 1000,
         "label": {"x": 10, "y": 10, "angle": 0, "size": 12}},
        {"fips": "65000", "abbr": "NWT", "name": "新北市", "population": 10, "label": None},
    ]
    nation = {
        "vintage": "戶籍人口 2025 年底", "year": 2025, "currency": "TWD",
        "country": {"name": "臺灣", "name_en": "Taiwan", "abbr": "TW"},
        "nation": {"population": 1010, "yields": {}}, "yields": [], "industries": {},
    }
    # Population 1000 + 2000 spread as density over full-land cells → conserves exactly.
    d0, d1 = 1000 / (2 * HEX_AREA), 2000 / (2 * HEX_AREA)
    lenses = {
        "vintage": "2026", "groups": [{"id": "people", "name": "People"}],
        "lenses": [{"id": "density", "group": "people", "name": "Population", "icon": "l-people", "emoji": "*",
                    "unit": "people / km²", "format": "float", "scale": "log", "domain": [1, 2000],
                    "ramp": ["#000000", "#ffffff"], "higher_is": "neutral", "source": "ris_population",
                    "description": "d", "values": [d0, d0, None, d1, d1, None]}],
    }
    sources = [{
        "id": "ris_population", "title": "RIS", "publisher": "MOI", "homepage": "h", "license": "od",
        "description": "d", "used_for": ["population"], "vintage": "2025",
        "files": [{"file": "a", "url": "u", "retrieved": "t", "sha256": "s", "bytes": 1}],
    }]
    interim = {
        "_world": {"data": {"counties": ["10002010", "10002020"], "county_samples": [[0] * 7, [0] * 7, [], [1] * 7, [1] * 7, []]}},
        "ris_population": {"data": {"towns": {"10002010": {"pop": [1000.0]}, "10002020": {"pop": [2000.0]}}}},
    }
    return {
        "world.json": world, "cities.json": cities, "states.json": states,
        "nation.json": nation, "lenses.json": lenses, "sources.json": sources,
    }, interim


class CheckTest(unittest.TestCase):
    def run_check(self, web, interim):
        with tempfile.TemporaryDirectory() as tmp:
            wd, idir = Path(tmp) / "web", Path(tmp) / "interim"
            wd.mkdir()
            idir.mkdir()
            for name, doc in web.items():
                if doc is not None:
                    (wd / name).write_text(json.dumps(doc))
            for name, doc in interim.items():
                (idir / f"{name}.json").write_text(json.dumps(doc))
            return check.run(wd, idir, quiet=True)

    def levels(self, rep, level):
        return [m for lv, m in rep.lines if lv == level]

    def test_clean_dataset_passes(self):
        rep = self.run_check(*dataset())
        self.assertEqual(self.levels(rep, "FAIL"), [])
        self.assertEqual(self.levels(rep, "WARN"), [])
        self.assertTrue(any("density conservation" in m and "100.00%" in m for m in self.levels(rep, "PASS")))

    def test_missing_optional_is_a_note(self):
        web, interim = dataset()
        web["lenses.json"] = None
        rep = self.run_check(web, interim)
        self.assertFalse(rep.failed)
        notes = " | ".join(self.levels(rep, "NOTE"))
        self.assertIn("lenses.json", notes)

    def test_missing_required_fails(self):
        web, interim = dataset()
        web["states.json"] = None
        self.assertTrue(self.run_check(web, interim).failed)

    def test_v1_world_fails(self):
        web, interim = dataset()
        del web["world.json"]["version"]
        rep = self.run_check(web, interim)
        self.assertTrue(any("version" in m for m in self.levels(rep, "FAIL")))

    def test_contract_violations(self):
        cases = {
            "lens value on water": lambda w: w["lenses.json"]["lenses"][0]["values"].__setitem__(2, 5.0),
            "lens wrong length": lambda w: w["lenses.json"]["lenses"][0]["values"].pop(),
            "owner out of range": lambda w: w["world.json"]["owner"].__setitem__(0, 7),
            "relief on water": lambda w: w["world.json"]["relief"].__setitem__(2, 2),
            "pct over 100": lambda w: w["world.json"]["pct"]["crop"].__setitem__(0, 90),
            "cities unsorted": lambda w: w["cities.json"].reverse(),
            "duplicate city id": lambda w: w["cities.json"][1].__setitem__("id", "63000"),
            "state order": lambda w: w["states.json"].reverse(),
            "sources without sha": lambda w: w["sources.json"][0]["files"][0].pop("sha256"),
            "string population": lambda w: w["nation.json"]["nation"].__setitem__("population", "1000"),
            "water above sea level": lambda w: w["world.json"]["elev"].__setitem__(2, 500),
            "state missing population": lambda w: w["states.json"][0].pop("population"),
            "nation missing population": lambda w: w["nation.json"]["nation"].pop("population"),
            "pct lens as percent": lambda w: w["lenses.json"]["lenses"].append(
                {**w["lenses.json"]["lenses"][0], "id": "share", "format": "pct", "scale": "linear",
                 "values": [50.0, 20.0, None, 10.0, 5.0, None]}),
            "city in unknown state": lambda w: w["cities.json"][0].__setitem__("states", ["ZZ"]),
            "metro not a bool": lambda w: w["cities.json"][0].__setitem__("metro", "yes"),
            "capital not a bool": lambda w: w["cities.json"][1].__setitem__("capital", 0),
            "river rank not int": lambda w: w["world.json"]["rivers"][0].__setitem__("rank", "x"),
            "pct on foreign cell": lambda w: w["world.json"]["pct"]["forest"].__setitem__(5, 30),
            "footprint without own cell": lambda w: w["cities.json"][0].__setitem__("footprint", [1]),
            "footprint unsorted": lambda w: w["cities.json"][0].__setitem__("footprint", [1, 0]),
            "footprint on water": lambda w: w["cities.json"][0].__setitem__("footprint", [0, 2]),
            "city missing footprint": lambda w: w["cities.json"][0].pop("footprint"),
            "county geoid not a string": lambda w: w["cities.json"][0].__setitem__("counties", [1001]),
        }
        for label, mutate in cases.items():
            web, interim = dataset()
            web = copy.deepcopy(web)
            mutate(web)
            with self.subTest(label):
                self.assertTrue(self.run_check(web, interim).failed, label)

    def test_quality_warnings(self):
        web, interim = dataset()
        web["cities.json"][1]["cell"] = 0  # shares first city's cell
        web["cities.json"][1]["footprint"] = [0, 3, 4]
        web["lenses.json"]["lenses"][0]["values"][0] *= 3  # breaks conservation
        web["world.json"]["rivers"].append({"name": "Lost", "rank": 5, "pts": [-500.0, -500.0, -400.0, -450.0]})
        rep = self.run_check(web, interim)
        warns = " | ".join(self.levels(rep, "WARN"))
        self.assertFalse(rep.failed)
        for text in ("density conservation", "more than one city", "outside the map"):
            self.assertIn(text, warns)

    def test_city_on_water_and_null_lens_share(self):
        web, interim = dataset()
        web["cities.json"][1]["cell"] = 2
        web["cities.json"][1]["footprint"] = [2, 3, 4]
        web["lenses.json"]["lenses"][0]["values"][3] = None
        rep = self.run_check(web, interim)
        warns = " | ".join(self.levels(rep, "WARN"))
        self.assertIn("non-land cells: 1", warns)
        self.assertIn("lens density: 25.0%", warns)

    def test_partial_land_share(self):
        """Cells half covered by county samples count half their area."""
        web, interim = dataset()
        interim["_world"]["data"]["county_samples"][0] = [0, 0, 0, -1, -1, -1, 0]  # 4/7 land
        rep = self.run_check(web, interim)
        self.assertTrue(any("density conservation" in m for m in self.levels(rep, "WARN")))

    def _add_unsampled_county(self, web, interim, pop):
        interim["_world"]["data"]["counties"].append("10002030")
        web["world.json"]["counties"].append({"geoid": "10002030", "name": "C Town"})
        interim["ris_population"]["data"]["towns"]["10002030"] = {"pop": [pop]}

    def test_unsampled_county_placed_is_noted(self):
        web, interim = dataset()
        self._add_unsampled_county(web, interim, 1000.0)
        web["lenses.json"]["lenses"][0]["values"][0] *= 2
        web["lenses.json"]["lenses"][0]["values"][1] *= 2
        rep = self.run_check(web, interim)
        self.assertTrue(any("hit by no sample" in m and "consistent" in m for m in self.levels(rep, "NOTE")))

    def test_dropped_unsampled_county_warns(self):
        web, interim = dataset()
        self._add_unsampled_county(web, interim, 5.0)
        rep = self.run_check(web, interim)
        self.assertTrue(any("density conservation" in m for m in self.levels(rep, "PASS")))
        self.assertTrue(any("hit by no sample" in m for m in self.levels(rep, "WARN")))


if __name__ == "__main__":
    unittest.main()
