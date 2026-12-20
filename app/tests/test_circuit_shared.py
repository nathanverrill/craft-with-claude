"""The shared circuit scripts (generators/circuit/): the frame lines blocks up with the scan, polygons
fill the right cells, ranges wrap past the finish, and the ground holds its water in."""
import math

from generators.circuit import frame as frame_mod
from generators.circuit.common import Frame, regions
from generators.circuit.rasterize import band, fill
from generators.circuit.strip import in_range, smooth


def make_frame(scale=0.5):
    d = frame_mod.make("t", [43.73, 7.41, 43.74, 7.43], scale, (3000, 0), -16)
    return Frame(d)


def test_frame_round_trip_and_scale():
    f = make_frame()
    lat, lon = f.latlon(f.x0 + 100, f.z0 + 200)
    x, z = f.xz(lat, lon)
    assert abs(x - (f.x0 + 100.5)) < 1e-6 and abs(z - (f.z0 + 200.5)) < 1e-6
    # 0.5 m a block: 1 km of latitude is about 2000 blocks
    _, z2 = f.xz(lat - 1000 / 111_320, lon)
    assert abs((z2 - z) - 2000) < 2


def test_heights_at_half_metre():
    f = make_frame()
    assert f.y(0) == -16 and f.y(10) == 4 and f.y(500) == 319  # capped at the build limit


def test_fill_square_and_hole():
    outer = [(0, 0), (10, 0), (10, 10), (0, 10)]
    hole = [(4, 4), (6, 4), (6, 6), (4, 6)]
    cells = fill([outer, hole])
    assert len(cells) == 100 - 4 and (5, 5) not in cells and (0, 0) in cells


def test_band_width():
    cells = band([(0.0, 5.5), (20.0, 5.5)], 2.0)
    assert {(10, z) for z in range(4, 8)} <= cells and (10, 1) not in cells


def test_ranges_wrap_past_the_finish():
    assert in_range(3300, 3020, 150, 3323) and in_range(10, 3020, 150, 3323)
    assert not in_range(1000, 3020, 150, 3323)


def test_smooth_closed_keeps_constant():
    assert smooth([2.0] * 50, 9) == [2.0] * 50


def test_regions_cover_box_once():
    box = (1664, -1574, 4336, 1573)
    cells = sum((b[2] - b[0] + 1) * (b[3] - b[1] + 1) for b in regions(box))
    assert cells == (4336 - 1664 + 1) * (1573 + 1574 + 1)
    assert all(b[0] >> 9 == b[2] >> 9 and b[1] >> 9 == b[3] >> 9 for b in regions(box))


def test_ground_shell_holds_the_sea(monkeypatch):
    """A sea column beside land: the land's shell reaches down past the sea floor, so no water touches air."""
    from generators.circuit import ground as g
    G = g.Ground.__new__(g.Ground)
    f = make_frame()
    G.f, G.cols, G.rows, G.mask = f, f.cols, f.rows, {}
    from array import array
    n = f.cols * f.rows
    G.kind = array("b", [g.PAVED]) * n
    G.top = array("h", [0]) * n
    G.chunks = {((f.x0 + c) >> 4, (f.z0 + r) >> 4) for c in range(4) for r in range(4)}
    G.G = type("R", (), {"v": array("f", [2.0]) * n})()
    G.false = bytearray(n)
    G.area = bytearray([1]) * n
    j = 1 * f.cols + 1
    G.false[j] = 1  # a moored boat the scan called ground, 2 m over the sea: cleared
    G.kind[j], G.top[j] = g.SEA, -30
    for k in (j - 1, j + 1, j - f.cols, j + f.cols):
        G.top[k] = 4
    cells = G.cells_for((f.x0, f.z0, f.x0 + 2, f.z0 + 2))
    x, z = f.x0 + 1, f.z0 + 1
    water = [y for (cx, y, cz), b in cells.items() if (cx, cz) == (x, z) and b == "water"]
    assert water and max(water) == f.sea_y
    assert cells[(x, f.sea_y + 1, z)] == "air" and cells[(x, f.y(2.0) + 1, z)] == "air"
    for dx, dz in ((1, 0), (-1, 0), (0, 1), (0, -1)):
        col = [y for (cx, y, cz) in cells if (cx, cz) == (x + dx, z + dz)]
        assert min(col) <= -30 and max(col) == 4  # a wall from the floor up to the quay


