"""One height list for Suzuka: every stand and building, each height marked documented, measured, estimated or guess.

  geopackage/.venv/bin/python -W ignore heights/suzuka_list.py
Writes data/heights/suzuka/heights.json and HEIGHTS.md. Reads the frozen map, never writes to it.
"""
import json
import numpy as np
from shapely.geometry import Point
from stand_ground import R, poly, st, z

OUT = "data/heights/suzuka/"
GH, SVY = "noribento/suzuka-3d", "GSI 5 m ground survey"
OFF = "Mobilityland press document, 9 April 2009"
PH = "photos 14 (2022) and 59 (2009), Wikimedia Commons"
items = []


def add(name, status, source, way=None, id=None, note="", **heights):
    items.append(dict(name=name, osm_way=way, map_id=id, status=status, source=source, note=note, **heights))


# --- measured or documented by us
roof = dict(roof_front_edge_asl_m=59.5, pm_m=2.5)
M = {
    183394522: ("Main stand upper tier V2", "measured", PH, dict(roof, roof_front_edge_above_track_m=[21, 26.5]),
                "The roof edge is level while the track falls, so it is 21 m above the track at the last-corner end and 26.5 m at the Turn 1 end. "
                "The GitHub file's 30 to 32 m is its author's guess and is too high."),
    183394524: ("VIP Suite", "measured", PH, dict(roof_front_edge_asl_m=63.0, pm_m=2.4, roof_front_edge_above_track_m=[30.5, 32], glass_bottom_above_track_m=20),
                "Official figure for the suite is 28 m above the track, which fits between the glass bottom and the roof edge."),
}
stands = R.const("STANDS")
for s in stands:
    guess = any(k in " ".join(s.get("unverified") or []) for k in ("rows", "row ", "height", "riser", "structure", "size"))
    if s["id"] in ("V1", "V2"):          # rows counted on the official seating plans; the step per row is worked out
        guess = False
    tiers = [dict(rows=t["rows"], step_m=t["riser"], depth_m=t["tread"], name=t["id"]) for t in s["tiers"]]
    for w in s["osmWays"] or [None]:
        extra, note, status, src = {}, "", "guess" if guess else "estimated", GH
        name, mid = s["name"], None
        if w in poly:
            mid, name, p = poly[w]
            x0, y0, x1, y1 = p.bounds
            zs = np.array([z(x, y) for x in np.arange(x0, x1, 2) for y in np.arange(y0, y1, 2) if p.contains(Point(x, y))])
            zs = zs[zs > -100]
            tr = float(np.mean([q[1] for q in sorted(st, key=lambda q: q[2].distance(p))[:12]]))
            lo, hi = np.percentile(zs, 3), np.percentile(zs, 97)
            extra = dict(ground_asl_m=[round(float(lo), 1), round(float(hi), 1)], ground_above_track_m=[round(float(lo - tr), 1), round(float(hi - tr), 1)])
            front = s["frontHeight"] if not isinstance(s["frontHeight"], list) else float(np.mean([q[1] for q in s["frontHeight"]]))
            if s["structure"] != "frame" and lo - tr > front + 2:
                note = f"Stands on a bank: the ground is {lo - tr:.0f} m or more above the track, where the GitHub file starts the seats at {front:g} m. Use the surveyed ground."
        if s.get("roof") and w not in M:
            extra["roof_underside_above_front_row_m"] = round(s["roof"]["soffit"] - s["frontHeight"], 1)
        if w in M:
            name, status, src, h, note = M[w]
            extra.update(h)
        add(name, status, src + (f"; ground: {SVY}" if mid else ""), w, mid, note, structure=s["structure"], permanent=s["permanent"],
            seats=dict(tiers=tiers, status="guess" if guess else "estimated", source=GH) if tiers else None, **extra)

ids = {f["properties"].get("osm"): f["properties"]["id"] for f in json.load(open("data/circuits/suzuka/circuit.geojson"))["features"]}
draw = "2009 circuit drawings as read by " + GH + " (drawings not seen by us)"
add("Pit building", "documented", draw, 184422099, ids.get("way/184422099"),
    "Checked: photo 14 gives the roof's front edge 13.7 to 14.9 m above the track, +-2; photo 21 gives the same proportions for the back wall, floors and stair towers.",
    floors_m=[0, 5.05, 9.85], roof_back_m=13.4, roof_front_m=15.3, stair_towers_m=17.0, control_pod_m=12.5, turn_1_nose_m=11.0)
