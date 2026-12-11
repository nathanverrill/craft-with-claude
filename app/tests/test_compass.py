"""A compass per structure: one for a build and its passes, aimed at it, going to it."""
from bridge import compass


def entry(i, name, lo, hi, facing="north"):
    return {"id": i, "name": name, "say": None, "lo": list(lo), "hi": list(hi),
            "origin": [lo[0], lo[1], hi[2]], "facing": facing}


def test_a_build_and_its_passes_share_one_compass():
    items = [
        entry(79, "Lando Norris's 2025 McLaren MCL39", (595, 96, 1415), (625, 110, 1494)),
        entry(103, "even bigger McLaren: body", (568, 96, 1368), (652, 136, 1589)),
        entry(19, "narwhal with donuts on its horn", (183, 57, 291), (248, 86, 317)),
        entry(110, "even bigger McLaren: clear the old car", (568, 96, 1368), (652, 136, 1589)),
        entry(90, "heart (sketch)", (0, 0, 0), (40, 40, 40)),
    ]
    found = compass.structures(items)
    assert [(s["id"], s["go"]) for s in found] == [(19, 19), (79, 103)]
    assert found[1]["lo"] == [568, 96, 1368] and found[1]["hi"] == [652, 136, 1589]
    assert compass.structures(items, skip={19}) == found[1:]


def test_neighbours_whose_boxes_only_graze_stay_apart_and_stacked_parts_join():
    scene = entry(18, "Nightmare scene", (-390, 60, 61), (-311, 127, 140))
    house_pass = entry(43, "house: walls", (-353, 72, 121), (-293, 102, 179))
    head = entry(65, "statue: head", (-170, 253, 641), (-135, 293, 678))
    body = entry(64, "statue: bodice", (-162, 188, 641), (-141, 252, 691))
    assert not compass.same(scene, house_pass)  # 40% of the smaller: neighbours
    assert compass.same(head, body)  # one on the other


def test_the_item_points_at_the_build_and_carries_where_it_goes():
    made = compass.item({"id": 79, "go": 103, "name": "Lando Norris's 2025 McLaren MCL39", "say": None,
                         "lo": [568, 96, 1368], "hi": [652, 136, 1589]})
    assert made.startswith('carrot_on_a_stick[item_model="minecraft:compass",')
    assert "custom_data={cwc_build:103}" in made
    assert "pos:[I;610,116,1478]" in made and "tracked:false" in made
    assert "Lando Norris's 2025 McLaren MCL39 (#79)" in made


def test_a_right_click_is_read_from_the_held_slot():
    class Server:
        def __init__(self):
            self.sent = []

        def command(self, c):
            self.sent.append(c)
            if c.startswith("scoreboard players get"):
                return "steve has 1 [cwc_compass]"
            if c.endswith("SelectedItemSlot"):
                return "steve has the following entity data: 3"
            if "Inventory[{Slot:3b}]" in c:
                return "steve has the following entity data: 103"
            return ""
    server = Server()
    assert compass.used(server, "steve") == 103
    assert "scoreboard players set steve cwc_compass 0" in server.sent


def test_the_atlas_compass_points_at_the_landing_pad_and_carries_the_atlas_mark():
    made = compass.atlas_item([214, 293, 582])
    assert "custom_data={cwc_build:0}" in made and "pos:[I;214,293,582]" in made
    assert "Atlas: every build" in made
