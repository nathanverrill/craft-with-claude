from bridge import saved

FILES = {  # name -> (size, mtime)
    "bob_the_drag_queen_pass2": ((41, 92, 27), 2),
    "bob_the_drag_queen_pass1": ((41, 92, 27), 1),
    "bob_the_drag_queen_fix": ((41, 92, 27), 5),
    "bottas_god_p1_0": ((101, 90, 70), 1),
    "bottas_god_p2_2": ((101, 56, 70), 2),  # taller or shorter passes still belong
    "valtteri_bottas_in_drag_pass1": ((51, 133, 27), 1),
    "fallingwater": ((80, 60, 90), 9),
    "fallingwater_house_pass_1": ((29, 32, 29), 1),
    "fallingwater_panes": ((29, 32, 29), 2),
    "rupaul_statue_plinth_and_massing": ((31, 56, 21), 1),
    "rupaul_statue_face_by_raven": ((31, 56, 21), 2),
    "rupaul_old_statue_cleared": ((31, 56, 21), 0),
    "rupaul_statue_x3": ((93, 168, 63), 3),
    "pot_of_gold": ((13, 13, 17), 1),
    "gold_keeper_s_cottage_p1_base_frame": ((40, 40, 36), 1),
    "rainbow_arch": ((11, 33, 4), 1),
    "rainbow_soft_edges_and_clouds": ((33, 50, 14), 2),
}
GROUPS = saved.groups(FILES)


def pick(request):
    g = saved.find(request, GROUPS)
    return g and g["files"]


def test_passes_are_one_build_in_the_order_made():
    assert pick("Put Bob the Drag Queen there.") == [
        "bob_the_drag_queen_pass1", "bob_the_drag_queen_pass2", "bob_the_drag_queen_fix"]
    assert pick("Put the Bottas god statue there.") == ["bottas_god_p1_0", "bottas_god_p2_2"]


def test_clears_are_left_out():
    assert all("cleared" not in n for g in GROUPS for n in g["files"])
    assert pick("Put the RuPaul statue there.") == [
        "rupaul_statue_plinth_and_massing", "rupaul_statue_face_by_raven"]


def test_closest_name_wins():
    assert pick("Put Fallingwater there.") == ["fallingwater"]
    assert pick("Put the small Fallingwater house there.") == ["fallingwater_house_pass_1", "fallingwater_panes"]
    assert pick("Put Valtteri Bottas in drag there.") == ["valtteri_bottas_in_drag_pass1"]
    assert pick("Put the pot of gold there.") == ["pot_of_gold"]
    assert pick("Put the gold keeper's cottage there.") == ["gold_keeper_s_cottage_p1_base_frame"]
    assert pick("Put the rainbow there.") == ["rainbow_arch"]


def test_giant_means_the_x3_copy():
    assert pick("Put the giant RuPaul statue there.") == ["rupaul_statue_x3"]


def test_nothing_matches():
    assert pick("Put the Eiffel Tower there.") is None


def test_put_takes_where_options_and_several_files():
    """`bridge put` must keep --look, --at and --distance (the fast path and the models use them)."""
    import subprocess
    import sys
    from pathlib import Path
    out = subprocess.run([sys.executable, "-m", "bridge", "put", "--help"], capture_output=True, text=True,
                         cwd=Path(__file__).resolve().parents[1]).stdout
    for opt in ("--look", "--at", "--distance", "file [file ...]"):
        assert opt in out
