import json
import struct

from bridge.glb import glb_bytes, kind, mesh


def read(data: bytes):
    magic, version, total = struct.unpack("<4sII", data[:12])
    n, typ = struct.unpack("<I4s", data[12:20])
    doc = json.loads(data[20:20 + n])
    m, typ2 = struct.unpack("<I4s", data[20 + n:28 + n])
    return magic, version, total, typ, typ2, doc, data[28 + n:28 + n + m]


def faces(parts, mat="solid"):
    return len(parts[mat][3]) // 6 if mat in parts else 0


def test_one_block_is_a_cube_of_six_faces_standing_on_the_ground_centred():
    parts, _ = mesh({(0, 0, 0): "stone"})
    pos = parts["solid"][0]
    assert faces(parts) == 6
    assert min(pos[1::3]) == 0 and max(pos[1::3]) == 1
    assert min(pos[0::3]) == -0.5 and max(pos[0::3]) == 0.5


def test_faces_between_two_solid_blocks_are_left_out():
    parts, _ = mesh({(0, 0, 0): "stone", (1, 0, 0): "oak_planks"})
    assert faces(parts) == 10


def test_every_face_turns_outward_for_grids_and_the_world():
    for local in (True, False):
        parts, _ = mesh({(0, 0, 0): "stone"}, local)
        pos, nor, _, idx = parts["solid"]
        for t in range(0, len(idx), 3):
            a, b, c = ([pos[3 * i + k] for k in range(3)] for i in idx[t:t + 3])
            u = [b[k] - a[k] for k in range(3)]
            v = [c[k] - a[k] for k in range(3)]
            cross = (u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0])
            n = [nor[3 * idx[t] + k] for k in range(3)]
            assert sum(x * y for x, y in zip(cross, n)) > 0


def test_glass_is_see_through_and_shows_the_solid_block_behind_it():
    parts, _ = mesh({(0, 0, 0): "stone", (1, 0, 0): "glass", (2, 0, 0): "glass"})
    assert faces(parts, "solid") == 6
    assert faces(parts, "clear") == 9  # not against the stone or each other
    assert kind("red_stained_glass")[0] == "clear"


def test_slabs_are_half_cubes_and_thin_things_are_left_out_and_counted():
    assert kind("stone_slab[type=bottom]")[2:] == (0.0, 0.5)
    assert kind("stone_slab[type=top]")[2:] == (0.5, 1.0)
    assert kind("torch") is None and kind("air") is None
    assert kind("sea_lantern")[0] == "solid"
    parts, left_out = mesh({(0, 0, 0): "stone", (0, 1, 0): "torch", (1, 0, 0): "poppy"})
    assert faces(parts) == 6 and left_out == {"torch": 1, "poppy": 1}


def test_the_file_is_valid_binary_gltf_with_a_material_for_each_kind():
    parts, _ = mesh({(0, 0, 0): "stone", (0, 1, 0): "glass"})
    data = glb_bytes(parts, "hut")
    magic, version, total, typ, typ2, doc, blob = read(data)
    assert (magic, version, total, typ, typ2) == (b"glTF", 2, len(data), b"JSON", b"BIN\x00")
    assert len(data) % 4 == 0 and doc["buffers"][0]["byteLength"] == len(blob)
    assert [m["name"] for m in doc["materials"]] == ["solid", "clear"]
    assert doc["materials"][1]["alphaMode"] == "BLEND"
    for acc in doc["accessors"]:
        view = doc["bufferViews"][acc["bufferView"]]
        size = {"VEC3": 12, "VEC4": 4, "SCALAR": 4}[acc["type"]]
        assert view["byteLength"] == acc["count"] * size
        assert view["byteOffset"] + view["byteLength"] <= len(blob)
