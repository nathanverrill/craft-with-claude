"""Pictures of the composed volume, before any world exists.

  render.py OUT.png --at X Y Z --yaw DEG --pitch DEG [--fov 70] [--size 1600x900]        a view (Minecraft's yaw: 0 looks to +z, 90 to -x, -90 to +x; pitch down is positive)
  render.py OUT.png --look X Y Z --from X Y Z                                            a view towards a point
  render.py OUT.png --lap M [--eye 1.2] [--back 0] [--side 0]                             from the track, looking down the road
  render.py OUT.png --map X0 Z0 X1 Z1                                                    straight down
"""
import argparse, json, math, os, re, subprocess, sys
import numpy as np
from PIL import Image
from kit import DATA, VOLUME, Site
HERE = os.path.dirname(os.path.abspath(__file__)); V = VOLUME
sys.path.insert(0, os.path.join(HERE, "../../app/generators"))
C = dict(white=(207, 213, 214), orange=(224, 97, 0), magenta=(169, 48, 159), light_blue=(35, 137, 198), yellow=(240, 175, 21), lime=(94, 168, 24), pink=(213, 101, 142),
         gray=(54, 57, 61), light_gray=(125, 125, 115), cyan=(21, 119, 136), purple=(100, 31, 156), blue=(44, 46, 143), brown=(96, 59, 31), green=(73, 91, 36), red=(142, 32, 32), black=(8, 10, 15))
T = dict(white=(209, 178, 161), orange=(161, 83, 37), magenta=(149, 88, 108), light_blue=(113, 108, 137), yellow=(186, 133, 35), lime=(103, 117, 52), pink=(161, 78, 78), gray=(57, 42, 35),
         light_gray=(135, 106, 97), cyan=(86, 91, 91), purple=(118, 70, 86), blue=(74, 59, 91), brown=(77, 51, 35), green=(76, 83, 42), red=(143, 61, 46), black=(37, 22, 16))
WOOL = dict(white=(233, 236, 236), orange=(240, 118, 19), light_blue=(58, 175, 217), yellow=(248, 197, 39), lime=(112, 185, 25), pink=(237, 141, 172), gray=(62, 68, 71), light_gray=(142, 142, 134), cyan=(21, 137, 145), blue=(53, 57, 157), brown=(114, 71, 40), green=(84, 109, 27), red=(160, 39, 34), black=(20, 21, 25), purple=(121, 42, 172), magenta=(189, 68, 179))
FIX = dict(mushroom_stem=(203, 196, 185), dark_prismarine=(52, 92, 76), waxed_oxidized_copper=(82, 162, 132), smooth_basalt=(72, 72, 78), polished_basalt=(98, 98, 100), nether_wart_block=(114, 2, 2), grass_block=(108, 142, 70), podzol=(98, 72, 38), coarse_dirt=(119, 85, 59), rooted_dirt=(144, 103, 76), dirt=(134, 96, 67), dirt_path=(148, 121, 65), farmland=(110, 74, 46), mud=(60, 57, 60), packed_mud=(142, 106, 79),
           sand=(219, 207, 163), gravel=(131, 127, 126), stone=(125, 125, 125), andesite=(136, 136, 136), polished_andesite=(132, 134, 133), diorite=(188, 188, 188), polished_diorite=(192, 193, 194), smooth_stone=(158, 158, 158), stone_bricks=(122, 121, 122), tuff=(108, 109, 102), calcite=(223, 224, 220), clay=(160, 166, 179),
           moss_block=(89, 109, 45), pale_moss_block=(106, 112, 105), water=(52, 92, 128), iron_block=(220, 220, 220), quartz_block=(235, 229, 222), smooth_quartz=(235, 229, 222), bamboo_block=(127, 143, 58), bamboo=(94, 144, 26), hay_block=(166, 139, 12),
           cherry_leaves=(229, 173, 194), azalea_leaves=(90, 114, 44), flowering_azalea_leaves=(99, 111, 61), oak_leaves=(72, 120, 38), birch_leaves=(100, 126, 66), spruce_leaves=(62, 97, 62), dark_oak_leaves=(62, 104, 32), jungle_leaves=(70, 128, 30), mangrove_leaves=(78, 122, 36), pale_oak_leaves=(116, 121, 109), acacia_leaves=(98, 128, 48),
           cherry_log=(54, 33, 44), cherry_planks=(226, 178, 172), oak_log=(109, 85, 50), birch_log=(216, 215, 210), spruce_log=(58, 37, 16), dark_oak_log=(60, 46, 26), jungle_log=(85, 67, 25), oak_planks=(162, 130, 78), spruce_planks=(114, 84, 48), birch_planks=(192, 175, 121), dark_oak_planks=(66, 43, 20), jungle_planks=(160, 115, 80), pink_petals=(230, 175, 200), iron_bars=(136, 139, 135), glass=(200, 225, 235), sea_lantern=(200, 220, 215), glowstone=(250, 215, 140), redstone_lamp=(200, 130, 80), lodestone=(147, 149, 152), short_grass=(110, 145, 70), tall_grass=(110, 145, 70), short_dry_grass=(180, 160, 105), tall_dry_grass=(180, 160, 105), dead_bush=(107, 79, 41), fern=(90, 130, 60), bricks=(150, 97, 83), deepslate_tiles=(54, 54, 55), polished_deepslate=(72, 72, 73), deepslate_bricks=(70, 70, 71), blackstone=(42, 36, 41), polished_blackstone=(53, 48, 56), mangrove_roots=(75, 60, 40))
