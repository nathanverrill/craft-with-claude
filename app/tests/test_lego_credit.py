"""Where a LEGO model came from and who made each part (bridge/lego_credit.py), and the
person's real request behind a placement (whomade.request_of)."""

import json

from bridge import lego, lego_convert, lego_credit, stats, whomade
from bridge.common import DIRECTOR


def grid(tmp_path, name, origin, rows):
    """A one-layer grid facing south (right is -x): rows from the near edge, each 3 wide."""
    path = tmp_path / f"{name}.grid.json"
    path.write_text(json.dumps({"name": name, "origin": origin, "facing": "south", "size": [3, 1, len(rows)],
                                "palette": {"#": "stone", ".": "air"}, "layers": [rows]}))
    return path


def item(path, ts, say, entry):
    head = whomade.grid_header(path)
    lo, hi = whomade.box_of(head["origin"], head["facing"], head["size"])
    return {"ts": ts, "world": "w", "entry": entry, "say": say, "label": say, "circuit": None, "scripted": False,
            "file": str(path), "origin": head["origin"], "facing": head["facing"], "size": head["size"],
            "lo": lo, "hi": hi}


def test_the_header_reads_source_lines_and_refuses_a_bad_source():
    text = ("# name: Hairpin\n# source: box 1 2 3 4 5 6\n# designed by: kobe (Rok Žgalin Kobe's technique)\n"
            "# built by: scar, rage\n# budget: PARTS=1500\n# source: build #12, #13\n# source: somewhere\n")
    head, problems = lego_credit.header(text)
    assert head == {"source": "box 1 2 3 4 5 6; build #12, #13", "designed by": "kobe (Rok Žgalin Kobe's technique)",
                    "built by": "scar, rage"}
    assert len(problems) == 1 and "line 7" in problems[0]
    assert lego_credit.boxes(head["source"]) == [[1, 2, 3, 4, 5, 6]]


def test_credit_text_reads_back():
    text = lego_credit.credit_text({"rage": 2, "scar": 4, "nobody": 0})
    assert text == "scar 4 studs, rage 2 studs"
    assert lego_credit.parse_credit(text) == {"scar": 4, "rage": 2}
    assert lego_credit.credit_text({"kobe": 1}) == "kobe 1 stud"


def test_each_part_knows_the_cells_it_stands_for():
    cells = {(x, 0, 0): "stone" for x in range(4)} | {(x, 1, 0): "stone" for x in range(2)}
    covers: list = []
    parts, _, _ = lego_convert.blocks_to_parts(cells, "brick", False, True, covers)
    assert len(covers) == len(parts)
    assert all(sum(c.values()) == lego_credit.studs(p) for p, c in zip(parts, covers))
    base = covers[0]  # the base plate stands for the bottom layer
    assert set(base) == {(x, 0, 0) for x in range(4)}
    covers = []
    parts, _, _ = lego_convert.blocks_to_parts({(0, 0, 0): "stone"}, "cube", False, False, covers)
    assert sum(sum(c.values()) for c in covers) == 3 * 4  # brick and two plates, 2 x 2 studs each


def test_a_shrunk_stud_is_shared_among_its_group():
    members = {(0, 0, 0): [(0, 0, 0), (1, 0, 0), (0, 1, 0), (1, 1, 0)]}
    maker_of = {(0, 0, 0): ("scar",), (1, 0, 0): ("scar",), (0, 1, 0): ("rage",), (1, 1, 0): ("rage", "keralis")}
    [got] = lego_credit.share([{(0, 0, 0): 4}], members, maker_of)
    assert got == {"scar": 2, "rage": 1.5, "keralis": 0.5}
    k_cells = {(r, u, 0): "stone" for r in range(4) for u in range(2)}
    assert lego_convert.groups(k_cells, 2) == {(0, 0, 0): [(0, 0, 0), (0, 1, 0), (1, 0, 0), (1, 1, 0)],
                                               (1, 0, 0): [(2, 0, 0), (2, 1, 0), (3, 0, 0), (3, 1, 0)]}


def test_find_many_answers_as_find_does(tmp_path):
    old = grid(tmp_path, "old", [10, 64, 10], ["###", "###"])
    new = grid(tmp_path, "new", [10, 64, 10], ["  #", ".  "])
    bulk = {"ts": "2026-12-12T03:00:00Z", "world": "w", "entry": 3, "say": "big", "label": "big", "circuit": None,
            "scripted": False, "lo": [-2000, 0, -2000], "hi": [2000, 100, 2000]}
    index = {"items": [item(old, "2026-12-12T01:00:00Z", "old", 1), item(new, "2026-12-12T02:00:00Z", "new", 2), bulk],
             "credits": {}}
    points = [(x, 64, z) for x in range(8, 13) for z in range(9, 13)] + [(500, 64, 500), (5000, 64, 0)]
    blocks = {(11, 64, 11): "stone"}
    many = whomade.find_many(index, points, "w", blocks)
    for p in points:
        how, it, _ = whomade.find(index, p, "w", blocks.get(p))
        assert many[p] == (how, it), p