def test_similarity_recovers_a_known_transform():
    import cmath
    from generators.circuit.f1fit import similarity
    a, b = cmath.rect(0.1, 0.3), complex(500, -200)
    src = [complex(x, y) for x, y in ((0, 0), (1000, 0), (0, 800), (700, 300))]
    a2, b2 = similarity(src, [a * p + b for p in src])
    assert abs(a2 - a) < 1e-9 and abs(b2 - b) < 1e-6


def test_polish_finds_the_roads_from_a_rotated_start():
    """A square lap of roads, the trace rotated 2 degrees and shifted 6 m: the pattern search puts it back."""
    import cmath
    from generators.circuit.f1fit import Nearest, polish, score
    corners = [0, 400, 400 + 300j, 300j]
    segs = list(zip(corners, corners[1:] + corners[:1]))
    near = Nearest(segs)
    trace = [a + (b - a) * k / 40 for a, b in segs for k in range(40)]
    a, b = cmath.rect(1, 0.035), complex(6, -4)
    assert score(trace, near, a, b) > 3
    a2, b2 = polish(trace, near, a, b)
    assert score(trace, near, a2, b2) < 0.3


def test_matching_follows_the_road_not_the_noise():
    from generators.circuit.matching import match
    road = [(1, complex(0, 0), complex(200, 0), {"highway": "primary"}),
            (2, complex(0, 25), complex(200, 25), {"highway": "primary"})]  # a parallel street 25 m off
    guide = [complex(x, 6 if x % 20 == 0 else -3) for x in range(4, 200, 4)]
    m = match(guide, road)
    assert all(q is not None and abs(q.imag) < 1e-9 for q in m)  # every point on the first road


def test_racing_line_stays_inside_its_edges():
    import cmath
    from generators.circuit.racing import racing_line
    n = 400
    centre = [cmath.rect(100, 2 * cmath.pi * k / n) for k in range(n)]
    normal = [-c / abs(c) for c in centre]   # left of anticlockwise travel points inwards
    a = racing_line(centre, normal, [5.0] * n, [5.0] * n, margin=1.0, iters=50)
    assert all(-4.0 - 1e-9 <= v <= 4.0 + 1e-9 for v in a)
    assert sum(a) / n > 3.0   # a circle's shortest line hugs the inside


def test_sea_flood_stops_at_walls_and_outside_the_marina():
    from generators.circuit.sea import flood
    # 6 x 3: a marina of the first 5 columns; a wall at column 2 (a quay); ground 0 at the seed, 1 m elsewhere
    cols = 6
    G = [1.0] * 18
    G[0] = 0.0
    inside = bytearray([1, 1, 1, 1, 1, 0] * 3)
    wall = bytearray([0, 0, 1, 0, 0, 0] * 3)
    sea = flood(inside, wall, G, cols)
    assert [j for j in range(18) if sea[j]] == [0, 1, 6, 7, 12, 13]   # stops at the quay
    assert not sea[5]                                                 # never outside the marina


def test_boats_moored_side_by_side_are_split_at_their_join():
    from generators.circuit.boats import split
    cols = 9
    # two 3 x 3 boats joined by one cell
    rows = ["111000111",
            "111111111",
            "111000111"]
    tall = bytearray(int(ch) for r in rows for ch in r)
    lab = split(tall, cols)
    left, right = {lab[j] for j in (0, 10, 20)}, {lab[j] for j in (6, 16, 26)}
    assert len(left) == 1 and len(right) == 1 and left != right
    assert all(lab[j] >= 0 for j in range(27) if tall[j]) and all(lab[j] < 0 for j in range(27) if not tall[j])