add("Leader Tower", "documented", OFF, None, "landmark-1", "Photo 14 and the GitHub file both put it 2 to 3 m further from the track centre than our map does.", height_m=27.5)
add("Circuit Wheel (Ferris wheel)", "documented", "circuit's own page (about 50 m); 50.4 from " + GH, 184107083, ids.get("way/184107083"), "", height_m=50.4, diameter_m=48)
add("Gantries on the main straight", "measured", PH, None, None, "Underside 3.8 m in one photo and 4.4 m in the other, over the centre line.", underside_m=4.0, top_m=6.2, pm_m=1.0)

done = {184422099, 184107083} | {i["osm_way"] for i in items if i["osm_way"]}
for b in R.const("PADDOCK_BUILDINGS") + R.const("BUILDINGS") + R.const("INFIELD_FACILITIES"):
    w = b.get("osmWay")
    if w in done and w:
        continue
    done.add(w)
    h = b.get("eaves") or b.get("height")
    office = b.get("kind") == "teamOffices" or str(b["id"]).startswith("team_offices")
    if b["id"] in ("team_offices",):
        w_note = "The mapped outline includes the porches; the building itself is 10.5 m deep."
    else:
        w_note = ""
    vague = any(k in u for u in b.get("unverified") or [] for k in ("height", "eaves", "storey"))
    add(b["name"], "documented" if office and not vague else "guess", draw if office else GH, w, ids.get(f"way/{w}"), w_note, height_m=h, levels=b.get("levels"), kind=b.get("kind"))

gba = json.load(open(OUT + "buildings_gba.json"))
rows = gba.get("buildings", gba) if isinstance(gba, dict) else gba
n = 0
for k, v in (rows.items() if isinstance(rows, dict) else ((r.get("osm_way") or r.get("osm") or r.get("way"), r) for r in rows)):
    w = int(str(k).split("/")[-1])
    h = v if isinstance(v, (int, float)) else v.get("height_m", v.get("height"))
    if w in done or h is None or h < 2:
        continue
    n += 1
    add("Building", "guess", "GlobalBuildingAtlas, estimated from satellite pictures", w, None, "", height_m=round(float(h), 1))

items = [{k: v for k, v in i.items() if v not in (None, "")} for i in items]
json.dump(dict(circuit="suzuka", made="2026-12-30", heights="metres; '_asl' = above sea level; '_above_track' = above the track beside it; others above the ground at the foot",
               status=dict(documented="from the circuit's own figures or drawings", measured="by us, from photos or the ground survey", estimated="by the GitHub author from plans, photos and the ground survey", guess="no real evidence; replace when something better turns up"),
               rights="Private use only. noribento/suzuka-3d states no licence; GlobalBuildingAtlas is CC BY-NC 4.0.", items=items), open(OUT + "heights.json", "w"), ensure_ascii=False, indent=1)
from collections import Counter
print(len(items), Counter(i["status"] for i in items), "of which satellite guesses", n)
with open(OUT + "HEIGHTS.md", "w") as f:
    f.write("# Suzuka heights\n\nMade by `mvp/heights/suzuka_list.py`. Metres. Full detail in `heights.json`.\n\n| Thing | Status | Heights | Note |\n|---|---|---|---|\n")
    skip = {"name", "status", "source", "note", "osm_way", "map_id", "seats", "permanent", "structure", "kind", "levels"}
    for i in items:
        if i["name"] == "Building":
            continue
        h = "; ".join(f"{k[:-2].replace('_', ' ')} {v}" for k, v in i.items() if k not in skip)
        if "seats" in i:
            h += "; rows " + "+".join(str(t["rows"]) for t in i["seats"]["tiers"]) + f" ({i['seats']['status']})"
        f.write(f"| {i['name']} | {i['status']} | {h} | {i.get('note', '')} |\n")
