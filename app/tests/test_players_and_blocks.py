from bridge.placing import stands_in
from bridge.where import online_players


class FakeRcon:
    def __init__(self, reply):
        self.reply = reply

    def command(self, c):
        return self.reply


def test_online_players_reads_the_list_reply():
    assert online_players(FakeRcon("There are 2 of a max of 20 players online: Steve, .Alex")) == ["Steve", ".Alex"]
    assert online_players(FakeRcon("There are 0 of a max of 20 players online: ")) == []


def test_soft_blocks_match_whole_names_not_parts_of_names():
    for soft in ("air", "water", "red_tulip", "wall_torch", "powered_rail", "white_carpet",
                 "stone_pressure_plate", "cave_vines", "pink_petals", "minecraft:snow[layers=1]"):
        assert stands_in(soft), soft
    for solid in ("oak_stairs", "snow_block", "flower_pot", "flowering_azalea_leaves", "stone_bricks"):
        assert not stands_in(solid), solid
