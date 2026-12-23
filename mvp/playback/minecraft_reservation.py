"""The circuit reservation in Minecraft: the block mask, its marker blocks, and a picture of the world.

    PY=mvp/geopackage/.venv/bin/python        (shapely, rasterio, numpy, PIL), with PYTHONPATH=app
    $PY mvp/playback/minecraft_reservation.py <circuit> <placement.json> preview [--zoom name:x1:z1:x2:z2:px ...]
    $PY mvp/playback/minecraft_reservation.py <circuit> <placement.json> mask
    $PY mvp/playback/minecraft_reservation.py <circuit> <placement.json> write --server-stopped
    $PY mvp/playback/minecraft_reservation.py <circuit> <placement.json> picture [--zoom name:from_m:to_m ...]

The reservation itself is geographic (mvp/place/reservation.py writes reservation.geojson beside the
place files). This is only the Minecraft adapter: the placement file gives the world, the scale and
where the place's origin sits, and the polygons become columns of blocks.

`preview`  a picture of the mask the geometry gives, before anything is stored or built: look at this first.
`mask`     every block a polygon touches is reserved (so the whole driving surface is, never a block
           less), and the blocks around the outside of the whole are the protected perimeter. Stored
           through the bridge (bridge/reserved.py), which from then on refuses every write into it.
`write`    the markers, with the server stopped: each reserved column one colour from the placement's
           bottom to its top, glass on the perimeter. They show the mask; they are not the mask.
`picture`  top-down, from the world's saved blocks (not from the mask): the highest block of every column.
"""
import argparse, hashlib, json, math, os, sys, time, zlib, gzip, struct
from pathlib import Path
import numpy as np

MVP = Path(__file__).resolve().parents[1]
APP = MVP.parent / "app"
M = 111_320.0
VALUES = {"circuit": 1, "pit_lane": 2, "garages": 3, "other": 4, "infrastructure": 5, "perimeter": 255}
BURN = ["infrastructure", "other", "garages", "pit_lane", "circuit"]          # the last burnt keeps a shared block
MARKERS = {"circuit": "yellow_concrete", "pit_lane": "orange_concrete", "garages": "magenta_concrete",
           "other": "light_blue_concrete", "infrastructure": "lime_concrete", "perimeter": "glass"}
RGB = {"yellow_concrete": (240, 175, 21), "orange_concrete": (224, 97, 0), "magenta_concrete": (169, 48, 159),
       "light_blue_concrete": (36, 137, 199), "lime_concrete": (94, 169, 24), "glass": (235, 250, 255), "water": (38, 70, 120), "air": (12, 12, 16),
       "grass_block": (88, 124, 62), "dirt": (110, 84, 60), "gray_concrete": (62, 66, 70), "sand": (190, 180, 140),
       "smooth_quartz": (226, 222, 214), "smooth_stone": (150, 150, 150), "polished_andesite": (126, 130, 128),
       "stone_bricks": (116, 116, 116), "andesite": (128, 128, 126), "stone": (112, 112, 112), "cobblestone": (104, 104, 104),
       "tuff": (98, 100, 94), "mossy_cobblestone": (98, 112, 92), "gravel": (120, 116, 112), "mud": (60, 58, 62), "clay": (150, 156, 166)}


def placement(path):
    pl = json.loads(Path(path).read_text())
    pl.setdefault("bottom_y", -64)
    pl.setdefault("top_y", 319)
    return pl


def polygons(circuit, pl):
    """class -> shapely geometry in block coordinates (x east, z south; a block is the unit square from its corner)."""
    import shapely
    from shapely.geometry import shape
    place = MVP / "data" / "place" / circuit
    o = json.loads((place / "origin.json").read_text())
    k = math.cos(math.radians(o["lat"]))
    src = place / "reservation.geojson"
    gj = json.loads(src.read_text())
    to_block = lambda c: np.column_stack([pl["x"] + (c[:, 0] - o["lon"]) * M * k / pl["scale"],
                                          pl["z"] - (c[:, 1] - o["lat"]) * M / pl["scale"]])
    out = {f["properties"]["class"]: shapely.transform(shape(f["geometry"]), to_block) for f in gj["features"]}
    return out, src


