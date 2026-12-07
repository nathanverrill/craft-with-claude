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


def test_growing_follows_its_settings(monkeypatch):
    tall = {(x, y, 0): "stone" for x in range(20) for y in range(40)}
    monkeypatch.setenv("BRIDGE_GROW_PER_LAYER", "0.05")
    assert live.grow_seconds(tall) == 2.0
    monkeypatch.setenv("BRIDGE_GROW_MAX", "1")
    assert live.grow_seconds(tall) == 1.0
    monkeypatch.setenv("BRIDGE_GROW_FROM", "1000")
    assert live.grow_seconds(tall) == 0.0                         # 800 cells is now a small change
    monkeypatch.setenv("BRIDGE_GROW_MAX", "lots")                  # not a number: the default
    monkeypatch.setenv("BRIDGE_GROW_FROM", "")
    assert live.grow_seconds(tall) == 2.0


def test_a_build_shows_a_tenth_at_a_time(monkeypatch):
    todo = live.steps({(0, y, 0): "stone" for y in range(40)} | {(1, 0, 0): "air", (1, 1, 0): "lily_pad"})
    pauses = live.grow_pauses(todo, 5.0)
    assert len(pauses) == 10 and sum(pauses.values()) == 5.0      # ten waits of half a second
    solid = [i for i, step in enumerate(todo) if step[0][0] == "stone"]
    assert max(pauses) == solid[-1]                               # the last wait comes after the top layer
    assert all(i in solid for i in pauses)                        # never after air or plants
    monkeypatch.setenv("BRIDGE_GROW_STEPS", "0")                  # 0: a wait after every layer, as before
    assert len(live.grow_pauses(todo, 5.0)) == 40
    monkeypatch.setenv("BRIDGE_GROW_STEPS", "4")
    assert sorted(live.grow_pauses(todo, 2.0).values()) == [.5] * 4
    assert live.grow_pauses(todo, 0.0) == {}                      # not growing: no waits
    assert len(live.grow_pauses(live.steps({(0, 0, 0): "stone"}), 1.0)) == 1  # fewer layers than steps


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


def test_two_part_and_hanging_blocks_go_by_exact_setblock_supports_first():
    cells = {(0, 65, 0): "oak_door[half=upper,facing=north]", (0, 64, 0): "oak_door[half=lower,facing=north]",
             (1, 64, 0): "red_bed[part=head,facing=east]", (2, 64, 0): "red_bed[part=foot,facing=east]",
             (3, 70, 0): "pointed_dripstone[vertical_direction=down,thickness=tip]",
             (3, 71, 0): "pointed_dripstone[vertical_direction=down,thickness=base]",
             (4, 66, 0): "lantern[hanging=true]", (5, 64, 0): "stone", (6, 64, 0): "oak_stairs[half=bottom]"}
    cmds = live.fragile_commands(cells)
    assert "setblock 5 64 0 stone" not in cmds and not any("stairs" in c for c in cmds)  # sturdy: live
    assert cmds.index("setblock 0 64 0 oak_door[half=lower,facing=north]") < \
        cmds.index("setblock 0 65 0 oak_door[half=upper,facing=north]")
    assert cmds.index("setblock 3 71 0 pointed_dripstone[vertical_direction=down,thickness=base]") < \
        cmds.index("setblock 3 70 0 pointed_dripstone[vertical_direction=down,thickness=tip]")
    assert len(cmds) == 7 and live.fragile("tall_grass[half=upper]") and live.fragile("sunflower")


def test_a_live_build_sends_fragile_blocks_after_the_rest(monkeypatch):
    from bridge import __main__ as bridge

    class Conn:
        placed = None

        def place(self, cells, progress=None, grow=0.0, stages=None):
            Conn.placed = cells
            return 1, set()

    class Rcon:
        sent = []

        def command(self, cmd):
            self.sent.append(cmd)
            return "Changed the block" if cmd.startswith("setblock") else ""

    monkeypatch.setattr(bridge.live.Live, "connect", classmethod(lambda cls: Conn()))
    monkeypatch.setattr(bridge, "push_up", lambda *a: [])
    monkeypatch.setattr(bridge.stats, "log_blocks", lambda *a, **k: None)
    monkeypatch.setattr(bridge.stats, "log_event", lambda *a, **k: None)
    monkeypatch.setattr(bridge, "mark_changed", lambda: None)
    rcon = Rcon()
    sent, problems = bridge.send(rcon, ["fill 0 63 0 2 63 0 stone",
                                        "setblock 0 64 0 oak_door[half=lower]",
                                        "setblock 0 65 0 oak_door[half=upper]"], 0)
    assert Conn.placed == {(x, 63, 0): "stone" for x in range(3)} and not problems
    assert rcon.sent == ["setblock 0 64 0 oak_door[half=lower]", "setblock 0 65 0 oak_door[half=upper]"]
