"""One status per Claude Code run, the sidebar, the asker's action bar and finish,
the phone page's steps and particles at the site (bridge/status.py)."""

import json
import subprocess
import sys
from types import SimpleNamespace

from bridge import request, stats, status as st, web
from bridge.status import Status


class FakeRcon:
    def __init__(self):
        self.sent = []

    def command(self, cmd):
        self.sent.append(cmd)
        if cmd.startswith("execute if block"):
            return "Test passed"
        if cmd.startswith("bossbar get"):
            return "Custom bossbar [x] has a value of 0"
        if cmd == "list":
            return "There are 1 of a max of 20 players online: steve"
        return ""


def runs_in(tmp_path, monkeypatch):
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(st, "RUNS", tmp_path / "runs")
    monkeypatch.setattr(st.time, "sleep", lambda s: None)
    monkeypatch.setattr(stats, "EVENTS", tmp_path / "events.jsonl")
    monkeypatch.setattr(stats, "BLOCKS", tmp_path / "blocks.jsonl")


def opened(rcon, key, request="a stone tower", site=True):
    status = Status(rcon, request, (10, 64, 10), own=False, key=key)
    status.start()
    if site:
        status.site, status.located = ((0, 64, 0), (4, 70, 4)), True
    status.save()
    return status


def test_a_run_is_its_nearest_claude_process():
    table = {50: (40, "python3"), 40: (30, "/bin/zsh"), 30: (20, "/usr/local/bin/claude"),
             20: (10, "claude"), 10: (1, "login")}
    assert st.claude_above(50, table) == 30
    assert st.claude_above(10, table) is None
    assert st.claude_above(99, table) is None


def test_the_run_id_can_be_set_and_falls_back_to_one_shared_run(monkeypatch):
    monkeypatch.setenv("CRAFT_RUN_ID", "Phone 12; op me")
    assert st.run_key() == "phone_12_op_me"  # only what a bar's id can hold
    monkeypatch.delenv("CRAFT_RUN_ID")
    monkeypatch.setattr(st, "owner", lambda: 4242)
    assert st.run_key() == "pid4242"
    monkeypatch.setattr(st, "owner", lambda: None)
    assert st.run_key() == st.SHARED


