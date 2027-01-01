"""A candidate revision of a circuit's map, for approval: the approved map with the physical features seen since added.

    mvp/geopackage/.venv/bin/python mvp/place/map_candidate.py <circuit>

The approved circuit.geojson is read and never written. From circuits/<circuit>/reservation_design.geojson it takes
only what is really there ("nature": "physical": a verge, an escape road, an apron, a barrier line), never space
that is merely held free. Writes, in data/circuits/<circuit>/candidate/:
  circuit.geojson       every approved feature unchanged, then the proposed ones ("proposed": true, with source,
                        evidence, confidence and who saw it)
  additions.geojson     the proposed features alone
  corrections.geojson   probable errors in approved features: the shape proposed for each. Not applied anywhere.
and pictures of before and after in app/out/map_candidate/. Approval makes candidate/circuit.geojson the new map.
"""
import json, sys, time
from pathlib import Path
import shapely
from shapely.geometry import shape

sys.path.insert(0, str(Path(__file__).parent))
from reservation_design import MVP, Place, window

COL = {"verge": "#5ea918", "runoff": "#2489c7", "escape_road": "#f0af15", "service_road": "#e06100", "apron": "#a9309f", "paved": "#888888", "barrier": "#ff2020"}
NAME = {"verge": "green", "runoff": "blue", "escape_road": "yellow", "service_road": "orange", "apron": "purple", "paved": "grey", "barrier": "red line"}


