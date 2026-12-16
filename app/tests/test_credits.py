"""The credit lectern (bridge/credits.py) and the text rule it is the one exception to."""

import re
from types import SimpleNamespace

from bridge import commands, credits, ledger, request
from bridge.cube import read_grid
from bridge.geometry import cell_commands, check_command
from bridge.status import Status


class Ground:
    """A fake world over RCON: solid at or below `floor` except cells in `air`,
    plus any cells listed in `solid`; `execute if block` answers from it."""

    def __init__(self, floor=63, solid=()):
        self.floor, self.solid, self.sent = floor, set(solid), []

    def command(self, cmd):
        self.sent.append(cmd)
        m = re.match(r"execute (if|unless) block (-?\d+) (-?\d+) (-?\d+) ", cmd)
        if m:
            x, y, z = map(int, m.groups()[1:])
            empty = not (y <= self.floor or (x, y, z) in self.solid)
            return "Test passed" if empty == (m.group(1) == "if") else "Test failed"
        return "Changed the block"


class Sea(Ground):
    """Water at and below y 62: neither free to stand in nor solid to stand on."""

    def command(self, cmd):
        self.sent.append(cmd)
        m = re.match(r"execute (if|unless) block (-?\d+) (-?\d+) (-?\d+) ", cmd)
        if m and int(m.group(3)) <= 62:
            return "Test failed"
        return super().command(cmd)


def entry(tmp_path, **more):
    index = tmp_path / "index.json"
    e = ledger.record(((0, 64, 0), (8, 70, 4)), {(0, 64, 0): "air"}, name="stone tower",
                      say="a stone tower", origin=[4, 64, 0], facing="south", index=index)
    e.update(more)
    return e, index


def test_strings_cannot_break_out_of_the_book():
    nasty = 'He said "hi" \\ then\nnext"}]}} replace\x07§c done é 🙂'
    out = credits.snbt(nasty)
    assert out.startswith('"') and out.endswith('"')
    inner = out[1:-1]
    assert not re.search(r'(?<!\\)(\\\\)*"', inner)  # every quote inside is escaped
    assert "\\n" in inner and "\n" not in inner and "\x07" not in inner and "§" not in inner
    assert "\\\\ then" in inner and "\\u00e9" in inner and "\\U0001f642" in inner
    assert inner.isascii()


def test_the_book_command_holds_every_page_as_a_string():
    block = credits.book_block('A "very" long build name that goes on and on', ['x"}]}', "two\nlines"], "west")
    assert block.startswith("minecraft:lectern[facing=west,has_book=true]{Book:{")
    assert 'title:"A \\"very\\" long build name that go"' in block  # 32 characters at most
    assert 'pages:[{"raw":"x\\"}]}"},{"raw":"two\\nlines"}]' in block
    outside = re.sub(r'"(?:\\.|[^"\\])*"', '""', block)  # what is left once every string is taken out
    assert outside.count("{") == outside.count("}") and outside.endswith("}}}}")


def test_pages_wrap_to_fit_and_each_section_starts_a_page():
    texts = credits.pages([["Title"], ["word " * 80], ["Credits"]])
    assert texts[0] == "Title" and texts[-1] == "Credits"
    for t in texts:
        lines = t.split("\n")
        assert len(lines) <= credits.HEIGHT and all(len(line) <= credits.WIDTH for line in lines)
    assert len(texts) == 4  # 80 words wrap to more than one page
    assert len(credits.pages([["x" * 400]] * 50)) == credits.MAX_PAGES


def test_each_agent_is_credited_to_the_person_whose_technique_it_practises():
    cases = {
        "Minecraft builder agent practising Grian's building technique. Use ...": "Grian",
        "Minecraft builder agent practising synn0's landscape technique - terrain": "synn0",
        "Minecraft builder agent practising RagePlaysGames' industrial building technique": "RagePlaysGames",
        "Look designer practising the painter Claude Monet's painting technique.": "Claude Monet",
        "Look designer practising the English watchmaker George Daniels's watchmaking technique.": "George Daniels",
        "Look designer practising the makeup technique of the drag artist and makeup artist Raven. Use": "Raven",
        "Architect agent practising the architectural technique of Mimar Sinan, the Ottoman court": "Mimar Sinan",
        "Architect agent practising Ludwig Mies van der Rohe's architectural technique.": "Ludwig Mies van der Rohe",
        "Formula 1 accuracy reviewer and source of facts. Use it to check": "Formula 1 accuracy reviewer and source of facts",
    }
    for desc, who in cases.items():
        assert credits.person(desc) == who, desc


