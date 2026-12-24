"""Real places into the world: arithmetic only, nothing is fetched."""
import io
import json
import struct
import zlib

import pytest

from bridge import geo


def test_nothing_is_fetched_without_the_go(tmp_path, monkeypatch):
    monkeypatch.setattr(geo, "CACHE", tmp_path)
    called = []
    monkeypatch.setattr(geo.urllib.request, "urlopen", lambda *a, **k: called.append(a))
    with pytest.raises(geo.Offline):
        geo.find("Eiffel Tower")
    assert called == []


def test_a_fetched_reply_is_kept_and_reused(tmp_path, monkeypatch):
    monkeypatch.setattr(geo, "CACHE", tmp_path)

    class Reply:
        def __init__(self, body):
            self.body = body

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def read(self):
            return self.body
    sent = []

    def urlopen(request, timeout):
        sent.append(request)
        return Reply(json.dumps([{"lat": "48.8584", "lon": "2.2945", "boundingbox": ["48.857", "48.859", "2.293", "2.296"],
                                  "display_name": "Tour Eiffel", "osm_type": "way", "osm_id": 5013364}]).encode())
    monkeypatch.setattr(geo.urllib.request, "urlopen", urlopen)
    hit, = geo.find("Eiffel Tower", online=True)
    assert hit["bbox"] == [48.857, 2.293, 48.859, 2.296] and hit["osm"] == "way/5013364"
    assert sent[0].get_header("User-agent") == geo.AGENT  # generic: nothing about the person
    geo.find("Eiffel Tower")  # from the cache, offline
    assert len(sent) == 1


def test_overpass_outlines_and_heights_are_read():
    reply = {"elements": [
        {"type": "way", "id": 1, "tags": {"building": "yes", "building:levels": "4", "roof:height": "2"},
         "geometry": [{"lat": 0, "lon": 0}, {"lat": 0, "lon": 0.001}, {"lat": 0.001, "lon": 0.001}]},
        {"type": "relation", "id": 2, "tags": {"building": "yes", "height": "40 m", "min_height": "10"},
         "members": [{"role": "outer", "geometry": [{"lat": 1, "lon": 1}]}, {"role": "inner", "geometry": [{"lat": 2, "lon": 2}]}]},
    ]}
    way, rel = geo.parse_overpass(reply)
    assert len(way["points"]) == 3 and rel["roles"] == ["outer", "inner"]
    assert geo.height(way["tags"]) == (0.0, 14.0)
    assert geo.height(rel["tags"]) == (10.0, 40.0)
    assert geo.height({}) == (0.0, geo.DEFAULT_HEIGHT)
    assert geo.metres("100'") == pytest.approx(30.48)
    assert "out geom;" in geo.overpass_query([1, 2, 3, 4]) and "(1,2,3,4)" in geo.overpass_query([1, 2, 3, 4])


def test_a_frame_puts_north_at_minus_z_and_east_at_plus_x():
    f = geo.Frame(48.8584, 2.2945, scale=1.0, x0=100, z0=200, y0=64, base=30)
    assert f.block(48.8584, 2.2945) == (100, 200)
    x, z = f.block(48.8584 + 100 / geo.M_PER_DEG, 2.2945)  # 100 m north
    assert x == 100 and z == 100
    x, _ = f.block(48.8584, 2.2945 + 50 / f.east)  # 50 m east
    assert x == 150
    assert f.y(30) == 64 and f.y(40) == 74


def test_an_outline_fills_its_columns_and_a_road_runs_along_its_points():
    f = geo.Frame(0, 0, scale=1.0)
    d = 10 / geo.M_PER_DEG  # 10 m
    square = [[0, 0], [0, d], [-d, d], [-d, 0]]
    cells = geo.footprint(f, square)
    assert len(cells) == 100 and (0, 0) in cells and (9, 9) in cells
    hole = [[-3 * d / 10, 3 * d / 10], [-3 * d / 10, 6 * d / 10], [-6 * d / 10, 6 * d / 10], [-6 * d / 10, 3 * d / 10]]
    assert len(geo.footprint(f, square, [hole])) == 91
    road = geo.line(f, [[0, 0], [0, d]])
    assert road[0] == (0, 0) and road[-1] == (10, 0) and len(road) == 11


