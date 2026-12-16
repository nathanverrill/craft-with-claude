from bridge import beacons


def test_clearing_takes_only_the_beacons_own_blocks():
    cmds = beacons.clearing((10, 70, -5))
    assert cmds[0] == "fill 10 70 -5 10 70 -5 air replace beacon"
    assert "fill 10 71 -5 10 71 -5 air replace yellow_stained_glass" in cmds
    assert cmds[-1] == "fill 9 69 -6 11 69 -4 air replace iron_block"
    assert all(" replace " in c for c in cmds)  # never a plain fill: nothing else is touched


def test_find_on_a_missing_folder_is_empty(tmp_path):
    assert beacons.find(tmp_path, 0, 0, 100, 100) == []
