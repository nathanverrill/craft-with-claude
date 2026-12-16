"""`go` stands the player outside a build, on its front, with room to stand."""
from bridge.commands import front_of, standing_room


def test_the_spot_is_outside_the_box_even_when_the_origin_is_inside_it():
    narwhal = {"origin": [220, 63, 300], "facing": "north", "lo": [183, 57, 291], "hi": [248, 86, 317]}
    assert front_of(narwhal) == (220, 63, 321)  # south of the box, looking north at it
    car = {"origin": [610, 96, 1368], "facing": "south", "lo": [568, 96, 1368], "hi": [652, 136, 1589]}
    assert front_of(car) == (610, 96, 1364)
    east = {"origin": [0, 64, 5], "facing": "east", "lo": [-3, 60, 0], "hi": [20, 70, 10]}
    assert front_of(east) == (-7, 64, 5)
    assert front_of({"lo": [0, 0, 0], "hi": [1, 1, 1]}) is None


def test_a_player_lands_where_two_cells_are_clear():
    class Ground:  # solid up to y 66, water at 67, air above
        def command(self, cmd):
            y = int(cmd.split()[4])
            if cmd.endswith("minecraft:water"):
                return "Test passed" if y == 67 else "Test failed"
            return "Test passed" if y >= 67 else "Test failed"
    assert standing_room(Ground(), 0, 63, 0) == 68


def test_placement_at_works_with_nobody_online(monkeypatch):
    import argparse
    from bridge import where
    from bridge.rcon import RconError

    def nobody(*a, **k):
        raise RconError("Can't tell who 'me' is (0 players online).")
    monkeypatch.setattr(where, "resolve_player", nobody)
    args = argparse.Namespace(player=None, on=None, at=[10, 70, -5], facing="north", look=False, distance=10)
    player, pos, origin, facing, forward, words = where.placement(None, args)
    assert (player, origin, facing) == ("", (10, 70, -5), "north")
    args.at = None
    import pytest
    with pytest.raises(RconError):
        where.placement(None, args)  # --distance still needs the player
