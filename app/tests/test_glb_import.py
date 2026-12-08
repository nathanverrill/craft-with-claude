import json
import struct
from array import array

import pytest

from bridge import cube
from bridge.glb import glb_bytes, mesh
from bridge.glb_import import (Model, ModelError, fill, nbt_bytes, read_gltf, relief, square_turn, to_blocks,
                               triangles, turned, voxelize)
from bridge.survey import png


def load(tmp_path, data: bytes):
    path = tmp_path / "m.glb"
    path.write_bytes(data)
    return Model(*read_gltf(path))


def blocks(tmp_path, data, **kw):
    return to_blocks(voxelize(list(triangles(load(tmp_path, data))), **kw))


def test_a_build_saved_as_glb_comes_back_block_for_block(tmp_path):
    cells = {(r, u, f): "white_concrete" for r in range(3) for u in range(2) for f in range(4)}
    cells[0, 2, 0] = "red_concrete"
    parts, _ = mesh(cells)
    back = blocks(tmp_path, glb_bytes(parts, "t"), scale=1)
    assert set(back) == set(cells)  # every block in place: up stays up, forward stays forward
    assert back[0, 2, 0] == "red_concrete"
    assert {b for p, b in back.items() if p != (0, 2, 0)} == {"white_concrete"}


def _glb(doc: dict, blob: bytes) -> bytes:
    blob += b"\0" * (-len(blob) % 4)
    doc["buffers"] = [{"byteLength": len(blob)}]
    js = json.dumps(doc).encode()
    js += b" " * (-len(js) % 4)
    return (struct.pack("<4sII", b"glTF", 2, 28 + len(js) + len(blob)) + struct.pack("<I4s", len(js), b"JSON")
            + js + struct.pack("<I4s", len(blob), b"BIN\0") + blob)


def quad(extra_nodes=None, texture=None, alpha=None):
    """A 1 x 1 square facing +Z, optionally with a texture and a node scale."""
    pos = array("f", [0, 0, 0, 1, 0, 0, 1, 1, 0, 0, 1, 0]).tobytes()
    uv = array("f", [0, 1, 1, 1, 1, 0, 0, 0]).tobytes()
    idx = array("I", [0, 1, 2, 0, 2, 3]).tobytes()
    blob = pos + uv + idx
    views = [{"buffer": 0, "byteOffset": 0, "byteLength": 48}, {"buffer": 0, "byteOffset": 48, "byteLength": 32},
             {"buffer": 0, "byteOffset": 80, "byteLength": 24}]
    mat = {"pbrMetallicRoughness": {"baseColorFactor": [0.27, 0.015, 0.015, alpha or 1]}}  # red concrete, linear
    if alpha:
        mat["alphaMode"] = "BLEND"
    doc = {"asset": {"version": "2.0"}, "scene": 0, "scenes": [{"nodes": [0]}],
           "nodes": [{"mesh": 0, **(extra_nodes or {})}],
           "meshes": [{"primitives": [{"attributes": {"POSITION": 0, "TEXCOORD_0": 1}, "indices": 2,
                                       "material": 0}]}],
           "materials": [mat],
           "accessors": [{"bufferView": 0, "componentType": 5126, "count": 4, "type": "VEC3"},
                         {"bufferView": 1, "componentType": 5126, "count": 4, "type": "VEC2"},
                         {"bufferView": 2, "componentType": 5125, "count": 6, "type": "SCALAR"}],
           "bufferViews": views}
    if texture:
        views.append({"buffer": 0, "byteOffset": len(blob), "byteLength": len(texture)})
        blob += texture
        doc["images"] = [{"bufferView": 3, "mimeType": "image/png"}]
        doc["textures"] = [{"source": 0}]
        mat["pbrMetallicRoughness"] = {"baseColorTexture": {"index": 0}}
    return _glb(doc, blob)


def test_size_sets_the_longest_side_and_the_material_sets_the_colour(tmp_path):
    out = blocks(tmp_path, quad(), size=8)
    xs, ys = {p[0] for p in out}, {p[1] for p in out}
    assert len(xs) == 8 and len(ys) == 8 and len({p[2] for p in out}) == 1
    assert set(out.values()) == {"red_concrete"}


def test_a_node_scale_is_applied(tmp_path):
    out = blocks(tmp_path, quad({"scale": [4, 2, 1]}), scale=1)
    assert len({p[0] for p in out}) == 4 and len({p[1] for p in out}) == 2


def test_the_texture_colours_the_blocks_top_to_bottom(tmp_path):
    top, bottom = (40, 50, 170), (240, 240, 240)  # blue over white
    image = png([[top] * 4, [top] * 4, [bottom] * 4, [bottom] * 4], scale=1)
    out = blocks(tmp_path, quad(texture=image), size=4)
    assert all(out[x, y, 0].startswith("blue_") for x in range(4) for y in (2, 3))
    assert all(out[x, y, 0].startswith("white_") for x in range(4) for y in (0, 1))


def test_see_through_becomes_glass_and_solid_fills_inside(tmp_path):
    assert "stained_glass" in next(iter(blocks(tmp_path, quad(alpha=0.3), size=4).values()))
    parts, _ = mesh({(r, u, f): "stone" for r in range(5) for u in range(5) for f in range(5)})
    model = load(tmp_path, glb_bytes(parts, "c"))
    shell = to_blocks(voxelize(list(triangles(model)), scale=1))
    full = fill(shell)
    assert len(shell) == 125 - 27 and len(full) == 125


def test_compressed_meshes_are_refused_and_the_nbt_loads(tmp_path):
    bad = json.loads(quad()[20:20 + struct.unpack("<I", quad()[12:16])[0]])
    bad["extensionsRequired"] = ["KHR_draco_mesh_compression"]
    with pytest.raises(ModelError):
        load(tmp_path, _glb(bad, b""))
    cells = blocks(tmp_path, quad(), size=4)
    (tmp_path / "q.nbt").write_bytes(nbt_bytes(cells))
    _, size, back = cube.load(tmp_path / "q.nbt")
    assert size == (4, 4, 1) and len(back) == 16


def test_a_scan_made_at_an_angle_is_turned_square_and_a_square_one_is_left(tmp_path):
    parts, _ = mesh({(r, 0, f): "stone" for r in range(10) for f in range(3)})
    tris = list(triangles(load(tmp_path, glb_bytes(parts, "s"))))
    assert square_turn(tris) == 0
    askew = turned(tris, 35)
    fix = square_turn(askew)
    assert fix == 55  # 35 + 55: a quarter turn, square again
    assert len(to_blocks(voxelize(turned(askew, fix), scale=1))) == 30


def test_relief_fills_each_row_from_its_front_to_the_back():
    out = relief({(0, 0, 0): "stone", (1, 0, 2): "red_wool", (0, 1, 3): "oak_planks"})
    assert {p for p in out if p[:2] == (0, 0)} == {(0, 0, z) for z in range(4)}
    assert out[1, 0, 3] == "red_wool" and (1, 0, 1) not in out
    assert out[0, 0, 3] == "stone"
    assert (1, 1, 3) in out  # the back wall closes the gap
