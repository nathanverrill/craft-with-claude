"""Put the fetched pictures and heights on the circuit's metre grid, and measure how the pictures sit.

    python align.py circuits/<circuit>.toml

Writes derived/<source>.tif for every xyz source (pictures at 0.25 m, heights at 1 m) and
derived/shifts.json: the local shift between the picture that is traced (the first) and the others,
by phase correlation in 128 m windows along the box.
"""
import json, sys
import numpy as np, rasterio
from rasterio.warp import Resampling, reproject
from rasterio.transform import from_origin
from pyproj import Transformer
import common


def grid(cfg, res):
    w, s, e, n = cfg["circuit"]["bbox"]
    t = Transformer.from_crs(4326, cfg["circuit"]["crs"], always_xy=True)
    xs, ys = zip(*(t.transform(x, y) for x, y in ((w, s), (e, s), (w, n), (e, n))))
    x0, x1, y0, y1 = np.floor(min(xs)), np.ceil(max(xs)), np.floor(min(ys)), np.ceil(max(ys))
    return from_origin(x0, y1, res, res), int((x1 - x0) / res), int((y1 - y0) / res)


def warp(cfg, src):
    res = 1.0 if src.get("heights") else 0.25
    tf, w, h = grid(cfg, res)
    out = cfg["dir"] / "derived" / f"{src['id']}.tif"
    out.parent.mkdir(exist_ok=True)
    with rasterio.open(cfg["dir"] / "raw" / src["id"] / "joined.tif") as d:
        a = np.zeros((d.count, h, w), d.dtypes[0])
        reproject(rasterio.band(d, list(range(1, d.count + 1))), a, dst_transform=tf, dst_crs=cfg["circuit"]["crs"],
                  resampling=Resampling.bilinear if src.get("heights") else Resampling.cubic)
        with rasterio.open(out, "w", driver="GTiff", width=w, height=h, count=d.count, dtype=a.dtype,
                           crs=cfg["circuit"]["crs"], transform=tf, compress="deflate", tiled=True) as o:
            o.write(a)
    return out


def edges(g):
    from scipy import ndimage as nd
    g = nd.gaussian_filter(g.astype("float32"), 2)
    return np.hypot(nd.sobel(g, 0), nd.sobel(g, 1))


def shift(a, b):
    """How far b must move (cols, rows) to lie on a, and how definite the answer is."""
    win = np.outer(np.hanning(a.shape[0]), np.hanning(a.shape[1]))
    A, B = np.fft.fft2((a - a.mean()) * win), np.fft.fft2((b - b.mean()) * win)
    r = A * np.conj(B)
    c = np.fft.fftshift(np.fft.ifft2(r / (np.abs(r) + 1e-3 * np.abs(r).max())).real)
    from scipy.ndimage import gaussian_filter
    c = gaussian_filter(c, 1.5)
    m = c.shape[0] // 2
    k = c[m - 48:m + 49, m - 48:m + 49]
    y, x = np.unravel_index(k.argmax(), k.shape)
    return x - 48, y - 48, float(k.max() / k.std())


def fit(rows, least=9, floor=1.0):
    """East and north correction as a plane over the box, from the clear windows, outliers dropped."""
    r = np.array([x for x in rows if x[4] > least])
    c = r[:, :2].mean(0)
    A = np.c_[np.ones(len(r)), (r[:, :2] - c) / 1000]
    keep = np.ones(len(r), bool)
    for _ in range(8):
        k = np.linalg.lstsq(A[keep], r[keep, 2:4], rcond=None)[0]
        d = np.hypot(*(r[:, 2:4] - A @ k).T)
        keep = d < max(floor, 2.5 * np.median(d))
    return {"centre": c.tolist(), "k": k.tolist(), "used": int(keep.sum()), "clear": len(r),
            "left_over_m": [round(float(v), 2) for v in np.percentile(d[keep], [50, 90])]}


def correction(cfg):
    """f(x, y) -> (dx, dy) to add to a true position to find it in the traced picture (sign: see use)."""
    f = json.loads((cfg["dir"] / "derived" / "shifts.json").read_text())["fit"]
    c, k = np.array(f["centre"]), np.array(f["k"])
    return lambda x, y: np.stack([np.ones_like(x), (x - c[0]) / 1000, (y - c[1]) / 1000], -1) @ k


if __name__ == "__main__":
    cfg = common.load(sys.argv[1])
    outs = [(s, warp(cfg, s)) for s in cfg["source"] if s["kind"] in ("xyz", "wcs")]
    pics = [p for s, p in outs if not s.get("heights")]
    base = edges(rasterio.open(pics[0]).read().mean(0))
    tf = rasterio.open(pics[0]).transform
    res = {}
    for p in pics[1:]:
        other, rows = edges(rasterio.open(p).read().mean(0)), []
        for r in range(0, base.shape[0] - 512, 512):
            for c in range(0, base.shape[1] - 512, 512):
                dx, dy, q = shift(other[r:r + 512, c:c + 512], base[r:r + 512, c:c + 512])
                x, y = tf * (c + 256, r + 256)
                rows.append([round(x), round(y), dx * .25, -dy * .25, round(q, 1)])
        good = np.array([r for r in rows if r[4] > 9])
        res[p.stem] = rows
        if len(good):
            med = np.median(good[:, 2:4], 0)
            spread = np.percentile(np.hypot(*(good[:, 2:4] - med).T), [50, 90])
            print(f"{pics[0].stem} -> {p.stem}: {len(good)} of {len(rows)} windows clear; move east {med[0]:+.2f} north {med[1]:+.2f} m; "
                  f"left over: middle {spread[0]:.2f}, 90% {spread[1]:.2f} m")
        else:
            print(p.stem, "no clear windows; best", max(r[4] for r in rows))
    ref = cfg["circuit"].get("position_from")
    if ref:
        res["fit"] = fit(res[ref])
        print("correction fitted:", res["fit"])
    (cfg["dir"] / "derived" / "shifts.json").write_text(json.dumps(res))
