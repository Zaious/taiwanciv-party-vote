"""Validate web/data/*.json against docs/DATA_CONTRACTS.md (v2) and report data quality.

    uv run python -m pipeline check

Part 1 checks each file's shape: required keys, types, per-cell array lengths
and value ranges, cross references (lens sources, resource types, state order).
Part 2 is a data-quality report: population conservation of the density lens,
cities on water or sharing a cell, null yields, rivers outside the map, counties
missing from the hex sampling and per-lens null shares.

Every line is PASS, WARN or FAIL (NOTE for information). The exit code is 1 if
anything FAILed. WARN thresholds are the constants below.

Part 3 runs builder-level checks: any module in pipeline/build/ may define

    def check(web_dir: Path) -> list[tuple[str, str]]   # [(level, message)], level in PASS/NOTE/WARN/FAIL

to validate the files it PRODUCES, so a new builder never has to edit this file. It is discovered
automatically (see run_builder_checks); a missing output should be reported as a NOTE (or WARN), not a FAIL,
unless the file is required. A check that raises is reported as a FAIL with the error.
"""

from __future__ import annotations

import json
import math
import re
from collections import Counter, defaultdict
from pathlib import Path

from .core.paths import INTERIM, WEB_DATA

# Density lens total vs ACS county total. Tight because lenses.py uses the same
# land-share formula, so this mainly catches dropped or double-counted people.
CONSERVATION_TOLERANCE = 0.005
LENS_NULL_WARN = 0.05  # share of Taiwanese cells with a null lens value
CONUS_EXCLUDE = {"02", "15", "60", "66", "69", "72", "78"}  # AK, HI, territories

REQUIRED = ["world.json", "cities.json", "states.json", "nation.json", "sources.json"]
OPTIONAL = ["lenses.json"]

WATER_IDS = range(0, 4)
RELIEF_IDS = range(0, 4)
COVER_KEYS = [
    "none", "forest_deciduous", "forest_evergreen", "forest_mixed", "scrub", "grassland",
    "pasture", "cropland", "wetland", "urban", "barren", "ice",
]
PCT_KEYS = ["forest", "crop", "pasture", "grass", "shrub", "wetland", "developed"]
LENS_FORMATS = {"int", "usd", "pct", "float", "minutes", "years", "category"}
LENS_SCALES = {"log", "linear"}
HIGHER_IS = {"good", "bad", "neutral"}
COLOR = re.compile(r"^#[0-9a-fA-F]{3}([0-9a-fA-F]{3})?([0-9a-fA-F]{2})?$")


# ---------------------------------------------------------------- reporting


class Report:
    """Collects PASS/WARN/FAIL/NOTE lines and prints them as they come."""

    def __init__(self, quiet: bool = False):
        self.lines: list[tuple[str, str]] = []
        self.quiet = quiet

    def _add(self, level: str, msg: str) -> None:
        self.lines.append((level, msg))
        if not self.quiet:
            print(f"  {level:4}  {msg}")

    def ok(self, msg):
        self._add("PASS", msg)

    def warn(self, msg):
        self._add("WARN", msg)

    def fail(self, msg):
        self._add("FAIL", msg)

    def note(self, msg):
        self._add("NOTE", msg)

    def section(self, title):
        if not self.quiet:
            print(f"\n[{title}]")

    def count(self, level: str) -> int:
        return sum(1 for lv, _ in self.lines if lv == level)

    @property
    def failed(self) -> bool:
        return self.count("FAIL") > 0


def is_int(v) -> bool:
    return isinstance(v, int) and not isinstance(v, bool)


def is_num(v) -> bool:
    return isinstance(v, (int, float)) and not isinstance(v, bool) and math.isfinite(v)


def _sample(items, n=5) -> str:
    items = list(items)
    more = f" … (+{len(items) - n})" if len(items) > n else ""
    return ", ".join(str(x) for x in items[:n]) + more


def need_keys(r: Report, what: str, obj, keys) -> bool:
    """FAIL (once per object kind) if `obj` is not a dict or lacks keys. Returns True if all present."""
    if not isinstance(obj, dict):
        r.fail(f"{what}: expected an object, got {type(obj).__name__}")
        return False
    missing = [k for k in keys if k not in obj]
    if missing:
        r.fail(f"{what}: missing {', '.join(missing)}")
        return False
    return True