def main():
    pl = Place(sys.argv[1])
    R = pl.cfg["reservation"]
    if "primary_photo" in R:                                # the pictures are over the photograph the map was traced from
        R["photo"], R["credits"] = R["primary_photo"], [R["primary_photo_credit"]]
    approved = json.loads((MVP / R["from_map"]["file"]).read_text())
    design = json.loads(pl.design.read_text())["features"]
    count, add, fix, uses = {}, [], [], []
    from shapely.ops import unary_union
    import numpy as np
    M_ = 111_320.0
    to_ll = lambda c: np.column_stack([np.round(pl.lon + c[:, 0] / (M_ * pl.k), 8), np.round(pl.lat + c[:, 1] / M_, 8)])
    taken = unary_union([g for q, g in pl.shapes(MVP / R["from_map"]["file"]) if g.geom_type.endswith("Polygon")
                         and q["layer"] in ("track_surface", "kerb", "runoff", "pit_lane_area")]).buffer(0)
    for n, f in enumerate(design):
        q = f["properties"]
        if q.get("nature") != "physical" or q.get("rejected"):
            continue
        common = {"note": q["why"], "sources": q.get("source") or R.get("photo_source", q.get("seen_on", "")), "evidence": "traced from a photograph", "confidence": q.get("confidence"),
                  "by": q.get("by"), "as_of": q.get("as_of") or R.get("photo_as_of"), "accuracy_m": R.get("proposed_accuracy_m"), "design_number": n, "proposed": True}
        if q["action"] == "correct":
            fix.append({"type": "Feature", "properties": {"corrects": q["corrects"], "name": q["name"]} | ({"approved": q["approved"]} if q.get("approved") else {}) | common, "geometry": f["geometry"]})
            continue
        lay = q["feature"]
        count[lay] = count.get(lay, 0) + 1
        props = {"id": f"proposed-{lay}-{count[lay]}", "layer": lay, "name": q["name"]} | {k: q[k] for k in ("kind", "surface") if k in q}
        g = shapely.transform(shape(f["geometry"]), pl.en)
        if g.geom_type == "Polygon":                        # what the approved map already holds takes precedence: a proposed area never lies on it
            g = g.difference(taken)
            g = max(getattr(g, "geoms", [g]), key=lambda x: x.area) if not g.is_empty else g
            if g.is_empty or g.area < 1:
                continue
            f = f | {"geometry": json.loads(shapely.to_geojson(shapely.transform(g, to_ll)))}
        props |= {"length_m": round(g.length, 1)} if g.geom_type == "LineString" else {"area_m2": round(g.area, 1)}
        add.append({"type": "Feature", "properties": props | common | {"status": q.get("status", "permanent")}, "geometry": f["geometry"]})
        if q.get("use"):                                    # what an event uses the ground for is not geography: kept in its own file, by season
            uses.append({"type": "Feature", "properties": {"use": q["use"], "season": q.get("use_season"), "sources": q.get("use_source"), "of": props["id"],
                                                           "by": q.get("by"), "status": "race weekend"}, "geometry": f["geometry"]})
    out = MVP / R["from_map"]["file"]
    out = out.parent / "candidate"
    out.mkdir(exist_ok=True)
    head = {"reference_season": pl.cfg.get("reference_season"), "candidate_of": R["from_map"].get("baseline"), "made": time.strftime("%Y-%m-%d"), "state": "proposed, not approved"}
    dump = lambda name, feats, **kw: (out / name).write_text(json.dumps({"type": "FeatureCollection", "name": f"{pl.name}_{name.split('.')[0]}", "about": head | kw, "features": feats}, ensure_ascii=False))
    # a correction Nathan approved takes the place of the approved feature's shape in the candidate; the rest only stand beside it
    ok = {f["properties"]["corrects"]: f for f in fix if f["properties"].get("approved")}
    feats = [f if f["properties"]["id"] not in ok else
             f | {"geometry": ok[f["properties"]["id"]]["geometry"],
                  "properties": f["properties"] | {"corrected": {k: ok[f["properties"]["id"]]["properties"][k] for k in ("approved", "note", "sources", "confidence", "by")}}}
             for f in approved["features"]]
    dump("circuit.geojson", feats + add)
    dump("additions.geojson", add)
    dump("event_uses.geojson", uses, note="what an event uses ground for, by season: not part of the map of the place; 'of' names the physical feature")
    dump("corrections.geojson", fix, note="not applied: each is the shape proposed for the approved feature it names")

    if "--data" in sys.argv:                                # the files only, the pictures as they are
        print(f"{pl.name}: candidate map with {len(add)} proposed features and {len(fix)} corrections written; pictures not redrawn")
        return
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import geopandas as gpd
    old = pl.shapes(MVP / R["from_map"]["file"])
    new = [(f["properties"], shapely.transform(shape(f["geometry"]), pl.en)) for f in add]
    cor = [(f["properties"], shapely.transform(shape(f["geometry"]), pl.en)) for f in fix]
    pics = MVP.parent / "app" / "out" / "map_candidate"
    pics.mkdir(parents=True, exist_ok=True)
    views = {"whole": (window(pl, 0, len(pl.P), 90), 0.7)} | {k: (window(pl, *v), 0.4) for k, v in R["views"].items()}
    for nm, (box, res) in views.items():
        e0, n0, e1, n1 = box
        img = pl.photo(box, res)
        fig, axs = plt.subplots(1, 2, figsize=(2 * (e1 - e0) / res / 100, (n1 - n0) / res / 100), dpi=100)
        fig.subplots_adjust(left=0, right=1, bottom=0, top=1, wspace=0.005)
        for ax, after in zip(axs, (False, True)):
            ax.imshow(img, extent=(e0, e1, n0, n1), interpolation="nearest")
            areas = [g for q, g in old if g.geom_type.endswith("Polygon") and q["layer"] in ("track_surface", "kerb", "runoff", "pit_lane_area", "building", "stand")]
            gpd.GeoSeries(areas).boundary.plot(ax=ax, color="white", linewidth=0.7)
            gpd.GeoSeries([g for q, g in old if q["layer"] == "barrier"]).plot(ax=ax, color="#00e5ff", linewidth=0.9)
            if after:
                for q, g in new:
                    c = COL.get(q["layer"], "#ffffff")
                    gpd.GeoSeries([g]).plot(ax=ax, color=c, alpha=0.5, linewidth=2.2) if g.geom_type != "LineString" else gpd.GeoSeries([g]).plot(ax=ax, color=c, linewidth=2.2)
                if cor:
                    gpd.GeoSeries([g.boundary if g.geom_type != "LineString" else g for q, g in cor]).plot(ax=ax, color="#ff00ff", linewidth=2, linestyle="--")
            ax.text(0.01, 0.99, (f"{nm.replace('_', ' ')}: candidate. " + ", ".join(f"{NAME[k]}: {k.replace('_', ' ')}" for k in COL if k in count) + "; dashed magenta: proposed correction"
                                 if after else f"{nm.replace('_', ' ')}: approved map ({R['from_map'].get('baseline', '')}). white: areas, cyan: barriers") + f"\n{R['credits'][0]}",
                    transform=ax.transAxes, va="top", color="white", fontsize=10, bbox=dict(facecolor="black", alpha=0.7, pad=3, edgecolor="none"))
            ax.set_xlim(e0, e1); ax.set_ylim(n0, n1); ax.set_axis_off()
        fig.savefig(pics / f"{pl.name}_{nm}.png", dpi=100)
        plt.close(fig)
    print(f"{pl.name}: candidate map with {len(add)} proposed features (" + ", ".join(f"{k} {v}" for k, v in count.items()) + f") and {len(fix)} proposed corrections in "
          f"{out.relative_to(MVP.parent)}/; {len(views)} before-and-after pictures in app/out/map_candidate/")


if __name__ == "__main__":
    main()