def test_building_over_a_tunnel_stays_above_its_roof():
    """Inner faces of a building go down to the lowest neighbouring roof, but never into a tunnel under it,
    even where the scan sees the road at the tunnel's mouth."""
    from array import array
    from generators.circuit import buildings as bmod
    f = make_frame()
    b = bmod.Buildings.__new__(bmod.Buildings)
    b.f, b.cfg = f, {}
    n = f.cols * f.rows
    ground = array("f", [0.0]) * n
    surface = array("f", [20.0]) * n
    cells = {(f.x0 + 10 + dx, f.z0 + 10 + dz) for dx in range(5) for dz in range(5)}
    for dx in range(5):   # the scan sees the road at the mouth: two rows low, which the median keeps
        for dz in (3, 4):
            surface[(10 + dz) * f.cols + 10 + dx] = 2.0
    b.G = type("R", (), {"at": lambda self, x, z: ground[(z - f.z0) * f.cols + x - f.x0]})()
    b.S = type("R", (), {"at": lambda self, x, z: surface[(z - f.z0) * f.cols + x - f.x0]})()
    roof_y = f.y(5.0)
    b.mask = {c: (f.y(0.0), roof_y, 1) for c in cells}   # a tunnel under the whole building
    out = b.building("t", "default", cells, {})
    assert out and min(y for (_, y, _) in out) > roof_y


def test_restrip_frees_only_what_the_new_strip_leaves():
    from generators.circuit.restrip import columns
    old = {(0, 0): (0, 5, 0), (1, 0): (0, 5, 0), (2, 0): (0, 5, 0)}
    new = {(1, 0): (0, 5, 0), (2, 0): (0, 5, 0), (3, 0): (0, 5, 0)}
    assert columns(old, new) == ({(0, 0)}, {(3, 0)})


def test_raceday_never_writes_into_the_strip_or_a_kept_box():
    from generators.circuit.raceday import Kit
    k = Kit.__new__(Kit)
    k.mask = {(0, 0): (-5, 10, 0)}
    k.keep = [(100, 100, 110, 110)]
    k.out = {}
    k.put(0, 10, 0, "stone")      # the strip's air: refused
    k.put(0, 12, 0, "stone")      # above it, but not made to span the road: refused, never left floating
    k.put(0, 11, 0, "stone", span=True)   # a gantry beam, a footbridge deck: allowed
    k.put(105, 5, 105, "stone")   # a landmark built by hand: refused
    k.put(1, 0, 0, "stone")
    assert k.out == {(0, 11, 0): "stone", (1, 0, 0): "stone"}


def test_photo_vegetation_classes():
    """IGN's dark blue-grey canopy and bright green lawns are vegetation; asphalt, white tents, red
    roofs and shadows are not, or not judged."""
    from generators.circuit.vegetation import classify
    assert classify(50, 59, 58) == 1      # plane tree canopy, Boulevard Albert 1er
    assert classify(90, 150, 70) == 1     # a lawn
    assert classify(90, 88, 89) == 2      # asphalt
    assert classify(214, 219, 213) == 2   # a white race tent
    assert classify(160, 90, 70) == 2     # terracotta roof
    assert classify(20, 25, 30) == 0      # shadow: no judgement


def test_playback_distance_is_pinned_to_every_sector_line():
    """Speed summed over time drifts; the lap must still reach each sector line at its sector time."""
    from generators.circuit.playback import interp_t, pin
    times = [i * 0.25 for i in range(401)]            # 100 s
    dist = [t * 30.0 * 1.03 for t in times]           # 3% long, like a speed trace
    marks = [(0.0, 0.0), (30.0, 1000.0), (70.0, 2400.0), (100.0, 3323.0)]
    out = pin(times, dist, marks)
    for t, s in marks:
        assert abs(interp_t(times, out, t) - s) < 1e-6
    assert all(b >= a for a, b in zip(out, out[1:]))  # never runs backwards


def test_landmark_scan_tile_corners_round_trip():
    """A photo tile's corners map back to the same tile, so a landmark's tiles line up with its blocks."""
    from generators.circuit.landmark_scan import tile_corner, tile_of
    for lat, lon in ((43.7347, 7.4206), (43.7396, 7.4277)):
        tx, ty = tile_of(lat, lon)
        nw_lat, nw_lon = tile_corner(tx, ty)
        se_lat, se_lon = tile_corner(tx + 1, ty + 1)
        assert nw_lat >= lat >= se_lat and nw_lon <= lon <= se_lon
        assert tile_of(nw_lat - 1e-7, nw_lon + 1e-7) == (tx, ty)


