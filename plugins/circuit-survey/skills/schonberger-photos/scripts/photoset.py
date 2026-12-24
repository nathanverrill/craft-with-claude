#!/usr/bin/env python3
"""Judge and prepare a set of photographs or video frames for 3D reconstruction.

  look    sizes, cameras, focal length in pixels, sharpness, exposure, neighbours
  frames  pick sharp frames, evenly spread, from an ordered folder of frames
  mask    find what never moves in a video (logos, captions, a car's own body)
  plan    ground pixel, spacing, angles, blur and depth error before shooting
  strip   copy photos without location, names, dates or hidden extras
  fit     scale, turn and place a model from known points or distances

Needs numpy and Pillow. It does not reconstruct anything. It never prints a
location, a serial number or a person's name: only whether a file holds one.
"""
import argparse
import csv
import json
import math
import sys
from pathlib import Path

import numpy as np
from PIL import Image, ImageFilter, ImageOps

KINDS = {".jpg", ".jpeg", ".png", ".tif", ".tiff"}
# EXIF numbers that reconstruction uses, and that say nothing about who or where.
KEEP_MAIN = (271, 272, 274)  # make, model, orientation
KEEP_SUB = (33434, 33437, 34855, 37386, 41989, 40962, 40963)
SMALL = 256


def photos(folder):
    found = sorted(p for p in Path(folder).iterdir()
                   if p.suffix.lower() in KINDS and not p.name.startswith("."))
    if not found:
        sys.exit(f"no photographs in {folder} (reads {', '.join(sorted(KINDS))})")
    return found


def grey(path, width):
    """Grey picture, upright, at most `width` wide, 0 to 255."""
    with Image.open(path) as im:
        im = ImageOps.exif_transpose(im).convert("L")
        if im.width > width:
            im = im.resize((width, max(1, round(im.height * width / im.width))),
                           Image.Resampling.BOX)
        return np.asarray(im, dtype=np.float32)


def sharpness(g):
    """Fine detail against overall contrast. Compare only within one set."""
    lap = (g[:-2, 1:-1] + g[2:, 1:-1] + g[1:-1, :-2] + g[1:-1, 2:]
           - 4 * g[1:-1, 1:-1])
    return float(lap.var() / (g.var() + 1.0))


def alike(a, b):
    """Correlation of two equal pieces, -1 to 1."""
    a, b = a - a.mean(), b - b.mean()
    d = math.sqrt(float((a * a).sum()) * float((b * b).sum()))
    return float((a * b).sum()) / d if d > 1e-6 else 0.0


def overlap(a, b, least=0.3):
    """Shared part of two small pictures, 0 to 1, or None if none can be found.

    It looks for one sideways shift (phase correlation), so it fits neighbours
    from a walk or a video. Turning, zooming or strong depth give None.
    """
    if a.shape != b.shape:
        return None
    h, w = a.shape
    win = np.outer(np.hanning(h), np.hanning(w))
    f = np.fft.rfft2((a - a.mean()) * win) * np.conj(np.fft.rfft2((b - b.mean()) * win))
    peak = np.fft.irfft2(f / (np.abs(f) + 1e-6), s=(h, w))
    best = (least, None)
    for i in np.argsort(peak.ravel())[-3:]:
        y, x = divmod(int(i), w)
        for dy in (y, y - h):
            for dx in (x, x - w):
                hh, ww = h - abs(dy), w - abs(dx)
                if hh < h * 0.2 or ww < w * 0.2:
                    continue
                pa = a[max(dy, 0):max(dy, 0) + hh, max(dx, 0):max(dx, 0) + ww]
                pb = b[max(-dy, 0):max(-dy, 0) + hh, max(-dx, 0):max(-dx, 0) + ww]
                c = alike(pa, pb)
                if c > best[0]:
                    best = (c, hh * ww / (h * w))
    return best[1]


def exif_facts(path):
    with Image.open(path) as im:
        w, h = im.size
        ex = im.getexif()
        sub = ex.get_ifd(0x8769)
        gps = bool(ex.get_ifd(0x8825))
        xmp = any(k in im.info for k in ("xmp", "XML:com.adobe.xmp"))
    f35, mm = sub.get(41989), sub.get(37386)
    f35 = float(f35) if f35 else None
    return {"w": w, "h": h, "gps": gps, "xmp": xmp,
            "camera": " ".join(str(ex.get(k, "")).strip("\0 ") for k in (271, 272)).strip() or "unknown",
            "mm": float(mm) if mm else None, "f35": f35,
            "f_px": f35 * math.hypot(w, h) / math.hypot(36, 24) if f35 else None,
            "shutter": float(sub[33434]) if sub.get(33434) else None,
            "iso": sub.get(34855)}


