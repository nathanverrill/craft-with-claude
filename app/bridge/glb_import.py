"""A 3D model made into blocks: a binary glTF (.glb, or .gltf with its files)
read, turned into a cube of blocks and saved as `builds/<name>.nbt`, to `put`.

What it reads: triangle meshes in the scene, with each node's position,
rotation and scale; colour from the material, vertex colours and the base
colour texture (PNG or JPEG, read through macOS `sips` or Pillow). Meshes
compressed with Draco or meshopt are refused: export without compression.

How: every triangle is sampled at points closer together than half a block,
each point a quarter of a block inside the surface (so a model `bridge glb`
wrote comes back block for block), and each block takes the average colour of
its points, matched to the nearest block colour (the mural palette). A
see-through material (alpha below 0.6) becomes glass.

The result is a shell one block thick. `--solid` fills what the shell
encloses. An open scan (a wall, a corner, a room) encloses nothing, so
`--relief` makes it a solid panel instead: it stands, and holds together as LEGO.

Size: `--size N` makes the longest side N blocks (default 64); `--scale S` is
S blocks a metre instead (1 keeps a phone scan at its real size). glTF is +Y
up with the front facing +Z, so the model's front faces whoever places it.
A scan made at an angle is turned square with the blocks first (`--turn
auto`, the default; or `--turn DEGREES`, 0 for none).
"""

import base64
import io
import json
import math
import shutil
import struct
import subprocess
import tempfile
from array import array
from collections import Counter
from pathlib import Path

from .image import Palette, decode_png

COMPONENTS = {5120: ("b", 127), 5121: ("B", 255), 5122: ("h", 32767), 5123: ("H", 65535),
              5125: ("I", None), 5126: ("f", None)}
WIDTH = {"SCALAR": 1, "VEC2": 2, "VEC3": 3, "VEC4": 4, "MAT4": 16}
COMPRESSED = ("KHR_draco_mesh_compression", "EXT_meshopt_compression", "KHR_meshopt_compression")


class ModelError(ValueError):
    pass


# -- reading the file ---------------------------------------------------------

def read_gltf(path) -> tuple[dict, bytes, Path]:
    """(the JSON document, the binary chunk, the folder) of a .glb or .gltf."""
    path = Path(path)
    data = path.read_bytes()
    if data[:4] == b"glTF":
        _, version, _ = struct.unpack("<4sII", data[:12])
        if version != 2:
            raise ModelError(f"glTF version {version}: only 2 is read")
        n, kind = struct.unpack("<I4s", data[12:20])
        if kind != b"JSON":
            raise ModelError("the first chunk is not JSON")
        doc = json.loads(data[20:20 + n])
        blob, pos = b"", 20 + n
        if pos + 8 <= len(data):
            m, kind = struct.unpack("<I4s", data[pos:pos + 8])
            if kind == b"BIN\x00":
                blob = data[pos + 8:pos + 8 + m]
        return doc, blob, path.parent
    try:
        return json.loads(data), b"", path.parent
    except ValueError as e:
        raise ModelError("not a .glb or .gltf file") from e


