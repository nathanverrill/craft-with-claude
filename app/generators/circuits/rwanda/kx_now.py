"""Keralis pass: the circuit as it stands now, merged from app/out/rk_*.grid.json."""
import json, pickle, sys
from pathlib import Path
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent.parent))
from bridge.cube import read_grid
OUT = HERE.parent.parent / "out"
CACHE = OUT / "rk_now.pkl"

def load():
    if CACHE.exists():
        return pickle.loads(CACHE.read_bytes())
    cells = {}
    for p in sorted(OUT.glob("rk_*.grid.json")):
        d = json.loads(p.read_text())
        x0, y0, z0 = d["origin"]
        size, c = read_grid(d)
        rc = 426 - z0
        f0 = -648 - x0
        for (i, u, f), b in c.items():
            cells[(rc + i, y0 + u, f0 + f)] = b
    CACHE.write_bytes(pickle.dumps(cells))
    return cells

if __name__ == "__main__":
    c = load()
    rs = [k[0] for k in c]; fs = [k[2] for k in c]
    print(len(c), min(rs), max(rs), min(fs), max(fs))
