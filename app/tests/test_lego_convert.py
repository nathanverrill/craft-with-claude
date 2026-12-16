

def test_budget_shrinks_until_the_parts_fit():
    from bridge import lego_convert as lc
    cells = {(x, y, z): ("minecraft:stone" if (x + z) % 3 else "minecraft:oak_planks")
             for x in range(24) for y in range(6) for z in range(24)}
    full, _, _ = lc.blocks_to_parts(cells, "brick", False, False)
    k, parts, _, _ = lc.fit_budget(cells, len(full) // 6, "brick", False, False)
    assert k > 1 and len(parts) <= len(full) // 6
    small = lc.shrink({(0, 0, 0): "minecraft:dirt", (0, 1, 0): "minecraft:stone"}, 2)
    assert small == {(0, 0, 0): "minecraft:stone"}  # the highest solid cell shows