class Model:
    def __init__(self, doc: dict, blob: bytes, folder: Path):
        self.doc, self.folder = doc, folder
        used = set(doc.get("extensionsRequired", [])) | set(doc.get("extensionsUsed", []))
        if used & set(COMPRESSED):
            raise ModelError("the meshes are compressed (" + ", ".join(sorted(used & set(COMPRESSED)))
                             + "): export the model again without compression")
        self.buffers = []
        for i, b in enumerate(doc.get("buffers", [])):
            uri = b.get("uri")
            self.buffers.append(blob if uri is None and i == 0 else self._uri(uri))
        self.textures: dict[int, tuple] = {}

    def _uri(self, uri: str) -> bytes:
        if uri.startswith("data:"):
            return base64.b64decode(uri.partition(",")[2])
        return (self.folder / uri).read_bytes()

    def view(self, i: int) -> tuple[bytes, int]:
        v = self.doc["bufferViews"][i]
        start = v.get("byteOffset", 0)
        return self.buffers[v["buffer"]][start:start + v["byteLength"]], v.get("byteStride", 0)

    def accessor(self, i: int) -> list:
        """An accessor's elements as tuples of floats (normalized ones 0 to 1)."""
        a = self.doc["accessors"][i]
        code, top = COMPONENTS[a["componentType"]]
        width, count = WIDTH[a["type"]], a["count"]
        if "sparse" in a:
            raise ModelError("sparse accessors are not read")
        if "bufferView" not in a:
            return [(0.0,) * width] * count
        data, stride = self.view(a["bufferView"])
        size = struct.calcsize(code)
        stride = stride or size * width
        start = a.get("byteOffset", 0)
        if stride == size * width:
            flat = array(code, data[start:start + count * stride])
            out = [tuple(flat[k * width:(k + 1) * width]) for k in range(count)]
        else:
            fmt = "<" + code * width
            out = [struct.unpack_from(fmt, data, start + k * stride) for k in range(count)]
        if a.get("normalized") and top:
            out = [tuple(max(c / top, -1.0) for c in e) for e in out]
        return out

    def texture(self, i: int):
        """(width, height, rows of rgb) of a texture's image, cached; None if unreadable."""
        if i not in self.textures:
            self.textures[i] = None
            src = self.doc["textures"][i].get("source")
            if src is not None:
                img = self.doc["images"][src]
                raw = self.view(img["bufferView"])[0] if "bufferView" in img else self._uri(img["uri"])
                try:
                    self.textures[i] = decode_image(raw)
                except (ValueError, OSError, subprocess.CalledProcessError):
                    pass
        return self.textures[i]


def decode_image(raw: bytes, largest: int = 1024):
    """(width, height, rows of rgb) of PNG or JPEG bytes, no larger than `largest`."""
    try:
        from PIL import Image  # optional
        im = Image.open(io.BytesIO(raw)).convert("RGB")
        im.thumbnail((largest, largest))
        return im.width, im.height, [[im.getpixel((x, y)) for x in range(im.width)] for y in range(im.height)]
    except ImportError:
        pass
    if not shutil.which("sips"):
        raise ValueError("reading textures needs macOS sips or Pillow")
    with tempfile.TemporaryDirectory() as tmp:
        src, out = Path(tmp) / "in", Path(tmp) / "out.png"
        src.write_bytes(raw)
        subprocess.run(["sips", "-s", "format", "png", "-Z", str(largest), str(src), "--out", str(out)],
                       capture_output=True, check=True)
        return decode_png(out.read_bytes())


# -- the scene ----------------------------------------------------------------

def _mul(a, b):
    return [sum(a[r + 4 * k] * b[k + 4 * c] for k in range(4)) for c in range(4) for r in range(4)]


def node_matrix(node: dict) -> list:
    """A node's local matrix, column-major as glTF stores it."""
    if "matrix" in node:
        return list(node["matrix"])
    tx, ty, tz = node.get("translation", (0, 0, 0))
    x, y, z, w = node.get("rotation", (0, 0, 0, 1))
    sx, sy, sz = node.get("scale", (1, 1, 1))
    rot = [1 - 2 * (y * y + z * z), 2 * (x * y + z * w), 2 * (x * z - y * w), 0,
           2 * (x * y - z * w), 1 - 2 * (x * x + z * z), 2 * (y * z + x * w), 0,
           2 * (x * z + y * w), 2 * (y * z - x * w), 1 - 2 * (x * x + y * y), 0,
           0, 0, 0, 1]
    for c, s in enumerate((sx, sy, sz)):
        for r in range(3):
            rot[4 * c + r] *= s
    rot[12:15] = tx, ty, tz
    return rot


