"""The circuit checks that replaced repeated critic complaints (docs/review-loop-plan.md step 2): each
detector finds its fault in a small made-up world and passes a clean one, and the judge turns the
figures into the right pass, fail or not-run line."""
from types import SimpleNamespace

from generators.circuit.checks import judge_figures
from generators.circuit.review_figures import find_steps, lane_top, ripple_share, sea_stubs

TUFF = "chiseled_tuff"


class FakeWorld:
    def __init__(self, blocks=None, default="air"):
        self.blocks, self.default = blocks or {}, default

    def block(self, x, y, z):
        return self.blocks.get((x, y, z), self.default)


class Sea(FakeWorld):
    def block(self, x, y, z):
        return self.blocks.get((x, y, z), "water" if y <= -16 else "air")


def lane_column(w, x, z, top=None, standing=None):
    w.blocks[(x, -10, z)] = TUFF
    w.blocks[(x, -9, z)] = "smooth_basalt"
    if top:
        w.blocks[(x, -8, z)] = top
    if standing:
        w.blocks[(x, -7 if top else -8, z)] = standing


def test_lane_top_reads_the_lane_by_its_marker():
    w = FakeWorld()
    lane_column(w, 0, 0)
    lane_column(w, 1, 0, top="polished_blackstone_slab")
    lane_column(w, 2, 0, standing="smooth_stone")
    w.blocks[(3, -9, 0)] = "stone"                              # no marker: not lane
    assert lane_top(w, 0, 0, -9, TUFF) == (-8.0, "smooth_basalt", None)
    assert lane_top(w, 1, 0, -9, TUFF)[0] == -7.5
    assert lane_top(w, 2, 0, -9, TUFF)[2] == "smooth_stone"     # a wall standing on the lane
    assert lane_top(w, 3, 0, -9, TUFF) is None


def test_steps_are_whole_blocks_between_lane_columns():
    tops = {(0, 0): (5, -8.0, "smooth_basalt", None), (1, 0): (5, -7.5, "slab", None),
            (2, 0): (5, -6.5, "slab", None), (0, 1): (5, -8.0, "smooth_basalt", None)}
    steps = find_steps(tops)
    assert len(steps) == 1                      # half a block is a ramp; a whole one is a step
    assert steps[0]["low"][0] == 1 and steps[0]["high"][0] == 2 and steps[0]["rise_blocks"] == 1.0


def test_ripples_find_contour_rings_not_a_flat_or_pitched_roof():
    flat = {(x, z): 10 for x in range(20) for z in range(20)}
    pitched = {(x, z): 10 + min(x, 19 - x) for x in range(20) for z in range(20)}
    rings = {(x, z): 10 + ((x // 2 + z // 3) % 2) for x in range(20) for z in range(20)}
    assert ripple_share(flat) == 0
    assert ripple_share(pitched) < 0.15          # only the ridge
    assert ripple_share(rings) > 0.5


def test_sea_stubs_skip_the_shore():
    f = SimpleNamespace(sea_y=-16)
    w = Sea()
    w.blocks[(5, -16, 5)] = "stone"                                   # a stub in open water
    for x in range(10, 13):
        w.blocks[(x, -16, 0)] = "stone"                               # rock joined to a quay
    w.blocks[(13, -16, 0)] = "stone_bricks"
    w.blocks[(15, -16, 15)] = "stone"                                 # a pile under a deck
    for x in range(14, 17):
        w.blocks[(x, -14, 15)] = "smooth_stone"
    for y in (-15, -14):
        w.blocks[(15, y, 15)] = "smooth_stone"
    stubs = sea_stubs(w, f, (0, 0, 20, 20), {"stone"})
    assert [s["at"] for s in stubs] == [[5, -16, 5]]


def figures(**over):
    fig = {"floating": {"groups": 0, "blocks": 0},
           "pit_lane_steps": {"steps": 0, "lane_columns": 100},
           "fast_lane": {"cells_in_band": 0, "blocks": {}},
           "footbridges": {"bridges": [{"found": True, "s": 10.0, "clear_blocks": 11,
                                        "stairs": {"left": {"stair_blocks": 12, "top_below_deck": 0, "foot_over_ground": 1},
                                                   "right": {"stair_blocks": 12, "top_below_deck": 0, "foot_over_ground": 1}}}]},
           "marshal_posts": {"posts": 3, "found": 2, "missing": [], "in_tunnel_not_checked": ["MP9"]},
           "flat_roofs": {"roofs": [{"name": "Casino", "ripple": 0.017}]},
           "sea_stubs": {"count": 0, "columns": 0}}
    fig.update(over)
    return fig


def test_judge_passes_a_clean_circuit():
    assert all(ok for ok, _ in judge_figures(figures(), {}).values())


def test_judge_fails_each_fault():
    bridge = figures()["footbridges"]["bridges"][0]
    low = {**bridge, "clear_blocks": 4}
    one_side = {**bridge, "stairs": {**bridge["stairs"], "left": {"stair_blocks": 0}}}
    cases = {"floating": {"floating": {"groups": 2, "blocks": 9}},
             "pit_steps": {"pit_lane_steps": {"steps": 1, "lane_columns": 100}},
             "fast_lane": {"fast_lane": {"cells_in_band": 7, "blocks": {"black_concrete": 7}}},
             "marshal_posts": {"marshal_posts": {"posts": 3, "found": 1, "missing": ["MP10"], "in_tunnel_not_checked": ["MP9"]}},
             "flat_roofs": {"flat_roofs": {"roofs": [{"name": "Casino", "ripple": 0.14}]}},
             "sea_stubs": {"sea_stubs": {"count": 3, "columns": 9}}}
    for name, over in cases.items():
        got = judge_figures(figures(**over), {})
        assert got[name][0] is False, name
        assert all(ok for k, (ok, _) in got.items() if k != name), name
    for b in (low, one_side):
        assert judge_figures(figures(footbridges={"bridges": [b]}), {})["footbridges"][0] is False


def test_a_check_not_run_is_never_a_pass():
    fig = figures()
    del fig["floating"]
    assert judge_figures(fig, {})["floating"][0] is None
    # a lane that was never found is not a lane without steps
    assert judge_figures(figures(pit_lane_steps={"steps": 0, "lane_columns": 0}), {})["pit_steps"][0] is False