def make_mask(circuit, pl):
    from rasterio.features import rasterize
    from rasterio.transform import Affine
    from scipy import ndimage as ndi
    geoms, src = polygons(circuit, pl)
    x1, z1, x2, z2 = geoms["whole"].bounds
    x0, z0 = math.floor(x1) - 3, math.floor(z1) - 3
    cols, rows = math.ceil(x2) + 3 - x0, math.ceil(z2) + 3 - z0
    tr = Affine.translation(x0, z0)                         # column, row -> block x, z
    a = rasterize([(geoms[c], VALUES[c]) for c in BURN if c in geoms], out_shape=(rows, cols), transform=tr,
                  all_touched=True, fill=0, dtype="uint8")
    reserved = a > 0
    a[ndi.binary_dilation(reserved, structure=np.ones((3, 3), bool)) & ~reserved] = VALUES["perimeter"]
    rr, cc = np.nonzero(a)
    chunks = sorted({(int(c), int(r)) for c, r in zip((cc + x0) >> 4, (rr + z0) >> 4)})
    head = {"circuit": circuit, "scale": pl["scale"], "x0": x0, "z0": z0, "cols": cols, "rows": rows,
            "values": {str(v): c for c, v in VALUES.items()}, "markers": MARKERS, "y": [pl["bottom_y"], pl["top_y"]],
            "rule": "a block any reservation polygon touches is reserved; the blocks round the outside of the whole are the perimeter",
            "source": str(src.relative_to(MVP.parent)), "source_sha256": hashlib.sha256(src.read_bytes()).hexdigest(),
            "made": time.strftime("%Y-%m-%d", time.gmtime()), "chunks": chunks}
    return head, a


def cmd_preview(a, pl):
    """The mask as it would be, drawn alone over land and sea: nothing is stored, nothing is built."""
    from PIL import Image, ImageDraw
    head, m = make_mask(a.circuit, pl)
    place = MVP / "data" / "place" / a.circuit
    pad = 40
    X0, Z0, W, H = head["x0"] - pad, head["z0"] - pad, head["cols"] + 2 * pad, head["rows"] + 2 * pad
    img = np.zeros((H, W, 3), np.uint8)
    img[:] = (46, 48, 52)
    if (place / "grid.json").exists():                       # land and sea only, to see where it is
        g = json.loads((place / "grid.json").read_text())
        G = np.fromfile(place / "ground.f32", "<f4").reshape(g["rows"], g["cols"])
        east = (X0 + np.arange(W) + 0.5 - pl["x"]) * pl["scale"]
        north = (pl["z"] - (Z0 + np.arange(H) + 0.5)) * pl["scale"]
        c = np.clip(((east - g["west"]) / g["cell_m"]).astype(int), 0, g["cols"] - 1)
        r = np.clip(((g["north"] - north) / g["cell_m"]).astype(int), 0, g["rows"] - 1)
        sea = ~(G[np.ix_(r, c)] > 0.3)
        img[sea] = (24, 38, 64)
    sub = img[pad:pad + head["rows"], pad:pad + head["cols"]]
    for cname, v in VALUES.items():
        sub[m == v] = RGB[MARKERS[cname]]
    out = MVP.parent / "app" / "out" / "reservation"
    out.mkdir(parents=True, exist_ok=True)
    made = []
    for nm, (x1, z1, x2, z2), sc in [("whole", (X0, Z0, X0 + W, Z0 + H), 1)] + [(z.split(":")[0], tuple(int(v) for v in z.split(":")[1:5]), int(z.split(":")[5])) for z in a.zoom or []]:
        crop = img[max(z1 - Z0, 0):z2 - Z0, max(x1 - X0, 0):x2 - X0]
        im = Image.fromarray(crop).resize((crop.shape[1] * sc, crop.shape[0] * sc), Image.NEAREST)
        ImageDraw.Draw(im).text((8, 6), f"{a.circuit} reservation mask (not built): {nm}, 1 block = {pl['scale']} m, north up", fill=(255, 255, 255))
        p = out / f"{a.circuit}_mask_{nm}.png"
        im.save(p)
        made.append(str(p.relative_to(MVP.parent)))
    n = {c: int((m == v).sum()) for c, v in VALUES.items()}
    print(f"{a.circuit}: mask preview, nothing stored or built: " + ", ".join(f"{c} {v:,}" for c, v in n.items()) + " columns; " + ", ".join(made))