def _apply(m, p):
    x, y, z = p
    return (m[0] * x + m[4] * y + m[8] * z + m[12], m[1] * x + m[5] * y + m[9] * z + m[13],
            m[2] * x + m[6] * y + m[10] * z + m[14])


def _srgb(c: float) -> float:
    c = min(max(c, 0.0), 1.0)
    return 255 * (12.92 * c if c <= .0031308 else 1.055 * c ** (1 / 2.4) - .055)


def triangles(model: Model):
    """Each triangle of the scene: (three points, a colour function of the
    barycentric weights giving sRGB 0-255, alpha)."""
    doc = model.doc
    scenes = doc.get("scenes") or [{"nodes": list(range(len(doc.get("nodes", []))))}]
    roots = scenes[doc.get("scene", 0)].get("nodes", [])
    stack = [(n, [1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1, 0, 0, 0, 0, 1]) for n in roots]
    while stack:
        n, parent = stack.pop()
        node = doc["nodes"][n]
        m = _mul(parent, node_matrix(node))
        stack.extend((c, m) for c in node.get("children", []))
        if "mesh" not in node:
            continue
        for prim in doc["meshes"][node["mesh"]]["primitives"]:
            if prim.get("mode", 4) != 4:
                continue  # points and lines carry no surface
            if set(prim.get("extensions", {})) & set(COMPRESSED):
                raise ModelError("a mesh is compressed: export the model again without compression")
            yield from _primitive(model, prim, m)


def _primitive(model: Model, prim: dict, m):
    att = prim["attributes"]
    pts = [_apply(m, p) for p in model.accessor(att["POSITION"])]
    idx = [int(i[0]) for i in model.accessor(prim["indices"])] if "indices" in prim else list(range(len(pts)))
    mat = model.doc["materials"][prim["material"]] if "material" in prim else {}
    pbr = mat.get("pbrMetallicRoughness", {})
    factor = pbr.get("baseColorFactor", [1, 1, 1, 1])
    alpha = factor[3] if mat.get("alphaMode") == "BLEND" else 1.0
    tex = uv = None
    if "baseColorTexture" in pbr:
        tex = model.texture(pbr["baseColorTexture"]["index"])
        key = f"TEXCOORD_{pbr['baseColorTexture'].get('texCoord', 0)}"
        uv = model.accessor(att[key]) if tex and key in att else None
    cols = model.accessor(att["COLOR_0"]) if "COLOR_0" in att else None

    def colour_of(a, b, c):
        def at(w):
            lin = list(factor[:3])
            if cols:
                for k in range(3):
                    lin[k] *= sum(cols[v][k] * wv for v, wv in zip((a, b, c), w))
            rgb = [_srgb(x) for x in lin]
            if uv:
                u = sum(uv[v][0] * wv for v, wv in zip((a, b, c), w)) % 1.0
                t = sum(uv[v][1] * wv for v, wv in zip((a, b, c), w)) % 1.0
                tw, th, rows = tex
                px = rows[min(int(t * th), th - 1)][min(int(u * tw), tw - 1)]
                rgb = [px[k] * rgb[k] / 255 for k in range(3)]
            return rgb
        return at

    for t in range(0, len(idx) - 2, 3):
        a, b, c = idx[t:t + 3]
        yield (pts[a], pts[b], pts[c]), colour_of(a, b, c), alpha


# -- into blocks --------------------------------------------------------------

