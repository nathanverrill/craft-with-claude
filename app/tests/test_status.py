import json
import time

import pytest

from bridge.status import BAR, Status, marker_over, site_of, standing_markers


class FakeRcon:
    def __init__(self, bar_exists=True):
        self.sent, self.bar_exists = [], bar_exists
        self.solid = []  # cells (as strings) that are not air

    def command(self, cmd):
        self.sent.append(cmd)
        if cmd.startswith("execute if block"):
            return "Test failed" if cmd.split()[3:6] in self.solid else "Test passed"
        if cmd.startswith("bossbar get"):
            return "Custom bossbar [x] has a value of 0" if self.bar_exists else "No bossbar exists"
        return ""


@pytest.fixture(autouse=True)
def no_wait(monkeypatch):
    monkeypatch.setattr("bridge.status.time.sleep", lambda s: None)


def status_for(rcon, request="Put a giant red thing on the house"):
    return Status(rcon, request, (10, 64, 10))


def names(sent):
    """Every title that was put on a bar."""
    out = []
    for cmd in sent:
        if " name " in cmd or cmd.startswith("bossbar add"):
            out.append(json.loads(cmd[cmd.index("{"):])["text"])
    return out


def test_bar_shows_what_was_asked_and_no_counts():
    rcon = FakeRcon()
    with status_for(rcon) as status:
        status.begin(200)
        for n in range(1, 201):
            status.progress(n)
    shown = names(rcon.sent)
    assert shown[0] == f"Claude: Put a giant red thing on the house #{status.id}"
    assert shown[-1] == f"Claude: Put a giant red thing on the house #{status.id} - done"
    assert not any(ch.isdigit() for text in shown for ch in text.replace(f"#{status.id}", ""))  # no "12/50" noise


def test_marker_goes_up_and_comes_down():
    rcon = FakeRcon()
    with status_for(rcon):
        pass
    sent = rcon.sent
    assert "setblock 9 64 9 iron_block" in sent and "setblock 11 64 11 iron_block" in sent
    assert "setblock 10 65 10 beacon" in sent
    assert "setblock 10 66 10 yellow_stained_glass" in sent
    assert "setblock 10 66 10 green_stained_glass" in sent
    assert "fill 10 65 10 10 65 10 air replace beacon" in sent  # taken down again
    assert "fill 10 66 10 10 66 10 air replace green_stained_glass" in sent
    assert sent[-1].startswith("bossbar remove craft:done_")  # the outcome's own bar
    assert f"bossbar remove {BAR}" in sent


def test_beacon_never_replaces_a_block_that_is_there():
    rcon = FakeRcon()
    rcon.solid = [["10", "64", "10"]]  # the centre of the base is solid ground
    with status_for(rcon):
        pass
    assert not any(c.startswith("setblock 10 64 10") for c in rcon.sent)


def test_beacon_floats_over_the_middle_of_the_build():
    assert marker_over(((100, 70, 50), (120, 75, 60)), top=69) == (110, 70, 55)  # on the surface, in view
    assert marker_over(((100, 70, 50), (120, 90, 60))) == (110, 91, 55)  # on top of a tall build, not in it
    assert marker_over(((100, 20, 50), (120, 40, 60)), top=72) == (110, 73, 55)  # a cave: on the land above
    assert marker_over(((0, 315, 0), (4, 319, 4))) == (2, 317, 2)  # stays inside the world


def test_beacon_is_measured_from_the_highest_block_without_itself():
    rcon = FakeRcon()
    status = status_for(rcon)
    status.cover(((0, 20, 0), (10, 40, 10)), ground=lambda x, z: 68)
    assert status.origin == (5, 69, 5)  # resting on the highest block
    seen = []
    status.cover(((0, 20, 0), (10, 40, 10)), ground=lambda x, z: seen.append(dict(status.placed)) or 68)
    assert seen == [{}] and status.origin == (5, 69, 5)  # taken down before measuring, so it never climbs


def test_beacon_follows_the_build_as_it_grows():
    rcon = FakeRcon()
    status = status_for(rcon)
    status.cover(((0, 64, 0), (10, 70, 10)))
    assert status.origin == (5, 71, 5) and "setblock 5 72 5 beacon" in rcon.sent
    status.cover(((0, 64, 0), (10, 80, 30)))  # a later pass builds further and taller
    assert status.origin == (5, 81, 15)
    assert "fill 5 72 5 5 72 5 air replace beacon" in rcon.sent
    assert "setblock 5 82 15 beacon" in rcon.sent


def test_site_of_reads_every_fill_and_setblock():
    cmds = ["fill 5 64 5 9 70 8 stone", "setblock 2 80 12 glass", "say hi"]
    assert site_of(cmds) == ((2, 64, 5), (9, 80, 12))
    assert site_of(["say hi"]) is None


