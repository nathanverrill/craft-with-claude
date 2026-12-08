"""A build saved as a 3D model: a binary glTF (.glb) file that Blender, Unity,
Unreal, three.js and most 3D viewers open.

A block is a one-metre cube in its average colour (the same colours as the
LEGO converter), with only the faces that can be seen: a face against a
solid neighbour is left out. Slabs are half cubes; stairs and other shaped
blocks are whole cubes. Glass, ice and water are see-through, in a second
material. Thin things (torches, flowers, carpets, panes, doors, fences) are
left out and counted, as for LEGO.

Up is +Y; the model stands on Y = 0, centred. A grid or .nbt faces -Z (its
forward is into the screen); a build from the world keeps the world's
directions (+X east, -Z north). The standard library writes it.
"""

import json
import struct
from array import array
from functools import lru_cache
from pathlib import Path

from .image import BLOCK_COLOURS
from .lego_convert import SOLID_PLANTS, block_rgb, is_thin
from .region import AIR
from .survey import is_plant

CLEAR = ("glass", "ice", "water")
FACES = (  # normal, then four corners counter-clockwise seen from outside
    ((1, 0, 0), ((1, 0, 0), (1, 1, 0), (1, 1, 1), (1, 0, 1))),
    ((-1, 0, 0), ((0, 0, 0), (0, 0, 1), (0, 1, 1), (0, 1, 0))),
    ((0, 1, 0), ((0, 1, 0), (0, 1, 1), (1, 1, 1), (1, 1, 0))),
    ((0, -1, 0), ((0, 0, 0), (1, 0, 0), (1, 0, 1), (0, 0, 1))),
    ((0, 0, 1), ((0, 0, 1), (1, 0, 1), (1, 1, 1), (0, 1, 1))),
    ((0, 0, -1), ((0, 0, 0), (0, 1, 0), (1, 1, 0), (1, 0, 0))),
)


@lru_cache(maxsize=4096)
def kind(block: str) -> tuple[str, tuple, float, float] | None:
    """(material, rgb, bottom, top) a block is drawn with, or None if it is
    left out. material is "solid" or "clear"; bottom and top are 0 to 1."""
    name = block.removeprefix("minecraft:").partition("[")[0]
    if name in AIR or name in ("snow", "light", "bubble_column"):
        return None
    if is_plant(name) and not name.endswith(SOLID_PLANTS) or is_thin(name):
        return None
    if name == "water":
        return "clear", (58, 110, 200), 0.0, 0.875
    if name == "lava":
        return "solid", (230, 110, 20), 0.0, 0.875
    if "glass" in name:
        tint = BLOCK_COLOURS.get(name.replace("stained_glass", "concrete"))
        return "clear", tint or ((40, 30, 45) if "tinted" in name else (196, 226, 236)), 0.0, 1.0
    if name.endswith("ice"):
        return "clear", (160, 196, 250), 0.0, 1.0
    base = name.removesuffix("_slab").removesuffix("_stairs")
    lo, hi = 0.0, 1.0
    if name.endswith("_slab"):
        t = block.partition("type=")[2][:6]
        lo, hi = (0.5, 1.0) if t.startswith("top") else (0.0, 1.0) if t.startswith("double") else (0.0, 0.5)
    return "solid", block_rgb(base), lo, hi


def _linear(c: int) -> int:
    """An sRGB channel as the linear byte glTF colours are read as."""
    c /= 255
    return round(255 * (c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4))


def mesh(cells: dict, local: bool = True) -> tuple[dict, dict]:
    """({material: (positions, normals, colours, indices)}, {left-out block: count})."""
    drawn, left_out = {}, {}
    for pos, block in cells.items():
        k = kind(block)
        if k:
            drawn[pos] = k
        else:
            name = block.partition("[")[0].removeprefix("minecraft:")
            if name not in AIR:
                left_out[name] = left_out.get(name, 0) + 1
    out = {"solid": (array("f"), array("f"), array("B"), array("I")),
           "clear": (array("f"), array("f"), array("B"), array("I"))}
    if not drawn:
        return {}, left_out
    xs = [p[0] for p in drawn]
    zs = [p[2] for p in drawn]
    cx, cz, y0 = (min(xs) + max(xs) + 1) / 2, (min(zs) + max(zs) + 1) / 2, min(p[1] for p in drawn)
    for (r, u, f), (mat, rgb, lo, hi) in drawn.items():
        pos_, nor, col, idx = out[mat]
        colour = [_linear(c) for c in rgb] + [255]
        for normal, corners in FACES:
            nb = drawn.get((r + normal[0], u + normal[1], f + normal[2]))
            if nb and _hides(nb, mat, (lo, hi), normal):
                continue
            start = len(pos_) // 3
            for cxr, cyr, czr in corners:
                x = r + cxr - cx
                y = u + (lo + (hi - lo) * cyr) - y0
                z = f + czr - cz
                pos_.extend((x, y, -z) if local else (x, y, z))
                nor.extend((normal[0], normal[1], -normal[2]) if local else normal)
                col.extend(colour)
            a, b, c, d = range(start, start + 4)
            idx.extend((a, b, c, a, c, d) if not local else (a, c, b, a, d, c))
    return {m: v for m, v in out.items() if v[3]}, left_out


