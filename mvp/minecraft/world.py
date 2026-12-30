"""Write the composed volume into a new, empty flat world, straight into its region files. Only while the server is stopped.

  world.py REGION_DIR [--server-stopped]        every chunk of the volume that holds anything but plain flat ground
Whole chunks are written; chunks of the world outside the volume are kept. Uses the bridge's own file format code and its guard.
"""
import json, os, sys, time, zlib
from multiprocessing import get_context
import numpy as np
from kit import VOLUME
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../app"))
from bridge import anvil
from bridge.anvil import BYTE, COMPOUND, LIST, LONG, STRING, Region, new_chunk, palette_entry, palette_list, write_nbt

def load():
    global M, IDX, SEC, PAL, BE
    M = json.load(open(os.path.join(VOLUME, "volume.json"))); IDX = np.load(os.path.join(VOLUME, "index.npy"))
    SEC = np.memmap(os.path.join(VOLUME, "sections.bin"), "uint16", "r").reshape(-1, 4096)
    PAL = [palette_entry(anvil.canonical(b)) for b in M["palette"]]
    BE = np.array([bool(anvil.block_entity_id(b.split("[")[0])) for b in M["palette"]])

def states(i):
    if i <= 0: return (COMPOUND, {"palette": palette_list([PAL[-i - 1 if i else 0]])})
    ids, inv = np.unique(SEC[i - 1], return_inverse=True)
    if len(ids) == 1: return (COMPOUND, {"palette": palette_list([PAL[ids[0]]])})
    bits = anvil.bits_for(len(ids)); per = 64 // bits
    a = np.zeros(-(-4096 // per) * per, "uint64"); a[:4096] = inv.ravel(); a = a.reshape(-1, per)
    longs = np.bitwise_or.reduce(a << (np.arange(per, dtype="uint64") * np.uint64(bits)), axis=1)
    return (COMPOUND, {"palette": palette_list([PAL[k] for k in ids]), "data": (anvil.LONGS, longs.astype(">u8").tobytes())})

def region(job):
    path, rx, rz, version = job
    r = Region(path); n = 0; now = int(time.time()); biome = (COMPOUND, {"palette": (LIST, (STRING, ["minecraft:plains"]))})
    for cz in range(rz * 32, rz * 32 + 32):
        for cx in range(rx * 32, rx * 32 + 32):
            i, j = cx - (M["x0"] >> 4), cz - (M["z0"] >> 4)
            if not (0 <= i < IDX.shape[2] and 0 <= j < IDX.shape[1]) or not IDX[:, j, i].any(): continue
            name, (tag, root) = new_chunk(cx, cz, version, biome)
            for q, s in enumerate(root["sections"][1][1]): s["block_states"] = states(int(IDX[q, j, i]))
            own = []
            for q in np.nonzero(IDX[:, j, i] > 0)[0]:           # chests, signs, beds and the like need an entry of their own
                sec = SEC[IDX[q, j, i] - 1]
                for c in np.nonzero(BE[sec])[0]:
                    own.append({"id": (STRING, anvil.block_entity_id(M["palette"][sec[c]].split("[")[0])), "x": (anvil.INT, cx * 16 + int(c & 15)), "y": (anvil.INT, int(q) * 16 - 64 + int(c >> 8)), "z": (anvil.INT, cz * 16 + int(c >> 4 & 15)), "keepPacked": (BYTE, 0)})
            root["block_entities"] = (LIST, (COMPOUND, own))
            r.put((cx & 31) + (cz & 31) * 32, (name, (tag, root)), now); n += 1
    if n: r.save()
    return n

def main(folder, stopped):
    from pathlib import Path
    folder = Path(folder); anvil.guard(folder, stopped); load(); t = time.time()
    version = anvil.Writer(folder).data_version((0, 0))
    x0, z0 = M["x0"] >> 9, M["z0"] >> 9; x1, z1 = (M["x0"] + M["w"] - 1) >> 9, (M["z0"] + M["d"] - 1) >> 9
    jobs = [(folder / f"r.{x}.{z}.mca", x, z, version) for x in range(x0, x1 + 1) for z in range(z0, z1 + 1)]
    with get_context("fork").Pool(8) as p: n = sum(p.imap_unordered(region, jobs))
    print(f"wrote {n:,} chunks in {len(jobs)} region files, {time.time() - t:.0f} s")

if __name__ == "__main__":
    main(sys.argv[1], "--server-stopped" in sys.argv)