def test_each_run_has_its_own_bars_and_file(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    rcon = FakeRcon()
    opened(rcon, "pid1", "a stone tower")
    opened(rcon, "phone7", "a sailboat")
    assert "bossbar add craft:pid1_build " in " ".join(rcon.sent)
    assert "bossbar add craft:phone7_build " in " ".join(rcon.sent)
    monkeypatch.setenv("CRAFT_RUN_ID", "phone7")
    assert Status.attach(rcon).request == "a sailboat"
    monkeypatch.setenv("CRAFT_RUN_ID", "pid1")
    assert Status.attach(rcon).request == "a stone tower"


def test_a_turn_ending_closes_only_its_own_runs_status(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    rcon = FakeRcon()
    opened(rcon, "pid1", "a stone tower")
    opened(rcon, "phone7", "a sailboat")
    rcon.sent.clear()
    monkeypatch.setenv("CRAFT_RUN_ID", "pid1")
    request.cmd_status(rcon, SimpleNamespace(step="end", text=[], doing=None, eta=None))
    assert not (tmp_path / "runs" / "pid1.json").exists()
    assert (tmp_path / "runs" / "phone7.json").exists()
    assert "bossbar remove craft:pid1_build" in rcon.sent
    assert not any("phone7" in c for c in rcon.sent)
    assert not any("objectives remove" in c for c in rcon.sent)  # the sailboat is still listed


def test_a_run_whose_claude_has_gone_is_taken_down(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    rcon = FakeRcon()
    gone = subprocess.Popen([sys.executable, "-c", "pass"])
    gone.wait()
    monkeypatch.setattr(st, "owner", lambda: gone.pid)
    old = opened(rcon, "pid9", "a lost boat")
    monkeypatch.setattr(st, "owner", lambda: None)
    opened(rcon, "pid1", "a stone tower")
    rcon.sent.clear()
    assert st.prune(rcon) == ["pid9"]
    assert not (tmp_path / "runs" / "pid9.json").exists() and (tmp_path / "runs" / "pid1.json").exists()
    assert "bossbar remove craft:pid9_build" in rcon.sent
    assert any(c.startswith("fill 10 65 10 10 65 10 air replace beacon") for c in rcon.sent)


def test_the_screen_holds_the_request_and_short_steps(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    rcon = FakeRcon()
    asked = ("build a tall stone lighthouse on the cliff with a spiral stair, a lantern room "
             "and a little keeper's cottage beside it")
    status = opened(rcon, "pid1", asked)
    assert status.request == asked  # all of it is kept
    title = status.title()
    assert title.startswith(st.PREFIX + "build a tall stone") and title.endswith("...")
    assert len(title) <= len(st.PREFIX) + st.BAR_CHARS
    status.agent("scar", "shaping the hill under the lighthouse and the cliff edge")
    named = [c for c in rcon.sent if c.startswith("bossbar set craft:pid1_agent_scar name")
             or c.startswith("bossbar add craft:pid1_agent_scar ")]
    assert named and json.loads(named[-1].split(" ", 3)[3])["text"] == "» scar: shaping the hill"
    assert status.steps[-1] == "scar: shaping the hill under the lighthouse and the cliff edge"  # phone card
    assert not any(c.startswith("scoreboard ") for c in rcon.sent)  # no sidebar


def test_a_short_request_shows_whole():
    from bridge.status import fit
    assert fit("make it night", 40) == "make it night"
    assert fit("one two three four", 12) == "one two..."


def test_the_asker_sees_the_finish_over_the_hotbar(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    rcon = FakeRcon()
    status = opened(rcon, "pid1")
    status.player = "steve"
    status.agent("claude", st.THINKING)
    status.agent("claude", "laying the base")
    assert not any(" actionbar " in c for c in rcon.sent)  # steps are on the bars, not repeated
    status.finish(note="Built a stone tower.")
    bars = [json.loads(c.split(" actionbar ", 1)[1]) for c in rcon.sent if c.startswith("title steve actionbar ")]
    assert bars == [{"text": "Done: Built a stone tower.", "color": "green"}]
    assert not any(c.startswith("title steve title ") or " subtitle " in c for c in rcon.sent)  # nothing big
    assert any("execute as steve at @s run playsound minecraft:entity.player.levelup" in c for c in rcon.sent)
    assert any(c.startswith("tellraw @a ") for c in rcon.sent)  # the chat line stays


def test_a_failure_tells_the_asker_in_red_and_an_odd_name_goes_to_everyone(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    rcon = FakeRcon()
    status = opened(rcon, "pid1")
    status.player = "steve @e[type=pig]"
    status.finish(failed=True, note="no room")
    line = [c for c in rcon.sent if c.startswith("title @a actionbar ")]
    assert line and json.loads(line[0].split(" actionbar ", 1)[1]) == {"text": "Failed: no room", "color": "red"}
    assert not any("levelup" in c for c in rcon.sent)
    assert any("block.note_block.bass" in c for c in rcon.sent)


def test_a_phone_run_writes_its_steps_to_its_card(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    replies = web.Replies(tmp_path / "r.json")
    rid = replies.add("build a sailboat", "working", "", "steve")
    monkeypatch.setenv("CRAFT_REPLY_ID", str(rid))
    rcon = FakeRcon()
    status = opened(rcon, "phone1", "build a sailboat")
    status.agent("claude", "sketching the hull")
    status.agent("dali", "melting the sails")
    status.finish(note="Built a sailboat.")
    card = replies.view()[-1]
    assert card["steps"] == ["sketching the hull", "dali: melting the sails", "Done: Built a sailboat."]


def test_steps_are_capped_kept_once_and_only_for_recent_replies(tmp_path):
    path = tmp_path / "steps.json"
    for n in range(20):
        web.add_step(1, f"step {n}", path)
    web.add_step(1, "step 19", path)
    assert web.read_steps(path)["1"] == [f"step {n}" for n in range(8, 20)]
    for rid in range(2, 40):
        web.add_step(rid, "x\x00<b>", path)
    kept = web.read_steps(path)
    assert len(kept) == web.KEEP and "1" not in kept and kept["39"] == ["x <b>"]


def test_a_phone_request_runs_as_its_own_run():
    env = web.claude_env("steve", 12)
    assert env["CRAFT_REPLY_ID"] == "12" and env["CRAFT_RUN_ID"] == "phone12" and env["MC_PLAYER"] == "steve"
    assert "CRAFT_REPLY_ID" not in web.claude_env("steve")


def test_the_phone_request_passes_its_reply_to_claude(tmp_path):
    replies, asked = web.Replies(tmp_path / "r.json"), []
    web.handle("build a castle", "steve", lambda t: False, None,
               lambda t, p, r: asked.append(r) or "ok", replies, background=lambda f: f())
    assert asked == [replies.items[-1]["id"]]


def test_the_page_shows_steps_escaped():
    assert "function steps(i)" in web.PAGE and "${esc(t)}" in web.PAGE and "class=\"steps\"" in web.PAGE


def test_particles_rise_over_the_blocks_going_in_at_most_once_a_second(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    rcon = FakeRcon()
    status = opened(rcon, "pid1")
    status.batch = ((0, 64, 0), (7, 64, 7))
    rcon.sent.clear()
    for now in (100.0, 100.3, 100.9, 101.1, 101.5, 102.2):
        status.sparkle(now)
    puffs = [c for c in rcon.sent if c.startswith("particle ")]
    assert len(puffs) == 3
    assert puffs[0] == "particle minecraft:happy_villager 4.0 64.5 4.0 2.0 0.25 2.0 0.0 12 normal"
    assert puffs[1].startswith("particle minecraft:end_rod 10.5 ")  # the column over the beacon
    assert all(c.endswith(" normal") for c in puffs)


def test_particles_at_the_finish_and_a_setting_to_turn_them_off(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    rcon = FakeRcon()
    opened(rcon, "pid1").finish()
    assert any(c.startswith("particle minecraft:totem_of_undying ") for c in rcon.sent)
    rcon = FakeRcon()
    opened(rcon, "pid2").finish(failed=True, note="no")
    assert any(c.startswith("particle minecraft:large_smoke ") for c in rcon.sent)
    monkeypatch.setenv("BRIDGE_PARTICLES", "off")
    rcon = FakeRcon()
    status = opened(rcon, "pid3")
    status.batch = ((0, 64, 0), (7, 64, 7))
    status.sparkle(100.0)
    status.finish()
    assert not any(c.startswith("particle ") for c in rcon.sent)


def test_one_ticker_keeps_every_runs_bars_moving(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    rcon = FakeRcon()
    a = opened(rcon, "pid1")
    a.agent("claude", "laying the base")
    a.save()
    b = opened(rcon, "phone2", "a sailboat")
    b.agent("claude", "sketching")
    b.save()
    rcon.sent.clear()
    st.run_ticker(rcon, tmp_path / "runs", limit=0.05)
    assert not any(c.startswith(("bossbar set craft:pid1_build name", "bossbar set craft:phone2_build name"))
                   for c in rcon.sent)  # the request's bar keeps the request; Claude's steps are not shown
    assert not any("agent_claude" in c for c in rcon.sent)
    assert not any(c.startswith("scoreboard ") for c in rcon.sent)  # no sidebar


def test_the_beacon_shimmers_while_a_request_is_open_and_not_when_particles_are_off(monkeypatch):
    from bridge import status as st
    sent = []

    class R:
        def command(self, c):
            sent.append(c)
            return ""
    saved = {"agents": {}, "placed": [[10, 64, 20, "iron_block"], [10, 65, 20, "beacon"]]}
    monkeypatch.delenv("BRIDGE_PARTICLES", raising=False)
    st._tick(R(), "pid1", saved, 0)
    shimmer = [c for c in sent if c.startswith("particle minecraft:end_rod")]
    assert shimmer and " 10.5 66.5 20.5 " in shimmer[0]
    sent.clear()
    st._tick(R(), "pid1", saved, 1)  # not every tick
    assert not [c for c in sent if c.startswith("particle")]
    monkeypatch.setenv("BRIDGE_PARTICLES", "off")
    st._tick(R(), "pid1", saved, 0)
    assert not [c for c in sent if c.startswith("particle")]


def hook(monkeypatch, payload):
    import io
    monkeypatch.setattr(sys, "stdin", io.StringIO(json.dumps(payload)))


def status_step(rcon, step):
    request.cmd_status(rcon, SimpleNamespace(step=step, text=[], doing=None, eta=None))


def test_a_builder_hired_in_the_background_keeps_the_status_open_past_the_turn(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    monkeypatch.setattr(request, "start_ticker", lambda: None)
    monkeypatch.setenv("CRAFT_RUN_ID", "pid1")
    rcon = FakeRcon()
    opened(rcon, "pid1", "a walk-through heart")
    hook(monkeypatch, {"hook_event_name": "SubagentStart", "agent_type": "pearl"})
    status_step(rcon, "hired")
    assert "bossbar add craft:pid1_agent_pearl" in " ".join(rcon.sent)
    status_step(rcon, "end")  # the turn ends while pearl works
    assert (tmp_path / "runs" / "pid1.json").exists()
    assert Status.attach(rcon).helpers == {"pearl"}
    hook(monkeypatch, {"hook_event_name": "SubagentStop", "agent_type": "pearl"})
    status_step(rcon, "left")
    assert "bossbar remove craft:pid1_agent_pearl" in rcon.sent
    status_step(rcon, "end")  # the next turn's end closes it
    assert not (tmp_path / "runs" / "pid1.json").exists()


def test_lookups_get_no_bar_and_a_plugin_agent_goes_by_its_own_name(tmp_path, monkeypatch):
    assert request.hook_agent({"agent_type": "Explore"}) == ""
    assert request.hook_agent({"tool_input": {"subagent_type": "general-purpose"}}) == ""
    assert request.hook_agent({"agent_type": "formula-1:mclaren"}) == "mclaren"
    assert request.hook_agent({}) == ""
    runs_in(tmp_path, monkeypatch)
    monkeypatch.setenv("CRAFT_RUN_ID", "pid1")
    rcon = FakeRcon()
    hook(monkeypatch, {"agent_type": "rage"})
    status_step(rcon, "hired")  # no status open: nothing to do, and no error
    assert rcon.sent == [] or not any("agent_rage" in c for c in rcon.sent)


def test_a_builder_claude_stops_loses_its_bar(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    monkeypatch.setattr(request, "start_ticker", lambda: None)
    monkeypatch.setenv("CRAFT_RUN_ID", "pid1")
    rcon = FakeRcon()
    opened(rcon, "pid1", "a waterfall")
    hook(monkeypatch, {"hook_event_name": "SubagentStart", "agent_type": "scar", "agent_id": "agent-ad63c1"})
    status_step(rcon, "hired")
    hook(monkeypatch, {"hook_event_name": "SubagentStart", "agent_type": "grian", "agent_id": "b7e2"})
    status_step(rcon, "hired")
    hook(monkeypatch, {"tool_name": "TaskStop", "tool_input": {"task_id": "ad63c1"}})
    status_step(rcon, "stopped")
    assert "bossbar remove craft:pid1_agent_scar" in rcon.sent
    left = Status.attach(rcon)
    assert left.helpers == {"grian"} and left.runs == {"b7e2": "grian"}
    hook(monkeypatch, {"tool_input": {"task_id": "b1f9"}})  # a shell task, not a builder
    status_step(rcon, "stopped")
    assert Status.attach(rcon).helpers == {"grian"}


def test_a_child_started_under_the_lock_does_not_keep_it(tmp_path):
    import fcntl
    import os
    import time
    lock = tmp_path / "status.lock"
    with st.locked(lock):
        assert len(st.HELD) == 1
        if st.in_background():  # the child: a long-lived ticker, say
            time.sleep(2)
            os._exit(0)
    assert st.HELD == []
    time.sleep(0.3)  # time for the child to start
    with open(lock, "w") as fh:  # while the child still runs, the lock is free
        fcntl.flock(fh, fcntl.LOCK_EX | fcntl.LOCK_NB)


def test_each_request_keeps_its_own_beacon(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    monkeypatch.setattr(st, "LINGER", tmp_path / "markers.json")
    monkeypatch.setattr(st, "in_background", lambda: False)  # leave the green beacon up
    rcon = FakeRcon()
    status = opened(rcon, "pid1", "a donut beach", site=False)
    status.agent("pearl", "raising the beach")
    status.move((100, 64, 100))
    status.take_over("an even bigger car")  # the bar moves on; the beach keeps its beacon
    status.move((300, 96, 300))
    assert status.beacons["a donut beach"]["origin"] == [100, 64, 100]
    assert (300, 97, 300) in status.placed and status.placed[300, 97, 300] == "beacon"
    rcon.sent.clear()
    status.cover(((90, 64, 90), (110, 80, 110)), "beach pass", request="a donut beach")
    assert status.beacons["a donut beach"]["origin"] == [100, 81, 100]  # over the beach as it grows
    assert (300, 97, 300) in status.placed  # the car's beacon stayed put
    status.save()
    back = st.Status.load(rcon, json.loads((tmp_path / "runs" / "pid1.json").read_text()), "pid1")
    assert back.beacons == status.beacons
    assert (100, 82, 100) in st.standing_markers(tmp_path / "runs", tmp_path / "markers.json")
    rcon.sent.clear()
    status.agent_done("pearl")  # the beach's last builder: its beacon goes green and comes down
    assert "setblock 100 83 100 green_stained_glass" in rcon.sent
    assert "a donut beach" not in status.beacons
    assert (300, 97, 300) in status.placed


def test_each_request_has_a_bar_with_its_builders_beneath(tmp_path, monkeypatch):
    runs_in(tmp_path, monkeypatch)
    monkeypatch.setattr(st, "LINGER", tmp_path / "markers.json")
    monkeypatch.setattr(st, "in_background", lambda: False)
    rcon = FakeRcon()
    status = opened(rcon, "pid1", "a donut beach with a giant statue lying on the sand", site=False)
    status.agent("pearl", "raising the beach")
    status.take_over("an even bigger McLaren on a bigger mesa")
    status.agent("rage", "laying the floor")
    status.agent("scar", "raising the base")
    beach = status.bars["a donut beach with a giant statue lying on the sand"]
    assert status.order() == ["craft:pid1_build", "craft:pid1_agent_rage", "craft:pid1_agent_scar",
                              beach, "craft:pid1_agent_pearl"]
    added = [c for c in rcon.sent if c.startswith(f"bossbar add {beach} ")]
    assert json.loads(added[0].split(" ", 3)[3])["text"] == "Claude: a donut beach with a..."  # 24 at most
    shown = [c.split()[2] for c in rcon.sent if c.endswith(" players @a")][-5:]
    assert shown == status.order()  # given back top to bottom, so they stack in that order
    rcon.sent.clear()
    status.agent_done("pearl")  # the beach is done: its bar goes green, then away with its beacon
    assert f"bossbar set {beach} color green" in rcon.sent and beach not in status.bars
    assert status.order() == ["craft:pid1_build", "craft:pid1_agent_rage", "craft:pid1_agent_scar"]