def test_agents_are_found_by_name_in_the_repo(tmp_path):
    (tmp_path / ".claude/agents").mkdir(parents=True)
    (tmp_path / "plugins/painters/agents").mkdir(parents=True)
    (tmp_path / ".claude/agents/pearl.md").write_text(
        "---\nname: pearl\ndescription: Minecraft builder agent practising PearlescentMoon's building technique.\n---\n")
    (tmp_path / "plugins/painters/agents/dali.md").write_text(
        "---\ndescription: Look designer practising the painter Salvador Dalí's painting technique.\n---\n")
    assert credits.crew_lines(["pearl_bob", "dali", "nobody"], tmp_path) == \
        ["pearl_bob: PearlescentMoon", "dali: Salvador Dalí", "nobody", "Directed by Claude Code."]
    assert credits.crew_lines([], tmp_path) == ["Built by Claude Code."]


def test_the_real_agents_all_name_someone():
    for path in list(credits.ROOT.glob(".claude/agents/*.md")) + list(credits.ROOT.glob("plugins/*/agents/*.md")):
        who = credits.person(credits.description(path.stem))
        assert who and len(who) < 100 and "practising" not in who, (path.stem, who)


def test_the_lectern_goes_on_the_side_facing_the_player():
    e = {"lo": [0, 64, 0], "hi": [8, 70, 4], "facing": "south"}
    rcon = Ground()
    assert credits.spot(rcon, e, player_pos=(30, 64, 2)) == (9, 64, 2, "east")
    assert credits.spot(rcon, e, player_pos=(4, 64, -20)) == (4, 64, -1, "north")
    assert credits.spot(rcon, e) == (4, 64, -1, "north")  # no player: the side it was built from


def test_a_blocked_side_falls_back_to_another():
    e = {"lo": [0, 64, 0], "hi": [8, 70, 4], "facing": "south"}
    wall = {(9, y, z) for y in range(52, 80) for z in range(-3, 8)}  # a cliff all along the east side
    spot = credits.spot(Ground(solid=wall), e, player_pos=(30, 64, 2))
    assert spot and spot[3] != "east"
    hill = {(x, 64, -1) for x in range(-2, 11)}  # one block higher on the north side
    assert credits.spot(Ground(solid=hill), e, player_pos=(4, 64, -20)) == (4, 65, -1, "north")


def test_no_ground_beside_the_build_means_the_first_floor_inside_it():
    # a city on a rock out at sea: water on every side, a gate floor at y 101 from x 2 inward
    e = {"lo": [0, 63, 0], "hi": [20, 120, 20], "facing": "west"}
    sea = Sea(floor=-64)  # RCON sees open water beside it: nowhere to stand

    def block(x, y, z):
        if y <= 62:
            return "water"
        if 0 <= x <= 18 and y <= 100:
            return "stone"
        return "air"
    assert credits.spot(sea, e) is None  # never floats on the sea
    x, y, z, side = credits.spot(Ground(floor=200), e, block=block)
    assert y == 101 and side == "east" and x == 18 and z in (13, 7)


def test_the_lectern_is_part_of_the_build_so_undo_takes_it_away(tmp_path):
    e, index = entry(tmp_path)
    rcon = Ground()
    where = credits.place(rcon, e, {"asked": "a stone tower", "player": "steve", "crew": ["grian"],
                                    "blocks": 120, "minutes": 3}, player_pos=(30, 64, 2),
                          index=index, saved=tmp_path / "credits")
    assert where == (9, 64, 2, "east")
    sent = [c for c in rcon.sent if c.startswith("setblock 9 64 2 minecraft:lectern[facing=east,has_book=true]")]
    assert sent and sent[0].endswith(" replace")
    stored = ledger.find("#1", index)
    assert stored["credits"]["at"] == [9, 64, 2] and stored["lo"] == [0, 64, 0] and stored["hi"] == [8, 70, 4]
    last = stored["undo"][-1]
    assert ledger.load_cells(ledger.undo_path(last, index)) == {(9, 64, 2): "air"}  # undo puts the air back
    text = (tmp_path / "credits" / "1.txt").read_text()
    assert "Asked by steve" in text and "grian: Grian" in text and "120 blocks placed" in text
    assert "Not affiliated with or endorsed by the people named." in text


def test_it_can_be_put_at_a_chosen_spot_such_as_a_gate(tmp_path):
    e, index = entry(tmp_path)
    rcon = Ground()
    where = credits.place(rcon, e, {}, at=(40, 70, 9, "east"), index=index, saved=tmp_path)
    assert where == (40, 70, 9, "east")
    assert any(c.startswith("setblock 40 70 9 minecraft:lectern[facing=east") for c in rcon.sent)
    assert not any(c.startswith("execute if block") for c in rcon.sent)  # no looking for room
    assert ledger.find("#1", index)["credits"]["at"] == [40, 70, 9]