def square_turn(tris: list) -> float:
    """The turn about the vertical (degrees, 0 to 89) that squares the model
    with the block grid: the one whose footprint box is smallest. A scan is
    rarely made facing north; a model already square stays as it is."""
    pts = [p for t in tris for p in t[0]]
    pts = pts[::max(1, len(pts) // 6000)]

    def area(deg):
        c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
        xs = [c * x + s * z for x, _, z in pts]
        zs = [c * z - s * x for x, _, z in pts]
        return (max(xs) - min(xs)) * (max(zs) - min(zs))
    best = min(range(90), key=area)
    return 0.0 if area(0) <= area(best) * 1.01 else float(best)


def turned(tris: list, deg: float) -> list:
    """The triangles turned `deg` degrees about the vertical."""
    if not deg:
        return tris
    c, s = math.cos(math.radians(deg)), math.sin(math.radians(deg))
    return [(tuple((c * x + s * z, y, c * z - s * x) for x, y, z in t), colour, alpha)
            for t, colour, alpha in tris]


def voxelize(tris: list, size: int | None = 64, scale: float | None = None) -> dict:
    """{(x, y, z): (r, g, b, alpha)} with x right, y up, z forward (the
    model's -Z), every coordinate from 0."""
    if not tris:
        return {}
    allp = [p for t in tris for p in t[0]]
    lo = [min(p[i] for p in allp) for i in range(3)]
    hi = [max(p[i] for p in allp) for i in range(3)]
    if scale is None:
        scale = size / max(max(h - l for h, l in zip(hi, lo)), 1e-9)
    sums: dict = {}
    for (p0, p1, p2), colour, alpha in tris:
        a, b, c = ([(p[i] - lo[i]) * scale for i in range(3)] for p in (p0, p1, p2))
        u = [b[i] - a[i] for i in range(3)]
        v = [c[i] - a[i] for i in range(3)]
        nrm = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
        ln = math.sqrt(sum(x * x for x in nrm))
        if ln < 1e-12:
            continue
        inward = [-0.25 * x / ln for x in nrm]
        longest = max(math.dist(a, b), math.dist(b, c), math.dist(c, a))
        steps = max(1, math.ceil(longest * 2))
        _add(sums, a, b, c, (1 / 3, 1 / 3, 1 / 3), inward, colour, alpha)
        for i in range(steps + 1):
            for j in range(steps + 1 - i):
                _add(sums, a, b, c, (1 - (i + j) / steps, i / steps, j / steps), inward, colour, alpha)
    return {(x, y, -z): (v[0] / v[4], v[1] / v[4], v[2] / v[4], v[3] / v[4]) for (x, y, z), v in sums.items()}


def _add(sums, a, b, c, w, inward, colour, alpha):
    w = [x * 0.98 + 0.02 / 3 for x in w]  # off the edges, toward the middle
    p = [a[k] * w[0] + b[k] * w[1] + c[k] * w[2] + inward[k] for k in range(3)]
    key = (math.floor(p[0]), math.floor(p[1]), math.floor(p[2]))
    s = sums.setdefault(key, [0.0, 0.0, 0.0, 0.0, 0])
    for k, v in enumerate((*colour(w), alpha, 1)):
        s[k] += v


def to_blocks(voxels: dict) -> dict:
    """{(x, y, z): block} for voxels of colour, matched to the nearest block,
    every coordinate from 0."""
    if not voxels:
        return {}
    dx, dy, dz = (min(p[i] for p in voxels) for i in range(3))
    palette = Palette()
    return {(x - dx, y - dy, z - dz): _block(palette, rgba) for (x, y, z), rgba in voxels.items()}


def _block(palette: Palette, rgba) -> str:
    """The nearest block; see-through is glass, stained if it has a colour."""
    *rgb, alpha = rgba
    block = palette.nearest(rgb)[0]
    if alpha >= 0.6:
        return block
    dye = block.removesuffix("_concrete").removesuffix("_wool")
    return f"{dye}_stained_glass" if dye != block and max(rgb) - min(rgb) >= 40 else "glass"


def fill(cells: dict) -> dict:
    """The cells with what they enclose filled: every empty cell the outside
    cannot reach takes the block of the nearest cell above it."""
    w = max(p[0] for p in cells) + 1
    h = max(p[1] for p in cells) + 1
    d = max(p[2] for p in cells) + 1
    outside = set()
    todo = [(-1, -1, -1)]
    outside.add(todo[0])
    while todo:
        x, y, z = todo.pop()
        for nx, ny, nz in ((x + 1, y, z), (x - 1, y, z), (x, y + 1, z), (x, y - 1, z), (x, y, z + 1), (x, y, z - 1)):
            if -1 <= nx <= w and -1 <= ny <= h and -1 <= nz <= d and (nx, ny, nz) not in outside \
                    and (nx, ny, nz) not in cells:
                outside.add((nx, ny, nz))
                todo.append((nx, ny, nz))
    out = dict(cells)
    for x in range(w):
        for z in range(d):
            above = None
            for y in range(h - 1, -1, -1):
                if (x, y, z) in cells:
                    above = cells[x, y, z]
                elif above and (x, y, z) not in outside:
                    out[x, y, z] = above
    return out


def relief(cells: dict) -> dict:
    """The cells made a solid panel: each row front to back filled from its
    first block to the back with that block, on a whole back wall that holds
    the islands (a chair, a patch of ceiling)."""
    back = max(p[2] for p in cells)
    first: dict = {}
    for (x, y, z), b in cells.items():
        if (x, y) not in first or z < first[x, y][0]:
            first[x, y] = (z, b)
    out = dict(cells)
    for (x, y), (z0, b) in first.items():
        for z in range(z0, back + 1):
            out.setdefault((x, y, z), b)
    common = Counter(cells.values()).most_common(1)[0][0]
    xs, ys = [p[0] for p in first], [p[1] for p in first]
    for x in range(min(xs), max(xs) + 1):
        for y in range(min(ys), max(ys) + 1):
            out.setdefault((x, y, back), common)
    return out


def nbt_bytes(cells: dict) -> bytes:
    from .structure import structure_bytes
    size = [max(p[i] for p in cells) + 1 for i in range(3)]
    names = sorted(set(cells.values()))
    index = {n: i for i, n in enumerate(names)}
    blocks = [(x, y, z, index[b]) for (x, y, z), b in sorted(cells.items())]
    return structure_bytes(size, names, blocks)


def cmd_import(args) -> None:
    """Turn a .glb or .gltf into builds/<name>.nbt."""
    from . import ledger
    from .common import shown
    path = Path(args.file)
    name = ledger.slug(args.name or path.stem)
    try:
        model = Model(*read_gltf(path))
        tris = list(triangles(model))
    except (ModelError, KeyError, IndexError) as e:
        raise SystemExit(f"Can't read {path.name}: {e}") from e
    if not tris:
        raise SystemExit(f"{path.name} has no triangles (a point cloud or an empty scene?)")
    turn = square_turn(tris) if args.turn == "auto" else float(args.turn)
    cells = to_blocks(voxelize(turned(tris, turn), args.size, args.scale))
    if not cells:
        raise SystemExit("Nothing came out: try a larger --size.")
    if args.solid:
        cells = fill(cells)
    elif args.relief:
        cells = relief(cells)
    out = Path("builds") / f"{name}.nbt"
    out.parent.mkdir(exist_ok=True)
    from . import credit_tag, stats, worlds
    try:
        world = worlds.level()
    except SystemExit:
        world = None
    out.write_bytes(credit_tag.with_tag(nbt_bytes(cells), credit_tag.fields(
        by="claude (import)", say=f"import of {path.name}", time=stats.now_iso(), world=world), 9))
    w, h, d = (max(p[i] for p in cells) + 1 for i in range(3))
    kinds = len(set(cells.values()))
    turn_note = f", turned {turn:g}°" if turn else ""
    print(f"Wrote {shown(out)}: {w} wide, {h} high, {d} deep, {len(cells):,} blocks of {kinds} kinds, "
          f"from {len(tris):,} triangles{turn_note}. Place it with `python3 -m bridge put {shown(out)} --look`.")
    if w * h * d > 2_000_000:
        print("That is a big cube: a smaller --size places faster.")
