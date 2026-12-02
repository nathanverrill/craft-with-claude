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
