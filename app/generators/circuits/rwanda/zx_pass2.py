"""Pass 2, surface: asphalt texture, edge lines, kerbs, banded run-off, barriers."""
import math
from zx_common import write, noise, smooth_noise
from zx_plan import S, NEAR, TRACK, PAVILIONS, zone_of, kerb_side, level_at, quant, fill_column

# corner zones with banded run-off: name -> (r1, r2, f1, f2, light_blue, tyres)
BAND_ZONES = {
    "T1": (36, 60, 10, 36, False, True),
    "T2": (34, 56, 44, 68, True, False),
    "hairpin": (-70, -52, 80, 106, False, True),
    "final": (-70, -50, 12, 32, True, True),
}


def band_zone(p):
    for name, (r1, r2, f1, f2, blue, tyres) in BAND_ZONES.items():
        if r1 <= p["r"] <= r2 and f1 <= p["f"] <= f2:
            return name
    return None


ZONE_SIGN = {}
for name in BAND_ZONES:
    tot = sum(p["kappa"] for p in S if band_zone(p) == name)
    ZONE_SIGN[name] = 1 if tot > 0 else -1


def near_pavilion(r, f, pad=1.5):
    return any(math.hypot(r - pr, f - pf) <= d / 2 + pad for _, pr, pf, d, _ in PAVILIONS)


def asphalt(r, f, p, lat, slab):
    n = noise(r, f, 11)
    sn = smooth_noise(r, f, 4, 5)
    dark = False
    if abs(p["kappa"]) > 1 / 16:
        # rubbered racing line: inside at the apex, drifting out on the exit
        side = 1 if p["kappa"] > 0 else -1
        line = side * p["hw"] * 0.35
        dark = abs(lat - line) < 1.3 + 0.8 * sn and n > 0.25
    if slab:
        return ("polished_blackstone_slab[type=bottom]" if dark else
                "deepslate_tile_slab[type=bottom]" if n > 0.12 else "cobbled_deepslate_slab[type=bottom]")
    if dark:
        return "black_concrete" if n > 0.55 else "blackstone"
    if sn > 0.72 and n > 0.4:
        return "deepslate_tiles"
    return "gray_concrete" if n > 0.06 else "cyan_terracotta"


BAND = ["black_concrete", "black_concrete", "yellow_concrete", "red_concrete", "green_concrete"]


def build():
    cells = {}

    for (r, f), c in TRACK.items():
        k, lat = c["k"], c["lat"]
        p = S[k]
        hw = p["hw"]
        ytop, slab = c["ytop"], c["slab"]
        if c["track"]:
            edge = abs(lat) >= hw - 1
            if edge:
                kin, kout = kerb_side(k)
                side = 1 if p["kappa"] > 0 else -1
                is_inside = (lat * side) > 0
                red = int(p["s"] / 2) % 2 == 0
                if (kin and is_inside) or (kout and not is_inside):
                    # kerb: full block, standing half a block proud on slab cells
                    cells[(r, ytop, f)] = "red_concrete" if red else "white_concrete"
                    if slab:
                        cells[(r, ytop + 1, f)] = "red_nether_brick_slab[type=bottom]" if red else "smooth_quartz_slab[type=bottom]"
                    continue
                if slab:
                    cells[(r, ytop + 1, f)] = "smooth_quartz_slab[type=bottom]"
                else:
                    cells[(r, ytop, f)] = "white_concrete"
                continue
            if slab:
                cells[(r, ytop + 1, f)] = asphalt(r, f, p, lat, True)
            else:
                cells[(r, ytop, f)] = asphalt(r, f, p, lat, False)
            continue
        # off the track
        zone = band_zone(p)
        e = abs(lat) - hw          # distance beyond the edge
        outside = zone is not None and lat * ZONE_SIGN[zone] < 0
        if zone and outside and not near_pavilion(r, f) and zone_of(r, f) is None:
            _, _, _, _, blue, tyres = BAND_ZONES[zone]
            seq = BAND + (["light_blue_concrete"] if blue else [])
            sand = 4
            i = int(e)
            if i < len(seq):
                b = seq[i]
            elif i < len(seq) + sand:
                b = "sand" if noise(r, f, 3) > 0.3 else "smooth_sandstone"
            elif i == len(seq) + sand:
                b = "barrier"
            else:
                continue
            # flat at the edge level, dropping half a block where the edge has a slab
            fill_column(cells, r, f, ytop, "smooth_stone" if b == "barrier" else b)
            if slab:
                cells[(r, ytop + 1, f)] = "air"
            if b == "barrier":
                if tyres and abs(p["kappa"]) > 1 / 14:
                    cells[(r, ytop + 1, f)] = "black_wool"
                    cells[(r, ytop + 2, f)] = "black_wool" if noise(r, f, 9) > 0.3 else "gray_wool"
                else:
                    cells[(r, ytop + 1, f)] = "andesite_wall"
            continue
        if not c["corridor"]:
            continue
        # verge: grass with red-earth bare patches; a 1-high rail on the corridor edge
        n = noise(r, f, 21)
        sn = smooth_noise(r, f, 6, 8)
        top = "coarse_dirt" if sn > 0.7 else "rooted_dirt" if (sn > 0.62 and n > 0.5) else "grass_block"
        if slab:
            cells[(r, ytop + 1, f)] = "air"
        cells[(r, ytop, f)] = top
        if c["dist"] > 5.4 and not pit_gap(r, f):
            cells[(r, ytop + 1, f)] = "andesite_wall"
    return cells


def pit_gap(r, f):
    """Openings in the rail for the pit entry and exit roads and the stands."""
    if -52 <= r <= -38 and 19 <= f <= 24:
        return True
    if 32 <= r <= 44 and 19 <= f <= 24:
        return True
    if f <= 10 and -36 <= r <= 30:
        return True
    return False


if __name__ == "__main__":
    write(build(), "p2_surface", "Rwanda F1 track: surface")
