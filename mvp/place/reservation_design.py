"""The reservation as a site plan: look at it over the aerial photograph and the map, and draw where it is wrong.

    PY=mvp/geopackage/.venv/bin/python
    $PY mvp/place/reservation_design.py <circuit> sheets [--only NAME ...]   # working sheets with a metre grid, lap in sections
    $PY mvp/place/reservation_design.py <circuit> views                      # the pictures to show: whole and details, photo and map
    $PY mvp/place/reservation_design.py <circuit> add    <class> "<name>" "<why>" e,n e,n e,n ... [--by WHO]
    $PY mvp/place/reservation_design.py <circuit> remove "<name>" "<why>" e,n e,n e,n ... [--by WHO]
    $PY mvp/place/reservation_design.py <circuit> list | drop <number>
    $PY mvp/place/reservation_design.py <circuit> save                       # keep the reservation as it now stands, in the circuit's folder

Where land is reserved is decided by looking: a person or an agent reads the sheets and draws areas to add to the
reservation or to take out of it, as corner points in metres east and north of the place's origin (the sheets' grid).
Each is kept, with who drew it and why, in circuits/<circuit>/reservation_design.geojson (WGS84): geographic data,
nothing about any platform. mvp/place/reservation.py then joins them to the computed start and rounds the outline.
"""
import argparse, csv, json, math, sys
from pathlib import Path
import numpy as np

MVP = Path(__file__).resolve().parents[1]
M = 111_320.0
FILL = {"circuit": "#f0af15", "pit_lane": "#e06100", "garages": "#a9309f", "other": "#2489c7", "infrastructure": "#5ea918"}


class Place:
    def __init__(self, name):
        self.name = name
        self.cfg = json.loads((MVP / "circuits" / f"{name}.json").read_text())
        self.dir = MVP / "data" / "place" / name
        o = json.loads((self.dir / "origin.json").read_text())
        self.lat, self.lon, self.k = o["lat"], o["lon"], math.cos(math.radians(o["lat"]))
        rows = list(csv.DictReader(open(self.dir / "route.csv")))
        self.P = np.array([(float(r["east"]), float(r["north"])) for r in rows])
        self.folder = MVP / "circuits" / name                       # the circuit's own checked-in folder
        self.design = self.folder / "reservation_design.geojson"

    def ll(self, e, n):
        return self.lon + np.asarray(e) / (M * self.k), self.lat + np.asarray(n) / M

    def en(self, c):
        return np.column_stack([(c[:, 0] - self.lon) * M * self.k, (c[:, 1] - self.lat) * M])

    def shapes(self, path):
        import shapely
        from shapely.geometry import shape
        if not Path(path).exists():
            return []
        return [(f["properties"], shapely.transform(shape(f["geometry"]), self.en)) for f in json.loads(Path(path).read_text())["features"]]

    def photo(self, box, res):
        """The aerial photograph over a box (east0, north0, east1, north1) of the place's own frame, `res` metres a pixel."""
        import rasterio
        from pyproj import Transformer
        from rasterio.windows import from_bounds
        src = MVP / self.cfg["reservation"]["photo"]
        e0, n0, e1, n1 = box
        E, N = np.meshgrid(np.arange(e0, e1, res) + res / 2, np.arange(n1, n0, -res) - res / 2)
        with rasterio.open(src) as r:
            x, y = Transformer.from_crs(4326, r.crs, always_xy=True).transform(*self.ll(E, N))
            w = from_bounds(x.min() - 2, y.min() - 2, x.max() + 2, y.max() + 2, r.transform)
            step = max(1, int(res / r.res[0]))
            img = r.read([1, 2, 3], window=w, out_shape=(3, max(1, int(w.height / step)), max(1, int(w.width / step))), boundless=True)
            tr = r.window_transform(w)
            col = np.clip(((x - tr.c) / (tr.a * step)).astype(int), 0, img.shape[2] - 1)
            row = np.clip(((y - tr.f) / (tr.e * step)).astype(int), 0, img.shape[1] - 1)
        return np.moveaxis(img[:, row, col], 0, -1)

    def map_layers(self):
        import geopandas as gpd, shapely
        m = self.cfg["reservation"]["map"]
        out = {}
        if "geojson" in m:                                  # a circuit's own map of its surroundings: a layer is a value of "layer"
            from shapely.geometry import shape
            fs = json.loads((MVP / m["geojson"]).read_text())["features"]
            hw = lambda q: next((t.split("=")[1] for t in (q.get("tags") or "").split(", ") if t.startswith("highway=")), "")
            for key, layer in m["layers"].items():
                got = [f for f in fs if f["properties"]["layer"] == layer]
                out[key] = gpd.GeoDataFrame({"highway": [hw(f["properties"]) for f in got]},
                                            geometry=[shapely.transform(shape(f["geometry"]), self.en) for f in got])
            return out
        g = MVP / m["gpkg"]
        for key, layer in self.cfg["reservation"]["map"]["layers"].items():
            d = gpd.read_file(g, layer=layer).to_crs(4326)
            out[key] = gpd.GeoDataFrame(d.drop(columns="geometry"), geometry=[shapely.transform(x, self.en) for x in d.geometry])   # metres, no CRS
        return out


