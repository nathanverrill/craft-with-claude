"""The surface every part draws on: a surveyed site and its passes."""

from bridge.geometry import cell_commands, local_to_world

LEAF = "[persistent=true]"
# blocks that do not hold water back
SOFT = {"air", "lily_pad", "sugar_cane", "short_grass", "tall_grass", "fern", "pink_petals",
        "blue_orchid", "allium", "cornflower", "azure_bluet", "pink_tulip", "lily_of_the_valley",
        "oxeye_daisy", "lilac", "peony", "bamboo", "azalea", "flowering_azalea", "seagrass",
        "warped_fence", "oak_fence", "dark_oak_fence"}
WET = {"water", "seagrass"}
# the status beacon and its glass: never built over
BEACON = {"iron_block", "yellow_stained_glass", "white_stained_glass", "glass", "beacon",
          "green_stained_glass", "red_stained_glass"}


class Canvas:
    """Cells per pass, in local (right, forward) columns with world y.

    canvas.ground[c] and canvas.top[c] are the surveyed ground and the top of
    whatever stands on it (trees) for column c = (r, f).
    """

    def __init__(self, site: dict, passes=(1, 2, 3, 4, 5)):
        self.site = site
        self.origin, self.fwd = site["origin"], tuple(site["forward"])
        self.half, self.W, self.D = site["half"], site["width"], site["depth"]
        self.cols = {(i - self.half, f) for f in range(self.D) for i in range(self.W)}
        self.ground = {c: site["ground"][c[1]][c[0] + self.half] for c in self.cols}
        self.top = {c: site["top"][c[1]][c[0] + self.half] for c in self.cols}
        gb = site.get("ground_block")
        self.ground_block = {c: gb[c[1]][c[0] + self.half] for c in self.cols} if gb else {}
        self.skip = {c for c, b in self.ground_block.items() if b in BEACON}
        self.passes = {n: {} for n in passes}

    def inside(self, c) -> bool:
        return c in self.cols and c not in self.skip

    def edge(self, c) -> int:
        """Cells from column c to the nearest edge of the box (0 on the edge)."""
        r, f = c
        return min(r + self.half, self.W - 1 - (r + self.half), f, self.D - 1 - f)

    def world(self, r, y, f):
        return local_to_world(self.origin, self.fwd, r, y - self.origin[1], f)

    def put(self, n: int, r: int, y: int, f: int, block: str) -> None:
        if self.inside((r, f)):
            self.passes[n][self.world(r, y, f)] = block

    def get(self, r, y, f):
        """The block a later pass left at a cell, or None."""
        p = self.world(r, y, f)
        for n in sorted(self.passes, reverse=True):
            if p in self.passes[n]:
                return self.passes[n][p]
        return None

    def cells(self, n=None) -> dict:
        if n is not None:
            return self.passes[n]
        out = {}
        for k in sorted(self.passes):
            out.update(self.passes[k])
        return out

    def commands(self, n=None) -> list[str]:
        """Commands for one pass, or every pass in order."""
        if n is not None:
            return cell_commands(self.passes[n])
        return [c for k in sorted(self.passes) for c in cell_commands(self.passes[k])]

    def leaks(self) -> list:
        """Water cells with a side or bottom that is neither water nor solid
        (the surveyed ground counts as solid). Empty when every source is held."""
        final = self.cells()
        col = {self.world(r, 0, f)[0::2]: (r, f) for r, f in self.cols}

        def solid(p):
            b = final.get(p)
            if b is not None:
                name = b.split("[")[0]
                return name not in SOFT and name not in WET and not b.endswith(LEAF)
            c = col.get((p[0], p[2]))
            return c is not None and p[1] <= self.ground[c]
        bad = []
        for (x, y, z), b in final.items():
            if b.split("[")[0] not in WET:
                continue
            for q in ((x + 1, y, z), (x - 1, y, z), (x, y, z + 1), (x, y, z - 1), (x, y - 1, z)):
                nb = final.get(q)
                if not (nb and nb.split("[")[0] in WET) and not solid(q):
                    bad.append(((x, y, z), q))
        return bad