def test_rework_writes_only_where_the_old_design_still_stands(monkeypatch, tmp_path):
    """A changed pass leaves what later passes laid over it: a cell changes only where the world still
    holds the old design's block; a new-only cell needs air and its column's old cells intact."""
    import bridge.region
    from generators.circuit import rework
    world = {(0, 1, 0): "stone", (1, 1, 0): "oak_leaves", (0, 2, 0): "air", (2, 1, 0): "stone", (2, 2, 0): "air",
             (3, 1, 0): "stone"}

    class FakeWorld:
        def __init__(self, *_):
            pass

        def block(self, x, y, z):
            return "minecraft:" + world.get((x, y, z), "air")
    monkeypatch.setattr(bridge.region, "World", FakeWorld)
    old = {(0, 1, 0): "stone", (1, 1, 0): "stone", (2, 1, 0): "stone", (3, 1, 0): "stone"}
    new = {(0, 1, 0): "polished_andesite", (1, 1, 0): "polished_andesite", (0, 2, 0): "lantern",
           (2, 1, 0): "stone", (5, 2, 0): "lantern"}
    fig = {"changed": 0, "kept": 0}
    out = rework.changed(lambda b: old, lambda b: new, tmp_path, fig)((0, 0, 9, 9))
    assert out[(0, 1, 0)] == "polished_andesite"      # still the old block: changed
    assert (1, 1, 0) not in out                        # a tree grew there since: left alone
    assert out[(0, 2, 0)] == "lantern"                 # new-only, air, column intact
    assert (5, 2, 0) not in out                        # new-only with no old column: left alone
    assert out[(3, 1, 0)] == "air"                     # only the old design had it, still there: cleared


def test_rework_fills_under_a_lowered_floor_and_lets_hulls_into_water(monkeypatch, tmp_path):
    """A floor laid lower leaves no air pocket where the old one stood (it is filled), and a pass
    allowed into water (boats) replaces water but nothing else."""
    import bridge.region
    from generators.circuit import rework
    world = {(0, 5, 0): "sand", (0, 4, 0): "stone", (1, 3, 0): "water", (2, 3, 0): "oak_planks"}

    class FakeWorld:
        def __init__(self, *_):
            pass

        def block(self, x, y, z):
            return world.get((x, y, z), "air")
    monkeypatch.setattr(bridge.region, "World", FakeWorld)
    old = {(0, 5, 0): "sand", (0, 4, 0): "stone"}
    new = {(0, 2, 0): "sand"}
    fig = {"changed": 0, "kept": 0}
    out = rework.changed(lambda b: old, lambda b: new, tmp_path, fig, lambda x, z: 5, "stone")((0, 0, 9, 9))
    assert out[(0, 5, 0)] == "stone" and out[(0, 4, 0)] == "stone"   # filled, never air
    hull = {(1, 3, 0): "smooth_quartz", (2, 3, 0): "smooth_quartz"}
    out = rework.changed(lambda b: {}, lambda b: hull, tmp_path, fig, None, "keep", ("air", "water"), False)(
        (0, 0, 9, 9))
    assert out == {(1, 3, 0): "smooth_quartz"}                        # into water, not over planks


def test_playback_pack_runs_every_tick_in_order_and_cleans_up():
    """The lap is played by the server: each tick's function moves the camera and schedules the next,
    the last schedules the end, and the end stops spectating; slow motion adds ticks, never skips."""
    from types import SimpleNamespace
    from generators.circuit.playback import camera_ticks, lap_pack, path_chunks
    f = SimpleNamespace(blocks=lambda m: m * 2)
    rows = [[i / 20, i, 0, 100 + i * 8.0, 0, 50.0, 250, 7, 100, 0, -90.0] for i in range(41)]
    ticks = camera_ticks(rows, f, "onboard")
    assert len(ticks) == 41 and ticks[10][0] == rows[10][3]
    slow = camera_ticks(rows, f, "onboard", speed=0.5)
    assert len(slow) == 81 and all(b[0] >= a[0] for a, b in zip(slow, slow[1:]))
    pack = lap_pack(ticks, "someone")
    fn = "data/playback/function/"
    for k in range(len(ticks)):
        nxt = f"t/{k + 1}" if k + 1 < len(ticks) else "end"
        assert pack[f"{fn}t/{k}.mcfunction"].rstrip().endswith(f"schedule function playback:{nxt} 1t")
    assert "spectate\n" in pack[fn + "end.mcfunction"] and "kill" in pack[fn + "end.mcfunction"]
    chunks = path_chunks(ticks)
    assert (100 // 16, 50 // 16) in chunks and len(chunks) == len(set(chunks))
    assert pack[fn + "load.mcfunction"].count("forceload add") == len(chunks)