def test_failure_shows_red():
    rcon = FakeRcon()
    with pytest.raises(RuntimeError), status_for(rcon):
        raise RuntimeError
    assert "setblock 10 66 10 red_stained_glass" in rcon.sent
    assert not any("green_stained_glass" in c for c in rcon.sent)


def test_each_agent_gets_a_bar_that_says_what_it_does():
    rcon = FakeRcon()
    status = status_for(rcon)
    status.agent("scar", "shaping the gorge")
    status.agent("grian", "building the house")
    status.agent("scar", "planting trees")
    assert names(rcon.sent) == ["scar: shaping the gorge", "grian: building the house",
                                "scar: planting trees"]
    status.agent_done("scar")
    assert "bossbar remove craft:agent_scar" in rcon.sent
    status.finish()
    assert "bossbar remove craft:agent_grian" in rcon.sent


def test_any_agent_name_gets_a_bar_it_can_hold():
    rcon = FakeRcon()
    status = status_for(rcon)
    status.agent("synn0-deep", "carving")
    status.agent("x; stop", "bad")
    assert "bossbar add craft:agent_synn0_deep {\"text\": \"synn0_deep: carving\"}" in rcon.sent
    assert any(c.startswith("bossbar add craft:agent_x_stop ") for c in rcon.sent)
    status.agent_done("synn0-deep")
    assert "bossbar remove craft:agent_synn0_deep" in rcon.sent


def test_quotes_in_the_request_cannot_break_the_command():
    rcon = FakeRcon()
    status_for(rcon, 'say "hi" {\\} now').start()
    assert names(rcon.sent)[0].startswith('Claude: say "hi" {\\} now #')


def test_attach_resumes_a_saved_request_and_ignores_a_stale_one(tmp_path):
    path = tmp_path / "status.json"
    saved = status_for(FakeRcon())
    saved.agent("scar", "shaping")
    saved.save(path)
    again = Status.attach(FakeRcon(), path)
    assert again.request == saved.request and again.agents == {"scar": "shaping"}
    assert not again.own
    assert Status.attach(FakeRcon(bar_exists=False), path) is None
    assert not path.exists()


def test_finish_says_so_in_chat_with_a_sound():
    rcon = FakeRcon()
    with status_for(rcon, "Build a hut"):
        pass
    chat = [json.loads(c[len("tellraw @a "):]) for c in rcon.sent if c.startswith("tellraw")]
    assert chat == [{"text": "Claude: Build a hut - done", "color": "green"}]
    assert any("playsound minecraft:block.note_block.chime" in c for c in rcon.sent)


def test_failure_says_why_in_chat():
    rcon = FakeRcon()
    status = status_for(rcon, "Build a hut")
    status.finish(failed=True, note="Unknown block type 'stoone'")
    chat = [json.loads(c[len("tellraw @a "):]) for c in rcon.sent if c.startswith("tellraw")]
    assert chat == [{"text": "! Claude: Build a hut - failed: Unknown block type 'stoone'",
                     "color": "red"}]
    tags = [c for c in rcon.sent if "summon armor_stand" in c]
    assert any('"text": "!"' in c for c in tags)  # a red "!" floating over the beacon
    assert any("stoone" in c for c in tags)  # with the reason under it


def test_standing_beacons_are_known_so_an_undo_never_keeps_one(tmp_path):
    state, linger = tmp_path / "shared.json", tmp_path / "markers.json"
    status = status_for(FakeRcon())
    status.start()
    status.save(state)
    linger.write_text(json.dumps({
        "1": {"cells": [[1, 2, 3]], "until": time.time() + 5},
        "2": {"cells": [[7, 8, 9]], "until": time.time() - 5}}))  # already taken down
    cells = standing_markers(tmp_path, linger)
    assert (10, 65, 10) in cells and (1, 2, 3) in cells and (7, 8, 9) not in cells


def test_a_heard_prompt_can_be_renamed_and_dismissed_without_a_word():
    rcon = FakeRcon()
    status = status_for(rcon, "make a big statue thing")
    status.start()
    status.agent("claude", "thinking")
    status.rename("Floating statue")
    assert names(rcon.sent)[-1] == f"Claude: Floating statue #{status.id}"
    status.dismiss()
    assert f"bossbar remove {BAR}" in rcon.sent and "bossbar remove craft:agent_claude" in rcon.sent
    assert "fill 10 65 10 10 65 10 air replace beacon" in rcon.sent
    assert not any(c.startswith(("tellraw", "execute as")) for c in rcon.sent)