def test_each_build_remembers_who_placed_it_for_its_book(tmp_path):
    from bridge.placing import credit
    e, index = entry(tmp_path)
    credit(e["id"], None, {"claude": "", "grian": "walls"}, index)  # the one agent at work
    credit(e["id"], None, {"grian": "", "rage": ""}, index)  # two at once: can't tell, so no one
    credit(e["id"], "wright", {}, index)  # named with --by
    assert ledger.find("#1", index)["crew"] == ["grian", "wright"]
    rcon = Ground()
    credits.place(rcon, ledger.find("#1", index), {"crew": ["pearl"]}, player_pos=(30, 64, 2),
                  index=index, saved=tmp_path)
    text = (tmp_path / "1.txt").read_text()
    assert text.index("pearl") < text.index("grian: Grian") < text.index("wright")


def test_placing_it_again_replaces_the_earlier_lectern(tmp_path):
    e, index = entry(tmp_path)
    credits.place(Ground(), e, {}, player_pos=(30, 64, 2), index=index, saved=tmp_path)
    e = ledger.find("#1", index)
    rcon = Ground()
    credits.place(rcon, e, {}, player_pos=(4, 64, -20), index=index, saved=tmp_path)
    assert "fill 9 64 2 9 64 2 air replace minecraft:lectern" in rcon.sent
    stored = ledger.find("#1", index)
    assert stored["credits"]["at"] == [4, 64, -1]
    assert stored["undo"].count("1-credits.json.gz") == 1


def test_a_finished_request_credits_its_build_unless_turned_off(tmp_path, monkeypatch):
    e, index = entry(tmp_path)
    monkeypatch.setattr(ledger, "default_index", lambda: index)
    monkeypatch.chdir(tmp_path)
    placed = []
    monkeypatch.setattr(credits, "place", lambda rcon, entry, about, *a, **k: placed.append((entry["id"], about)))
    status = Status(Ground(), "a stone tower", (4, 71, 2), own=False)
    status.site, status.entries, status.player, status.crew = ((0, 64, 0), (8, 70, 4)), {"a stone tower": 1}, "", ["grian"]
    status.asked = "una torre de piedra"
    status.steps = ["Translating from Spanish", "laying stone"]
    request.credit(Ground(), status)
    assert placed[0][0] == 1
    about = placed[0][1]
    assert about["crew"] == ["grian"] and about["original"] == "una torre de piedra" and about["language"] == "Spanish"
    status.request, status.plan = "una torre de piedra", "a stone tower"  # the bar kept the words as said
    request.credit(Ground(), status)
    assert placed[-1][1]["asked"] == "a stone tower" and placed[-1][1]["original"] == "una torre de piedra"
    placed.pop()
    monkeypatch.setenv("BRIDGE_CREDITS", "off")
    request.credit(Ground(), status)
    assert len(placed) == 1


def test_text_is_still_refused_everywhere_else(tmp_path, monkeypatch):
    book = ('setblock 1 64 1 minecraft:lectern[has_book=true]{Book:{id:"minecraft:written_book",'
            'components:{"minecraft:written_book_content":{title:"x",author:"y",pages:["hi"]}}}}')
    assert check_command(book)
    assert check_command('setblock 1 64 1 oak_sign{front_text:{messages:["hi","","",""]}}')
    assert check_command("setblock 1 64 1 written_book")
    assert check_command("setblock 1 64 1 lectern") is None  # an empty lectern is only a block
    _, cells = read_grid({"size": [1, 1, 1], "palette": {"L": 'lectern{Book:{pages:["hi"]}}'}, "layers": [["L"]]})
    assert all(check_command(c) for c in cell_commands(cells))  # a grid cannot carry a book
    rcon = Ground()
    for cmd in (book, 'give @p written_book[written_book_content={title:"x",author:"y",pages:["z"]}]',
                'data merge block 1 64 1 {front_text:{messages:["a","b","c","d"]}}'):
        try:
            commands.cmd_cmd(rcon, SimpleNamespace(command=cmd))
        except SystemExit as e:
            assert "credit book" in str(e)
        else:
            raise AssertionError(f"not refused: {cmd}")
    assert not rcon.sent


def test_who_placed_it_is_logged_for_good(tmp_path, monkeypatch):
    from bridge import placing
    got = []
    monkeypatch.setattr(placing.stats, "log_event", lambda kind, **d: got.append((kind, d)))
    e, index = entry(tmp_path)
    placing.credit(e["id"], "scar-spa", {}, index)
    placing.credit(e["id"], None, {"grian": ""}, index)
    assert ("credit", {"entry": e["id"], "by": "scar-spa", "signed": True}) in got
    assert ("credit", {"entry": e["id"], "by": "grian", "signed": False}) in got
