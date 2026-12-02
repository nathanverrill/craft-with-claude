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


class Server:
    """Answers the few commands push_up sends, for one player."""

    def __init__(self, pos):
        self.pos, self.sent = pos, []

    def command(self, cmd):
        self.sent.append(cmd)
        if cmd == "list":
            return "There are 1 of a max of 20 players online: Steve"
        if cmd.endswith(" Pos"):
            return "Steve has the following entity data: [{}d, {}d, {}d]".format(*self.pos)
        if cmd.endswith(" Rotation"):
            return "Steve has the following entity data: [90.0f, 10.0f]"
        return ""


def test_a_player_inside_new_blocks_is_lifted_on_top_of_them():
    from bridge.__main__ import push_up
    cells = {(0, y, 0): "stone" for y in range(64, 70)} | {(1, 64, 0): "stone"}
    s = Server((0.5, 64.0, 0.5))
    assert push_up(s, ["fill 0 64 0 1 69 0 stone"], cells) == ["Steve"]
    assert s.sent[-1] == "tp Steve 0.500 70 0.500"


def test_players_beside_the_build_or_in_soft_blocks_stay_put():
    from bridge.__main__ import push_up
    cells = {(0, 64, 0): "stone", (2, 64, 0): "short_grass", (2, 65, 0): "water"}
    for pos in ((5.5, 64.0, 0.5), (2.5, 64.0, 0.5), (0.5, 70.0, 0.5)):
        s = Server(pos)
        assert push_up(s, ["fill 0 64 0 2 65 0 stone"], cells) == [], pos