def check_cells(r: Report, name: str, arr, n: int, lo=None, hi=None, *, kind="int") -> bool:
    """A per-cell array: length n, every value an int (or number) within [lo, hi]."""
    if not isinstance(arr, list) or len(arr) != n:
        got = len(arr) if isinstance(arr, list) else type(arr).__name__
        r.fail(f"{name}: expected {n} values, got {got}")
        return False
    test = is_int if kind == "int" else is_num
    bad = [i for i, v in enumerate(arr) if not test(v) or (lo is not None and v < lo) or (hi is not None and v > hi)]
    if bad:
        r.fail(f"{name}: {len(bad)} values not {kind} in [{lo}, {hi}] (cells {_sample(bad)}; e.g. {arr[bad[0]]!r})")
        return False
    return True


# ---------------------------------------------------------------- validators


def check_world(r: Report, w) -> dict | None:
    """Validate world.json. Returns a small context (n, owner, states, …) for the other checks, or None."""
    if not isinstance(w, dict):
        r.fail("world.json: not an object")
        return None
    fails_before = r.count("FAIL")
    if w.get("version") != 2:
        r.fail(f"world.json: version is {w.get('version')!r}, expected 2 (still v1?)")
    if not need_keys(r, "world.json grid", w.get("grid"), ["radius", "cols", "rows"]):
        return None
    g = w["grid"]
    if not (is_num(g["radius"]) and g["radius"] > 0 and is_int(g["cols"]) and is_int(g["rows"]) and g["cols"] > 0 and g["rows"] > 0):
        r.fail(f"world.json grid: bad values {g}")
        return None
    n = g["cols"] * g["rows"]
    need_keys(r, "world.json", w, ["width", "height", "margin", "owner", "county", "elev", "water", "relief", "cover", "pct", "tables", "states", "counties", "rivers"])
    for k in ("width", "height", "margin"):
        if k in w and not is_num(w[k]):
            r.fail(f"world.json {k}: not a number ({w[k]!r})")

    states, counties = w.get("states") or [], w.get("counties") or []
    if not all(isinstance(s, dict) and {"fips", "abbr", "name"} <= s.keys() for s in states):
        r.fail("world.json states: every entry needs fips, abbr, name")
    if not all(isinstance(c, dict) and {"geoid", "name"} <= c.keys() for c in counties):
        r.fail("world.json counties: every entry needs geoid, name")

    ok = True
    owner = w.get("owner")
    ok &= check_cells(r, "world.json owner", owner, n, -2, len(states) - 1)
    ok &= check_cells(r, "world.json county", w.get("county"), n, -1, len(counties) - 1)
    ok &= check_cells(r, "world.json elev", w.get("elev"), n)
    if "elev_max" in w:
        ok &= check_cells(r, "world.json elev_max", w["elev_max"], n, 0, 9000)
    water = w.get("water")
    if "water" in w:
        ok &= check_cells(r, "world.json water", water, n, 0, 3)
    if "relief" in w:
        ok &= check_cells(r, "world.json relief", w["relief"], n, 0, 3)
    if "cover" in w:
        ok &= check_cells(r, "world.json cover", w["cover"], n, 0, len(COVER_KEYS) - 1)
    owner_ok = isinstance(owner, list) and len(owner) == n and all(is_int(v) for v in owner)

    if owner_ok and isinstance(water, list) and len(water) == n:
        wet_land = sum(1 for o, wt in zip(owner, water) if o != -1 and wt != 0)
        dry_water = sum(1 for o, wt in zip(owner, water) if o == -1 and wt == 0)
        if wet_land or dry_water:
            r.warn(f"world.json: owner/water disagree on {wet_land} land cells with water>0 and {dry_water} water cells with water=0")
        if isinstance(w.get("relief"), list) and len(w["relief"]) == n:
            bad = sum(1 for wt, rl in zip(water, w["relief"]) if is_int(wt) and wt != 0 and rl != 0)
            if bad:
                r.fail(f"world.json relief: {bad} water cells have relief != 0")
        elev = w.get("elev")
        if isinstance(elev, list) and len(elev) == n:
            high = [i for i, (wt, e) in enumerate(zip(water, elev)) if is_int(wt) and wt != 0 and is_num(e) and e > 0]
            if high:
                r.fail(f"world.json elev: {len(high)} water cells have elev > 0 (water elev is mean depth, <= 0; cells {_sample(high)})")

    pct = w.get("pct")
    if "pct" in w:
        if need_keys(r, "world.json pct", pct, PCT_KEYS):
            for k in PCT_KEYS:
                ok &= check_cells(r, f"world.json pct.{k}", pct[k], n, 0, 100)
            if owner_ok and all(isinstance(pct[k], list) and len(pct[k]) == n for k in PCT_KEYS):
                over = [i for i in range(n) if sum(pct[k][i] or 0 for k in PCT_KEYS if is_num(pct[k][i])) > 100 + len(PCT_KEYS)]
                outside = [i for i in range(n) if owner[i] < 0 and any(pct[k][i] for k in PCT_KEYS)]
                if over:
                    r.fail(f"world.json pct: {len(over)} cells sum above 100% (cells {_sample(over)})")
                if outside:
                    r.fail(f"world.json pct: {len(outside)} non-Taiwanese cells have non-zero land-cover shares (must be 0)")

    tables = w.get("tables")
    if "tables" in w and need_keys(r, "world.json tables", tables, ["water", "relief", "cover"]):
        for t, ids in (("water", WATER_IDS), ("relief", RELIEF_IDS)):
            got = sorted(e.get("id") for e in tables[t] if isinstance(e, dict))
            if got != list(ids) or not all("name" in e for e in tables[t]):
                r.fail(f"world.json tables.{t}: expected ids {list(ids)} with names, got {got}")
        bad = [e for e in tables["cover"] if not isinstance(e, dict) or not is_int(e.get("id")) or not 0 <= e["id"] < len(COVER_KEYS)
               or e.get("key") != COVER_KEYS[e["id"]] or "name" not in e or (e["id"] and not COLOR.match(str(e.get("color", ""))))]
        if bad:
            r.fail(f"world.json tables.cover: {len(bad)} entries don't match the fixed cover ids/keys or lack name/color: {_sample(bad, 2)}")

    rivers = w.get("rivers") or []
    bad = [i for i, rv in enumerate(rivers) if not isinstance(rv, dict) or not {"name", "rank", "pts"} <= rv.keys()
           or not is_int(rv["rank"]) or not isinstance(rv["pts"], list) or len(rv["pts"]) < 4 or len(rv["pts"]) % 2 or not all(is_num(v) for v in rv["pts"])]
    if bad:
        r.fail(f"world.json rivers: {len(bad)} malformed (need name, int rank, pts=[x0,y0,x1,y1,…])")

    if ok and r.count("FAIL") == fails_before:
        r.ok(f"world.json: {g['cols']}×{g['rows']} grid, {len(states)} states, {len(counties)} counties, {len(rivers)} rivers")
    return {
        "n": n, "grid": g, "owner": owner if owner_ok else None, "states": states, "counties": counties,
        "width": w.get("width"), "height": w.get("height"), "rivers": rivers,
        "scale": ((w.get("projection") or {}).get("scale") or 1.0),  # map units per real km
    }


