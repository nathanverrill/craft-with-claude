"""Put back what newly generated land spilled into circuits' edges, from a backup (no agents).

Run from app/ with the server stopped:
    BRIDGE_OFFLINE=1 python3 generators/edge_restore.py <backup.tar.gz> <slug> [<slug> ...] [--dry]

Circuit tiles at the edge of a world box were written while the land outside had never been
generated; when the game generated it later, its ores, stone blobs, caves, springs, lava and
trees could reach a few blocks in. The backup given holds the world from before that land
was generated, so for every cell within BAND blocks inside each box edge:

- if the world and the backup hold different blocks (not just another state of the same block),
  and the world's block is natural (ground, stone and ore, fluid, plants, trees), the backup's
  block is put back;
- left alone: a built block (a fix made since the backup), air (spill adds blocks; air is a fix),
  and solid ground where the backup had air (the deep fill ran after the backup).

Writes go through the offline region writer (anvil) in one batch per circuit, under the shared
write lock, and the counts are printed by kind. Afterwards run `bridge deepfill` over the box
(restored band cells may be hollow again where the deep fill ran after the backup) and
`bridge beacons --clear`. Only the region files the bands need are read from the backup.
"""
import json
import re
import sys
import tarfile
import time
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))
BAND = 16
NATURAL = re.compile(
    r"^(air|cave_air|water|lava|bubble_column|stone|deepslate|tuff|granite|diorite|andesite|calcite|dripstone_block|"
    r"pointed_dripstone|gravel|dirt|coarse_dirt|rooted_dirt|grass_block|podzol|mycelium|clay|sand|red_sand|"
    r"sandstone|red_sandstone|snow|snow_block|powder_snow|ice|packed_ice|blue_ice|moss_block|moss_carpet|"
    r"amethyst_block|budding_amethyst|smooth_basalt|.*_ore|raw_.*_block|bedrock|infested_.*|magma_block|obsidian|"
    r"short_grass|tall_grass|fern|large_fern|dead_bush|.*_flower.*|dandelion|poppy|.*tulip|azure_bluet|oxeye_daisy|"
    r"cornflower|lily_of_the_valley|sunflower|lilac|rose_bush|peony|sweet_berry_bush|bush|firefly_bush|"
    r"short_dry_grass|tall_dry_grass|leaf_litter|pink_petals|wildflowers|cactus|sugar_cane|kelp|kelp_plant|seagrass|"
    r"tall_seagrass|lily_pad|vine|glow_lichen|sculk.*|hanging_roots|spore_blossom|big_dripleaf.*|small_dripleaf|"
    r"cave_vines.*|azalea|flowering_azalea|brown_mushroom|red_mushroom|pumpkin|melon|bee_nest|"
    r"(oak|spruce|birch|jungle|acacia|dark_oak|mangrove|cherry|pale_oak)_(log|wood|leaves|sapling)|"
    r"mangrove_roots|muddy_mangrove_roots|pale_moss_block|pale_moss_carpet|pale_hanging_moss|creaking_heart|"
    r"resin_clump|cactus_flower)$")


AIR = {"air", "cave_air", "void_air"}
FILL = {"stone", "deepslate", "bedrock", "tuff", "granite", "diorite", "andesite", "gravel", "dirt", "calcite"} | {
    f"{m}_ore" for m in ("coal", "iron", "copper", "gold", "redstone", "lapis", "diamond", "emerald")} | {
    f"deepslate_{m}_ore" for m in ("coal", "iron", "copper", "gold", "redstone", "lapis", "diamond", "emerald")}


def natural(name: str) -> bool:
    return bool(NATURAL.match(name.split("[")[0]))


def band_chunks(box):
    x1, z1, x2, z2 = box
    out = set()
    for cx in range(x1 >> 4, (x2 >> 4) + 1):
        for cz in range(z1 >> 4, (z2 >> 4) + 1):
            bx1, bz1, bx2, bz2 = cx * 16, cz * 16, cx * 16 + 15, cz * 16 + 15
            if bx1 <= x1 + BAND or bx2 >= x2 - BAND or bz1 <= z1 + BAND or bz2 >= z2 - BAND:
                out.add((cx, cz))
    return out


def extract(tar_path: Path, regions: set, into: Path, level: str) -> None:
    into.mkdir(parents=True, exist_ok=True)
    want = {f"{level}/dimensions/minecraft/overworld/region/r.{rx}.{rz}.mca" for rx, rz in regions}
    have = {p.name for p in into.glob("r.*.mca")}
    want = {w for w in want if w.rsplit("/", 1)[1] not in have}
    if not want:
        return
    with tarfile.open(tar_path) as tar:
        for member in tar:
            if member.name in want:
                member.name = member.name.rsplit("/", 1)[1]
                tar.extract(member, into, filter="data")


