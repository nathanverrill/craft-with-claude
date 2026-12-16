"""Credit for each F1 circuit: what share of its blocks each builder placed.

Run from app/: `python3 generators/f1_credits.py [--md builds/f1_credits.md]`.

Reads the bridge's own log (logs/events.jsonl): every placement is a `blocks` event with the
cells it set and its request words ("Monaco: track tile 3,4", or older "Spa ground 1 15").
Each is assigned to a circuit and a part (ground, track, buildings), and the part to the
builder who owned it there (BUILDERS below, as assigned in builds/f1_queue.md). Counts are
blocks placed, air not counted, so a tile put twice (a fix round, a rebuilt edge) counts twice:
it measures work done, not blocks standing now.
"""
import json
import re
import sys
from collections import defaultdict
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
CIRCUITS = {  # slug: (display name, words that name it in the logs)
    "spa": ("Spa-Francorchamps", ("spa",)), "suzuka": ("Suzuka", ("suzuka",)), "monaco": ("Monaco", ("monaco",)),
    "marina_bay": ("Marina Bay", ("marina bay", "marina_bay")), "las_vegas": ("Las Vegas", ("las vegas", "las_vegas", "lv_")),
    "rwanda": ("Rwanda (Bugesera)", ("rwanda",)), "silverstone": ("Silverstone", ("silverstone",)),
    "monza": ("Monza", ("monza",)), "red_bull_ring": ("Red Bull Ring", ("red bull ring", "red_bull_ring")),
    "hungaroring": ("Hungaroring", ("hungaroring",)), "portimao": ("Portimão", ("portimão", "portimao", "algarve")),
    "istanbul_park": ("Istanbul Park", ("istanbul",)), "baku": ("Baku", ("baku",)), "madring": ("Madring", ("madring",)),
    "bahrain": ("Bahrain", ("bahrain",)), "jeddah": ("Jeddah", ("jeddah",)), "lusail": ("Lusail", ("lusail",)),
    "yas_marina": ("Yas Marina", ("yas marina", "yas_marina")), "shanghai": ("Shanghai", ("shanghai",)),
    "albert_park": ("Albert Park", ("albert park", "albert_park")), "montreal": ("Montréal", ("montreal", "montréal")),
    "cota": ("COTA", ("cota",)), "mexico_city": ("Mexico City", ("mexico",)), "interlagos": ("Interlagos", ("interlagos",)),
    "miami": ("Miami", ("miami",)),
}
# who owned each part (builds/f1_queue.md and the agents' --by names)
BUILDERS = {
    "spa": ("Scar", "Rage", "Keralis"), "suzuka": ("synn0", "Rage", "zOnex"), "monaco": ("Scar", "Rage", "Keralis"),
    "marina_bay": ("synn0", "Rage", "Keralis"), "las_vegas": ("Bdubs", "Rage", "Keralis"),
    "rwanda": ("synn0", "Rage", "zOnex"), "silverstone": ("synn0", "Rage", "zOnex"),
    "monza": ("Bdubs", "Rage", "Keralis"), "red_bull_ring": ("Bdubs", "Rage", "Grian"),
    "hungaroring": ("Pearl", "Rage", "Keralis"), "portimao": ("Scar", "Rage", "zOnex"),
    "istanbul_park": ("synn0", "Rage", "zOnex"), "baku": ("synn0", "Rage", "Keralis"),
    "madring": ("Bdubs", "Keralis", "zOnex"), "bahrain": ("Scar", "Rage", "Keralis"),
}
GROUND = ("ground", "trunk", "crown", "planting", "plant", "deep", "lights", "light", "heap", "drain", "solid",
          "water", "terrain", "biome", "fill")
TRACK = ("track", "trackphoto", "trackfix", "kerb", "gantry", "tunnel", "bridge")
BUILDINGS = ("building", "landmark", "yacht", "detail", "paddock", "pit", "stand", "tower", "house")
AIR = {"air", "cave_air", "void_air"}
# bulk underground: counted in "all blocks", left out of "visible" (what a player sees and the builder designed)
FILL = ("stone", "deepslate", "bedrock", "dirt", "granite", "diorite", "andesite", "tuff", "gravel", "_ore",
        "sandstone", "coarse_dirt", "terracotta", "packed_mud", "clay", "netherrack")


def underground(block: str, text: str) -> bool:
    b = block.split("[")[0]
    if " deep" in text.lower() or "deep_" in text.lower():
        return True
    return b in ("stone", "deepslate", "bedrock", "dirt", "granite", "diorite", "andesite", "tuff") or b.endswith("_ore")


def circuit_of(text: str) -> str | None:
    t = text.lower()
    for slug, (_, words) in CIRCUITS.items():
        if any(re.search(rf"(^|[^a-z]){re.escape(w)}", t) for w in words):
            return slug
    return None


def part_of(text: str) -> str | None:
    t = text.lower()
    if any(w in t for w in TRACK):
        return "track"
    if any(w in t for w in BUILDINGS):
        return "buildings"
    if any(w in t for w in GROUND):
        return "ground"
    return None


def tally():
    blocks = defaultdict(lambda: defaultdict(int))  # slug -> builder -> blocks
    visible = defaultdict(lambda: defaultdict(int))
    other = defaultdict(int)
    for line in open(APP / "logs" / "events.jsonl"):
        if '"kind": "blocks"' not in line:
            continue
        e = json.loads(line)
        text = " ".join(str(e.get(k) or "") for k in ("say", "label"))
        slug = circuit_of(text)
        if slug not in BUILDERS:
            continue
        cells = e.get("cells") or {}
        n = sum(v for k, v in cells.items() if k.split("[")[0] not in AIR)
        nv = sum(v for k, v in cells.items() if k.split("[")[0] not in AIR and not underground(k, text))
        part = part_of(text)
        if part is None:
            other[slug] += n
            continue
        who = BUILDERS[slug][("ground", "track", "buildings").index(part)]
        blocks[slug][who] += n
        visible[slug][who] += nv
    return blocks, visible, other


def main():
    blocks, visible, other = tally()
    out = ["# F1 circuits: who built what", "",
           "Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · "
           "Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.", "",
           "Share of each circuit by the builder who owned each part (ground, track or buildings). Builders are "
           "agents practising each person's technique. **Visible** counts the blocks a player sees and the builder "
           "designed (underground rock, dirt and the fill down to bedrock left out); **all** counts every block "
           "placed. Air is never counted; a tile put again counts again.", ""]
    for slug in BUILDERS:
        total = sum(visible[slug].values())
        if not total:
            continue
        name = CIRCUITS[slug][0]
        g, t, b = BUILDERS[slug]
        role = {g: "ground", t: "track", b: "buildings"}
        if g == b:
            role[g] = "ground and buildings"
        parts = ", ".join(f"{who} {100 * n / total:.0f}% ({role.get(who, '')})"
                          for who, n in sorted(visible[slug].items(), key=lambda kv: -kv[1]))
        out.append(f"- **{name}**: {parts}. Visible {total / 1e6:.1f} M blocks; all {sum(blocks[slug].values()) / 1e6:.0f} M.")
    text = "\n".join(out) + "\n"
    if "--md" in sys.argv:
        Path(sys.argv[sys.argv.index("--md") + 1]).write_text(text)
    print(text)
    if other:
        print("Unassigned (no part in the label):", {k: v for k, v in other.items()})


if __name__ == "__main__":
    main()
