"""Projected village polygons (web/data/villages.json) for zoomed-in village-level election rendering.

Decoded from taiwan-atlas@2021.9.20 ``villages-10t.json`` (7,701 villages), projected into the
exact map coordinate space of ``world.json`` (MapProjection), with bounding boxes for fast
viewport culling and hit-testing on the canvas. Loaded lazily by the frontend only when zoomed in.
"""

from __future__ import annotations

import json
import re
from pathlib import Path

from ..core.geo import MapProjection
from ..core.paths import RAW
from ..core.store import load_interim, write_web
from ..sources.tw_boundaries import VILLAGES_FILE, decode_topojson, in_window, official

REQUIRES = ["_world", "tw_boundaries", "cec_2026"]
PRODUCES = ["villages.json"]


def _project_ring(ring: list[tuple[float, float]], proj: MapProjection) -> list[float]:
    """Project (lon, lat) ring into flat [x0, y0, x1, y1, ...] rounded to 0.1 map units, dropping adjacent duplicates."""
    pts: list[float] = []
    px_prev = py_prev = None
    for lon, lat in ring:
        x, y = proj(lon, lat)
        rx, ry = round(x, 1), round(y, 1)
        if rx == px_prev and ry == py_prev:
            continue
        pts.append(rx)
        pts.append(ry)
        px_prev, py_prev = rx, ry
    return pts if len(pts) >= 6 else []


def build() -> None:
    world = load_interim("_world")
    cec = load_interim("cec_2026")
    proj = MapProjection(**world["projection"])

    topo_path = RAW / "tw_boundaries" / VILLAGES_FILE
    topo = json.loads(topo_path.read_text(encoding="utf-8"))
    cec_villages = cec["areas"]["villages"]

    items: list[dict] = []
    matched = 0
    for props, rings in decode_topojson(topo, "villages"):
        vc = (props.get("VILLCODE") or "").strip()
        if not vc:
            continue
        kept_rings = [_project_ring(r, proj) for r in rings if in_window(r)]
        kept_rings = [r for r in kept_rings if r]
        if not kept_rings:
            continue
        xs = [r[k] for r in kept_rings for k in range(0, len(r), 2)]
        ys = [r[k] for r in kept_rings for k in range(1, len(r), 2)]
        if vc in cec_villages:
            matched += 1
            vname = cec_villages[vc]["name"]
        else:
            vname = official((props.get("VILLNAME") or "").strip())
        items.append({
            "id": vc,
            "c": (props.get("COUNTYCODE") or vc[:5]).strip(),
            "d": vc[5:8],
            "name": vname,
            "town": official((props.get("TOWNNAME") or "").strip()),
            "county": official((props.get("COUNTYNAME") or "").strip()),
            "bbox": [min(xs), min(ys), max(xs), max(ys)],
            "rings": kept_rings,
        })

    items.sort(key=lambda it: it["id"])
    write_web(
        "villages.json",
        {
            "version": 1,
            "vintage": "taiwan-atlas 2021.9.20（內政部國土測繪中心村里界）",
            "sources": ["tw_boundaries"],
            "matched_2026": matched,
            "total": len(items),
            "villages": items,
        },
    )
    print(f"    {len(items)} village polygons ({matched} matched to 2026 CEC codes)")


def check(web_dir: Path) -> list[tuple[str, str]]:
    p = web_dir / "villages.json"
    if not p.exists():
        return [("NOTE", "villages.json: missing (not built yet)")]
    doc = json.loads(p.read_text(encoding="utf-8"))
    vs = doc.get("villages") or []
    bad = [v.get("id") for v in vs if not isinstance(v, dict) or not re.fullmatch(r"\d{11}", str(v.get("id", ""))) or not v.get("rings")]
    if bad:
        return [("FAIL", f"villages.json: {len(bad)} malformed village entries (e.g. {bad[0]!r})")]
    return [("PASS", f"villages.json: {len(vs)} polygons ({doc.get('matched_2026')} matched to 2026 CEC)")]