def test_a_point_lies_in_the_column_that_an_outline_round_it_fills():
    # block() and line() once put every point one block south of footprint()
    f = geo.Frame(50.437, 5.969, 1.0, 2600, -40)
    for east in (-7.6, -0.4, 0.3, 12.5):
        for north in (-9.7, -0.2, 0.4, 31.5):
            lat, lon = f.lat0 + north / geo.M_PER_DEG, f.lon0 + east / f.east
            a, b = 0.45 / geo.M_PER_DEG, 0.45 / f.east
            x, z = f.block(lat, lon)
            exact = f.x0 + east, f.z0 - north
            assert x <= exact[0] < x + 1 and z <= exact[1] < z + 1
            around = geo.footprint(f, [[lat - 2 * a, lon - 2 * b], [lat + 2 * a, lon - 2 * b], [lat + 2 * a, lon + 2 * b], [lat - 2 * a, lon + 2 * b]])
            assert (x, z) in around
            assert geo.line(f, [[lat, lon], [lat, lon]]) == [(x, z)]


def test_terrarium_pixels_and_tiles():
    assert geo.terrarium_height((128, 0, 0)) == 0  # sea level
    assert geo.terrarium_height((128, 100, 128)) == pytest.approx(100.5)
    x, y = geo.tile_of(0, 0, 1)
    assert (x, y) == (1.0, 1.0)
    assert geo.zoom_for(0, 30) == 13  # about 19 m a pixel at zoom 13 on the equator
    assert geo.zoom_for(60, 1000) < geo.zoom_for(60, 10)


def test_elevation_reads_tiles_into_rows(tmp_path, monkeypatch):
    monkeypatch.setattr(geo, "CACHE", tmp_path)

    def tile(*a, **k):  # every pixel 50 m above sea
        raw = b"".join(b"\x00" + bytes((128, 50, 0)) * 256 for _ in range(256))
        def chunk(kind, body):
            return struct.pack(">I", len(body)) + kind + body + struct.pack(">I", zlib.crc32(kind + body))
        return (b"\x89PNG\r\n\x1a\n" + chunk(b"IHDR", struct.pack(">IIBBBBB", 256, 256, 8, 2, 0, 0, 0))
                + chunk(b"IDAT", zlib.compress(raw)) + chunk(b"IEND", b""))
    monkeypatch.setattr(geo, "fetch", tile)
    grid = geo.elevation(geo.around(45, 7, 100), 25)
    assert grid["size"] == [4, 4] and grid["heights"][0][0] == 50


def test_ground_between_samples_is_smoothed():
    grid = {"bbox": [0, 0, 1, 1], "size": [2, 2], "heights": [[100, 100], [0, 0]]}  # north high, south low
    assert geo.ground_at(grid, 0.75, 0.5) == 100  # on the northern samples' row
    assert geo.ground_at(grid, 0.5, 0.5) == pytest.approx(50)  # halfway between the rows
    assert geo.ground_at(grid, 0.0, 0.0) == 0  # past the edge: the edge's height


def test_tiles_have_bounds_and_a_path_needs_only_its_own_tiles():
    s, w, n, e = geo.tile_bounds(1, 0, 0)
    assert (w, e) == (-180, 0) and n == pytest.approx(85.0511, abs=1e-3) and s == pytest.approx(0, abs=1e-9)
    box = geo.around(50.437, 5.969, 2000)
    every = geo.tiles_for(18, bbox=box)
    path = [[box[0], box[1]], [box[2], box[3]]]  # one diagonal across the box
    along = geo.tiles_for(18, path=path, buffer=30)
    assert len(along) < len(every) / 4
    assert geo.metres_per_pixel(50.437, 18) == pytest.approx(0.38, abs=0.01)