def check_cities(r: Report, cities, ctx: dict | None) -> None:
    if not isinstance(cities, list) or not cities:
        r.fail("cities.json: expected a non-empty list")
        return
    keys = ["id", "name", "full", "states", "metro", "capital", "x", "y", "cell", "population", "counties", "footprint"]
    fails_before = r.count("FAIL")
    missing = Counter(k for c in cities for k in keys if not isinstance(c, dict) or k not in c)
    if missing:
        r.fail(f"cities.json: missing keys {dict(missing)} (counts of cities)")
    ids = Counter(c.get("id") for c in cities)
    dup = [i for i, k in ids.items() if k > 1]
    if dup:
        r.fail(f"cities.json: duplicate ids {_sample(dup)}")
    bad_id = [c.get("id") for c in cities if not (isinstance(c.get("id"), str) and re.fullmatch(r"\d{5}", c["id"]))]
    if bad_id:
        r.fail(f"cities.json: ids must be 5-digit COUNTYCODE strings: {_sample(bad_id)}")
    pops = [c.get("population") for c in cities]
    if any(not is_num(p) or p <= 0 for p in pops):
        r.fail("cities.json: every city needs a positive population")
    elif pops != sorted(pops, reverse=True):
        r.fail("cities.json: not sorted by population, descending")
    capitals = [c.get("name") for c in cities if c.get("capital") is True]
    if len(capitals) != 1:
        r.warn(f"cities.json: expected exactly one capital (臺北市), found {capitals}")
    n = ctx["n"] if ctx else None
    abbrs = {s.get("abbr") for s in ctx["states"] if isinstance(s, dict)} if ctx and ctx["states"] else None
    for c in cities:
        what = f"cities.json {c.get('id')} {c.get('name')}"
        if not (is_num(c.get("x")) and is_num(c.get("y"))):
            r.fail(f"{what}: x/y must be numbers")
        if not is_int(c.get("cell")) or (n is not None and not 0 <= c["cell"] < n):
            r.fail(f"{what}: cell {c.get('cell')!r} out of range")
        if not isinstance(c.get("states"), list) or not c.get("states"):
            r.fail(f"{what}: states must be a non-empty list")
        elif abbrs is not None and not set(c["states"]) <= abbrs:
            r.fail(f"{what}: states {sorted(set(map(str, c['states'])) - abbrs)} are not world.json state abbrs")
        if not (isinstance(c.get("metro"), bool) and isinstance(c.get("capital"), bool)):
            r.fail(f"{what}: metro and capital must be true/false")
        _check_city_view(r, what, c, ctx)
        if r.count("FAIL") - fails_before > 20:
            r.fail("cities.json: too many errors, stopping")
            return
    if r.count("FAIL") == fails_before:
        r.ok(f"cities.json: {len(cities)} cities, footprints {sum(len(c.get('footprint') or []) for c in cities)} hexes")


