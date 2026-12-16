"""A compass for each build: it points at the build, and right-clicking it goes there.

`bridge compass` gives a player one compass per structure in the build list (passes
and rebuilds of one structure share a compass), or only the builds named. Each is a
carrot on a stick drawn as a compass, aimed at the build with a lodestone target, named
after the build, with the build's number in its data. Right-clicking one is counted by
the scoreboard; `bridge names` (running in the background) sees the count and takes
the player to the build, to the same spot as `bridge go`.

Pointing and travel need Java's item models and the bridge running here; a Bedrock
player sees a carrot on a stick, and a world shipped elsewhere does not travel.
"""

import json
import re

from .names import cells, label, named

USED = "cwc_compass"  # scoreboard objective: right-clicks of a carrot on a stick
TAG = "cwc_build"  # the item's custom data: which build it goes to
OVERLAP = 0.5  # boxes sharing this much of the smaller one are one structure
STACKED = 0.25  # or touching, one over the other, over this much of the smaller footprint


def _overlap(a, b) -> int:
    n = 1
    for lo1, hi1, lo2, hi2 in zip(a["lo"], a["hi"], b["lo"], b["hi"]):
        d = min(hi1, hi2) - max(lo1, lo2) + 1
        if d <= 0:
            return 0
        n *= d
    return n


def _area(e) -> int:
    return (e["hi"][0] - e["lo"][0] + 1) * (e["hi"][2] - e["lo"][2] + 1)


def _footprint(a, b) -> int:
    n = 1
    for i in (0, 2):
        d = min(a["hi"][i], b["hi"][i]) - max(a["lo"][i], b["lo"][i]) + 1
        if d <= 0:
            return 0
        n *= d
    return n


def same(a, b) -> bool:
    """Two builds are one structure if their boxes share half of the smaller one,
    or one stands on the other (touching, over a quarter of the smaller footprint):
    a statue's stacked parts, a car on its mesa, a showcase's layers."""
    if _overlap(a, b) >= OVERLAP * min(cells(a), cells(b)):
        return True
    gap = max(a["lo"][1], b["lo"][1]) - min(a["hi"][1], b["hi"][1])
    return -2 <= gap <= 2 and _footprint(a, b) >= STACKED * min(_area(a), _area(b))


def structures(items, skip=()) -> list[dict]:
    """One entry per structure, by number, named by its first build and aimed at
    the middle of all its builds together; `go` is its newest build (where to stand)."""
    keep = [e for e in items if named(e) and e["id"] not in skip
            and not re.search(r"\b(clear|fix)\b", e.get("say") or e["name"])]
    parent = list(range(len(keep)))

    def root(i):
        while parent[i] != i:
            parent[i] = parent[parent[i]]
            i = parent[i]
        return i
    for i in range(len(keep)):
        for j in range(i):
            if same(keep[i], keep[j]):
                parent[root(i)] = root(j)
    groups: dict[int, list[dict]] = {}
    for i, entry in enumerate(keep):
        groups.setdefault(root(i), []).append(entry)
    out = []
    for group in sorted(groups.values(), key=lambda g: g[0]["id"]):
        first = group[0]
        lo = [min(e["lo"][i] for e in group) for i in range(3)]
        hi = [max(e["hi"][i] for e in group) for i in range(3)]
        newest = max((e for e in group if e.get("origin")), key=lambda e: e["id"], default=group[-1])
        out.append({**newest, "id": first["id"], "go": newest["id"], "name": first.get("say") or first["name"],
                    "say": first.get("say"), "lo": lo, "hi": hi})
    return out


def item(entry) -> str:
    """The give command's item: a compass-looking carrot on a stick aimed at the build."""
    (x1, y1, z1), (x2, y2, z2) = entry["lo"], entry["hi"]
    target = [(x1 + x2) // 2, (y1 + y2) // 2, (z1 + z2) // 2]
    name = json.dumps({"text": label(entry), "color": "gold", "italic": False})
    lore = json.dumps([{"text": "Right-click to go there", "color": "gray", "italic": False}])
    return ("carrot_on_a_stick["
            'item_model="minecraft:compass",'
            f"custom_name={name},lore={lore},"
            f"custom_data={{{TAG}:{entry.get('go', entry['id'])}}},"
            f'lodestone_tracker={{target:{{pos:[I;{target[0]},{target[1]},{target[2]}],dimension:"minecraft:overworld"}},'
            "tracked:false},"
            "unbreakable={}]")


ATLAS = 0  # the custom data of the atlas compass


def atlas_item(landing) -> str:
    """The one compass a player carries: it points at the sky atlas, and right-clicking
    it goes to the atlas's landing pad, where a portal leads to every build."""
    entry = {"id": ATLAS, "go": ATLAS, "name": "Atlas", "lo": list(landing), "hi": list(landing)}
    made = item(entry)
    name = json.dumps({"text": "Atlas: every build", "color": "gold", "italic": False})
    return re.sub(r"custom_name=\{[^}]*\}", lambda m: "custom_name=" + name, made, count=1)


F1_ATLAS = -1  # the custom data of the F1 atlas compass (build numbers are positive)


def f1_atlas_item(landing) -> str:
    """The F1 atlas compass: it points at the F1 atlas, and right-clicking it goes to
    its landing pad, where a station leads to every circuit."""
    entry = {"id": F1_ATLAS, "go": F1_ATLAS, "name": "F1 atlas", "lo": list(landing), "hi": list(landing)}
    name = json.dumps({"text": "F1 atlas: every circuit", "color": "gold", "italic": False})
    return re.sub(r"custom_name=\{[^}]*\}", lambda m: "custom_name=" + name, item(entry), count=1)


def give(rcon, player: str, entries) -> int:
    """Give `player` a compass for each entry. Returns how many went in."""
    n = 0
    for entry in entries:
        if rcon.command(f"give {player} {item(entry)} 1").startswith("Gave"):
            n += 1
    return n


def setup(rcon) -> None:
    rcon.command(f"scoreboard objectives add {USED} minecraft.used:minecraft.carrot_on_a_stick")


def used(rcon, player: str) -> int | None:
    """The build a player just right-clicked a compass for, or None."""
    got = re.search(r"has (\d+) \[", rcon.command(f"scoreboard players get {player} {USED}"))
    if not got or got[1] == "0":
        return None
    rcon.command(f"scoreboard players set {player} {USED} 0")
    slot = re.search(r"data: (\d+)", rcon.command(f"data get entity {player} SelectedItemSlot"))
    if not slot:
        return None
    reply = rcon.command(f'data get entity {player} Inventory[{{Slot:{slot[1]}b}}].components."minecraft:custom_data".{TAG}')
    found = re.search(r"data: (-?\d+)", reply)
    return int(found[1]) if found else None
