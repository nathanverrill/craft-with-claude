"""Generate the land in a ring one chunk wide just outside Baku's world box (rage-baku,
finishing pass), so its trees and ores have spilled in before the edge tiles are checked.

    python3 builds/baku/edge_ring.py    (from app/, the server online)

A stretch of at most 32 chunks at a time: forceload add, wait until every chunk passes
`execute if loaded`, forceload remove exactly what was added. Chunks already force-loaded
by someone else are left alone (neither added nor removed).
"""
import json
import re
import subprocess
import sys
import time
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
F = json.load(open(APP / "builds/baku/frame.json"))
X1, Z1, X2, Z2 = F["world_box"]


def cmd(c):
    r = subprocess.run([sys.executable, "-m", "bridge", "cmd", c], cwd=APP, capture_output=True, text=True)
    return r.stdout + r.stderr


def ring():
    cx1, cz1, cx2, cz2 = X1 // 16 - 1, Z1 // 16 - 1, X2 // 16 + 1, Z2 // 16 + 1
    out = []
    for cx in range(cx1, cx2 + 1):
        out.append((cx, cz1))
    for cz in range(cz1 + 1, cz2 + 1):
        out.append((cx2, cz))
    for cx in range(cx2 - 1, cx1 - 1, -1):
        out.append((cx, cz2))
    for cz in range(cz2 - 1, cz1, -1):
        out.append((cx1, cz))
    return out


def main():
    held = set(tuple(map(int, m)) for m in re.findall(r"\[(-?\d+), (-?\d+)\]", cmd("forceload query")))
    chunks = [c for c in ring() if c not in held]
    print(f"{len(chunks)} chunks in the ring ({len(held)} force-loaded by others, left alone)", flush=True)
    t0 = time.time()
    for k in range(0, len(chunks), 32):
        part = chunks[k:k + 32]
        for cx, cz in part:
            cmd(f"forceload add {cx * 16} {cz * 16}")
        try:
            for _ in range(120):
                if all("passed" in cmd(f"execute if loaded {cx * 16 + 8} 100 {cz * 16 + 8}").lower()
                       for cx, cz in part):
                    break
                time.sleep(2)
            else:
                print("  not all loaded:", part[0], flush=True)
        finally:
            for cx, cz in part:
                cmd(f"forceload remove {cx * 16} {cz * 16}")
        print(f"  {k + len(part)}/{len(chunks)} ({time.time() - t0:.0f}s)", flush=True)
    cmd("save-all flush")


if __name__ == "__main__":
    main()