def _check_city_view(r: Report, what: str, c: dict, ctx: dict | None) -> None:
    """counties and footprint of one city."""
    fp = c.get("footprint")
    if not (isinstance(fp, list) and fp and all(is_int(v) for v in fp) and fp == sorted(set(fp))):
        r.fail(f"{what}: footprint must be a non-empty sorted list of distinct cell ints")
    else:
        if c.get("cell") not in fp:
            r.fail(f"{what}: footprint does not include the city's own cell {c.get('cell')}")
        owner = ctx["owner"] if ctx else None
        if owner and any(not 0 <= v < ctx["n"] or owner[v] < 0 for v in fp):
            r.fail(f"{what}: footprint has cells that are not Taiwanese land")
    cs = c.get("counties")
    if not (isinstance(cs, list) and all(isinstance(g, str) and re.fullmatch(r"\d{8}", g) for g in cs)):
        r.fail(f"{what}: counties must be a list of 8-digit TOWNCODE strings")


def check_states(r: Report, states, ctx: dict | None) -> None:
    if not isinstance(states, list) or not states:
        r.fail("states.json: expected a non-empty list")
        return
    fails_before = r.count("FAIL")
    if ctx and [s.get("fips") for s in states] != [s.get("fips") for s in ctx["states"]]:
        r.fail("states.json: not in the same order (fips) as world.json states")
    for s in states:
        what = f"states.json {s.get('abbr') if isinstance(s, dict) else s!r}"
        if not need_keys(r, what, s, ["fips", "abbr", "name", "population"]):
            continue
        if not (is_num(s["population"]) and s["population"] > 0):
            r.fail(f"{what}: population must be a positive number, got {s['population']!r}")
        lab = s.get("label")
        if lab is not None and not (isinstance(lab, dict) and all(is_num(lab.get(k)) for k in ("x", "y", "angle", "size"))):
            r.fail(f"{what}: label must be {{x, y, angle, size}} numbers")
        if r.count("FAIL") - fails_before > 20:
            r.fail("states.json: too many errors, stopping")
            return
    if r.count("FAIL") == fails_before:
        r.ok(f"states.json: {len(states)} states")


def check_nation(r: Report, nat) -> None:
    """Validate nation.json (slim election-only schema)."""
    if not need_keys(r, "nation.json", nat, ["vintage", "year", "nation", "yields", "industries"]):
        return
    fails_before = r.count("FAIL")
    if not isinstance(nat["vintage"], str) or not is_int(nat["year"]):
        r.fail("nation.json: vintage must be a string and year an int")
    if not isinstance(nat["yields"], list):
        r.fail("nation.json: yields must be a list")
    if not isinstance(nat["industries"], dict):
        r.fail("nation.json: industries must be an object")
    if need_keys(r, "nation.json nation", nat["nation"], ["population"]):
        if not (is_num(nat["nation"]["population"]) and nat["nation"]["population"] > 0):
            r.fail(f"nation.json nation: population must be a positive number, got {nat['nation']['population']!r}")
    if r.count("FAIL") == fails_before:
        r.ok(f"nation.json: {nat['vintage']}")


