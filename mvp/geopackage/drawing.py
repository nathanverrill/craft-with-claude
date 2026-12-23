"""Step 3: bring a to-scale vector drawing of the track (a PDF page) onto the ground.

    python drawing.py circuits/<circuit>.toml

The settings name the PDF page and the fill colour of the track ribbon. The ribbon is rebuilt from
the page's own vector shapes, then placed with a shift, a turn and ONE scale (no stretching), first
against the lap's route and then, if a measured track surface exists, it is only compared with it.
Writes `ref_drawing_track`, `ref_drawing_centreline` and `ref_drawing_labels`, each carrying the
misfit, so nobody mistakes a registered drawing for a survey.
"""
import sys
import numpy as np
import pymupdf
from scipy.spatial import cKDTree
from shapely.geometry import LineString, Point, Polygon
from shapely.ops import unary_union
from shapely.affinity import affine_transform
import common, sources


def ribbon(page, grey, min_width):
    polys = []
    for d in page.get_drawings():
        f = d.get("fill")
        if d["type"] != "f" or not f or max(abs(a - b) for a, b in zip(f, grey)) > 0.02:
            continue
        pts = []
        for it in d["items"]:
            if it[0] == "l":
                pts += ([(it[1].x, -it[1].y)] if not pts else []) + [(it[2].x, -it[2].y)]
        if len(pts) >= 3:
            p = Polygon(pts)
            if p.area > 0:
                polys.append(p if p.is_valid else p.buffer(0))
    whole = unary_union(polys).buffer(0.02).buffer(-0.02)          # close hairline cracks between triangles
    core = whole.buffer(-min_width / 2).buffer(min_width / 2 + 0.05)  # where it is at least min_width wide
    keep = unary_union([p for p in polys if p.centroid.within(core)]).buffer(0.02).buffer(-0.02)
    return max(keep.geoms, key=lambda g: g.area) if hasattr(keep, "geoms") else keep


def midline(poly, step):
    """Midway between the ribbon's outer and inner edge, as a closed line."""
    inner = max(poly.interiors, key=lambda r: r.length)
    outer = poly.exterior
    pts = []
    for s in np.arange(0, outer.length, step):
        a = outer.interpolate(s)
        b = inner.interpolate(inner.project(a))
        pts.append(((a.x + b.x) / 2, (a.y + b.y) / 2))
    return LineString(pts + [pts[0]])


def similarity(src, dst):
    """Least-squares shift, turn and one scale taking src points onto dst points."""
    ms, md = src.mean(0), dst.mean(0)
    a, b = src - ms, dst - md
    u, s, vt = np.linalg.svd(b.T @ a)
    d = np.sign(np.linalg.det(u @ vt))
    r = u @ np.diag([1, d]) @ vt
    k = (s * [1, d]).sum() / (a ** 2).sum()
    return k, r, md - k * r @ ms


def register(line, target):
    src = np.array([line.interpolate(s).coords[0] for s in np.linspace(0, line.length, 1500, endpoint=False)])
    dst = np.array([target.interpolate(s).coords[0] for s in np.arange(0, target.length, 1.0)])
    tree, best = cKDTree(dst), None
    k0 = target.length / line.length
    for deg in range(0, 360, 5):                      # try every heading, keep the best
        c, s = np.cos(np.radians(deg)), np.sin(np.radians(deg))
        r = np.array([[c, -s], [s, c]]); k = k0; t = dst.mean(0) - k * r @ src.mean(0)
        for _ in range(40):
            moved = k * src @ r.T + t
            dist, idx = tree.query(moved)
            k, r, t = similarity(src, dst[idx])
        dist = tree.query(k * src @ r.T + t)[0]
        if best is None or np.median(dist) < best[0]:
            best = (np.median(dist), k, r, t, dist)
    return best[1:]


def run(cfg):
    d = cfg["drawing"]
    src = next(s for s in cfg["source"] if s["id"] == d["source"])
    page = pymupdf.open(next((cfg["dir"] / "raw" / d["source"]).glob("*.pdf")))[d["page"]]
    rib = ribbon(page, d["ribbon_fill"], d["min_width_pt"])
    mid = midline(rib, 0.3)
    route = common.route(cfg)[0]
    k, r, t, dist = register(mid, route)
    m = [k * r[0, 0], k * r[0, 1], k * r[1, 0], k * r[1, 1], t[0], t[1]]
    place = lambda g: affine_transform(g, m)
    turn = np.degrees(np.arctan2(r[1, 0], r[0, 0]))
    fit = f"placed on the OSM route: scale {k:.4f} m per point, turn {turn:.2f} deg; misfit to the route median {np.median(dist):.1f} m, 95% {np.percentile(dist, 95):.1f} m"
    print("  " + fit)
    base = {"source": d["source"], "data_date": src.get("data_date"), "licence": src["licence"], "terms": src.get("terms"),
            "evidence": "taken from a drawing", "layout_year": cfg["circuit"]["layout_year"], "registration": fit}
    track, centre = place(rib), place(mid)
    # same running direction and starting place as the lap's route
    ring = list(centre.coords)[:-1]
    if Polygon(ring).exterior.is_ccw == (cfg["circuit"]["direction"] == "clockwise"):
        ring = ring[::-1]
    i0 = int(np.argmin([Point(c).distance(Point(route.coords[0])) for c in ring]))
    ring = ring[i0:] + ring[:i0]
    centre = LineString(ring + [ring[0]])
    print(f"  drawing centre line: {common.true_length(cfg, centre):.0f} m (official {cfg['circuit']['official_length_m']})")
    sources.write(cfg, "ref_drawing_track", [base | {"geometry": track, "source_id": f"page {d['page'] + 1}: track ribbon"}])
    sources.write(cfg, "ref_drawing_centreline", [base | {"geometry": centre, "source_id": f"page {d['page'] + 1}: midway between the ribbon's edges",
                                                         "length_m": round(common.true_length(cfg, centre), 1)}])
    labels = []
    for b in page.get_text("dict")["blocks"]:
        for ln in b.get("lines", []):
            for sp in ln["spans"]:
                txt = sp["text"].strip()
                x, y = (sp["bbox"][0] + sp["bbox"][2]) / 2, -(sp["bbox"][1] + sp["bbox"][3]) / 2
                p = place(Point(x, y))
                if txt and p.distance(track) < d.get("label_reach_m", 120):
                    kind = {v: k for k, v in d.get("label_colours", {}).items()}.get(f"{sp['color']:06x}", "other")
                    labels.append(base | {"geometry": p, "text": txt, "kind": kind, "colour": f"{sp['color']:06x}",
                                          "source_id": f"page {d['page'] + 1}: label", "note": "position of the label on the drawing, not of the thing itself"})
    sources.write(cfg, "ref_drawing_labels", labels)


if __name__ == "__main__":
    run(common.load(sys.argv[1]))