def test_a_conversion_credits_a_brick_spanning_two_makers(tmp_path, monkeypatch):
    # two placements side by side: x 10 by scar, x 9 by rage (facing south, right is -x)
    a = grid(tmp_path, "a", [10, 64, 10], [" # "])
    b = grid(tmp_path, "b", [9, 64, 10], [" # "])
    index = {"items": [item(a, "2026-12-12T01:00:00Z", "Spa: ground", 1), item(b, "2026-12-12T02:00:00Z", "Spa: track", 2)],
             "credits": {"w#1": ["scar-spa"], "w#2": ["rage-spa"]}}
    monkeypatch.setattr(whomade, "build_index", lambda: index)
    monkeypatch.setattr(stats, "read", lambda path: [])
    cells = {(0, 0, 0): "stone", (1, 0, 0): "stone", (2, 0, 0): "stone"}  # world x 9, 10, 11 at y 64, z 10
    covers: list = []
    parts, _, _ = lego_convert.blocks_to_parts(cells, "brick", False, False, covers)
    info = {"covers": covers, "groups": None, "local": False, "lo": [9, 64, 10], "cells": cells, "world": "w"}
    per, chains = lego_credit.conversion(info, parts)
    assert per == [{"rage": 1.0, "scar": 1.0, "game": 1.0}]  # one 1 x 3 brick over three makers' cells
    assert chains["scar"][1].startswith(f"Directed by {DIRECTOR}") and "agent scar-spa" in "\n".join(chains["scar"])
    rec = lego_credit.record("t", parts, per, chains, {"source": "box 9 64 10 11 64 10"})
    assert list(rec)[:2] == ["notice", "directed_by"] and rec["parts_mixed"] == 1 and rec["parts_single_maker"] == 0
    assert [m["maker"] for m in rec["makers"]] == ["game", "rage", "scar"] and rec["parts"][0]["index"] == 1


def test_a_designed_brick_credits_its_designer_and_keeps_part_credits(tmp_path):
    text = ("# name: T\n# source: build #4\n# designed by: kobe (Rok Žgalin Kobe's technique)\n"
            "fill plate White 0 0 0 3 1\npart brick 2x2 Red 0 1 0  # credit: scar 3 studs, rage 1 stud\n")
    _, parts, problems = lego.parse(text)
    head, bad = lego_credit.header(text)
    assert not problems and not bad
    per, chains = lego_credit.designed(head, parts)
    assert per[0] == {"kobe": 8} and per[-1] == {"scar": 3, "rage": 1}
    assert "agent kobe" in "\n".join(chains["kobe"]) and "Rok Žgalin Kobe" in "\n".join(chains["kobe"])
    ldr = lego.ldraw(parts, "t", credits=[lego_credit.credit_text(d) for d in per], head=["source: build #4"])
    lines = ldr.splitlines()
    assert "0 // source: build #4" in lines
    for i, line in enumerate(lines):
        if line.startswith("1 "):
            assert lines[i - 1].startswith("0 // credit: ")
    again = lego.brick_text("T", parts, "", head, [lego_credit.credit_text(d) for d in per])
    assert "# designed by: kobe" in again and lego.parse(again)[1][-1].credit == "scar 3 studs, rage 1 stud"


# ---- the person's request behind a placement ---------------------------------------------

def turn(start, prompt, agents=(), kind="prompt", session="s"):
    return {"session": session, "start": start, "end": start + 5, "prompt": prompt, "kind": kind, "agents": list(agents)}


def test_a_run_launched_by_a_notification_quotes_the_persons_last_real_request():
    run = {"type": "scar", "start": 400, "end": 900, "prompt": "Build the ground of Monaco as its ground builder."}
    turns = [turn(100, "build the Monaco circuit, the big one"),
             turn(200, "<task-notification> <task-id>a1</task-id> done"),
             turn(250, "This session is being continued from a previous conversation that ran out of context."),
             turn(300, "No world changes - good."),
             turn(395, "<task-notification> <task-id>a2</task-id> done", [run], kind="notification"),
             turn(500, "make it day")]  # after the run began: not behind it
    got, own = whomade.request_of(turns, turns[4], run)
    assert (got, own) == ("build the Monaco circuit, the big one", False)


def test_the_brief_quoting_the_persons_words_finds_their_prompt():
    run = {"type": "scar", "start": 400, "prompt": 'The request, in the person\'s words: "make tracks ... start with '
                                                     'Monaco (the big one)". Build the ground.'}
    turns = [turn(100, "then make tracks in the following order, start with Monaco (the big one) and the rest"),
             turn(200, "Okay got it, those are just batches"),
             turn(395, "<task-notification> done", [run], kind="notification")]
    assert whomade.request_of(turns, turns[2], run) == (turns[0]["prompt"], True)


def test_the_persons_own_turn_is_quoted_and_loops_are_skipped():
    run = {"type": "rage", "start": 110, "prompt": "Build it."}
    turns = [turn(100, "build a pit building", [run])]
    assert whomade.request_of(turns, turns[0], run) == ("build a pit building", True)
    loop = "Check the build queue and start the next circuit when one finishes."
    turns = [turn(10, "build all the circuits")] + [turn(20 + i, loop) for i in range(3)]
    assert whomade.request_of(turns, turns[-1]) == ("build all the circuits", False)


def test_a_long_prompt_is_quoted_around_what_the_brief_quoted():
    prompt = "first " * 80 + "start with Monaco (the big one) and the rest"
    got = whomade.excerpt(prompt, ["start with monaco (the big one)"])
    assert got.startswith("... ") and "start with Monaco (the big one)" in got and len(got) < 260
    assert whomade.excerpt("short one") == "short one"