def check_lenses(r: Report, doc, ctx: dict | None, source_ids: set | None) -> None:
    if not need_keys(r, "lenses.json", doc, ["vintage", "groups", "lenses"]):
        return
    fails_before = r.count("FAIL")
    groups = {g.get("id") for g in doc["groups"] if isinstance(g, dict) and "name" in g}
    if len(groups) != len(doc["groups"]):
        r.fail("lenses.json groups: every group needs id and name")
    ids = Counter(l.get("id") for l in doc["lenses"] if isinstance(l, dict))
    if any(k > 1 for k in ids.values()):
        r.fail(f"lenses.json: duplicate lens ids {[i for i, k in ids.items() if k > 1]}")
    keys = ["id", "group", "name", "icon", "emoji", "unit", "format", "scale", "domain", "ramp", "higher_is", "source", "description", "values"]
    for lens in doc["lenses"]:
        what = f"lenses.json {lens.get('id') if isinstance(lens, dict) else lens!r}"
        if not need_keys(r, what, lens, keys):
            continue
        if lens["group"] not in groups:
            r.fail(f"{what}: unknown group {lens['group']!r}")
        if lens["format"] not in LENS_FORMATS or lens["scale"] not in LENS_SCALES or lens["higher_is"] not in HIGHER_IS:
            r.fail(f"{what}: format/scale/higher_is must be one of {sorted(LENS_FORMATS)}/{sorted(LENS_SCALES)}/{sorted(HIGHER_IS)}")
        d = lens["domain"]
        if not (isinstance(d, list) and len(d) == 2 and all(is_num(v) for v in d) and d[0] < d[1]) or (lens["scale"] == "log" and d[0] <= 0):
            r.fail(f"{what}: domain must be [lo, hi] with lo < hi (lo > 0 for log): {d!r}")
        if not (isinstance(lens["ramp"], list) and len(lens["ramp"]) >= 2 and all(COLOR.match(str(c)) for c in lens["ramp"])):
            r.fail(f"{what}: ramp must be ≥2 #hex colours")
        if source_ids is not None and lens["source"] not in source_ids:
            r.warn(f"{what}: source {lens['source']!r} is not in sources.json")
        if "note" in lens and not (lens["note"] is None or isinstance(lens["note"], str)):
            r.fail(f"{what}: note must be a string or null")
        if lens["format"] == "category":
            _check_categories(r, what, lens)
        elif "categories" in lens:
            r.fail(f"{what}: categories is only for format 'category'")
        vals = lens["values"]
        if ctx is None:
            continue
        if not isinstance(vals, list) or len(vals) != ctx["n"]:
            r.fail(f"{what}: values must have {ctx['n']} entries, got {len(vals) if isinstance(vals, list) else type(vals).__name__}")
            continue
        bad = [i for i, v in enumerate(vals) if v is not None and not is_num(v)]
        if bad:
            r.fail(f"{what}: {len(bad)} values are neither number nor null (cells {_sample(bad)})")
        if ctx["owner"]:
            off = [i for i, v in enumerate(vals) if v is not None and ctx["owner"][i] < 0]
            if off:
                r.fail(f"{what}: {len(off)} values on non-Taiwanese cells (must be null)")
        if lens["format"] == "pct" and any(is_num(v) and not -1e-9 <= v <= 1 + 1e-9 for v in vals):
            r.fail(f"{what}: format pct but some values are outside 0..1 (pct lenses are fractions)")
        if lens["format"] == "category":
            n = len(lens["categories"]) if isinstance(lens.get("categories"), list) else 0
            if any(is_num(v) and not (is_int(v) and 0 <= v < n) for v in vals):
                r.fail(f"{what}: category values must be integer indices into categories (0..{n - 1}) or null")
    if r.count("FAIL") == fails_before:
        r.ok(f"lenses.json: {len(doc['lenses'])} lenses in {len(groups)} groups ({doc['vintage']})")


def _check_categories(r: Report, what: str, lens: dict) -> None:
    """A categorical lens: categories [{id, name, color}], ramp = their colours, linear domain [0, n-1]."""
    cats = lens.get("categories")
    if not (isinstance(cats, list) and len(cats) >= 2
            and all(isinstance(c, dict) and {"id", "name", "color"} <= c.keys() and COLOR.match(str(c["color"])) for c in cats)):
        r.fail(f"{what}: format category needs categories: [{{id, name, color}}] (≥2, #hex colours)")
        return
    n = len(cats)
    if [str(c).lower() for c in lens["ramp"]] != [str(c["color"]).lower() for c in cats]:
        r.fail(f"{what}: ramp must list the categories' colours in order")
    if lens["scale"] != "linear" or lens["domain"] != [0, n - 1]:
        r.fail(f"{what}: a categorical lens needs scale 'linear' and domain [0, {n - 1}]")
    if len({c["id"] for c in cats}) != n:
        r.fail(f"{what}: duplicate category ids")