def do_look(a):
    files = photos(a.folder)
    rows, last = [], None
    for p in files:
        r = {"file": p.name, **exif_facts(p)}
        g = grey(p, 1600)
        r["sharp"] = sharpness(g)
        r["dark"], r["blown"] = float((g <= 3).mean()), float((g >= 252).mean())
        r["mean"] = float(g.mean())
        s = grey(p, SMALL)
        r["overlap"] = overlap(last, s) if last is not None else None
        last = s
        rows.append(r)
    mid = float(np.median([r["sharp"] for r in rows]))
    groups = {}
    for r in rows:
        key = (r["camera"], r["mm"], max(r["w"], r["h"]), min(r["w"], r["h"]))
        groups.setdefault(key, []).append(r)
        r["flags"] = [n for n, bad in (
            ("soft", r["sharp"] < 0.4 * mid),
            ("dark", r["dark"] > 0.2), ("blown", r["blown"] > 0.2),
            ("no focal length", r["f_px"] is None),
            ("near copy", (r["overlap"] or 0) > 0.97)) if bad]
    print(f"{len(rows)} pictures, {len(groups)} camera and zoom group(s)")
    for (cam, mm, big, small), rs in groups.items():
        f = rs[0]["f_px"]
        print(f"  {len(rs)} x {cam}, {big}x{small}, "
              + (f"{mm:g} mm, " if mm else "")
              + (f"focal about {f:.0f} px" if f else "focal length not stated"))
    known = [r["overlap"] for r in rows if r["overlap"] is not None]
    if known:
        print(f"neighbour overlap found for {len(known)} of {len(rows) - 1} pairs: "
              f"middle {np.median(known):.0%}, least {min(known):.0%}")
    else:
        print("neighbour overlap: none found (not in order, or turned and stepped too far)")
    light = [r["mean"] for r in rows]
    if max(light) > 1.6 * max(min(light), 1):
        print(f"brightness varies a lot: {min(light):.0f} to {max(light):.0f} of 255")
    for r in rows:
        if r["flags"]:
            print(f"  {r['file']}: {', '.join(r['flags'])}")
    n = sum(r["gps"] for r in rows)
    print(f"files holding a location: {n}; other embedded notes: {sum(r['xmp'] for r in rows)}"
          + (" (use `strip` before sharing)" if n else ""))
    if a.json:
        Path(a.json).write_text(json.dumps(rows, indent=1))


def choose(small, sharp, low, high):
    """Indexes to keep: the sharpest frame whose overlap with the last is low..high."""
    n, near = len(small), [0]
    while near[-1] + 1 < n and (overlap(small[0], small[near[-1] + 1]) or 0) >= high:
        near.append(near[-1] + 1)
    i = max(near, key=lambda k: sharp[k])
    keep, gaps = [i], []
    while i < n - 1:
        good, seen, j = [], None, i + 1
        while j < n:
            o = overlap(small[i], small[j])
            if o is None or o < low:
                break
            seen = j
            if o <= high:
                good.append(j)
            j += 1
        if not good and j == n:
            break  # the rest hardly moved
        if not good and seen is None:
            gaps.append(i)
        i = max(good, key=lambda k: sharp[k]) if good else (seen or i + 1)
        keep.append(i)
    return keep, gaps


def do_frames(a):
    files = photos(a.folder)
    small = [grey(p, SMALL) for p in files]
    sharp = [sharpness(grey(p, 1600)) for p in files]
    keep, gaps = choose(small, sharp, a.low, a.high)
    Path(a.out).write_text("\n".join(files[i].name for i in keep) + "\n")
    print(f"kept {len(keep)} of {len(files)} frames, listed in {a.out}")
    if gaps:
        print(f"{len(gaps)} step(s) where no shared part was found, after: "
              + ", ".join(files[i].name for i in gaps[:8]))
    print("This spreads frames by how far the picture moved. A camera that only "
          "turned looks the same as one that moved sideways: check by eye.")


def do_mask(a):
    files = photos(a.folder)
    pick = [files[i] for i in np.unique(np.linspace(0, len(files) - 1, min(60, len(files))).astype(int))]
    if len(pick) < 8:
        sys.exit("needs at least 8 frames, from different places")
    with Image.open(pick[0]) as im:
        full = im.size
    stack = np.stack([grey(p, 960) for p in pick])
    mean, change = stack.mean(0), stack.std(0)
    gy, gx = np.gradient(mean)
    still = (change < a.change) & (np.hypot(gx, gy) > 4)
    im = Image.fromarray((still * 255).astype("uint8")).filter(ImageFilter.MaxFilter(9))
    im = im.filter(ImageFilter.MaxFilter(5)).resize(full, Image.Resampling.NEAREST)
    out = ImageOps.invert(im)
    out.save(a.out)
    part = 1 - np.asarray(out).mean() / 255
    print(f"{part:.1%} of the picture never moves; black in {a.out} (black = ignore)")