def window(pl, s0, s1, pad):
    idx = np.arange(s0, s1) % len(pl.P)
    e, n = pl.P[idx, 0], pl.P[idx, 1]
    return (math.floor((e.min() - pad) / 20) * 20, math.floor((n.min() - pad) / 20) * 20,
            math.ceil((e.max() + pad) / 20) * 20, math.ceil((n.max() + pad) / 20) * 20)


def draw(pl, box, path, base="photo", res=0.25, grid=False, title="", layers=None, alpha=0.38):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    import geopandas as gpd
    e0, n0, e1, n1 = box
    wpx = (e1 - e0) / res
    fig, ax = plt.subplots(figsize=(wpx / 100, (n1 - n0) / res / 100), dpi=100)
    fig.subplots_adjust(left=0.035 if grid else 0, right=1, bottom=0.03 if grid else 0, top=1)
    if base == "photo":
        ax.imshow(pl.photo(box, res), extent=(e0, e1, n0, n1), interpolation="nearest")
    else:
        ax.set_facecolor("#f2efe9")
        L = layers
        if (pl.dir / "grid.json").exists():                 # the sea, from the ground heights (the map's own water is only inland)
            g = json.loads((pl.dir / "grid.json").read_text())
            G = np.fromfile(pl.dir / "ground.f32", "<f4").reshape(g["rows"], g["cols"])
            step = max(res, 1.0)
            cc = np.clip(((np.arange(e0, e1, step) - g["west"]) / g["cell_m"]).astype(int), 0, g["cols"] - 1)
            rr = np.clip(((g["north"] - np.arange(n1, n0, -step)) / g["cell_m"]).astype(int), 0, g["rows"] - 1)
            from scipy import ndimage as ndi
            land = ndi.binary_opening(G[np.ix_(rr, cc)] > 0.3, np.ones((int(15 / step), int(15 / step)), bool))   # moored boats the scan took for land are sea
            sea = ~land
            im = np.zeros(sea.shape + (4,), np.uint8)
            im[sea] = (170, 211, 223, 255)
            ax.imshow(im, extent=(e0, e1, n0, n1), interpolation="nearest", zorder=0)
        if "water" in L and len(L["water"]):
            L["water"].plot(ax=ax, color="#aad3df", zorder=1)
        L["buildings"].plot(ax=ax, color="#d9d0c9", edgecolor="#b9a99b", linewidth=0.4, zorder=2)
        r = L["roads"]
        hw = r["highway"].fillna("") if "highway" in r.columns else None
        big = hw.isin(["primary", "secondary", "tertiary", "trunk", "raceway", "residential", "unclassified", "living_street", "service",
                       "primary_link", "secondary_link", "tertiary_link", "pedestrian"]) if hw is not None else np.ones(len(r), bool)
        r[big].plot(ax=ax, color="#8a8a8a", linewidth=max(3.0, 8.5 / res / 4), zorder=3)      # about 8 m wide, with a casing
        r[big].plot(ax=ax, color="white", linewidth=max(2.0, 7 / res / 4), zorder=4)
        r[~big].plot(ax=ax, color="#c8a3a0", linewidth=0.7, linestyle="--", zorder=4)
    for props, g in pl.shapes(pl.dir / "reservation.geojson"):
        c = props["class"]
        if c == "whole":
            gpd.GeoSeries([g]).boundary.plot(ax=ax, color="black", linewidth=2.6, zorder=8)
            gpd.GeoSeries([g]).boundary.plot(ax=ax, color="white", linewidth=1.2, zorder=9)
        else:
            gpd.GeoSeries([g]).plot(ax=ax, color=FILL[c], alpha=alpha, zorder=7)
    if grid:
        for lay, col in pl.cfg["reservation"].get("sheet_lines", {}).items():      # the map's own lines, to judge by: barriers and the like
            got = [g for q, g in pl.shapes(MVP / pl.cfg["reservation"]["from_map"]["file"]) if q["layer"] == lay]
            if got:
                gpd.GeoSeries(got).plot(ax=ax, color=col, linewidth=1.1, zorder=11)
        for props, g in pl.shapes(pl.design):
            col = {"add": "#00ff66", "correct": "#ff00ff"}.get(props["action"], "#ff2020")
            gpd.GeoSeries([g if g.geom_type == "LineString" else g.boundary]).plot(ax=ax, color=col, linewidth=1.4, linestyle="--", zorder=10)
        ax.set_xticks(np.arange(e0, e1 + 1, 20)); ax.set_yticks(np.arange(n0, n1 + 1, 20))
        ax.tick_params(labelsize=7, length=2, pad=1)
        ax.grid(True, color="white", linewidth=0.35, alpha=0.55)
        ax.tick_params(axis="x", labelrotation=90)
        for i in range(0, len(pl.P), 20):
            if e0 < pl.P[i, 0] < e1 and n0 < pl.P[i, 1] < n1:
                ax.annotate(f"s{i}", pl.P[i], color="yellow", fontsize=7, ha="center", zorder=12)
    else:
        ax.set_axis_off()
    if title:
        ax.text(0.01, 0.99, title, transform=ax.transAxes, va="top", color="white", fontsize=10,
                bbox=dict(facecolor="black", alpha=0.7, pad=3, edgecolor="none"), zorder=20)
    ax.set_xlim(e0, e1); ax.set_ylim(n0, n1)
    path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(path, dpi=100)
    plt.close(fig)


