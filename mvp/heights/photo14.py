"""Photo 14 (5 March 2022, from the last corner): main stand roof, VIP suite, pit building."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.dirname(__file__))
from camera import Straight, Photo
S = Straight("data/circuits/suzuka/circuit.geojson")
P = Photo((2560, 1920))
ab = lambda *p: S.ab(np.array(p))[0]
g = S.ground
finL, finR = ab(49262.7, -127993.7), ab(49251.1, -128003.7)
g1L, g1R = ab(49294.0, -128019.7), ab(49273.3, -128037.1)
g2L, g2R = ab(49474.3, -128236.6), ab(49454.4, -128253.3)
tow = ab(49486.9, -128286.0)
print("finish", finL, finR, "g1", g1L, g1R, "g2", g2L, g2R, "tower", tow, "ground", g(tow[0]))
v2, vn, vf = ab(49409.7, -128124.1), ab(49418.9, -128132.0), ab(49457.1, -128177.0)
pts = [((998, 956), lambda e: [*finL, g(0)]), ((1582, 936), lambda e: [*finR, g(0)]),
       ((789, 757), lambda e: [*g1L, g(40) + e[0]]), 
       ((1020, 601), lambda e: [*g2L, g(322) + e[1]]), ((1380, 592), lambda e: [*g2R, g(322) + e[1]]),
       ((None, 289), lambda e: [*tow, g(tow[0]) + 27.5]),
       ((547, 239), lambda e: [*v2, 52 + e[2]]), ((530, 181), lambda e: [*vn, 52 + e[3]]), ((621, 199), lambda e: [*vf, 52 + e[4]])]
lines = [((1095, 748), S.edge("left")), ((1040, 862), S.edge("left")), ((1412, 737), S.edge("right")), ((1500, 836), S.edge("right"))]
best, many = P.fit([-90, 25, 52, 0.05, -0.08, 0, 4200], pts, lines, unknown=5, runs=300, map_err=1.0)
c = best.x
print("camera a b z", c[:3].round(1), "ground", g(c[0]).round(1), "angles", np.degrees(c[3:6]).round(2), "focal", c[6].round(0), "gantry undersides", c[7:].round(2))
for (p, fn) in pts: print("  miss", (P.project(c, fn(c[7:]))[0][0] - np.array([0 if v is None else v for v in p])).round(1))
def show(name, pixel, b, base=None):
    v = np.array([P.on_plane(x, pixel, b) for x in many]); a, z = P.on_plane(c, pixel, b)
    gr = g(a); print(f"{name:42s} lap {a:6.1f}±{2*v[:,0].std():4.1f}  z {z:5.1f}  above track there {z-gr:5.1f} ±{2*v[:,1].std():.1f}")
for k, (nm, a) in enumerate((("V2 roof front tip", v2[0]), ("VIP roof front near", vn[0]), ("VIP roof front far", vf[0]))):
    print(f"FREE HEIGHT {nm}: {52 + c[9 + k]:.1f} asl, {52 + c[9 + k] - g(a):.1f} ±{2 * many[:, 9 + k].std():.1f} above the track beside it ({g(a):.1f})")
for nm, q in (("V2", (49409.7, -128124.1)), ("V2 near", (49288.9, -127980.8)), ("VIP near", (49418.9, -128132.0)), ("VIP far", (49457.1, -128177.0)), ("pit front near", (49231.1,-128007.3)), ("pit front far", (49455.8, -128274.3))): print(nm, ab(*q).round(1))
for d in (-2, 0, 2):
    print("roof edge offset", d)
    show("V2 roof front tip, T1 end (top)", (547, 239), 36.6 + d)
    show("VIP roof front, near corner", (530, 181), 38.7 + d)
    show("VIP roof front, far corner", (621, 199), 38.7 + d)
    show("VIP glass bottom, near corner", (437, 378), 38.7 + d + 3)
    show("Pit roof lip, far tip", (1593, 443), -23 + d)
    show("Pit roof lip, middle", (1950, 390), -23 + d)
    show("Pit roof lip, near bend", (2270, 335), -23 + d)