def _hides(nb, mat: str, own: tuple, normal) -> bool:
    """Whether the neighbour hides this face: a whole solid block hides any
    face, a see-through block only a see-through face; a slab's top and
    bottom always show."""
    nmat, _, nlo, nhi = nb
    whole = nlo == 0 and nhi == 1
    if normal[1] and own != (0.0, 1.0):
        return False
    if nmat == "solid":
        return whole
    return mat == "clear" and whole


def glb_bytes(parts: dict, name: str) -> bytes:
    """A .glb file of one mesh with a primitive per material."""
    blob = bytearray()
    views, accessors, prims = [], [], []

    def add(data: array, target: int, comp: int, typ: str, count: int, extra=None) -> int:
        while len(blob) % 4:
            blob.append(0)
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(data) * data.itemsize,
                      "target": target})
        blob.extend(data.tobytes())
        accessors.append({"bufferView": len(views) - 1, "componentType": comp, "count": count,
                          "type": typ, **(extra or {})})
        return len(accessors) - 1

    materials = []
    for mat, (pos, nor, col, idx) in parts.items():
        n = len(pos) // 3
        lo = [min(pos[i::3]) for i in range(3)]
        hi = [max(pos[i::3]) for i in range(3)]
        prims.append({"attributes": {
            "POSITION": add(pos, 34962, 5126, "VEC3", n, {"min": lo, "max": hi}),
            "NORMAL": add(nor, 34962, 5126, "VEC3", n),
            "COLOR_0": add(col, 34962, 5121, "VEC4", n, {"normalized": True})},
            "indices": add(idx, 34963, 5125, "SCALAR", len(idx)),
            "material": len(materials)})
        m = {"name": mat, "pbrMetallicRoughness": {"baseColorFactor": [1, 1, 1, 1], "metallicFactor": 0,
                                                   "roughnessFactor": 0.9}}
        if mat == "clear":
            m.update(alphaMode="BLEND", doubleSided=True)
            m["pbrMetallicRoughness"]["baseColorFactor"] = [1, 1, 1, 0.45]
            m["pbrMetallicRoughness"]["roughnessFactor"] = 0.1
        materials.append(m)
    while len(blob) % 4:
        blob.append(0)
    doc = {"asset": {"version": "2.0", "generator": "Craft with Claude bridge"},
           "scene": 0, "scenes": [{"name": name, "nodes": [0]}], "nodes": [{"name": name, "mesh": 0}],
           "meshes": [{"name": name, "primitives": prims}], "materials": materials,
           "accessors": accessors, "bufferViews": views, "buffers": [{"byteLength": len(blob)}]}
    js = json.dumps(doc, separators=(",", ":")).encode()
    js += b" " * (-len(js) % 4)
    total = 12 + 8 + len(js) + 8 + len(blob)
    return (struct.pack("<4sII", b"glTF", 2, total) + struct.pack("<I4s", len(js), b"JSON") + js
            + struct.pack("<I4s", len(blob), b"BIN\x00") + bytes(blob))


def cmd_glb(args) -> None:
    """Save a grid, .nbt, build from the list or box of the world as out/<name>.glb."""
    from . import ledger
    from .common import shown
    from .lego_convert import read_cells
    name, cells, note, local = read_cells(args)
    parts, left_out = mesh(cells, local)
    if not parts:
        raise SystemExit("Nothing to draw: the build is empty or all thin things.")
    out = Path("out") / f"{ledger.slug(name)}.glb"
    out.parent.mkdir(exist_ok=True)
    data = glb_bytes(parts, name)
    out.write_bytes(data)
    faces = sum(len(p[3]) for p in parts.values()) // 6
    print(f"Wrote {shown(out)}: {faces:,} faces, {len(data) / 1e6:.1f} MB, {note}. "
          "Open it in Blender, a 3D viewer or a game engine.")
    if left_out:
        top = sorted(left_out.items(), key=lambda kv: -kv[1])
        print("Left out, too thin for a cube: " + ", ".join(f"{n} {k}" for k, n in top[:8])
              + (f" and {len(top) - 8} more kinds" if len(top) > 8 else ""))