def test_the_claude_bar_keeps_moving():
    from bridge.status import VERBS, tick_text
    shown = [tick_text("thinking", n) for n in range(7)]
    assert shown[:4] == [VERBS[0] + ".", VERBS[0] + "..", VERBS[0] + "...", VERBS[1] + "."]
    assert len(set(shown)) == 7  # never the same twice in a row of ticks
    assert tick_text("designing the arch", 4) == "designing the arch.."


def test_claude_s_step_rides_on_the_request_bar():
    from bridge.status import BAR, PREFIX, main_title, overall
    rcon = FakeRcon()
    status = status_for(rcon, "make the McLaren much bigger")
    status.start()
    status.agent("claude", "rage rebuilding the car body", minutes=30)
    assert not any("agent_claude" in c for c in rcon.sent)  # no bar of its own
    assert names(rcon.sent)[-1] == f"{PREFIX}make the McLaren much bigger | rage rebuilding the #{status.id}"
    status.agent("rage", "laying the floor")
    assert any(c.startswith("bossbar add craft:agent_rage ") for c in rcon.sent)
    long = main_title("word " * 40, "ab12", "laying the floor")
    assert long.endswith("... | laying the floor #ab12")  # the step and id always show; the request is cut
    assert overall({"claude": [0, 600], "rage": [0, 100]}, 300) == 50  # Claude's estimate leads
    assert overall({"rage": [0, 100], "scar": [0, 400]}, 50) == 50
    assert overall({}, 50) is None


def test_a_bar_with_an_estimate_counts_down():
    from bridge.status import eta_text
    assert eta_text("sculpting", [0, 600], 120) == ("sculpting (8 min)", 20)
    assert eta_text("sculpting", [0, 600], 560)[0] == "sculpting (1 min)"
    assert eta_text("sculpting", [0, 600], 700) == ("sculpting (late)", 100)


def test_only_game_requests_are_shown_in_the_game():
    from bridge.request import is_game_request
    for prompt in ("build a small stone tower in front of me", "make it taller", "take me to the castle",
                   "put the Water Lilies painting in front of me", "make it night", "undo that"):
        assert is_game_request(prompt), prompt
    for prompt in ("make logical commits", "merge and push, then do the watch builds grow feature",
                   "update the README", "write a report on the last week", "what effort is used?",
                   "delete lego and library here an don github", "main has the bridge fix?",
                   "not yet. why is there a beacon on the mclaren still?", "status of this?"):
        assert not is_game_request(prompt), prompt
    for prompt in ("send spicy to the mclaren car", "can you make it night?", "build a bridge over the river",
                   "fix the roof of the castle"):
        assert is_game_request(prompt), prompt


def test_everything_said_on_the_phone_is_for_the_game(monkeypatch):
    from bridge.request import is_game_request
    monkeypatch.setenv("CRAFT_REPLY_ID", "7")
    assert is_game_request("why is the tower so short?")


def test_the_main_bar_names_the_request_with_no_numbers():
    from bridge.status import PREFIX, Status

    class Quiet:
        def command(self, cmd):
            return ""
    s = Status(Quiet(), "Lily pond", (0, 64, 0))
    assert s.title() == f"{PREFIX}Lily pond #{s.id}"


def test_phoebeing_is_one_of_the_words():
    from bridge.status import VERBS
    assert "Phoebeing" in VERBS


def test_a_new_request_takes_the_title_while_earlier_agents_keep_working():
    rcon = FakeRcon()
    status = status_for(rcon, "Bob statue")
    status.agent("pearl_bob", "sculpting")
    status.take_over("George statue")
    status.agent("pearl_george", "sculpting")
    assert status.request == "George statue"
    status.agent_done("pearl_george")  # George is done, Bob is still going
    assert status.request == "Bob statue"


def test_the_title_stays_while_its_own_agent_works():
    rcon = FakeRcon()
    status = status_for(rcon, "Bob statue")
    status.agent("pearl_bob", "sculpting")
    status.take_over("George statue")
    status.agent("pearl_george", "sculpting")
    status.agent_done("pearl_bob")  # Bob is done; the bar still names George
    assert status.request == "George statue"


def test_closing_a_request_names_one_still_under_way():
    rcon = FakeRcon()
    status = status_for(rcon, "Bob statue")
    status.agent("pearl_bob", "sculpting")
    status.take_over("make it night")
    status.settle(closing=True)
    assert status.request == "Bob statue"


def test_owners_survive_save_and_attach(tmp_path):
    path = tmp_path / "status.json"
    status = status_for(FakeRcon(), "Bob statue")
    status.agent("pearl_bob", "sculpting")
    status.take_over("George statue")
    status.save(path)
    again = Status.attach(FakeRcon(), path)
    assert again.owners["pearl_bob"] == "Bob statue"