def bridge():
    os.chdir(APP)                                           # the bridge works inside app/
    sys.path.insert(0, str(APP))
    from bridge.common import load_env
    load_env()
    from bridge import worlds
    return worlds


def cmd_mask(a, pl):
    head, m = make_mask(a.circuit, pl)
    worlds = bridge()
    from bridge import reserved
    old = reserved.mask(pl["world"])
    gone = []
    if old is not None:                                      # columns that were reserved and no longer are
        was = np.frombuffer(old.data, np.uint8).reshape(old.rows, old.cols)
        rr, cc = np.nonzero(was)
        xs, zs = cc + old.x0, rr + old.z0
        c2, r2 = xs - head["x0"], zs - head["z0"]
        inside = (c2 >= 0) & (c2 < head["cols"]) & (r2 >= 0) & (r2 < head["rows"])
        still = np.zeros(len(xs), bool)
        still[inside] = m[r2[inside], c2[inside]] > 0
        gone = [[int(x), int(z)] for x, z in zip(xs[~still], zs[~still])]
    rel = reserved.folder(pl["world"]) / "reservation_released.json"
    if gone:
        before = json.loads(rel.read_text()) if rel.exists() else []
        rel.parent.mkdir(parents=True, exist_ok=True)
        rel.write_text(json.dumps(sorted({tuple(c) for c in before + gone})))
        print(f"  {len(gone):,} columns leave the reservation: `write` empties their markers, then the terrain is laid there again")
    p = reserved.save(pl["world"], head, m.tobytes())
    n = {c: int((m == v).sum()) for c, v in VALUES.items()}
    print(f"{pl['world']}: mask {head['cols']} x {head['rows']} blocks at x {head['x0']}, z {head['z0']}: "
          + ", ".join(f"{c} {v:,}" for c, v in n.items()) + f" columns; stored at app/{p.relative_to(APP) if p.is_absolute() else p}")


def load_mask(pl):
    bridge()
    from bridge import reserved
    m = reserved.mask(pl["world"])
    if m is None:
        raise SystemExit(f"{pl['world']} has no reservation mask yet: run `mask` first")
    return m, np.frombuffer(m.data, np.uint8).reshape(m.rows, m.cols)


