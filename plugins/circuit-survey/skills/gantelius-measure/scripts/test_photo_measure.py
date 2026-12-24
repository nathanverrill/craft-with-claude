"""Made-up views with known answers. Run: <python with numpy> test_photo_measure.py (or pytest on this file)"""
import copy, json, math, sys, tempfile
from pathlib import Path
import numpy as np
sys.path.insert(0, str(Path(__file__).parent))
import photo_measure as t

W, H = 1920, 1080


def view(f=1500, tilt=-8, turn=30, roll=1.5, cam=(0, -40, 6), size=(W, H), shift=(0, 0), k=0.0):
    """-> function: world point (east, north, up) to pixel. k is the lens bend (below 0 is barrel)."""
    a, b, c = map(math.radians, (turn, tilt, roll))
    fwd = np.array([math.sin(a) * math.cos(b), math.cos(a) * math.cos(b), math.sin(b)])
    right = np.array([math.cos(a), -math.sin(a), 0]); down = np.cross(fwd, right)
    R = np.array([right * math.cos(c) + down * math.sin(c), down * math.cos(c) - right * math.sin(c), fwd])
    r = math.hypot(*size) / 2
    def p(X):
        q = R @ (np.asarray(X, float) - cam); assert q[2] > 0
        u = f * q[:2] / q[2]; u = u * (1 + k * (u @ u) / r ** 2)
        return (u + np.array(size) / 2 + shift).tolist()
    return p


def scene(p, at=(12, 0), zs=0.0, more=0):
    """A 20 x 12 m building 9 m high with a 4 m door post as the known height, and a 2.5 m fence and 8 m road to find."""
    e, n = at; L = lambda *P: [p(q) for q in P]
    mid = lambda a, b: [tuple(np.array(a) + (np.array(b) - a) * s) for s in np.linspace(0, 1, 2 + more)]
    return dict(image=[W, H], click=1.0, principal_point_pm_percent=0, lines=dict(
        x=[L(*mid((e, n, 0), (e + 20, n, 0))), L(*mid((e, n, 9), (e + 20, n, 9)))],
        y=[L(*mid((e, n, 0), (e, n + 12, 0))), L(*mid((e, n, 9), (e, n + 12, 9)))],
        z=[L(*mid((e, n, 0), (e, n, 9))), L(*mid((e + 20, n, 0), (e + 20, n, 9)))]),
        known=dict(post=dict(base=p((e + 5, n, 0)), top=p((e + 5, n, 4)), metres=4)),
        measure=dict(fence=dict(base=p((8, -8, 0)), top=p((8, -8, 2.5))), wall=dict(base=p((e + 20, n, 0)), top=p((e + 20, n, 9))),
                     road=dict(a=p((6, -14, 0)), b=p((14, -14, 0))), canopy=dict(a=p((e, n, 9)), b=p((e + 20, n, 9)), z=9)))

TRUE = dict(fence=2.5, wall=9, road=8, canopy=20)


def right(out, want=TRUE, tol=1e-3):
    for k, v in want.items(): assert abs(out[k] - v) < tol, (k, out[k], v)


def fails(case, word):
    try: t.solve_once(case)
    except t.Bad as e: assert word in str(e), e; return
    raise AssertionError("should have refused: " + word)


def test_two_and_three_vanishing_points():
    out, cam, pic, *_ = t.solve_once(scene(view()))
    right(out); assert abs(out["focal length, px"] - 1500) < .5 and abs(out["camera height"] - 6) < 1e-3 and abs(out["camera tilt up, degrees"] + 8) < .01
    c = scene(view()); del c["lines"]["z"]; right(t.solve_once(c)[0])


def test_uprights_and_one_level_set():
    c = scene(view()); del c["lines"]["y"]; right(t.solve_once(c)[0])


def test_one_vanishing_point_with_lens():
    c = scene(view(roll=0, turn=0)); c["lines"] = dict(y=c["lines"]["y"]); c["focal_px"] = 1500; right(t.solve_once(c)[0])
    c.pop("focal_px"); fails(c, "horizon")


def test_drone_looking_down():
    p = view(tilt=-60, turn=20, cam=(5, -25, 50)); out = t.solve_once(scene(p))[0]; right(out); assert abs(out["camera height"] - 50) < .01


def test_crop_heights_hold_but_widths_do_not():
    c = scene(view(shift=(400, -150))); good = {k: TRUE[k] for k in ("fence", "wall")}
    out = t.solve_once(c)[0]; right(out, good); assert abs(out["road"] - 8) > .3
    c["principal_point"] = "three"; right(t.solve_once(c)[0])
    c["principal_point"] = [W / 2 + 400, H / 2 - 150]; right(t.solve_once(c)[0])
    assert any("lens centre" in w or "disagree" in w for w in t.run(scene(view(shift=(400, -150))), 40)[1])