def cmd_sheets(pl, a):
    out = MVP.parent / "app" / "out" / "reservation" / "sheets"
    if a.photo:                                             # the same sheets over another photograph, to check against
        pl.cfg["reservation"]["photo"] = a.photo
        out = out.with_name("sheets_" + Path(a.photo).stem)
    n, span = len(pl.P), 240
    pad = pl.cfg["reservation"].get("sheet_pad_m", 50)
    made = []
    for k, s0 in enumerate(range(0, n, span)):
        nm = f"{k:02d}_s{s0}"
        if a.only and nm not in a.only and str(k) not in a.only:
            continue
        draw(pl, window(pl, s0, min(s0 + span, n), pad), out / f"{nm}.png", grid=True, res=0.25,
             title=f"{pl.name} sheet {k}: lap {s0} to {min(s0 + span, n)} m. Grid 20 m, metres east (across) and north (up) of the origin")
        made.append(nm)
    print(f"{pl.name}: {len(made)} working sheets in app/out/reservation/{out.name}/: " + " ".join(made))


def cmd_views(pl, a):
    out = MVP.parent / "app" / "out" / "reservation"
    layers = pl.map_layers()
    credit = pl.cfg["reservation"].get("credits", ["aerial photograph: IGN (Etalab open licence)", "map: © OpenStreetMap contributors (ODbL)"])
    whole = window(pl, 0, len(pl.P), 90)
    key = "yellow circuit, orange pit lane, magenta pit complex, blue run-off and escape roads, green race-weekend ground; white line: the reserved boundary"
    made = []
    for base, cr in zip(("photo", "map"), credit):
        p = out / f"{pl.name}_reservation_whole_{base}.png"
        draw(pl, whole, p, base=base, res=0.7, layers=layers, title=f"{pl.cfg.get('name', pl.name)}: reserved land\n{key}\n{cr}")
        made.append(p.name)
    for nm, (s0, s1, pad) in pl.cfg["reservation"]["views"].items():
        for base, cr in zip(("photo", "map"), credit):
            p = out / f"{pl.name}_reservation_{nm}_{base}.png"
            draw(pl, window(pl, s0, s1, pad), p, base=base, res=0.22, layers=layers, title=f"{nm.replace('_', ' ')}: reserved land. {cr}")
            made.append(p.name)
    print(f"{pl.name}: {len(made)} pictures in app/out/reservation/: " + " ".join(made))