def restore(slug: str, live, old, dry: bool) -> dict:
    box = json.loads((APP / "builds" / slug / "frame.json").read_text())["world_box"]
    x1, z1, x2, z2 = box
    cells, kinds = {}, Counter()
    for cx, cz in sorted(band_chunks(box)):
        now, was = live._chunk(cx, cz), old._chunk(cx, cz)
        if not was:
            continue  # the backup has no such chunk: nothing to put back from
        for sy in set(now) | set(was):
            a, b = now.get(sy), was.get(sy)
            if a == b:
                continue
            a = a or ["air"] * 4096
            b = b or ["air"] * 4096
            for i in range(4096):
                if a[i] == b[i]:
                    continue
                x, z = cx * 16 + (i & 15), cz * 16 + ((i >> 4) & 15)
                if not (x1 <= x <= x2 and z1 <= z <= z2):
                    continue
                if min(x - x1, x2 - x, z - z1, z2 - z) >= BAND:
                    continue
                now_name, was_name = a[i].split("[")[0], b[i].split("[")[0]
                if now_name == was_name:
                    continue  # the same block, another state (leaf decay distance, fluid level)
                if now_name in AIR:
                    continue  # spill adds blocks (ore, trees, fluids); air now is a fix or a dug cell
                if was_name in AIR and now_name in FILL:
                    continue  # ground filled since the backup (bridge deepfill), not spill
                if not natural(a[i]):
                    continue  # built since the backup (a fix): keep it; mud counts as built (dams)
                if was_name == "lava":
                    continue  # never put lava back
                cells[(x, sy * 16 + (i >> 8), z)] = "minecraft:" + b[i]
                kinds[a[i].split("[")[0] + " -> " + b[i].split("[")[0]] += 1
    # Seal the edge where spilled fluid is being removed and fluid stands right behind it outside,
    # so the spring there can't run in again (one stone block in the edge cell; sea and lakes the
    # circuit holds are not touched, only cells this restore takes fluid out of).
    seals = 0
    for (x, y, z), block in list(cells.items()):
        if block.removeprefix("minecraft:").split("[")[0] not in AIR:
            continue
        if live.block(x, y, z).split("[")[0] not in ("water", "lava"):
            continue
        outside = [(x - 1, z)] if x == x1 else [(x + 1, z)] if x == x2 else []
        outside += [(x, z - 1)] if z == z1 else [(x, z + 1)] if z == z2 else []
        if any(live.block(ox, y, oz).split("[")[0] in ("water", "lava") for ox, oz in outside):
            cells[(x, y, z)] = "minecraft:stone"
            seals += 1
    if seals:
        kinds["seal (stone at the edge)"] += seals
    if cells and not dry:
        from bridge import anvil, offline
        with offline.writing():
            writer = anvil.Writer(offline.region_dir())
            got = offline.place(writer, cells, name=f"{slug}: edge restore", say=f"{slug}: edge restore",
                                by="claude", record=False)
            writer.save()
        offline.log_put(f"{slug}: edge restore", cells, got["seconds"], say=f"{slug}: edge restore")
    return {"cells": len(cells), "kinds": kinds.most_common(6)}


def main(argv):
    from bridge import offline, worlds
    from bridge.common import load_env
    from bridge.region import World
    load_env()
    dry = "--dry" in argv
    args = [a for a in argv if a != "--dry"]
    tar_path, slugs = Path(args[0]), args[1:]
    level = worlds.level()
    scratch = APP / "out" / "edge_restore_backup"
    regions = set()
    for slug in slugs:
        box = json.loads((APP / "builds" / slug / "frame.json").read_text())["world_box"]
        regions |= {(cx >> 5, cz >> 5) for cx, cz in band_chunks(box)}
    t0 = time.time()
    extract(tar_path, regions, scratch, level)
    print(f"backup regions ready ({len(regions)}) in {time.time() - t0:.0f}s", flush=True)
    for slug in slugs:
        t0 = time.time()
        live, old = World(offline.region_dir()), World(scratch)
        r = restore(slug, live, old, dry)
        print(f"{slug}: {'would put' if dry else 'put'} {r['cells']} cells in {time.time() - t0:.0f}s; {r['kinds']}",
              flush=True)


if __name__ == "__main__":
    main(sys.argv[1:])
