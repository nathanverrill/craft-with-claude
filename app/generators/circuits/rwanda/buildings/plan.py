"""Rwanda buildings: the plan as data (zonex). Run from app/.

The look, in one sentence: a white circuit rising out of red earth - grey
concrete frames and white-clad fronts with clean light edges, steel trusses
in iron, and yellow cranes as the one accent, all still being built.

Blocks with fixed roles:
  mass    light_gray_concrete (the bare frame; gray_concrete at the feet,
          white_concrete and smooth_quartz where a part is finished)
  edge    smooth_stone on bare slab edges, smooth_quartz on finished ones
  accent  yellow_concrete: the tower cranes and nothing else large

Focal point: the conical tower in the paddock, half-built in scaffolding, on
the site's one axis (z 27714), which is also the middle of the pit building,
the gap between the middle two stands and the line of two cranes.

Symmetry: everything is mirrored about that axis. The works progress the
same way from it on both sides: the middle of the pit building and the middle
two stands are furthest on, the ends least; the tower's canopies are finished,
half-built and only begun in opposite pairs.

Scale: 1 block = 1 m (real size). Outlines are 1 thick everywhere (no wall
here is a megabase wall). Small things - cabins, pallets, stacks, the
existing village houses - stand beside the big ones to show their size.
"""
import json
import math

from . import site as S

AXIS_Z = 27614          # the middle of the four stand pads synn0 graded (pads.json)
PIT_Z0 = 27464          # first bay (smallest z): 30 bays of 10 m to 27763
BAYS = 30
STAND_ZA = (27404, 27514, 27624, 27734)   # synn0's stand pads, 110 m apart
TOWER = (14703, AXIS_Z)  # in the paddock's lowest terrace, about 150 m west of the centre line


def straight():
    return [p for p in S.LAP if p["s"] <= 640 or p["s"] >= 5960]


_ST = None


def centre_at(z):
    """Main straight centre x and planned track y at z."""
    global _ST
    if _ST is None:
        _ST = straight()
    p = min(_ST, key=lambda p: abs(p["z"] - z))
    return p["x"], p["track_y"]


class B:
    def __init__(self, id, kind, bbox, floor=None, **kw):
        self.id, self.kind, self.bbox, self.floor = id, kind, bbox, floor
        self.kw = kw

    def __repr__(self):
        return f"<{self.id} {self.kind} {self.bbox} F={self.floor}>"


def load():
    out = []
    # the pit building: one structure, floors per bay from the pit lane's level
    xs = [centre_at(PIT_Z0 + 10 * b + 5)[0] for b in range(BAYS)]
    out.append(B("pit", "pit", (min(xs) - 46, PIT_Z0 - 1, max(xs) - 29, PIT_Z0 + 10 * BAYS + 1)))
    # grandstands
    for k in range(4):
        za = STAND_ZA[k]
        cx, ty = centre_at(za + 45)
        stage = "far" if k in (1, 2) else "early"
        out.append(B(f"stand{k + 1}", "stand", (cx + 34, za, cx + 64, za + 89), floor=ty, za=za, cx=cx, stage=stage))
    # the tower and its canopies
    tx, tz = TOWER
    out.append(B("tower", "tower", (tx - 11, tz - 11, tx + 11, tz + 11)))
    for k in range(6):
        a = math.radians(60 * k)
        R = 8 if k in (0, 3) else 6
        cx, cz = round(tx + 23 * math.cos(a)), round(tz + 23 * math.sin(a))
        stage = {0: "done", 3: "done", 1: "steel", 4: "steel", 2: "begun", 5: "begun"}[k]
        out.append(B(f"canopy{k}", "canopy", (cx - R, cz - R, cx + R, cz + R), R=R, c=(cx, cz),
                     H={0: 9, 3: 9, 1: 11, 4: 11, 2: 7, 5: 7}[k], stage=stage))
    # paddock village: brick hospitality units in mirrored pairs
    for k, dz in enumerate((25, 55, 85)):
        stage = ("done", "walls", "frame")[k]
        for sgn in (-1, 1):
            cz = AXIS_Z + sgn * dz
            ux = centre_at(cz)[0] - 96
            out.append(B(f"unit{k}{'n' if sgn < 0 else 's'}", "unit", (ux, cz - 6, ux + 11, cz + 5), stage=stage))
    # tower cranes: two on the axis, two at the pit building's ends
    pit_back = min(xs) - 55
    for cid, (mx, mz, H, L, d) in {
            "crane1": (tx - 40, AXIS_Z, 60, 40, (1, 0)),
            "crane2": (centre_at(AXIS_Z)[0] + 74, AXIS_Z, 55, 34, (-1, 0)),
            "crane3": (pit_back, PIT_Z0 - 18, 50, 44, (0, 1)),
            "crane4": (pit_back, PIT_Z0 + 10 * BAYS + 18, 50, 44, (0, -1))}.items():
        ex = [mx - 3, mz - 3, mx + 3, mz + 3]
        for t in range(-14, L + 3):
            ex = [min(ex[0], mx + d[0] * t - 2), min(ex[1], mz + d[1] * t - 2),
                  max(ex[2], mx + d[0] * t + 2), max(ex[3], mz + d[1] * t + 2)]
        out.append(B(cid, "crane", tuple(ex), m=(mx, mz), H=H, L=L, d=d, portal=(cid == "crane2")))
    # round thatched pavilions on stone terraces at the arm's east shore
    out.append(B("pavilions", "pavilions", (14618, 26948, 14690, 27012), c=(14668, 26980)))
    out.append(B("pavilions2", "pavilions2", (14630, 26838, 14690, 26882), c=(14668, 26860)))
    # the site compound
    # the site compound on synn0's bare pad inside the final curve
    out.append(B("compound", "compound", (14682, 27922, 14788, 28038)))
    # the houses already on the land (none on the paddock terraces synn0 graded)
    taken = [b.bbox for b in out] + [(14680, 27330, 14830, 27761)]
    try:
        houses = json.load(open(S.HERE / "houses.json"))
    except OSError:
        houses = []
    for n, h in enumerate(houses):
        cells = [tuple(c) for c in h["cells"]]
        xs_, zs_ = [c[0] for c in cells], [c[1] for c in cells]
        bb = (min(xs_), min(zs_), max(xs_), max(zs_))
        cx, cz = h["centre"]
        if not (S.in_box(bb[0], bb[1]) and S.in_box(bb[2], bb[3])):
            continue
        if any(not (bb[2] + 8 < t[0] or bb[0] - 8 > t[2] or bb[3] + 8 < t[1] or bb[1] - 8 > t[3]) for t in taken):
            continue
        if S.nearest_lap(cx, cz, 96)[0] < 45 or S.ground_y(cx, cz) < 164:
            continue
        out.append(B(f"house{n}", "house", bb, cells=cells, roof=h["kind"]))
    return out


if __name__ == "__main__":
    bs = load()
    from collections import Counter
    print(Counter(b.kind for b in bs))
    for b in bs:
        if b.kind != "house":
            x0, z0, x1, z1 = b.bbox
            near = min(S.nearest_lap(x, z, 200)[0] for x in range(x0, x1 + 1, 2) for z in range(z0, z1 + 1, 2))
            print(b, "nearest lap", near if near == float("inf") else round(near), "tiles", S.tile_of(x0, z0), S.tile_of(x1, z1))