LABEL = {"circuit": "Circuit", "pit_lane": "Pit lane", "garages": "Pit complex", "other": "Run-off and escape roads",
         "infrastructure": "Race-weekend ground"}


def cmd_save(pl, a):
    """Keep the reservation as it now stands in the circuit's folder: one file with a feature for each section, one
    with the sections joined into a single outline. WGS84, counter-clockwise rings; colours as simplestyle."""
    from shapely.geometry import mapping
    from shapely.geometry.polygon import orient
    from shapely.ops import unary_union
    import shapely
    got = {q["class"]: (q, g) for q, g in pl.shapes(pl.dir / "reservation.geojson")}
    to_ll = lambda c: np.column_stack([np.round(pl.lon + c[:, 0] / (M * pl.k), 8), np.round(pl.lat + c[:, 1] / M, 8)])
    def geo(g):
        parts = [orient(x, 1.0) for x in getattr(g, "geoms", [g])]
        g = shapely.transform(parts[0] if len(parts) == 1 else shapely.MultiPolygon(parts), to_ll)
        if not g.is_valid:                                  # rounding can make two parts touch: mend, keep the areas
            v = shapely.make_valid(g)
            polys = [x for x in getattr(v, "geoms", [v]) for x in getattr(x, "geoms", [x]) if x.geom_type == "Polygon" and x.area > 0]
            g = shapely.MultiPolygon([orient(x, 1.0) for x in polys]) if len(polys) > 1 else orient(polys[0], 1.0)
        return json.loads(shapely.to_geojson(g))
    name = pl.cfg.get("name", pl.name)
    head = {"circuit": name, "frame": "WGS84 longitude, latitude", "made": __import__("time").strftime("%Y-%m-%d"),
            "rule": "land reserved for the circuit and what serves it on race weekend; anything else that overlaps it is cut off",
            "made_by": pl.cfg["reservation"].get("made_by", "mvp/place/reservation.py from the measured corridor, the road's edges and the areas drawn by eye in reservation_design.geojson"),
            "sources": pl.cfg["reservation"].get("sources_note", "")}
    feats = []
    for c in FILL:
        if c in got and not got[c][1].is_empty:
            g = got[c][1]
            feats.append({"type": "Feature", "properties": {"section": c, "name": LABEL[c], "area_m2": round(g.area), "fill": FILL[c], "fill-opacity": 0.5,
                                                            "stroke": FILL[c], "stroke-width": 1}
                          | ({"map_features": got[c][0]["made_of"]} if got[c][0].get("made_of") else {}), "geometry": geo(g)})
    pl.folder.mkdir(parents=True, exist_ok=True)
    one = pl.folder / "reservation_sections.geojson"
    one.write_text(json.dumps({"type": "FeatureCollection", "name": f"{pl.name}_reservation_sections", "about": head, "features": feats}, ensure_ascii=False) + "\n")
    whole = got["whole"][1].buffer(0)                       # the sections joined, as reservation.py joined them
    two = pl.folder / "reservation.geojson"
    two.write_text(json.dumps({"type": "FeatureCollection", "name": f"{pl.name}_reservation", "about": head, "features": [
        {"type": "Feature", "properties": {"name": f"{name}: reserved land", "area_m2": round(whole.area), "sections": [f["properties"]["section"] for f in feats],
                                           "fill": "#888888", "fill-opacity": 0.4, "stroke": "#000000", "stroke-width": 2}, "geometry": geo(whole)}]}, ensure_ascii=False) + "\n")
    n = len(getattr(whole, "geoms", [whole]))
    print(f"{pl.name}: saved {one.relative_to(MVP.parent)} ({len(feats)} sections: " + ", ".join(f"{f['properties']['section']} {f['properties']['area_m2']:,} m2" for f in feats)
          + f") and {two.relative_to(MVP.parent)} (one outline in {n} piece(s), {whole.area:,.0f} m2)")


