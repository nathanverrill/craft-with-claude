"""Which blocks the saved world uses, and where: from every chunk section's palette, so the whole
world is read quickly. Used to check that the reserved track blocks (track_blocks.json) appear
nowhere but on a track.

    PYTHONPATH=app python3 app/generators/block_census.py [block ...] [--box X1 Z1 X2 Z2] [--top N]

With blocks named: how many chunk sections hold each, and the chunks (first few). Without: the
most used blocks. Reads the active world's overworld region files; the server may be running
(the last save is read).
"""
from __future__ import annotations

import argparse
import gzip
import json
import os
import struct
import sys
import zlib
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP)]

from bridge.region import block_name, parse_nbt  # noqa: E402


def chunks(region_dir: Path, box=None):
    """(cx, cz, [(section_y, palette names)]) for every saved chunk, inside box (blocks) if given."""
    for path in sorted(region_dir.glob("r.*.*.mca")):
        _, rx, rz, _ = path.name.split(".")
        rx, rz = int(rx), int(rz)
        if box and (rx * 512 > box[2] or rx * 512 + 511 < box[0] or rz * 512 > box[3] or rz * 512 + 511 < box[1]):
            continue
        raw = path.read_bytes()
        for k in range(1024):
            off = int.from_bytes(raw[4 * k:4 * k + 3], "big") * 4096
            if not off:
                continue
            cx, cz = rx * 32 + (k & 31), rz * 32 + (k >> 5)
            if box and (cx * 16 > box[2] or cx * 16 + 15 < box[0] or cz * 16 > box[3] or cz * 16 + 15 < box[1]):
                continue
            (length,) = struct.unpack(">i", raw[off:off + 4])
            kind, body = raw[off + 4], raw[off + 5:off + 4 + length]
            body = gzip.decompress(body) if kind == 1 else zlib.decompress(body) if kind == 2 else body
            secs = []
            for sec in parse_nbt(body).get("sections", []):
                st = sec.get("block_states")
                if st:
                    secs.append((sec["Y"], {block_name(e).removeprefix("minecraft:").split("[")[0] for e in st["palette"]}))
            yield cx, cz, secs


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("blocks", nargs="*")
    ap.add_argument("--box", nargs=4, type=int, metavar=("X1", "Z1", "X2", "Z2"))
    ap.add_argument("--top", type=int, default=40)
    ap.add_argument("--json", help="write the full counts here")
    args = ap.parse_args()
    from bridge import worlds
    from bridge.common import load_env
    os.chdir(APP)
    load_env(Path(".env"))
    region = Path(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    want = set(args.blocks)
    counts: dict[str, int] = {}
    where: dict[str, list] = {b: [] for b in want}
    n = 0
    for cx, cz, secs in chunks(region, args.box):
        n += 1
        for y, names in secs:
            for b in names:
                counts[b] = counts.get(b, 0) + 1
                if b in want and len(where[b]) < 12:
                    where[b].append((cx * 16, y * 16, cz * 16))
    print(f"{n} chunks read")
    if want:
        for b in sorted(want):
            print(f"{b:28s} {counts.get(b, 0):7d} sections  {where[b][:6]}")
    else:
        for b, k in sorted(counts.items(), key=lambda kv: -kv[1])[:args.top]:
            print(f"{b:28s} {k:7d}")
    if args.json:
        Path(args.json).write_text(json.dumps(counts, indent=1))


if __name__ == "__main__":
    main()