def cmd_write(a, pl):
    m, arr = load_mask(pl)
    from bridge import anvil, ledger, reserved, stats, worlds
    from bridge.offline import region_dir, writing
    from bridge.placing import credit
    if worlds.level() != pl["world"]:
        raise SystemExit(f"The active world is {worlds.level()}, the placement is for {pl['world']}")
    rdir = Path(os.environ.get("WORLD_REGION_DIR") or region_dir())
    anvil.guard(rdir, server_stopped=a.server_stopped)
    names = {v: MARKERS[c] for c, v in VALUES.items()}
    ys = range(pl["bottom_y"], pl["top_y"] + 1)
    began, total, chunks, kinds = time.time(), 0, 0, {}
    T = 64                                                  # blocks a side written at once (memory)
    tiles = {}
    for cx, cz in m.chunks:
        tiles.setdefault(((cx * 16) // 512, (cz * 16) // 512), set()).add(((cx * 16) // T, (cz * 16) // T))
    rel = reserved.folder(pl["world"]) / "reservation_released.json"
    freed = [tuple(c) for c in json.loads(rel.read_text())] if rel.exists() else []
    freed = [c for c in freed if not m.kind(*c)]
    if freed:                                               # old markers out: air, for the terrain generator to lay again
        w = anvil.Writer(rdir, relight_neighbours=True)
        for i in range(0, len(freed), 4000):
            w.write({(x, y, z): "air" for x, z in freed[i:i + 4000] for y in ys}, keep_before=False)
        w.save()
        print(f"  {len(freed):,} released columns emptied")
    if rel.exists():
        rel.unlink()
    with writing(), reserved.marking():
        for reg in sorted(tiles):
            w = anvil.Writer(rdir, relight_neighbours=True)
            for tx, tz in sorted(tiles[reg]):
                c0, r0 = tx * T - m.x0, tz * T - m.z0
                sub = arr[max(r0, 0):max(r0 + T, 0), max(c0, 0):max(c0 + T, 0)]
                rr, cc = np.nonzero(sub)
                if not len(rr):
                    continue
                cells = {}
                for r, c in zip(rr.tolist(), cc.tolist()):
                    b = names[int(sub[r, c])]
                    x, z = m.x0 + max(c0, 0) + c, m.z0 + max(r0, 0) + r
                    cells.update(((x, y, z), b) for y in ys)
                    kinds[b] = kinds.get(b, 0) + len(ys)
                total += len(cells)
                w.write(cells, keep_before=False)
            chunks += w.save()
    secs = time.time() - began
    lo, hi = (m.x0, pl["bottom_y"], m.z0), (m.x0 + m.cols - 1, pl["top_y"], m.z0 + m.rows - 1)
    say = a.say or f"{a.circuit}: circuit reservation markers"
    entry = ledger.record((lo, hi), None, name=say, say=say)
    credit(entry["id"], "claude", {})
    stats.log_event("blocks", label=f"{a.circuit}-reservation", transport="region", commands=0, calls=0, errors=0, error_examples=[],
                    seconds=round(secs, 3), pace=0, cells=kinds, cell_count=total, say=say, request=say, entry=entry["id"],
                    by="claude", skills=[], sources=[m.head.get("source", "")], circuit=a.circuit)
    print(f"{pl['world']}: reservation markers written: {total:,} blocks in {chunks} chunks, y {pl['bottom_y']}..{pl['top_y']}, {secs:.0f}s ("
          + ", ".join(f"{k} {v:,}" for k, v in kinds.items()) + ")")


# ---- the picture: what the saved world holds, read from its region files ----

def chunk_tops(raw, cx, cz):
    """(names, 16x16 index into names) of the highest block that is not air in each column of a chunk, or None."""
    from bridge.region import block_name, parse_nbt
    i = 4 * ((cx & 31) + (cz & 31) * 32)
    off = int.from_bytes(raw[i:i + 3], "big") * 4096
    if not off:
        return None
    (length,) = struct.unpack(">i", raw[off:off + 4])
    kind, body = raw[off + 4], raw[off + 5:off + 4 + length]
    body = gzip.decompress(body) if kind == 1 else zlib.decompress(body) if kind == 2 else body
    names, top = ["air"], np.zeros((16, 16), np.int32)
    for sec in sorted(parse_nbt(body).get("sections", []), key=lambda s: -s["Y"]):
        st = sec.get("block_states")
        if not st:
            continue
        pal = [block_name(e).split("[")[0] for e in st["palette"]]
        if pal == ["air"]:
            continue
        base = len(names)
        names += pal
        data = st.get("data")
        if not data:
            idx = np.zeros((16, 16, 16), np.int32)
        else:
            bits = max(4, (len(pal) - 1).bit_length())
            per = 64 // bits
            longs = np.array(data, dtype=np.int64).view(np.uint64)
            v = (longs[:, None] >> (np.arange(per, dtype=np.uint64) * np.uint64(bits))) & np.uint64((1 << bits) - 1)
            idx = v.reshape(-1)[:4096].astype(np.int32).reshape(16, 16, 16)           # y, z, x
        air = np.array([p in ("air", "cave_air", "void_air") for p in pal])
        solid = ~air[idx]
        has = solid.any(axis=0)
        ytop = 15 - np.argmax(solid[::-1], axis=0)
        pick = np.take_along_axis(idx, ytop[None], axis=0)[0] + base
        need = (top == 0) & has
        top[need] = pick[need]
        if (top > 0).all():
            break
    return names, top


def cmd_picture(a, pl):
    from PIL import Image, ImageDraw
    m, arr = load_mask(pl)
    from bridge.offline import region_dir
    rdir = Path(os.environ.get("WORLD_REGION_DIR") or region_dir())
    pad = 40
    X0, Z0 = (m.x0 - pad) & ~15, (m.z0 - pad) & ~15
    X1, Z1 = (m.x0 + m.cols + pad + 15) & ~15, (m.z0 + m.rows + pad + 15) & ~15
    img = np.zeros((Z1 - Z0, X1 - X0, 3), np.uint8)
    img[:] = RGB["air"]
    files, seen = {}, {}
    for cz in range(Z0 >> 4, Z1 >> 4):
        for cx in range(X0 >> 4, X1 >> 4):
            f = rdir / f"r.{cx >> 5}.{cz >> 5}.mca"
            if f not in files:
                files = {f: f.read_bytes() if f.exists() else None}          # one region file in memory at a time
            if not files[f]:
                continue
            got = chunk_tops(files[f], cx, cz)
            if got is None:
                continue
            names, top = got
            lut = np.array([RGB.get(n, (150, 60, 60) if "concrete" in n else (120, 120, 120)) for n in names], np.uint8)
            img[cz * 16 - Z0:cz * 16 - Z0 + 16, cx * 16 - X0:cx * 16 - X0 + 16] = lut[top]
            for n_, c_ in zip(*np.unique(top, return_counts=True)):
                seen[names[n_]] = seen.get(names[n_], 0) + int(c_)
    out = MVP.parent / "app" / "out" / "reservation"
    out.mkdir(parents=True, exist_ok=True)
    # does the world hold what the mask says? every masked column's top block against its marker
    want = {v: MARKERS[c] for c, v in VALUES.items()}
    sub = img[m.z0 - Z0:m.z0 - Z0 + m.rows, m.x0 - X0:m.x0 - X0 + m.cols]
    wrong = {c: int(((arr == v) & (sub != np.array(RGB[MARKERS[c]], np.uint8)).any(axis=2)).sum()) for c, v in VALUES.items()}
    stray = int(((arr == 0) & np.isin(sub.reshape(-1, 3).view([("", np.uint8)] * 3).reshape(arr.shape),
                                      np.array([RGB[b] for b in MARKERS.values()], np.uint8).view([("", np.uint8)] * 3))).sum())
    legend = [("main circuit", "yellow_concrete"), ("pit lane", "orange_concrete"), ("garages", "magenta_concrete"),
              ("run-off and escape roads", "light_blue_concrete"), ("race-weekend ground", "lime_concrete"),
              ("protected perimeter (glass)", "glass")]

    def save(name, box, scale):
        x1, z1, x2, z2 = box
        crop = img[max(z1 - Z0, 0):z2 - Z0, max(x1 - X0, 0):x2 - X0]
        im = Image.fromarray(crop).resize((crop.shape[1] * scale, crop.shape[0] * scale), Image.NEAREST)
        d = ImageDraw.Draw(im)
        d.rectangle([6, 6, 250, 28 + 16 * len(legend) + 30], fill=(0, 0, 0))
        d.text((12, 10), f"{a.circuit} reservation, {pl['world']}: top block of every column", fill=(255, 255, 255))
        for i, (label, block) in enumerate(legend):
            d.rectangle([12, 28 + 16 * i, 24, 38 + 16 * i], fill=RGB[block])
            d.text((30, 27 + 16 * i), label, fill=(255, 255, 255))
        d.text((12, 30 + 16 * len(legend)), f"x {x1}..{x2}, z {z1}..{z2}; north up; 1 block = {pl['scale']} m", fill=(200, 200, 200))
        d.text((12, 44 + 16 * len(legend)), f"{scale} px a block", fill=(200, 200, 200))
        p = out / f"{pl['world']}_{name}.png"
        im.save(p)
        return p
    made = [save("whole", (X0, Z0, X1, Z1), 1)]
    for z in a.zoom or []:
        nm, x1, z1, x2, z2, sc = z.split(":")
        made.append(save(nm, (int(x1), int(z1), int(x2), int(z2)), int(sc)))
    marks = {b: seen.get(b, 0) for b in MARKERS.values()}
    print(f"{pl['world']}: picture of the saved blocks, {img.shape[1]} x {img.shape[0]} columns: "
          + ", ".join(f"{b} on top of {n:,}" for b, n in marks.items())
          + f"; masked columns whose top block is not their marker: {sum(wrong.values()):,} {wrong}; marker blocks outside the mask: {stray:,}; "
          + ", ".join(str(p.relative_to(MVP.parent)) for p in made))


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("circuit")
    ap.add_argument("placement")
    ap.add_argument("what", choices=["preview", "mask", "write", "picture"])
    ap.add_argument("--server-stopped", action="store_true")
    ap.add_argument("--say", help="the request in the person's words, for the build list")
    ap.add_argument("--zoom", action="append", help="a closer picture: name:x1:z1:x2:z2:pixels_a_block")
    a = ap.parse_args()
    pl = placement(Path(a.placement).resolve())
    {"preview": cmd_preview, "mask": cmd_mask, "write": cmd_write, "picture": cmd_picture}[a.what](a, pl)


if __name__ == "__main__":
    main()
