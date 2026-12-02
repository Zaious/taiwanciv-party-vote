"""Cities = the 22 counties and cities (縣市), placed at their most populous township.

Each city keeps its identity, true position (x, y) at the centroid of its most populous
township (household registration, end of the latest year), one land cell for its banner,
population, member townships, and hex footprint. Socio-economic yields are intentionally
omitted (election-only map).
"""

from __future__ import annotations

import math

from ..core.geo import MapProjection
from ..core.hexgrid import HexGrid
from ..core.store import load_interim, load_interim_payload, write_web
from .growth import Growth

REQUIRES = ["_world", "tw_boundaries", "ris_population"]
PRODUCES = ["cities.json", "nation.json"]

CAPITAL = "63000"  # 臺北市, seat of the central government


def ring_search(grid: HexGrid, start: int, max_rings: int):
    """Yield (ring, cell) for every cell within `max_rings` steps of `start`, nearest rings first."""
    seen = {start}
    frontier = [start]
    yield 0, start
    for ring in range(1, max_rings + 1):
        nxt = []
        for c in frontier:
            for n in grid.neighbours(c):
                if n not in seen:
                    seen.add(n)
                    nxt.append(n)
                    yield ring, n
        frontier = nxt


def nearest_land(grid: HexGrid, owner: list[int], cell: int, x: float, y: float, state: int, max_rings=8):
    """Nearest Taiwan land cell to (x, y), preferring `state`: the first ring with land, plus one more."""
    found_ring = None
    best = None
    for ring, c in ring_search(grid, cell, max_rings):
        if found_ring is not None and ring > found_ring + 1:
            break
        if owner[c] < 0:
            continue
        found_ring = ring if found_ring is None else found_ring
        cx, cy = grid.center(*grid.col_row(c))
        score = (owner[c] != state, math.hypot(cx - x, cy - y))
        if best is None or score < best[0]:
            best = (score, c)
    return best[1] if best else -1


def free_cell(grid: HexGrid, owner, taken: set, cell: int, x: float, y: float, state: int, max_rings=2):
    """Nearest untaken land cell within `max_rings`, preferring `state`; None if there is none."""
    best = None
    for ring, c in ring_search(grid, cell, max_rings):
        if owner[c] < 0 or c in taken:
            continue
        cx, cy = grid.center(*grid.col_row(c))
        score = (owner[c] != state, math.hypot(cx - x, cy - y))
        if best is None or score < best[0]:
            best = (score, c)
    return best[1] if best else None


def ring_centroid(rings: list[list[tuple[float, float]]]) -> tuple[float, float]:
    """Area-weighted centroid (lon, lat) of a township's largest ring (its main island or main piece)."""
    def area_c(r):
        a = cx = cy = 0.0
        for (x0, y0), (x1, y1) in zip(r, r[1:] + r[:1]):
            f = x0 * y1 - x1 * y0
            a += f
            cx += (x0 + x1) * f
            cy += (y0 + y1) * f
        return a / 2, cx, cy
    best = max(rings, key=lambda r: abs(area_c(r)[0]))
    a, cx, cy = area_c(best)
    if a == 0:
        return best[0]
    return cx / (6 * a), cy / (6 * a)


FOOTPRINT_MAJORITY = 4  # of a cell's 7 township samples


def footprints(world: dict, members: dict[str, list[str]]) -> dict[str, set[int]]:
    """City id → land cells where at least FOOTPRINT_MAJORITY of the 7 township samples are member townships."""
    city_of = {g: code for code, geoids in members.items() for g in geoids}
    by_index = [city_of.get(g) for g in world["counties"]]
    out: dict[str, set[int]] = {}
    for cell, s in enumerate(world["county_samples"]):
        if not s or world["owner"][cell] < 0:
            continue
        votes: dict[str, int] = {}
        for k in s:
            code = by_index[k] if k >= 0 else None
            if code:
                votes[code] = votes.get(code, 0) + 1
        for code, n in votes.items():
            if n >= FOOTPRINT_MAJORITY:
                out.setdefault(code, set()).add(cell)
    return out


def build() -> None:
    world = load_interim("_world")
    bounds = load_interim("tw_boundaries")
    ris_payload = load_interim_payload("ris_population")
    ris = ris_payload["data"]
    proj = MapProjection(**world["projection"])
    grid = HexGrid(**world["grid"])
    owner = world["owner"]
    growth = Growth(ris)

    state_index = {fips: i for i, fips in enumerate(world["states"])}
    towns_of: dict[str, list[dict]] = {}
    for t in bounds["counties"]:
        towns_of.setdefault(t["state_fips"], []).append(t)

    cities = []
    for s in bounds["states"]:
        fips = s["fips"]
        towns = towns_of[fips]
        seat = max(towns, key=lambda t: ris["towns"][t["geoid"]]["pop"][-1] or 0)
        lon, lat = ring_centroid(seat["rings"])
        x, y = proj(lon, lat)
        cities.append({
            "id": fips,
            "name": s["name"],
            "full": f"{s['name']} {s['name_en']}",
            "name_en": s["name_en"],
            "seat": seat["name"],
            "states": [s["abbr"]],
            "metro": True,
            "capital": fips == CAPITAL,
            "x": round(x, 1),
            "y": round(y, 1),
            "cell": grid.cell_at(x, y),
            "population": growth.population(fips),
            "counties": sorted(t["geoid"] for t in towns),
            "yields": {},
        })
    cities.sort(key=lambda c: -(c["population"] or 0))

    taken: set[int] = set()
    snapped, moved, shared = [], [], []
    for c in cities:
        state = state_index[c["id"]]
        cell = c["cell"]
        if cell < 0 or owner[cell] != state:
            cell = nearest_land(grid, owner, max(cell, 0), c["x"], c["y"], state)
            snapped.append(c["name"])
        if cell in taken:
            alt = free_cell(grid, owner, taken, cell, c["x"], c["y"], state)
            if alt is None:
                shared.append(c["name"])
            else:
                cell = alt
                moved.append(c["name"])
        taken.add(cell)
        c["cell"] = cell

    feet = footprints(world, {c["id"]: c["counties"] for c in cities})
    own_only = []
    for c in cities:
        cells = feet.get(c["id"], set())
        if c["cell"] not in cells:
            if not cells:
                own_only.append(c["name"])
            cells = cells | {c["cell"]}
        c["footprint"] = sorted(cells)

    print(f"    {len(cities)} cities, placed at their most populous township")
    for c in cities:
        print(f"      {c['name']}: {c['seat']}, pop {c['population']:,}, footprint {len(c['footprint'])}")
    for label, items in (
        ("snapped onto their own land", snapped),
        ("moved to a free neighbouring cell", moved),
        ("still sharing a cell", shared),
        ("with a one-hex footprint", own_only),
    ):
        if items:
            print(f"    {len(items)} {label}: {', '.join(items)}")

    write_web("cities.json", cities)
    write_web(
        "nation.json",
        {
            "vintage": f"戶籍人口 {growth.end} 年底",
            "year": growth.end,
            "currency": "TWD",
            "country": {"name": "臺灣", "name_en": "Taiwan", "abbr": "TW"},
            "nation": {"population": growth.population(), "yields": {}},
            "yields": [],
            "industries": {},
        },
    )
