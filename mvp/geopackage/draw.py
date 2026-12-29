"""Draw a circuit's GeoJSON over its photograph, to be looked at.

    python draw.py circuits/<circuit>.toml OUT.png [west south east north] [--scale PIXELS_PER_M] [--photo SOURCE] [--levels]
"""
import json, sys
import numpy as np, rasterio
from PIL import Image, ImageDraw, ImageFont
from rasterio.windows import from_bounds
from shapely.geometry import shape
from shapely.ops import transform
import align, common

COL = {"track_surface": ("#ff00ff", 60), "track_edge": ("#ff00ff", 255), "kerb": ("#ff2020", 200), "barrier": ("#00e5ff", 255), "pit_lane_area": ("#8060ff", 90),
       "stand": ("#ffa500", 110), "building": ("#ffffff", 110), "landmark": ("#ffff00", 150), "centreline": ("#ffffff", 255), "timing_line": ("#ffff00", 255),
       "structure": ("#00ff00", 255), "corner": ("#ffff00", 255), "marshal_light": ("#40a0ff", 255), "pit_lane": ("#c0a0ff", 255), "other_track": ("#a0a0a0", 255), "water": ("#2060ff", 110)}
RUN = {"gravel": ("#ffd060", 110), "asphalt": ("#404040", 130), "painted asphalt": ("#00c080", 130)}

if __name__ == "__main__":
    a = sys.argv[1:]
    scale = float(a.pop(a.index("--scale") + 1)) if "--scale" in a else 1.0
    cfg = common.load(a[0])
    photo = a.pop(a.index("--photo") + 1) if "--photo" in a else cfg["circuit"].get("position_from")
    levels = "--levels" in a          # stations too: green on the bridge, white on the ground, each with its level
    a = [x for x in a if not x.startswith("--")]
    feats = []
    for n in ("surroundings", "circuit"):
        feats += json.loads((common.REPO / "mvp/data/circuits" / cfg["circuit"]["id"] / f"{n}.geojson").read_text())["features"]
    proj = common.to_crs(cfg)
    if len(a) > 2:
        b = proj(shape({"type": "LineString", "coordinates": [[float(a[2]), float(a[3])], [float(a[4]), float(a[5])]]})).bounds
    else:
        b = proj(shape(next(f for f in feats if f["properties"]["layer"] == "circuit")["geometry"])).bounds
    with rasterio.open(cfg["dir"] / "derived" / f"{photo}.tif") as r:
        im = r.read(window=from_bounds(*b, r.transform), boundless=True, out_shape=(3, int((b[3] - b[1]) * scale), int((b[2] - b[0]) * scale)))
    im = Image.fromarray(im.transpose(1, 2, 0)).convert("RGBA")
    font = ImageFont.load_default(14)
    xy = lambda c: [((p[0] - b[0]) * scale, (b[3] - p[1]) * scale) for p in c]
    feats.sort(key=lambda f: f["properties"]["layer"] == "station")          # labels go on top
    for f in feats:
        p = f["properties"]; L = p["layer"]
        colour, alpha = RUN.get(p.get("surface"), COL.get(L, (None, 0))) if L == "runoff" else COL.get(L, (None, 0))
        if L == "station" and levels:
            colour, alpha = ("#00ff00" if p["level"] else "#ffffff"), 255
        if not colour:
            continue
        if p["status"] == "race weekend":
            colour = "#ff7000" if L == "timing_line" else "#ff3030" if L == "stand" else colour
        g = proj(shape(f["geometry"]))
        lay = Image.new("RGBA", im.size); d = ImageDraw.Draw(lay)
        rgb = tuple(int(colour[i:i + 2], 16) for i in (1, 3, 5))
        for q in getattr(g, "geoms", [g]):
            if q.geom_type == "Polygon":
                d.polygon(xy(q.exterior.coords), fill=rgb + (min(alpha, 70) if L == "structure" else alpha,), outline=rgb + (255,))
            elif q.geom_type == "LineString":
                d.line(xy(q.coords), fill=rgb + (255,), width=3 if L in ("timing_line", "structure") else 2 if L == "barrier" else 1)
            else:
                x, y = xy(q.coords)[0]; r_ = 5 if L == "corner" else 3
                d.ellipse([x - r_, y - r_, x + r_, y + r_], fill=rgb + (255,))
                if L == "station":
                    d.text((x + 6, y - 7), f"L{p['level']}", fill=rgb, font=font, stroke_width=2, stroke_fill="black")
                if L == "corner":
                    d.text((x + 7, y - 8), f"T{p['number']}", fill="white", font=font, stroke_width=2, stroke_fill="black")
        im = Image.alpha_composite(im, lay)
    im.convert("RGB").save(a[1])