def test_a_turn_that_changed_nothing_counts_as_failed(tmp_path, monkeypatch):
    from bridge import request as main, stats
    log = tmp_path / "events.jsonl"
    monkeypatch.setattr(stats, "EVENTS", log)
    log.write_text("\n".join(json.dumps(e) for e in [
        {"ts": "2026-12-03T10:00:01Z", "kind": "cmd", "command": "tps"},
        {"ts": "2026-12-03T10:00:02Z", "kind": "cmd", "command": "data get entity steve Pos"},
    ]) + "\n")
    t0 = 1796292000.0  # 2026-12-03T10:00:00Z
    assert not main.changed_in_game_since(t0)
    with log.open("a") as fh:
        fh.write(json.dumps({"ts": "2026-12-03T10:00:05Z", "kind": "cmd", "command": "give steve apple"}) + "\n")
    assert main.changed_in_game_since(t0)


def test_the_status_bar_keeps_the_servers_own_logging_on():
    rcon = FakeRcon()
    status_for(rcon).start(place_marker=False)
    assert "gamerule send_command_feedback false" in rcon.sent  # no command lines in chat
    assert "gamerule log_admin_commands true" in rcon.sent  # but the server log keeps them
    assert "gamerule log_admin_commands false" not in rcon.sent


def test_the_request_id_is_kept_across_commands_and_reaches_the_logs(tmp_path, monkeypatch):
    from bridge import stats, status as status_module
    monkeypatch.setattr(status_module, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(stats, "LOGS", tmp_path)
    monkeypatch.setattr(stats, "EVENTS", tmp_path / "events.jsonl")
    monkeypatch.setattr(stats, "BLOCKS", tmp_path / "blocks.jsonl")
    first = status_for(FakeRcon())
    first.save()
    again = Status.attach(FakeRcon())  # the next command of the request
    assert again.id == first.id
    stats.log_event("cmd", command="x")
    stats.log_blocks(["setblock 1 2 3 stone"], "x", "rcon")
    for name in ("events.jsonl", "blocks.jsonl"):
        assert json.loads((tmp_path / name).read_text().splitlines()[-1])["req"] == first.id


def test_builds_under_way_at_once_keep_their_own_boxes():
    rcon = FakeRcon()
    status = status_for(rcon)
    status.cover(((0, 64, 0), (10, 70, 10)), "a cherry tree")
    status.cover(((200, 64, 200), (210, 70, 210)), "a spaceship")  # another build, far away
    assert status.origin == (205, 71, 205)  # the beacon goes to the build now growing
    status.cover(((0, 64, 0), (12, 72, 12)), "a cherry tree")
    assert status.origin == (6, 73, 6)  # not halfway between the two
    assert set(status.sites) == {"a cherry tree", "a spaceship"}


def test_blocks_go_in_while_the_shared_request_is_unlocked(tmp_path, monkeypatch):
    import fcntl
    from bridge import placing as bridge
    monkeypatch.chdir(tmp_path)

    class Request:
        request, entries, failed, saved, covered, blocks = "a hut", {}, False, 0, None, 0

        def save(self):
            Request.saved += 1

        def cover(self, site, key=None, ground=None):
            Request.covered = key

    monkeypatch.setattr(bridge.Status, "attach", classmethod(lambda cls, rcon: Request()))
    monkeypatch.setattr(bridge.live, "ground", lambda: None)
    free = []

    def send(*a, **k):  # another builder could take the lock now
        with open("out/status.lock", "w") as fh:
            fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)
            free.append(True)
        return 1, {"refused"}

    monkeypatch.setattr(bridge, "send", send)
    bridge.run_with_status(None, "hut", ["setblock 0 64 0 stone"], 0, (0, 64, 0), say="a hut")
    assert free == [True] and Request.saved == 2 and Request.covered == "a hut"


def test_the_beacon_can_be_raised_off_the_surface(monkeypatch):
    monkeypatch.setenv("BRIDGE_BEACON_LIFT", "10")
    assert marker_over(((100, 70, 50), (120, 75, 60)), top=69) == (110, 80, 55)


def test_a_spot_ahead_of_a_flying_player_drops_to_the_ground():
    from bridge.where import on_the_ground
    assert on_the_ground((5, 202, 7), lambda x, z: 63) == (5, 64, 7)
    assert on_the_ground((5, 64, 7), lambda x, z: 63) == (5, 64, 7)   # already on the ground
    assert on_the_ground((5, 60, 7), lambda x, z: 63) == (5, 60, 7)   # in a cave: left where it is