def check_sources(r: Report, doc) -> set | None:
    if not isinstance(doc, list):
        r.fail("sources.json: expected a list")
        return None
    fails_before = r.count("FAIL")
    keys = ["id", "title", "publisher", "homepage", "license", "description", "used_for", "vintage", "files"]
    ids = set()
    for s in doc:
        what = f"sources.json {s.get('id') if isinstance(s, dict) else s!r}"
        if not need_keys(r, what, s, keys):
            continue
        if s["id"] in ids:
            r.fail(f"{what}: duplicate id")
        ids.add(s["id"])
        bad = [f for f in s["files"] if not isinstance(f, dict) or not {"file", "url", "retrieved", "sha256", "bytes"} <= f.keys()]
        if bad:
            r.fail(f"{what}: {len(bad)} file entries lack file/url/retrieved/sha256/bytes")
        if not s["files"]:
            r.warn(f"{what}: no files cited (not fetched yet?)")
    if r.count("FAIL") == fails_before:
        r.ok(f"sources.json: {len(doc)} sources, {sum(len(s['files']) for s in doc if isinstance(s, dict))} files")
    return ids


# ---------------------------------------------------------------- data quality


def _interim(interim_dir: Path, name: str):
    p = interim_dir / f"{name}.json"
    return json.loads(p.read_text()) if p.exists() else None


def county_population(ris: dict, geoids) -> dict[str, float]:
    """Registered year-end population of the given townships (TOWNCODEs), where known (ris_population interim)."""
    towns = ris.get("data", {}).get("towns", {})
    out = {}
    for g in geoids:
        pops = (towns.get(g) or {}).get("pop") or []
        if pops and is_num(pops[-1]):
            out[g] = pops[-1]
    return out


def quality_density(r: Report, ctx: dict, lenses: dict, samples, county_pop: dict[str, float]) -> float | None:
    """Σ density × land area over Taiwanese cells vs the registered total of the map's counties. Returns the ratio."""
    dens = next((l for l in lenses.get("lenses", []) if isinstance(l, dict) and l.get("id") == "density"), None)
    if not dens or not isinstance(dens.get("values"), list) or len(dens["values"]) != ctx["n"] or not ctx["owner"]:
        r.note("density conservation: no usable density lens")
        return None
    if not county_pop:
        r.note("density conservation: no township populations (ris_population interim missing)")
        return None
    hex_area = 1.5 * math.sqrt(3) * (ctx["grid"]["radius"] / ctx.get("scale", 1.0)) ** 2  # km²
    total = 0.0
    for i, v in enumerate(dens["values"]):
        if v is None or ctx["owner"][i] < 0:
            continue
        s = samples[i] if samples and i < len(samples) else None
        land = sum(1 for k in s if k >= 0) / len(s) if s else 1.0
        total += v * hex_area * land
    acs_total = sum(county_pop.values())
    ratio = total / acs_total
    msg = (f"density conservation: Σ density × land area = {total / 1e6:.1f}M vs registered township total {acs_total / 1e6:.1f}M "
           f"({ratio:.2%}; tolerance ±{CONSERVATION_TOLERANCE:.1%}; land share {'from _world samples' if samples else 'assumed 1'})")
    (r.ok if abs(ratio - 1) <= CONSERVATION_TOLERANCE else r.warn)(msg)
    return ratio


def quality_cities(r: Report, ctx: dict, cities: list) -> None:
    owner = ctx["owner"]
    if owner:
        wet = [(c["name"], c.get("population")) for c in cities if is_int(c.get("cell")) and 0 <= c["cell"] < ctx["n"] and owner[c["cell"]] < 0]
        (r.warn if wet else r.ok)(f"cities on non-land cells: {len(wet)}" + (f" ({_sample([n for n, _ in wet], 8)})" if wet else ""))
    by_cell = defaultdict(list)
    for c in cities:
        by_cell[c.get("cell")].append(c.get("name"))
    shared = {cell: names for cell, names in by_cell.items() if len(names) > 1}
    (r.warn if shared else r.ok)(
        f"cells holding more than one city: {len(shared)}" + (f" ({_sample(['+'.join(v) for v in shared.values()], 6)})" if shared else ""))


def quality_rivers(r: Report, ctx: dict) -> None:
    W, H = ctx["width"], ctx["height"]
    if not (is_num(W) and is_num(H)):
        return
    outside_all, stray = [], 0
    for rv in ctx["rivers"]:
        pts = rv.get("pts") if isinstance(rv, dict) else None
        if not isinstance(pts, list):
            continue
        inside = [0 <= pts[j] <= W and 0 <= pts[j + 1] <= H for j in range(0, len(pts) - 1, 2)]
        if not any(inside):
            outside_all.append(rv.get("name"))
        stray += inside.count(False)
    if outside_all:
        r.warn(f"rivers entirely outside the map: {len(outside_all)} ({_sample(outside_all)})")
    elif stray:
        r.warn(f"rivers: {stray} vertices outside the map (contract says clipped)")
    else:
        r.ok(f"rivers: all {len(ctx['rivers'])} inside the map")


