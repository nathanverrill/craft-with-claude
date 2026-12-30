"""Compare the saved world with the volume, chunk by chunk, in boxes: readback.py x0 z0 x1 z1 [...]. Counts cells whose block (not state) differs."""
import collections, os, sys, json
import numpy as np
from pathlib import Path
from kit import VOLUME
A = os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../app"); sys.path.insert(0, A)
from bridge import anvil
from bridge.region import block_name
from bridge.common import load_env
M = json.load(open(os.path.join(VOLUME, "volume.json"))); IDX = np.load(os.path.join(VOLUME, "index.npy")); SEC = np.memmap(os.path.join(VOLUME, "sections.bin"), "uint16", "r").reshape(-1, 4096)
os.chdir(A); load_env()
from bridge.worlds import region_dir
want = np.array([b.split("[")[0] for b in M["palette"]]); a = list(map(int, sys.argv[1:])); n = same = 0; diff = collections.Counter(); regs = {}
for x0, z0, x1, z1 in zip(*[iter(a)] * 4):
    for cx in range(x0 >> 4, (x1 >> 4) + 1):
        for cz in range(z0 >> 4, (z1 >> 4) + 1):
            k = (cx >> 5, cz >> 5); regs.setdefault(k, anvil.Region(Path(region_dir()) / f"r.{k[0]}.{k[1]}.mca")); root = regs[k].chunk((cx & 31) + (cz & 31) * 32)[1][1]
            for s in root["sections"][1][1]:
                q = s["Y"][1] + 4
                if not 0 <= q < 24 or "block_states" not in s: continue
                st = s["block_states"][1]; pal = np.array([block_name(anvil.plain((st["palette"][1][0], p))).split("[")[0] for p in st["palette"][1][1]])
                got = pal[np.array(anvil.unpack_states(st["data"][1], len(pal)))] if "data" in st else np.full(4096, pal[0])
                i = IDX[q, cz - (M["z0"] >> 4), cx - (M["x0"] >> 4)]; w = want[SEC[i - 1]] if i > 0 else np.full(4096, want[-i - 1 if i else 0])
                e = got == w; n += 4096; same += int(e.sum())
                for p in zip(w[~e].tolist(), got[~e].tolist()): diff[p] += 1
print(f"{same:,} of {n:,} cells as planned"); [print(" ", c, *p) for p, c in diff.most_common(12)]