LAMP = ("lantern", "glowstone", "lamp", "froglight", "end_rod", "shroomlight", "torch")
def colour(b):
    n = b.split("[")[0].replace("minecraft:", "")
    if n in FIX: return FIX[n]
    if n.endswith("_wood"): n = n[:-5] + "_log"
    if n in FIX: return FIX[n]
    m = re.match(r"(light_blue|light_gray|[a-z]+)_(concrete_powder|concrete|terracotta|wool|carpet|stained_glass_pane|stained_glass|glazed_terracotta|banner|bed|candle)", n)
    if m and m[1] in C:
        c = np.array({"terracotta": T, "wool": WOOL, "carpet": WOOL}.get(m[2], C).get(m[1], C[m[1]]))
        return tuple(int(v) for v in (np.minimum(c * 1.12 + 12, 255) if m[2] == "concrete_powder" else c))
    base = re.sub(r"_(slab|stairs|wall|fence_gate|fence|trapdoor|door|pressure_plate|button)$", "", n)
    for k in (base, base + "s", base + "_block", base + "_planks"):
        if k in FIX: return FIX[k]
    from voxel_render import colour as c
    return c(n) or (150, 150, 150)
def kind(b):
    n = b.split("[")[0]
    if n in ("air", "cave_air", "light", "barrier"): return 0
    if n == "water": return 7
    if any(w in n for w in LAMP): return 11
    if n.endswith("_pane") or n in ("iron_bars", "ladder", "vine", "scaffolding") or "bars" in n or "trapdoor" in n: return 5
    if "glass" in n: return 6
    if "leaves" in n: return 8
    if n.endswith("_slab"): return 1 if "double" in b else 3 if "type=top" in b else 2
    if n.endswith("_stairs"): return 10
    if "carpet" in n or n in ("pink_petals", "leaf_litter", "snow", "wildflowers") or n.endswith("pressure_plate") or n == "rail": return 9
    if n.endswith(("_fence", "_wall", "chain", "_rod", "_sign", "fence_gate")): return 4
    if any(w in n for w in ("short_", "tall_", "fern", "bush", "sapling", "tulip", "poppy", "dandelion", "daisy", "cornflower", "allium", "bluet", "azalea")) and "block" not in n: return 12
    return 1
def shot(out, at, yaw, pitch, fov=70, size=(1600, 900), ortho=0, scale=1.0, sun=(150, 42)):
    m = json.load(open(os.path.join(V, "volume.json"))); exe = os.path.join(V, "render")
    src = os.path.join(HERE, "render.c")
    if not os.path.exists(exe) or os.path.getmtime(exe) < os.path.getmtime(src): subprocess.run(["clang", "-O3", "-ffast-math", "-o", exe, src], check=True, stderr=subprocess.DEVNULL)
    raw, npy = os.path.join(V, "index.raw"), os.path.join(V, "index.npy")
    if not os.path.exists(raw) or os.path.getmtime(raw) < os.path.getmtime(npy): np.load(npy).tofile(raw)
    p = os.path.join(V, f"palette{os.getpid()}.bin"); np.array([(*colour(b), kind(b)) for b in m["palette"]], "uint8").tofile(p)
    t = out + ".ppm"
    subprocess.run([exe, raw, os.path.join(V, "sections.bin"), p, str(m["w"]), str(m["d"]), str(m["palette"].index("grass_block")), str(at[0] - m["x0"]), str(at[1] + 64), str(at[2] - m["z0"]), str(yaw), str(pitch), str(fov), str(size[0]), str(size[1]), str(ortho), str(scale), str(sun[0]), str(sun[1]), t], check=True)
    Image.open(t).save(out); os.remove(t); os.remove(p); print(out)
if __name__ == "__main__":
    a = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter); a.add_argument("out")
    f = lambda n, k, d=None: a.add_argument(n, type=float, nargs=k, default=d)
    f("--at", 3); f("--from", 3); f("--look", 3); f("--map", 4); f("--yaw", None, 0); f("--pitch", None, 10); f("--fov", None, 70); f("--lap", None); f("--eye", None, 1.2); f("--back", None, 0); f("--side", None, 0); f("--sun", 2, (150, 42)); a.add_argument("--size", default="1600x900")
    o = a.parse_args(); size = tuple(int(v) for v in o.size.split("x"))
    if o.map:
        x0, z0, x1, z1 = o.map; s = max((x1 - x0) / size[0], (z1 - z0) / size[1])
        shot(o.out, ((x0 + x1) / 2, 318, (z0 + z1) / 2), 180, 89.99, size=size, ortho=1, scale=s, sun=o.sun)
    else:
        if o.lap is not None:
            S = Site(); L = S.line; x, z = S.on_lap(o.lap - o.back, o.side); q, r = S.on_lap(o.lap - o.back + 25, o.side); y = L["y"][int((o.lap - o.back) * 4) % len(L["y"])] + 1 + 2 * o.eye; y2 = L["y"][int((o.lap - o.back + 25) * 4) % len(L["y"])] + 1 + 2 * o.eye
            at = (float(x), float(y), float(z)); to = (float(q), float(y2), float(r))
        elif o.look: at, to = getattr(o, "from"), o.look
        else: at, to = o.at, None
        if to: d = np.subtract(to, at); o.yaw = math.degrees(math.atan2(-d[0], d[2])); o.pitch = -math.degrees(math.atan2(d[1], math.hypot(d[0], d[2])))
        shot(o.out, at, o.yaw, o.pitch, o.fov, size, sun=o.sun)