def quality_counties(r: Report, ctx: dict, world_interim: dict | None, county_pop: dict[str, float], gaz: dict | None,
                     ratio: float | None = None) -> None:
    """Townships with registered population that no hex sample hits, and whether their centre lands on a US cell.

    A group of such counties is a WARN unless the density lens conserves population to
    within the smaller of the tolerance and half that group's share. Dropping the group
    would move the ratio by its whole share, so only then is the ratio evidence that
    (at least most of) them are placed.
    """
    if not world_interim or "county_samples" not in world_interim:
        r.note("county coverage: _world interim missing")
        return
    geoids = world_interim.get("counties") or [c.get("geoid") for c in ctx["counties"]]
    hit = {k for s in world_interim["county_samples"] for k in s if k >= 0}
    hit |= {k for k in (world_interim.get("county") or []) if is_int(k) and k >= 0}
    unsampled = [(geoids[k], county_pop[geoids[k]]) for k in range(len(geoids)) if k not in hit and geoids[k] in county_pop]
    if not unsampled:
        r.ok("county coverage: every township with registered population is hit by a hex sample")
        return
    total_pop = sum(county_pop.values())

    def consistent(pop: float) -> bool:
        return ratio is not None and abs(ratio - 1) < min(CONSERVATION_TOLERANCE, pop / total_pop / 2)

    un_pop = sum(p for _, p in unsampled)
    (r.note if consistent(un_pop) else r.warn)(
        f"county coverage: {len(unsampled)} counties ({un_pop / 1e6:.2f}M people, {un_pop / total_pop:.2%}) are hit by no sample; "
        + ("the density ratio is consistent with them being placed by their centre" if consistent(un_pop)
           else "the density ratio cannot confirm they are placed (builders must place them by their centre)"))
    if not (gaz and ctx["owner"] and "projection" in world_interim):
        return
    try:
        from .core.geo import MapProjection
        from .core.hexgrid import HexGrid

        proj, grid = MapProjection(**world_interim["projection"]), HexGrid(**ctx["grid"])
    except Exception as exc:  # geo.py is shared code; don't let it take the report down
        r.note(f"county coverage: cannot project centres ({exc})")
        return
    off = []
    for geoid, pop in unsampled:
        g = gaz.get("counties", {}).get(geoid)
        if not g:
            off.append((geoid, pop, "no gazetteer point"))
            continue
        cell = grid.cell_at(*proj(g["lon"], g["lat"]))
        if cell < 0 or ctx["owner"][cell] < 0:
            off.append((geoid, pop, g.get("name")))
    if off:
        off_pop = sum(p for _, p, _ in off)
        placed = consistent(off_pop)
        names = _sample([f"{n} {g}" for g, _, n in sorted(off, key=lambda t: -t[1])])
        (r.note if placed else r.warn)(
            f"county coverage: {len(off)} unsampled counties ({off_pop:,.0f} people) have their centre off Taiwanese land: {names}; "
            + ("the density ratio is consistent with them being snapped onto land" if placed else "unless a builder snaps them they are dropped"))
    else:
        r.ok("county coverage: every unsampled county's centre is on a Taiwanese land cell")


def quality_lens_nulls(r: Report, ctx: dict, lenses: dict) -> None:
    if not ctx["owner"]:
        return
    us = [i for i, o in enumerate(ctx["owner"]) if o >= 0]
    for lens in lenses.get("lenses", []):
        vals = lens.get("values") if isinstance(lens, dict) else None
        if not isinstance(vals, list) or len(vals) != ctx["n"] or not us:
            continue
        share = sum(1 for i in us if vals[i] is None) / len(us)
        (r.warn if share > LENS_NULL_WARN else r.ok)(f"lens {lens.get('id')}: {share:.1%} of {len(us)} Taiwanese cells are null (warn above {LENS_NULL_WARN:.0%})")


# ---------------------------------------------------------------- entry point


def _load(r: Report, web_dir: Path, name: str, required: bool):
    p = web_dir / name
    if not p.exists():
        (r.fail if required else r.note)(f"{name}: missing" + ("" if required else " (optional, skipped)"))
        return None
    try:
        return json.loads(p.read_text())
    except ValueError as exc:
        r.fail(f"{name}: invalid JSON ({exc})")
        return None


