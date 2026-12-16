"""Where every 2027 Formula 1 circuit goes in the world: a stretched world map.

Each circuit's real latitude and longitude is scaled down (DEG blocks a degree, east +x,
north -z), anchored so Spa stays where it was built (x 2600, z 0). Europe keeps full
scale within NEAR degrees of Spa; farther away, distance from Spa is squeezed (each degree
past NEAR counts FAR of a degree), so the other continents come closer but stay in the
right direction. Then plots closer
than GAP blocks are pushed apart, a little at a time, until none overlap. Europe
spreads out while the oceans stay small, and the map keeps its rough shape. Spa never
moves.

Run from app/: `python3 generators/f1_plots.py` writes generators/f1_plots.json, which
every circuit's plan reads for its plot centre. The coordinates are each circuit's
middle, to well under a kilometre, which is plenty for a plot.
"""

import json
import math
from pathlib import Path

DEG = 1100  # blocks a degree near Spa, before spreading
NEAR = 14.0  # degrees from Spa kept at full scale; beyond, distances are squeezed
FAR = 0.3  # how much of each degree past NEAR is kept (the oceans shrink)
GAP = 6000  # blocks between plot centres: a 5.2 km plot and a margin
ANCHOR = ("BEL", 2600, 0)  # Spa, already built

# (code, Grand Prix, circuit, latitude, longitude); 2027 calendar, 24 rounds
CIRCUITS = [
    ("BHR", "Bahrain", "Bahrain International Circuit", 26.032, 50.511),
    ("SAU", "Saudi Arabian", "Jeddah Corniche Circuit", 21.632, 39.104),
    ("AUS", "Australian", "Albert Park Circuit", -37.850, 144.968),
    ("JPN", "Japanese", "Suzuka Circuit", 34.843, 136.541),
    ("CHN", "Chinese", "Shanghai International Circuit", 31.339, 121.220),
    ("MIA", "Miami", "Miami International Autodrome", 25.958, -80.239),
    ("CAN", "Canadian", "Circuit Gilles Villeneuve", 45.500, -73.523),
    ("MON", "Monaco", "Circuit de Monaco", 43.735, 7.421),
    ("POR", "Portuguese", "Algarve International Circuit", 37.227, -8.627),
    ("GBR", "British", "Silverstone Circuit", 52.072, -1.017),
    ("AUT", "Austrian", "Red Bull Ring", 47.220, 14.765),
    ("BEL", "Belgian", "Circuit de Spa-Francorchamps", 50.437, 5.969),
    ("HUN", "Hungarian", "Hungaroring", 47.582, 19.251),
    ("ITA", "Italian", "Monza Circuit", 45.616, 9.281),
    ("ESP", "Spanish", "Madring", 40.465, -3.616),
    ("AZE", "Azerbaijan", "Baku City Circuit", 40.373, 49.853),
    ("TUR", "Turkish", "Istanbul Park", 40.952, 29.405),
    ("SIN", "Singapore", "Marina Bay Street Circuit", 1.291, 103.864),
    ("USA", "United States", "Circuit of the Americas", 30.133, -97.641),
    ("MEX", "Mexico City", "Autodromo Hermanos Rodriguez", 19.404, -99.091),
    ("BRA", "Sao Paulo", "Interlagos", -23.701, -46.697),
    ("LVG", "Las Vegas", "Las Vegas Strip Circuit", 36.116, -115.173),
    ("QAT", "Qatar", "Lusail International Circuit", 25.490, 51.454),
    ("ABU", "Abu Dhabi", "Yas Marina Circuit", 24.467, 54.603),
]


# Circuits added after the calendar was laid out. They are placed by the same scaling,
# then pushed away from the plots already there, which never move (some are built).
EXTRA = [
    ("RWA", "Rwanda (proposed)", "Bugesera circuit (proposed)", -2.230, 30.160),
]


def add_extra(pos: dict, extra=EXTRA, circuits=CIRCUITS, deg: float = DEG, gap: float = GAP, anchor=ANCHOR) -> dict:
    """Place each extra circuit as `layout` would, then step it straight away from the
    nearest plot until it is `gap` from every plot. Existing plots stay put."""
    code0, ax, az = anchor
    lat0, lon0 = next((c[3], c[4]) for c in circuits if c[0] == code0)
    out = dict(pos)
    for c in extra:
        dx, dz = (c[4] - lon0) * math.cos(math.radians((c[3] + lat0) / 2)), -(c[3] - lat0)
        r = math.hypot(dx, dz)
        k = 1.0 if r <= NEAR else (NEAR + (r - NEAR) * FAR) / r
        x, z = ax + dx * k * deg, az + dz * k * deg
        for _ in range(10000):
            near = min(out.values(), key=lambda p: math.hypot(p[0] - x, p[1] - z))
            d = math.hypot(near[0] - x, near[1] - z) or 1e-6
            if d >= gap:
                break
            x += (x - near[0]) / d * (gap - d + 1)
            z += (z - near[1]) / d * (gap - d + 1)
        out[c[0]] = [round(x), round(z)]
    return out


def layout(circuits=CIRCUITS, deg: float = DEG, gap: float = GAP, anchor=ANCHOR, rounds: int = 5000):
    """{code: [x, z]}: scaled positions, pushed apart until every pair is `gap` apart."""
    code0, ax, az = anchor
    lat0, lon0 = next((c[3], c[4]) for c in circuits if c[0] == code0)
    pos = {}
    for c in circuits:
        dx, dz = (c[4] - lon0) * math.cos(math.radians((c[3] + lat0) / 2)), -(c[3] - lat0)
        r = math.hypot(dx, dz)
        k = 1.0 if r <= NEAR else (NEAR + (r - NEAR) * FAR) / r
        pos[c[0]] = [ax + dx * k * deg, az + dz * k * deg]
    for _ in range(rounds):
        moved = False
        codes = list(pos)
        for i, a in enumerate(codes):
            for b in codes[i + 1:]:
                dx, dz = pos[b][0] - pos[a][0], pos[b][1] - pos[a][1]
                d = math.hypot(dx, dz) or 1e-6
                if d < gap:
                    push = (gap - d) / 2 + 1
                    ux, uz = dx / d, dz / d
                    for code, s in ((a, -1), (b, 1)):
                        if code == code0:
                            continue
                        share = 2 if code0 in (a, b) else 1  # the anchor stays: the other moves all the way
                        pos[code][0] += s * ux * push * share
                        pos[code][1] += s * uz * push * share
                    moved = True
        if not moved:
            break
    return {k: [round(v[0]), round(v[1])] for k, v in pos.items()}


def main() -> None:
    pos = add_extra(layout())
    out = {"deg": DEG, "gap": GAP, "plots": [
        {"code": c[0], "grand_prix": c[1], "circuit": c[2], "lat": c[3], "lon": c[4], "centre": pos[c[0]]}
        for c in CIRCUITS + EXTRA]}
    Path(__file__).with_suffix(".json").write_text(json.dumps(out, indent=1))
    for p in out["plots"]:
        print(f"{p['code']}  {p['centre'][0]:>8} {p['centre'][1]:>8}  {p['circuit']}")


if __name__ == "__main__":
    main()