def do_plan(a):
    wide = a.width
    fpx = a.focal35 * wide / 36 if a.focal35 else wide / 2 / math.tan(math.radians(a.hfov / 2))
    z, cover = a.distance, a.distance * wide / fpx
    print(f"one pixel at {z:g} m covers {1000 * z / fpx:.1f} mm; one picture covers {cover:.1f} m")
    if a.speed:
        step = a.speed / a.fps
        print(f"the camera moves {step:.2f} m between frames; blur sideways "
              f"{a.speed * a.shutter * fpx / z:.1f} px at {z:g} m")
        base = max(1, math.floor(cover * (1 - a.overlap) / step)) * step
        print(f"take every {round(base / step)}th frame for about {1 - base / cover:.0%} overlap"
              if base < cover else "even neighbouring frames do not overlap at that distance")
    else:
        base = cover * (1 - a.overlap)
    print(f"step sideways {base:.2f} m between pictures "
          f"({max(0, 1 - base / cover):.0%} overlap), {math.degrees(2 * math.atan(base / 2 / z)):.1f} degrees")
    if a.length:
        print(f"about {math.ceil(a.length / base) + 1} pictures for one pass along {a.length:g} m")
    for name, b in (("neighbours", base), ("widest pair that still overlaps half", cover / 2)):
        print(f"depth error for a {a.error:g} px mistake, {name} ({b:.1f} m apart): "
              f"{z * z / (b * fpx) * a.error * 100:.1f} cm")
    print("Geometry only, before scale, drift and matching mistakes: a best case.")


def jpeg_clean(data, exif):
    """The same compressed picture with only colour data and `exif` as extras."""
    if data[:2] != b"\xff\xd8":
        raise ValueError("not a JPEG")
    out, i, placed = bytearray(b"\xff\xd8"), 2, False
    while True:
        if data[i] != 0xFF:
            raise ValueError("damaged JPEG")
        while data[i + 1] == 0xFF:
            i += 1
        kind = data[i + 1]
        if kind == 0xD9:
            return bytes(out + b"\xff\xd9")  # anything after the end is dropped
        size = int.from_bytes(data[i + 2:i + 4], "big")
        body = data[i + 4:i + 2 + size]
        extra = 0xE0 <= kind <= 0xEF or kind == 0xFE
        good = (kind == 0xE0 and body[:5] == b"JFIF\0" or kind == 0xEE
                or kind == 0xE2 and body[:12] == b"ICC_PROFILE\0")
        if not placed and kind != 0xE0:
            if exif:
                out += b"\xff\xe1" + (len(exif) + 2).to_bytes(2, "big") + exif
            placed = True
        if not extra or good:
            out += data[i:i + 2 + size]
        i += 2 + size
        if kind == 0xDA:  # picture data runs to the next real marker
            j = i
            while data[j] != 0xFF or data[j + 1] == 0 or 0xD0 <= data[j + 1] <= 0xD7:
                j += 1
            out += data[i:j]
            i = j


def do_strip(a):
    out = Path(a.out)
    if out.resolve() == Path(a.folder).resolve():
        sys.exit("write to another folder: the originals stay as they are")
    out.mkdir(parents=True, exist_ok=True)
    done = 0
    for p in photos(a.folder):
        with Image.open(p) as im:
            old, new = im.getexif(), Image.Exif()
            for k in KEEP_MAIN:
                if k in old:
                    new[k] = old[k]
            sub = old.get_ifd(0x8769)
            keep = {k: sub[k] for k in KEEP_SUB if k in sub}
            if keep:
                new[0x8769] = keep
            if im.format == "JPEG":
                (out / p.name).write_bytes(jpeg_clean(p.read_bytes(), new.tobytes()))
            else:
                clean = Image.frombytes(im.mode, im.size, im.tobytes())
                if im.mode == "P":
                    clean.putpalette(im.getpalette())
                clean.save(out / p.name)
        with Image.open(out / p.name) as im:
            if im.getexif().get_ifd(0x8825) or "xmp" in im.info:
                sys.exit(f"{p.name}: something was left behind; do not share it")
        done += 1
    print(f"{done} clean copies in {out}: focal length and camera kept; location, dates, "
          "names, serial numbers, thumbnails and attached video removed. "
          "Faces, number plates and file names are still there.")