LEVELS = ("PASS", "NOTE", "WARN", "FAIL")


def builder_checks() -> list[tuple[str, object]]:
    """(builder module name, check function) for every pipeline/build module that defines check(web_dir).

    Helpers without build() count too, so a module can check a file another builder writes.
    """
    import importlib
    import pkgutil

    from . import build as build_pkg

    out = []
    for m in sorted(pkgutil.iter_modules(build_pkg.__path__), key=lambda m: m.name):
        mod = importlib.import_module(f"{build_pkg.__name__}.{m.name}")
        fn = getattr(mod, "check", None)
        if callable(fn):
            out.append((m.name, fn))
    return out


def run_builder_checks(r: Report, web_dir: Path, checks=None) -> None:
    """Run each builder's check(web_dir) and add its lines to the report (prefixed with the builder name)."""
    checks = builder_checks() if checks is None else checks
    if not checks:
        return
    r.section("builder checks")
    for name, fn in checks:
        try:
            lines = fn(web_dir) or []
        except Exception as exc:  # a broken check must not hide the rest of the report
            r.fail(f"{name}: check() raised {type(exc).__name__}: {exc}")
            continue
        for item in lines:
            try:
                level, msg = item
            except (TypeError, ValueError):
                r.fail(f"{name}: check() returned {item!r}, expected (level, message)")
                continue
            level = str(level).upper()
            if level not in LEVELS:
                r.fail(f"{name}: unknown level {level!r} for: {msg}")
                continue
            r._add(level, f"{name}: {msg}")


def run(web_dir: Path = WEB_DATA, interim_dir: Path = INTERIM, quiet: bool = False, builder_checks_=None) -> Report:
    """Run every check and return the report.

    builder_checks_: None = discover the builder check() functions (part 3); a list of (name, fn) to run those
    instead; [] to skip part 3.
    """
    r = Report(quiet)
    r.section("contracts (docs/DATA_CONTRACTS.md v2)")
    docs = {name: _load(r, web_dir, name, True) for name in REQUIRED}
    docs.update({name: _load(r, web_dir, name, False) for name in OPTIONAL})
    ctx = check_world(r, docs["world.json"]) if docs["world.json"] is not None else None
    source_ids = check_sources(r, docs["sources.json"]) if docs["sources.json"] is not None else None
    if docs["nation.json"] is not None:
        check_nation(r, docs["nation.json"])
    if docs["cities.json"] is not None:
        check_cities(r, docs["cities.json"], ctx)
    if docs["states.json"] is not None:
        check_states(r, docs["states.json"], ctx)
    if docs["lenses.json"] is not None:
        check_lenses(r, docs["lenses.json"], ctx, source_ids)

    r.section("data quality")
    if ctx is None:
        r.note("world.json unusable; skipping the data-quality report")
        run_builder_checks(r, web_dir, builder_checks_)
        return r
    wi = _interim(interim_dir, "_world")
    world_interim = wi.get("data") if wi else None
    ris = _interim(interim_dir, "ris_population")
    gaz = None  # (US: Census Gazetteer centres for unsampled counties; Taiwan has none to report)
    geoids = [c.get("geoid") for c in ctx["counties"] if isinstance(c, dict)]
    geoids = [g for g in geoids if isinstance(g, str)]
    county_pop = county_population(ris, geoids) if ris else {}
    samples = world_interim.get("county_samples") if world_interim else None
    ratio = None
    if isinstance(docs["lenses.json"], dict):
        ratio = quality_density(r, ctx, docs["lenses.json"], samples, county_pop)
        quality_lens_nulls(r, ctx, docs["lenses.json"])
    quality_counties(r, ctx, world_interim, county_pop, gaz.get("data") if gaz else None, ratio)
    if isinstance(docs["cities.json"], list):
        cities = [c for c in docs["cities.json"] if isinstance(c, dict)]
        quality_cities(r, ctx, cities)
    quality_rivers(r, ctx)
    run_builder_checks(r, web_dir, builder_checks_)
    return r


def main(web_dir: Path = WEB_DATA, interim_dir: Path = INTERIM) -> int:
    r = run(web_dir, interim_dir)
    print(f"\ncheck: {r.count('PASS')} pass, {r.count('WARN')} warn, {r.count('FAIL')} fail")
    return 1 if r.failed else 0


if __name__ == "__main__":
    raise SystemExit(main())
