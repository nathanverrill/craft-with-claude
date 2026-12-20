"""Broadcast cameras (generators/circuit/cameras.py): the lap edit cuts to a camera that sees the car,
holds a shot rather than flicker, and lines up across the finish line (a wrap once left the first
stretch of the lap with no camera)."""
from generators.circuit.cameras import Cameras, edit, s_in, span


def cam(cid, clear_at, n=100):
    return {"id": cid, "aims": [{"s": s, "m": 10.0, "clear": s in clear_at} for s in range(0, n, 5)]}


def test_span_and_s_in_wrap_past_the_line():
    assert span(95, 5, 100) == [95, 96, 97, 98, 99, 0, 1, 2, 3, 4, 5]
    assert s_in(2, [90, 10], 100) and not s_in(50, [90, 10], 100)


def test_edit_prefers_the_plan_and_falls_back_to_a_camera_that_sees():
    a = cam("A", set(range(0, 50, 5)) - {20, 25, 30})
    b = cam("B", set(range(0, 100, 5)))
    cut, seen = edit([a, b], [[0, 50, "A"], [50, 100, "B"]], 100, min_m=5)
    assert seen == 1.0
    assert cut == [[0, 20, "A"], [20, 35, "B"], [35, 50, "A"], [50, 100, "B"]]   # B covers A's blind spot
    flick = cam("A", set(range(0, 100, 5)) - {20})
    cut, _ = edit([flick, b], [[0, 99, "A"]], 100, min_m=20)
    assert cut == [[0, 100, "A"]]                        # a 5 m cut-away is folded into the shot


def test_monaco_reference_covers_the_lap_once():
    import json
    from generators.circuit.common import circuit_dir
    ref = json.loads((circuit_dir("monaco05") / "cameras.json").read_text())
    n, hits = 3323, [0] * 3323
    for c in ref["cameras"]:
        if c.get("live"):
            for s in span(*c["live"], n)[:-1]:
                hits[s] += 1
    assert set(hits) == {1}
    assert len({c["id"] for c in ref["cameras"]}) == len(ref["cameras"])
    assert all(c["basis"] in ref["basis_kinds"] for c in ref["cameras"])


def test_monaco_mounts_resolve_and_see(tmp_path):
    cams = Cameras("monaco05")
    ref = __import__("json").loads((cams.tr.path.parent / "cameras.json").read_text())
    c = next(c for c in ref["cameras"] if c["id"] == "C09")     # the Fairmont roof over the hairpin
    r = cams.resolve(c)
    assert r["on_landmark"] == "fairmont" and r["seen_live"] >= 0.8 and not r["inside_a_building"]