def similarity(m, r):
    """Scale, turn, shift with r = s * R @ m + t, least squares (Umeyama 1991)."""
    cm, cr = m.mean(0), r.mean(0)
    u, d, vt = np.linalg.svd((r - cr).T @ (m - cm) / len(m))
    k = np.diag([1, 1, np.sign(np.linalg.det(u) * np.linalg.det(vt))])
    rot = u @ k @ vt
    s = float((d * np.diag(k)).sum() / ((m - cm) ** 2).sum(1).mean())
    return s, rot, cr - s * rot @ cm


def do_fit(a):
    with open(a.table, newline="") as f:
        rows = [r for r in csv.DictReader(f)]
    if rows and "real" in rows[0]:
        s = np.array([float(r["real"]) / float(r["model"]) for r in rows])
        w = np.array([float(r["real"]) for r in rows])
        best = float((s * w).sum() / w.sum())
        print(f"scale {best:.6g} metres per model unit, from {len(s)} distance(s)")
        for r, v in zip(rows, s):
            print(f"  {r['name']}: {100 * (best / v - 1):+.2f}% ({float(r['model']) * best - float(r['real']):+.3f} m)")
        if len(s) < 3:
            print("fewer than three distances: a wrong one cannot be seen")
        return
    m = np.array([[float(r[k]) for k in ("mx", "my", "mz")] for r in rows])
    r3 = np.array([[float(r[k]) for k in ("x", "y", "z")] for r in rows])
    if len(m) < 3:
        sys.exit("needs three points at least, not on one line")
    for name, pts in (("model", m), ("real", r3)):
        sv = np.linalg.svd(pts - pts.mean(0), compute_uv=False)
        if sv[1] < 0.05 * sv[0]:
            sys.exit(f"the {name} points lie almost on one line: the turn about it is not fixed")
    s, rot, t = similarity(m, r3)
    miss = np.linalg.norm(s * m @ rot.T + t - r3, axis=1)
    print(f"scale {s:.6g}; RMS miss {math.sqrt(float((miss ** 2).mean())):.3f} m on the points used")
    left = []
    for i in range(len(m)):
        text = f"  {rows[i]['name']}: {miss[i]:.3f} m"
        if len(m) >= 4:
            o = np.arange(len(m)) != i
            sv = np.linalg.svd(m[o] - m[o].mean(0), compute_uv=False)
            if sv[1] >= 0.05 * sv[0]:
                s2, r2, t2 = similarity(m[o], r3[o])
                left.append(float(np.linalg.norm(s2 * r2 @ m[i] + t2 - r3[i])))
                text += f"; {left[-1]:.3f} m when left out of the fit"
        print(text)
    if left:
        print(f"honest figure (each point left out in turn): RMS {math.sqrt(sum(v * v for v in left) / len(left)):.3f} m")
    else:
        print("no check was possible: use four points or more")
    if a.out:
        mat = np.eye(4)
        mat[:3, :3], mat[:3, 3] = s * rot, t
        Path(a.out).write_text(json.dumps({"matrix_model_to_real": mat.tolist(), "scale": s}, indent=1))


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("look"); p.add_argument("folder"); p.add_argument("--json"); p.set_defaults(go=do_look)
    p = sub.add_parser("frames"); p.add_argument("folder"); p.add_argument("out")
    p.add_argument("--low", type=float, default=0.75); p.add_argument("--high", type=float, default=0.9)
    p.set_defaults(go=do_frames)
    p = sub.add_parser("mask"); p.add_argument("folder"); p.add_argument("out")
    p.add_argument("--change", type=float, default=6.0); p.set_defaults(go=do_mask)
    p = sub.add_parser("plan"); p.add_argument("--distance", type=float, required=True, help="metres to the thing")
    p.add_argument("--width", type=int, required=True, help="picture width in pixels")
    lens = p.add_mutually_exclusive_group(required=True)
    lens.add_argument("--focal35", type=float, help="35 mm equivalent focal length")
    lens.add_argument("--hfov", type=float, help="horizontal field of view, degrees")
    p.add_argument("--overlap", type=float, default=0.75); p.add_argument("--length", type=float)
    p.add_argument("--error", type=float, default=1.0, help="matching mistake in pixels")
    p.add_argument("--speed", type=float, help="camera speed, m/s"); p.add_argument("--fps", type=float, default=25)
    p.add_argument("--shutter", type=float, default=0.002, help="seconds"); p.set_defaults(go=do_plan)
    p = sub.add_parser("strip"); p.add_argument("folder"); p.add_argument("out"); p.set_defaults(go=do_strip)
    p = sub.add_parser("fit"); p.add_argument("table", help="CSV: name,mx,my,mz,x,y,z or name,model,real")
    p.add_argument("--out"); p.set_defaults(go=do_fit)
    a = ap.parse_args(argv)
    a.go(a)


if __name__ == "__main__":
    main()
