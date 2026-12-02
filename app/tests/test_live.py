from bridge import live


def test_commands_become_their_final_cells_in_order():
    cells = live.cells_of(["fill 0 0 0 1 0 0 stone", "setblock 1 0 0 air", "fill 0 1 0 0 1 0 water"])
    assert cells == {(0, 0, 0): "stone", (1, 0, 0): "air", (0, 1, 0): "water"}


def test_commands_with_a_mode_or_other_commands_stay_on_rcon():
    assert live.cells_of(["fill 0 0 0 1 1 1 stone hollow"]) is None
    assert live.cells_of(["fill 0 0 0 1 1 1 water replace gravel"]) is None
    assert live.cells_of(["say hi"]) is None


def test_groups_go_solids_air_fluids_then_attached():
    cells = {(0, 0, 0): "lily_pad", (1, 0, 0): "water", (2, 0, 0): "air", (3, 0, 0): "stone",
             (4, 0, 0): "oak_leaves[persistent=true]", (5, 0, 0): "sugar_cane"}
    order = [b for b, _ in live.groups(cells)]
    assert order.index("stone") < order.index("air") < order.index("water") < order.index("lily_pad")
    assert order.index("oak_leaves[persistent=true]") < order.index("air")
    assert order[-1] in ("lily_pad", "sugar_cane")


def test_no_connection_when_switched_off(monkeypatch):
    monkeypatch.setenv("BRIDGE_LIVE", "0")
    assert live.Live.connect() is None


def test_steps_clear_top_down_then_build_bottom_up_then_water_then_plants():
    cells = {(0, 5, 0): "air", (0, 9, 0): "air", (0, 1, 0): "stone", (0, 3, 0): "dirt",
             (1, 2, 0): "water", (1, 4, 0): "lily_pad"}
    order = [(block, positions[0][1]) for step in live.steps(cells) for block, positions in step]
    assert order == [("air", 9), ("air", 5), ("stone", 1), ("dirt", 3), ("water", 2), ("lily_pad", 4)]


def test_growing_takes_a_tenth_of_a_second_a_layer_up_to_six():
    tall = {(x, y, 0): "stone" for x in range(20) for y in range(40)}
    assert live.grow_seconds(tall) == 4.0
    assert live.grow_seconds({(x, y, 0): "stone" for x in range(10) for y in range(100)}) == 6.0
    assert live.grow_seconds({(0, 0, 0): "stone"}) == 0.0          # small changes go in at once
    assert live.grow_seconds(tall, "0") == 0.0 and live.grow_seconds(tall, "2.5") == 2.5


def test_plain_commands_before_a_sweep_can_go_live():
    cmds = ["fill 0 0 0 1 1 1 stone", "setblock 2 2 2 water", "fill 0 3 0 9 9 9 air replace gravel"]
    assert live.plain_prefix(cmds) == 2 and live.plain_prefix(cmds[2:]) == 0
