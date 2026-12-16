"""Pass 1, layout: sub-base and track bed along the lap, pads for pits, paddock, stands."""
from zx_common import write
from zx_plan import (TRACK, PIT_LANE, PIT_BLDG, PADDOCK, STANDS, STAND_F, PIT_WALL_F,
                     fill_column)


def build():
    cells = {}
    for (r, f), c in TRACK.items():
        if not c["corridor"]:
            continue
        if c["track"]:
            top, slab = "gray_concrete", "deepslate_tile_slab[type=bottom]"
        else:
            top, slab = "grass_block", "mud_brick_slab[type=bottom]"
        fill_column(cells, r, f, c["ytop"], top)
        if c["slab"]:
            cells[(r, c["ytop"] + 1, f)] = slab
    r1, r2, f1, f2 = PIT_LANE
    for r in range(r1, r2 + 1):
        for f in range(PIT_WALL_F, f2 + 1):
            fill_column(cells, r, f, 68, "gray_concrete")
    r1, r2, f1, f2 = PIT_BLDG
    for r in range(r1, r2 + 1):
        for f in range(f1, f2 + 1):
            fill_column(cells, r, f, 68, "smooth_stone")
    for r1, r2, f1, f2, y in PADDOCK:
        for r in range(r1, r2 + 1):
            for f in range(f1, f2 + 1):
                fill_column(cells, r, f, y, "smooth_sandstone" if f != f1 else "smooth_quartz")
    for r1, r2 in STANDS:
        for r in range(r1, r2 + 1):
            for f in range(STAND_F[0], STAND_F[1] + 1):
                fill_column(cells, r, f, 68, "stone")
    return cells


if __name__ == "__main__":
    write(build(), "p1_layout", "Rwanda F1 track: layout")
