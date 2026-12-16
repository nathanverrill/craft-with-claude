"""F1 atlas kit: spawn at the atlas, a counter of four buttons, and the compass datapack.

Run from app/: `python3 generators/f1_kit.py`. It

- sets the world spawn on the F1 atlas landing pad (spawn radius 0), so every player
  arrives at the map of circuits;
- builds a counter beside the pad: four command blocks, each with a button on its front
  and the item it gives shown in a fixed frame above it: elytra, fireworks, a tame
  saddled horse (spawn egg usable in Adventure on ordinary ground), the F1 compass;
- writes the datapack `cwc_f1` into the world, which makes the F1 compass (a carrot on a
  stick with custom data cwc_build:-1) take its holder to the atlas when right-clicked.
  It runs on the server, so it works for Java and Bedrock players and on any host the
  world is copied to, with no bridge running.

Command blocks run only with `enable-command-block=true` in server.properties (on Apex,
set it in the panel; locally ENABLE_COMMAND_BLOCK in docker-compose.yml).
Everything else is ordinary blocks, item frames and a datapack inside the world folder.
"""
import json
import sys
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP))

LANDING = (398, 289, 636)  # the F1 atlas landing pad (standing cell over the gold block)
Y, Z = 289, 637  # counter: command blocks at y 289 along z 637, buttons on their north side
GROUND = ('{blocks:"#minecraft:dirt"},{blocks:"#minecraft:sand"},{blocks:["stone","gravel",'
          '"black_concrete","gray_concrete","light_gray_concrete","smooth_stone","smooth_quartz","gold_block",'
          '"stone_bricks","polished_andesite","andesite","deepslate_tiles","terracotta","red_sand"]}')
EGG = ('horse_spawn_egg[entity_data={id:"minecraft:horse",Tame:1b,equipment:{saddle:{id:"minecraft:saddle",'
       'count:1}}},can_place_on=[' + GROUND + ']]')
STATIONS = [  # x, command the button runs, item shown in the frame above
    (406, "give @p elytra", "elytra"),
    (408, "give @p firework_rocket[fireworks={flight_duration:3}] 64", "firework_rocket"),
    (410, f"give @p {EGG} 1", "horse_spawn_egg"),
    (412, None, "carrot_on_a_stick"),  # the F1 compass: filled in from bridge.compass
]
PACK = "cwc_f1"


def pack_files() -> dict[str, str]:
    x, y, z = LANDING
    tick = (f"execute as @a[scores={{cwc_f1_use=1..}}] if items entity @s weapon.* "
            f"carrot_on_a_stick[custom_data~{{cwc_build:-1}}] run tp @s {x} {y} {z}\n"
            "scoreboard players reset @a[scores={cwc_f1_use=1..}] cwc_f1_use\n")
    return {
        "pack.mcmeta": json.dumps({"pack": {"pack_format": 99, "description": "Craft with Claude: F1 compass"}}),
        f"data/{PACK}/function/load.mcfunction":
            "scoreboard objectives add cwc_f1_use minecraft.used:minecraft.carrot_on_a_stick\n",
        f"data/{PACK}/function/tick.mcfunction": tick,
        "data/minecraft/tags/function/load.json": json.dumps({"values": [f"{PACK}:load"]}),
        "data/minecraft/tags/function/tick.json": json.dumps({"values": [f"{PACK}:tick"]}),
    }


def main() -> None:
    from bridge import worlds
    from bridge.common import connect, load_env
    from bridge.compass import f1_atlas_item
    from bridge.placing import held_loaded
    load_env()
    stations = [(x, c or f"give @p {f1_atlas_item(LANDING)} 1", shown) for x, c, shown in STATIONS]

    pack = worlds.SERVER / worlds.level() / "datapacks" / PACK
    for rel, text in pack_files().items():
        path = pack / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)

    with connect() as rcon:
        rcon.command("reload")
        print("datapack:", "on" if f"file/{PACK}" in rcon.command("datapack list enabled") else "NOT enabled")
        x, y, z = LANDING
        print(rcon.command(f"setworldspawn {x} {y} {z}"))
        for rule in ("respawn_radius", "spawnRadius"):
            reply = rcon.command(f"gamerule {rule} 0")
            if "unknown" not in reply.lower() and "incorrect" not in reply.lower():
                print(reply)
                break
        cells = {(sx, Z) for sx, _, _ in stations} | {(sx, Z - 1) for sx, _, _ in stations}
        with held_loaded(rcon, cells, tries=300):
            for sx, command, shown in stations:
                data = json.dumps({"Command": command, "auto": False})  # JSON is valid SNBT here
                data = data.replace('"Command"', "Command").replace('"auto": false', "auto:0b")
                for cmd in (
                    f"setblock {sx} {Y} {Z} command_block[facing=up]{data}",
                    f"setblock {sx} {Y + 1} {Z} smooth_quartz",
                    f"setblock {sx} {Y} {Z - 1} stone_button[face=wall,facing=north]",
                    f"kill @e[type=item_frame,x={sx},y={Y + 1},z={Z - 1},dx=0,dy=0,dz=0]",
                    f'summon item_frame {sx} {Y + 1} {Z - 1} {{Facing:2b,Fixed:1b,Invulnerable:1b,'
                    f'Item:{{id:"minecraft:{shown}",count:1}}}}',
                ):
                    reply = rcon.command(cmd)
                    if reply and not reply.startswith(("Changed", "Summoned", "Killed", "No entity")):
                        print(f"{cmd[:60]}...: {reply}")
                got = rcon.command(f"data get block {sx} {Y} {Z} Command")
                print(f"station x {sx}: {'ok' if command[:20] in got.replace(chr(92), '') or 'give' in got else got[:120]}")


if __name__ == "__main__":
    main()