def test_level_changes():
    p = view(); c = scene(p); c["measure"] = dict(rail=dict(base=p((10, -5, 3)), top=p((10, -5, 4.1)), z=3)); right(t.solve_once(c)[0], dict(rail=1.1))


def test_roof_width_known_from_a_map():
    """The roof edge is 20 m long on the map; its height is not known, but the ground below its end is seen."""
    p = view(); c = scene(p); q = dict(a=p((12, 0, 9)), b=p((32, 0, 9)), foot=p((12, 0, 0)))
    c["known"] = dict(roof=dict(q, metres=20)); right(t.solve_once(c)[0])
    c = scene(p); c["measure"] = dict(roof=q); right(t.solve_once(c)[0], dict(roof=20))


def test_lens_bend():
    p = view(f=1000, turn=20, k=-.09); c = scene(p, more=4); c["straight"] = [[p((e, -28 - e * .36, 0)) for e in range(-3, 14, 2)]]; left = t.solve_once(c)[0]
    c["k1"] = "fit"; fixed = t.solve_once(c)[0]
    assert abs(fixed["wall"] - 9) < abs(left["wall"] - 9) / 3 and abs(fixed["wall"] - 9) < .1, (left["wall"], fixed["wall"])
    del c["k1"]; assert any("bends" in w for w in t.run(c, 10)[1])


def control(p, n=6):
    pts = [(-2, -10, 0), (25, -12, .5), (12, 0, 0), (32, 0, 0), (12, 12, 1), (4, 6, .2)][:n]
    m = scene(p)["measure"]; m.pop("canopy"); m["hidden foot"] = dict(at=[32, 0, 0], top=p((32, 0, 9))); m["spot"] = dict(point=p((8, -8, 0)))
    m = {k: v for k, v in m.items()}
    return dict(image=[W, H], click=1.0, principal_point_pm_percent=0, map_pm=.1, control=[dict(pixel=p(q), map=[q[0] + 7e5, q[1] + 4.8e6, q[2]]) for q in pts], measure=m)


def test_map_points():
    for f in (900, 4000):
        c = control(view(f=f, turn=22, cam=(0, -40, 6) if f < 2000 else (-20, -120, 15))); c["measure"]["hidden foot"]["at"] = [7e5 + 32, 4.8e6, 0]
        out = t.solve_once(c)[0]; right(out, {"fence": 2.5, "wall": 9, "road": 8, "hidden foot": 9, "spot east": 7e5 + 8, "spot north": 4.8e6 - 8, "focal length, px": f}, .02)
        c["control"] = c["control"][:4]; c["focal_px"] = f; right(t.solve_once(c)[0], {"fence": 2.5}, .02)


def test_refusals():
    p = view(); c = scene(p); c["measure"] = dict(sky=dict(a=[900, 10], b=[950, 10])); fails(c, "horizon")
    c = scene(p); c["known"] = {}; fails(c, "known size")
    q = view(turn=0, roll=0, tilt=0); c = scene(q); del c["lines"]["y"]; fails(c, "")


def test_leaning_and_second_known():
    c = scene(view()); c["measure"]["fence"]["top"][0] += 30
    c["known"]["door"] = dict(base=c["measure"]["wall"]["base"], top=c["measure"]["wall"]["top"], metres=10)
    w = t.run(c, 40)[1]; assert any("leaning" in x for x in w) and any("'door'" in x for x in w)


def test_ranges_hold_the_truth():
    """Clicks moved by the stated 1 px, 60 times: the 95% range should hold the truth about 95% of the time."""
    base = scene(view()); rng = np.random.default_rng(5); hit = n = 0
    for i in range(60):
        c = t.shake(base, rng); c["principal_point_pm_percent"] = 0; c.pop("_pp_shift")
        for k, r in t.run(c, 80, seed=i)[0].items():
            if k in TRUE: n += 1; hit += r["low"] <= TRUE[k] <= r["high"]
    assert .88 <= hit / n <= .99, hit / n
    return hit / n


def test_files():
    from PIL import Image
    d = Path(tempfile.mkdtemp()); (d / "c.json").write_text(json.dumps(scene(view()))); Image.new("RGB", (W, H)).save(d / "i.png")
    t.main(["draw", str(d / "c.json"), str(d / "i.png"), str(d / "o.png")]); assert np.asarray(Image.open(d / "o.png")).any()
    c = scene(view(cam=(-10, -45, 11), turn=40)); (d / "e.json").write_text(json.dumps(c))
    r = t.combine([scene(view()), c], 60); assert r["fence"]["agree"] and abs(r["fence"]["value"] - 2.5) < .01
    c["known"]["post"]["metres"] = 5; assert not t.combine([scene(view()), c], 60)["wall"]["agree"]


if __name__ == "__main__":
    for k, f in list(globals().items()):
        if k.startswith("test_"): r = f(); print("ok", k, "" if r is None else round(r, 3))
