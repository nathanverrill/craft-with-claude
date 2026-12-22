"""Play a reconstructed event in Minecraft: every car moves on its own, timed by the server, offline.

    PYTHONPATH=app python3 mvp/playback/minecraft.py <session> <placement.json> [--from T] [--seconds N]
        [--follow DRIVER]

Writes a datapack: one function per 0.2 s, each moving every car (an item_display of its
team colour) to where it was, gliding over the 0.2 s (teleport_duration 4), and scheduling
the next. Python starts it and exits; the server plays the rest. `function replay:end` stops it.
The player watches in spectator mode, riding the followed car.
"""
import csv, json, shutil, sys, time
from pathlib import Path

D = Path(__file__).resolve().parents[1] / "data"
STEP = 4          # ticks between waypoints: 0.2 s, every second 10 Hz row
CONCRETE = {"white": "F0F0F0", "orange": "E06100", "magenta": "A9309F", "light_blue": "2489C7",
            "yellow": "F0AF15", "lime": "5EA918", "pink": "D5658E", "gray": "36393D", "light_gray": "7D7D73",
            "cyan": "157788", "purple": "64209C", "blue": "2D2F8F", "brown": "603C20", "green": "495B24",
            "red": "8E2020", "black": "080A0F"}


def concrete(hexcol):
    h = (hexcol or "FFFFFF").lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return min(CONCRETE, key=lambda k: sum((a - int(CONCRETE[k][i:i + 2], 16)) ** 2
                                           for a, i in zip((r, g, b), (0, 2, 4)))) + "_concrete"


def arg(name, default=None):
    return sys.argv[sys.argv.index(name) + 1] if name in sys.argv else default


def main():
    key, pl = sys.argv[1], json.loads(Path(sys.argv[2]).read_text())
    ev = D / "event" / key
    movers = {r["id"]: r for r in csv.DictReader(open(ev / "movers.csv"))}
    t_from = float(arg("--from", 0))
    secs = float(arg("--seconds", 1e9))
    follow = arg("--follow")
    sc, X, Z, Y = pl["scale"], pl["x"], pl["z"], pl["y"]
    half_h = pl.get("car_height_m", 1.0) / sc / 2

    def block(r):
        return (X + float(r["east"]) / sc, Y + float(r["up"]) / sc + 1 + half_h, Z - float(r["north"]) / sc,
                (180 + float(r["heading"])) % 360)

    steps, chunks = {}, set()
    every = round(STEP / 20 * 10)      # rows are 10 Hz
    for f in sorted(ev.glob("tracks/*.csv")):
        drv = f.stem
        for r in csv.DictReader(open(f)):
            t = float(r["t"])
            if t < t_from or t > t_from + secs or round(t * 10) % every:
                continue
            x, y, z, yaw = block(r)
            k = round((t - t_from) * 10) // every
            steps.setdefault(k, []).append(f"tp @e[tag=car{drv},limit=1] {x:.2f} {y:.2f} {z:.2f} {yaw:.0f} 0")
            chunks.add((int(x) >> 4, int(z) >> 4))
    n = max(steps) + 1

    import os
    os.chdir(Path(__file__).resolve().parents[2] / "app")   # the bridge finds its settings from app/
    sys.path.insert(0, ".")
    from bridge import worlds
    from bridge.common import connect, load_env
    load_env()
    rc = connect()
    player = rc.command("list").split(":", 1)[-1].strip().split(",")[0].strip()
    pack = Path(worlds.pack_dir()).with_name("tmp_replay")
    shutil.rmtree(pack, ignore_errors=True)
    fn = pack / "data" / "replay" / "function"
    (fn / "s").mkdir(parents=True)
    (pack / "pack.mcmeta").write_text(json.dumps({"pack": {"description": "replay", "pack_format": 99,
                                                           "supported_formats": [0, 999]}}))
    first = {}
    for k in sorted(steps):
        for line in steps[k]:
            first.setdefault(line.split("tag=car")[1].split(",")[0], line.split("] ")[1])
    start = ["kill @e[tag=replay]"]
    start += [f"forceload add {cx * 16} {cz * 16}" for cx, cz in sorted(chunks)]
    for drv, pos in first.items():
        m = movers.get(drv, {})
        start.append(f"summon item_display {pos.rsplit(' ', 2)[0]} {{Tags:[replay,car{drv}],teleport_duration:{STEP},"
                     f"item:{{id:\"minecraft:{concrete(m.get('colour'))}\"}},item_display:\"none\","
                     f"transformation:{{left_rotation:[0f,0f,0f,1f],right_rotation:[0f,0f,0f,1f],translation:[0f,0f,0f],"
                     f"scale:[{2 / sc:.1f}f,{1 / sc:.1f}f,{5.6 / sc:.1f}f]}}}}")
    if follow and player:
        start += [f"gamemode spectator {player}", f"tp {player} @e[tag=car{follow},limit=1]",
                  f"spectate @e[tag=car{follow},limit=1] {player}"]
    start.append("schedule function replay:s/0 1t")
    (fn / "start.mcfunction").write_text("\n".join(start) + "\n")
    (fn / "end.mcfunction").write_text("kill @e[tag=replay]\nforceload remove all\n"
                                       + (f"spectate @s\ngamemode creative {player}\n" if player else ""))
    for k in range(n):
        body = ["execute unless entity @e[tag=replay,limit=1] run return 0"] + steps.get(k, [])
        if k % (20 // STEP) == 0:
            s = t_from + k * STEP / 20
            body.append(f'title @a actionbar {{"text":"{int(s // 3600)}:{int(s % 3600 // 60):02d}:{int(s % 60):02d}"}}')
        body.append(f"schedule function replay:s/{k + 1} {STEP}t" if k + 1 < n else "function replay:end")
        (fn / "s" / f"{k}.mcfunction").write_text("\n".join(body) + "\n")
    old = rc.sock.gettimeout()
    rc.sock.settimeout(300)
    t = time.time()
    rc.command("reload")
    rc.command("function replay:start")
    rc.sock.settimeout(old)
    print(f"replay {key}: {len(first)} cars, {n} steps ({n * STEP / 20:.0f} s), {len(chunks)} chunks, "
          f"reload {time.time() - t:.0f} s, following {follow or 'nobody'}; stop with: function replay:end")


main()