def cmd_edit(pl, a):
    from shapely.geometry import Polygon, mapping
    from shapely.geometry import LineString
    pts = [tuple(float(v) for v in p.split(",")) for p in a.points]
    line = bool(getattr(a, "line", False))
    g = LineString(pts) if line else Polygon(pts).buffer(0)
    if not line and (g.is_empty or g.area < 1):
        raise SystemExit("That is not an area: give at least three corner points as east,north")
    lon, lat = pl.ll([p[0] for p in pts], [p[1] for p in pts])
    ring = [[round(float(x), 8), round(float(y), 8)] for x, y in zip(lon, lat)]
    gj = json.loads(pl.design.read_text()) if pl.design.exists() else {
        "type": "FeatureCollection", "name": f"{pl.name}_reservation_design",
        "about": "areas drawn by eye over the aerial photograph: added to the reserved land or taken out of it (mvp/place/reservation_design.py)",
        "features": []}
    props = {"action": a.what, "name": a.name, "why": a.why, "by": a.by, "seen_on": pl.cfg["reservation"].get("photo_name", "aerial photograph"),
             "area_m2": round(g.area)}
    # what is really there (a proposed addition to the circuit's map) is kept apart from space only held free ("reserve")
    props["nature"] = "physical" if (a.what == "correct" or getattr(a, "feature", None)) else "reserve"
    for k in ("feature", "kind", "surface", "confidence", "status", "as_of", "source", "use", "use_season", "use_source"):
        if getattr(a, k, None):
            props[k] = getattr(a, k)
    if a.what == "correct":
        props["corrects"] = a.feature_id
    if line:
        props["length_m"] = round(g.length)
    if a.what == "add":
        props["class"] = a.cls
        if a.land:
            props["limit"] = "land"
    gj["features"].append({"type": "Feature", "properties": props, "geometry": {"type": "LineString", "coordinates": ring} if line else {"type": "Polygon", "coordinates": [ring + ring[:1]]}})
    pl.design.write_text(json.dumps(gj, indent=1, ensure_ascii=False) + "\n")
    print(f"{a.what} #{len(gj['features']) - 1}: {a.name}, {g.area:,.0f} m2, {props['nature']}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("circuit")
    sub = ap.add_subparsers(dest="what", required=True)
    p = sub.add_parser("sheets"); p.add_argument("--only", nargs="*"); p.add_argument("--photo", help="another photograph (path under mvp/) to draw the sheets over")
    sub.add_parser("views")
    p = sub.add_parser("add"); p.add_argument("cls", choices=list(FILL)); p.add_argument("name"); p.add_argument("why")
    p.add_argument("points", nargs="+"); p.add_argument("--by", default="claude")
    p.add_argument("--land", action="store_true", help="drawn out over the water: keep only the land in it, up to the quay's edge, without piers")
    phys = lambda q: [q.add_argument("--feature", help="what is really there, as a layer of the circuit's map (runoff, verge, escape_road, service_road, apron, paved, barrier, ...): makes this a proposed addition to the map; without it the area is only space held free"),
                      q.add_argument("--kind"), q.add_argument("--surface"), q.add_argument("--confidence", choices=["high", "medium", "low"]),
                      q.add_argument("--status", choices=["permanent", "race weekend", "year-specific"], help="permanent unless said"), q.add_argument("--as-of", dest="as_of", help="the season or date it is true of"),
                      q.add_argument("--use", help="what an event uses this ground for (e.g. 'Paddock A1'): kept apart from what the ground physically is"), q.add_argument("--use-season", dest="use_season"), q.add_argument("--use-source", dest="use_source"),
                      q.add_argument("--source", help="source ids, e.g. 'fia_2026_map, esri': what it is from the first, where it is from the second"),
                      q.add_argument("--line", action="store_true", help="the points are a line (a barrier), not an area: proposed for the map, not reserved")]
    phys(p)
    p = sub.add_parser("correct", help="a probable error in a feature of the circuit's map: the shape it should have, proposed, nothing changed")
    p.add_argument("feature_id"); p.add_argument("name"); p.add_argument("why"); p.add_argument("points", nargs="+"); p.add_argument("--by", default="claude")
    phys(p)
    p = sub.add_parser("tag", help="say afterwards what an area already drawn really is"); p.add_argument("number", type=int)
    p.add_argument("--feature"); p.add_argument("--kind"); p.add_argument("--surface"); p.add_argument("--confidence", choices=["high", "medium", "low"]); p.add_argument("--reserve", action="store_true")
    p.add_argument("--status", choices=["permanent", "race weekend", "year-specific"]); p.add_argument("--as-of", dest="as_of"); p.add_argument("--source")
    p.add_argument("--use"); p.add_argument("--use-season", dest="use_season"); p.add_argument("--use-source", dest="use_source")
    p.add_argument("--approved", help="a correction Nathan approved: the date and his words"); p.add_argument("--rejected", help="a proposal Nathan rejected: the date and why; it stays on record and leaves the candidate")
    p = sub.add_parser("remove"); p.add_argument("name"); p.add_argument("why"); p.add_argument("points", nargs="+"); p.add_argument("--by", default="claude")
    sub.add_parser("list")
    sub.add_parser("save")
    p = sub.add_parser("drop"); p.add_argument("number", type=int)
    a = ap.parse_args()
    pl = Place(a.circuit)
    if a.what == "sheets":
        cmd_sheets(pl, a)
    elif a.what == "views":
        cmd_views(pl, a)
    elif a.what in ("add", "remove", "correct"):
        cmd_edit(pl, a)
    elif a.what == "save":
        cmd_save(pl, a)
    else:
        gj = json.loads(pl.design.read_text()) if pl.design.exists() else {"features": []}
        if a.what == "tag":
            q = gj["features"][a.number]["properties"]
            for k in ("feature", "kind", "surface", "confidence", "status", "as_of", "source", "approved", "rejected", "use", "use_season", "use_source"):
                if getattr(a, k):
                    q[k] = getattr(a, k)
            q["nature"] = "reserve" if a.reserve else ("physical" if q.get("feature") else q.get("nature", "reserve"))
            if a.reserve:
                [q.pop(k, None) for k in ("feature", "kind", "surface", "confidence")]
            pl.design.write_text(json.dumps(gj, indent=1, ensure_ascii=False) + "\n")
        if a.what == "drop":
            gone = gj["features"].pop(a.number)
            pl.design.write_text(json.dumps(gj, indent=1, ensure_ascii=False) + "\n")
            print(f"dropped #{a.number}: {gone['properties']['name']}")
        for i, f in enumerate(gj["features"]):
            q = f["properties"]
            print(f"#{i} {q['action']:7} {q.get('class', ''):9} {q['area_m2']:>6} m2  {q.get('nature', 'reserve'):8} {q.get('feature', ''):12} {q.get('confidence', ''):6} {q['name']}  ({q['by']}: {q['why']})")


if __name__ == "__main__":
    main()
