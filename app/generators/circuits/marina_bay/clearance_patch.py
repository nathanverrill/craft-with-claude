"""Marina Bay riding clearance: the one-off cell patches the generators cannot express (rage-marina_bay).

    python3 -m builds.marina_bay.clearance_patch      # run from app/, after clearance_fix.py

- Two piers of the Benjamin Sheares viaduct (way 122067630) stood cut off 3 blocks above Republic
  Boulevard and a path by the pit straight (the track pass cleared the air over the ground there
  after the buildings pass): filled down to the ground, so the pier stands on it.
- A tree trunk of synn0's grows up through the viaduct deck (way 39961204) by the Flyer: the logs
  standing on the deck, within ride height, are taken away.
- Millenia Walk's building passage (OSM tunnel=building_passage, ways 747519713 / 747734200): the
  shopfront trim of the overlapping part kept 4 of air over the passage floor at y 67; the trim
  row at y 72 is taken out over the passage (no light is touched), giving 5.
- A status beacon's iron base was left under the East Coast Parkway deck over the lap (41742..41746
  y 70 z 21024..21026): removed (done once by hand, repeated here).
"""
import subprocess
import sys
import time

PIERS = [(x, z) for x in range(41490, 41496) for z in (21255, 21256)] + \
        [(41606, 21048), (41606, 21049), (41606, 21050), (41607, 21049), (41607, 21050), (41607, 21051),
         (41608, 21050), (41608, 21051), (41608, 21052)]
MILLENIA = [(x, 21225) for x in range(41302, 41322)] + [(x, z) for x in range(41291, 41302) for z in (21222, 21223, 21224)]
TRIM = ("light_gray_concrete", "smooth_stone", "white_concrete", "white_terracotta", "smooth_quartz")
AREAS = [(41289, 21220, 41323, 21227), (41486, 21044, 41612, 21260), (41505, 21455, 41520, 21468), (41738, 21018, 41750, 21032)]


def cmd(c):
    r = subprocess.run([sys.executable, "-m", "bridge", "cmd", c], capture_output=True, text=True)
    return (r.stdout + r.stderr).strip()


def main():
    for a in AREAS:
        cmd("forceload add %d %d %d %d" % a)
    try:
        for x, z in [(41607, 21049), (41492, 21256), (41512, 21461), (41744, 21025)]:
            for _ in range(60):
                if "passed" in cmd(f"execute if loaded {x} 70 {z}").lower():
                    break
                time.sleep(1)
        n = 0
        for x, z in PIERS:
            out = cmd(f"execute if block {x} 71 {z} light_gray_concrete run fill {x} 68 {z} {x} 70 {z} "
                      "light_gray_concrete replace air")
            n += "filled" in out.lower()
        print(f"piers: {n} columns filled down to the ground")
        for b in ("spruce_log", "dark_oak_log"):
            print("trunk:", cmd(f"fill 41509 75 21458 41517 81 21464 air replace {b}"))
        m = 0
        for x, z in MILLENIA:
            for b in TRIM:
                m += "changed" in cmd(f"execute if block {x} 72 {z} {b} run setblock {x} 72 {z} air").lower()
        print(f"Millenia Walk passage: {m} trim blocks taken out at y 72")
        print("beacon iron:", cmd("fill 41740 69 21020 41748 72 21030 air replace iron_block"))
    finally:
        for a in AREAS:
            cmd("forceload remove %d %d %d %d" % a)


if __name__ == "__main__":
    main()