def test_pictures_refuse_without_the_go_and_index_with_world_boxes(tmp_path, monkeypatch):
    monkeypatch.setattr(geo, "CACHE", tmp_path)
    with pytest.raises(geo.Offline):
        geo.pictures("esri", 18, bbox=geo.around(50.437, 5.969, 100))
    monkeypatch.setattr(geo, "fetch", lambda url, online=False, **k: b"jpeg")
    f = geo.Frame(50.437, 5.969, 1.0, 2600, 0)
    got = geo.pictures("esri", 18, bbox=geo.around(50.437, 5.969, 100), online=True, frame=f, name="spa")
    index = json.loads(open(got["index"]).read())
    assert index["credit"].startswith("Imagery © Esri") and index["tiles"][0]["world"]
    assert geo.picture_at(got["index"], 50.437, 5.969)
    assert geo.picture_at(got["index"], x=2600, z=0)


def test_ign_height_maps_are_read_in_pieces_little_endian(tmp_path, monkeypatch):
    import struct
    monkeypatch.setattr(geo, "CACHE", tmp_path)
    monkeypatch.setattr(geo, "PIECE", 3)
    asked = []

    def fetch(url, online=False, **k):
        asked.append(url)
        cols = int(url.split("WIDTH=")[1].split("&")[0]); rows = int(url.split("HEIGHT=")[1].split("&")[0])
        return struct.pack(f"<{rows * cols}f", *([42.5] * (rows * cols - 1) + [-99999.0]))
    monkeypatch.setattr(geo, "fetch", fetch)
    grid = geo.ign_heights(geo.around(43.739, 7.427, 5), "ground", 1.0)
    assert grid["size"] == [5, 5] and len(asked) == 4  # 5 x 5 in pieces of 3
    assert grid["heights"][0][0] == 42.5 and grid["heights"][2][2] is None  # a piece's last sample: no data
    assert "LIDAR-HD_MNT" in asked[0] and "x-bil" in asked[0]


def test_an_overpass_error_page_is_not_cached(tmp_path, monkeypatch):
    import io
    monkeypatch.setattr(geo, "CACHE", tmp_path)

    class Reply(io.BytesIO):
        def __enter__(self): return self
        def __exit__(self, *a): return False
    monkeypatch.setattr(geo.urllib.request, "urlopen",
                        lambda *a, **k: Reply(b"<p>runtime error: open64: 2 No such file</p>"))
    with pytest.raises(OSError):
        geo.fetch("https://example.invalid/api/interpreter", data=b"q", online=True, pause=0)
    assert not any(tmp_path.iterdir())


def test_a_cut_off_overpass_reply_is_not_cached(tmp_path, monkeypatch):
    """Overpass answers 200 and puts its error after the elements it had time for."""
    monkeypatch.setattr(geo, "CACHE", tmp_path)
    monkeypatch.setattr(geo.time, "sleep", lambda s: None)
    some = [{"type": "node", "id": i, "lat": 1.0, "lon": 2.0} for i in range(200)]
    whole = json.dumps({"elements": some + [{"type": "node", "id": 999, "lat": 1.0, "lon": 2.0,
                                             "tags": {"note": "runtime error"}}]}).encode()
    cut = json.dumps({"elements": some, "remark": "runtime error: Query timed out"}).encode()
    for bad in (cut, whole[:-40]):
        assert b"runtime error" not in bad[:2000]
        monkeypatch.setattr(geo.urllib.request, "urlopen", lambda *a, _b=bad, **k: io.BytesIO(_b))
        with pytest.raises(OSError):
            geo.fetch("https://example.org/api", b"data=x", online=True)
        assert not list(tmp_path.iterdir())
    monkeypatch.setattr(geo.urllib.request, "urlopen", lambda *a, **k: io.BytesIO(whole))
    assert geo.fetch("https://example.org/api", b"data=x", online=True) == whole  # a tag's words are no error
