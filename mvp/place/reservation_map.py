"""The vehicle reservation of a circuit that has an approved map (circuit.geojson): one protected space, in sections.

    mvp/geopackage/.venv/bin/python mvp/place/reservation_map.py <circuit>

The map is read and never written. Its features are the foundation: which layer goes to which section is said in
circuits/<circuit>.json ("reservation" > "from_map"); a line (the pit lane) is given the width its own note states.
To them are joined the areas drawn by eye over the aerial photograph (circuits/<circuit>/reservation_design.geojson,
made with reservation_design.py): added ground joins its section, removed ground leaves every section.
Software then only tidies: gaps narrower than 2 x "close_m" between reserved shapes are closed (nothing is ever
taken away), and pockets under "pocket_m2" are filled. Larger enclosed ground is listed, not taken: whether it is
reserved is decided by looking. Metres throughout; nothing here knows a platform or a scale.

Writes data/place/<circuit>/reservation.geojson (the sections and the whole, each section naming the map features
in it) and reservation.json (areas, pieces, enclosed ground left open). `reservation_design.py <circuit> save` keeps
the result in circuits/<circuit>/.
"""
import json, math, sys
from pathlib import Path
import numpy as np
import shapely
from shapely.geometry import Polygon, mapping, shape
from shapely.ops import unary_union

MVP = Path(__file__).resolve().parents[1]
M = 111_320.0
CLASSES = ["circuit", "pit_lane", "garages", "other", "infrastructure"]      # earlier keeps shared ground


def main():
    name = sys.argv[1]
    cfg = json.loads((MVP / "circuits" / f"{name}.json").read_text())
    R = cfg["reservation"]
    o = json.loads((MVP / "data" / "place" / name / "origin.json").read_text())
    k = math.cos(math.radians(o["lat"]))
    to_m = lambda c: np.column_stack([(c[:, 0] - o["lon"]) * M * k, (c[:, 1] - o["lat"]) * M])
    to_ll = lambda c: np.column_stack([np.round(o["lon"] + c[:, 0] / (M * k), 8), np.round(o["lat"] + c[:, 1] / M, 8)])
    src = R["from_map"]
    feats = json.loads((MVP / src["file"]).read_text())["features"]

    per, made_of = {c: [] for c in CLASSES}, {c: [] for c in CLASSES}
    for cls, picks in src["sections"].items():
        for pick in picks:
            pick = {"layer": pick} if isinstance(pick, str) else pick
            for f in feats:
                q = f["properties"]
                if q["layer"] != pick["layer"] or ("ids" in pick and q["id"] not in pick["ids"]):
                    continue
                g = shapely.transform(shape(f["geometry"]), to_m)
                if g.geom_type.endswith("LineString"):
                    g = g.buffer(pick["width_m"] / 2, cap_style="flat")
                per[cls].append(g.buffer(0)); made_of[cls].append(q["id"])
    per = {c: unary_union(v).buffer(0) if v else Polygon() for c, v in per.items()}

    drawn = []
    design = MVP / "circuits" / name / "reservation_design.geojson"
    if design.exists():
        for f in json.loads(design.read_text())["features"]:
            q = f["properties"]
            if q["action"] == "correct" or f["geometry"]["type"] != "Polygon":      # proposals for the map (a corrected shape, a barrier line): not reserved ground
                continue
            g = shapely.transform(shape(f["geometry"]), to_m).buffer(0)
            if q["action"] == "add":
                per[q["class"]] = unary_union([per[q["class"]], g])
            else:
                per = {c: v.difference(g) for c, v in per.items()}
            drawn.append({"action": q["action"], "class": q.get("class", ""), "name": q["name"], "by": q.get("by", ""), "area_m2": round(g.area)})

    def share():                                            # one section a place: the earlier class keeps shared ground
        taken = Polygon()
        for c in CLASSES:
            per[c] = per[c].difference(taken).buffer(0)
            taken = unary_union([taken, per[c]])
        return taken.buffer(0)

    def give(extra):                                        # ground the tidying adds goes to a section it touches
        for q in getattr(extra, "geoms", [extra]):
            if q.area < 1e-6:
                continue
            touch = [c for c in CLASSES if per[c].intersects(q.buffer(0.05))]
            c = "garages" if "pit_lane" in touch and "circuit" in touch else (touch[-1] if touch else "other")
            per[c] = unary_union([per[c], q]).buffer(0)

    before = share()
    r = R.get("close_m", 3.0)
    closed = before.buffer(r, 16).buffer(-r, 16)
    give(unary_union([closed, before]).difference(before))
    whole = share()
    pocket, open_ground = R.get("pocket_m2", 100.0), []
    for part in getattr(whole, "geoms", [whole]):
        for ring in part.interiors:
            q = Polygon(ring)
            if q.area < pocket:
                give(q)
            else:
                p = to_ll(np.array([q.representative_point().coords[0]]))[0]
                open_ground.append({"area_m2": round(q.area), "east_north": [round(v) for v in q.representative_point().coords[0]], "lon_lat": list(p)})
    whole = share()
    parts = sorted(getattr(whole, "geoms", [whole]), key=lambda p: -p.area)

    geo = lambda g: json.loads(shapely.to_geojson(shapely.transform(g, to_ll)))
    fc = [{"type": "Feature", "properties": {"class": c, "area_m2": round(per[c].area, 1), "made_of": made_of[c]}, "geometry": geo(per[c])}
          for c in CLASSES if not per[c].is_empty]
    fc.append({"type": "Feature", "properties": {"class": "whole", "area_m2": round(whole.area, 1)}, "geometry": geo(whole)})
    out = MVP / "data" / "place" / name
    (out / "reservation.geojson").write_text(json.dumps({"type": "FeatureCollection", "name": f"{name}_reservation", "features": fc}, separators=(",", ":")))
    open_ground.sort(key=lambda q: -q["area_m2"])
    (out / "reservation.json").write_text(json.dumps({
        "circuit": name, "from": src["file"], "area_m2": {c: round(per[c].area) for c in CLASSES} | {"whole": round(whole.area)},
        "pieces": [{"area_m2": round(p.area), "east_north": [round(v) for v in p.representative_point().coords[0]]} for p in parts],
        "drawn_by_eye": drawn, "enclosed_ground_left_open": open_ground}, indent=1))
    print(f"{name}: reserved {whole.area:,.0f} m2 in {len(parts)} piece(s): " + ", ".join(f"{c} {per[c].area:,.0f}" for c in CLASSES)
          + f"; {len(drawn)} drawn areas; {len(open_ground)} enclosed grounds left open; detail in mvp/data/place/{name}/reservation.json")


main()
