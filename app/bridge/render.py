"""Path-traced stills of the world with Chunky (https://chunky-dev.github.io/docs/), headless.

    python3 -m bridge render --camera out/monaco_camera.json --shot hairpin --spp 512 --size 1920x1080

Chunky is an optional external tool, not part of the bridge: it lives in downloads/chunky/
(gitignored), with its own settings home and the Minecraft client jar for textures:

    java -Dchunky.home=app/downloads/chunky/home -jar app/downloads/chunky/chunky-2.4.6.jar --updateAlpha
    java -Dchunky.home=app/downloads/chunky/home -jar app/downloads/chunky/chunky-2.4.6.jar -download-mc 26.3

Chunky never reads the world the server is writing: the server's save is flushed (when it runs),
then only the region files around the camera, and level.dat, are copied to a scratch world
(out/render/world/, the classic `region/` layout Chunky reads), and Chunky renders that copy.

The camera file: {"shots": [{"name", "x", "y", "z", "yaw", "pitch", "fov",
"sun_azimuth_deg", "sun_altitude_deg"}]}, yaw and pitch as Minecraft gives them (yaw 0 looks
south (+z), 90 west (-x); pitch positive looks down), fov the vertical field of view in degrees,
sun_azimuth_deg a compass bearing to the sun (0 north, 90 east, 180 south, 270 west).
"""

import json
import math
import os
import shutil
import subprocess
import sys
import time
import re
from pathlib import Path

from .common import START, shown

CHUNKY_DIR = Path("downloads/chunky")
CHUNKY_HOME = CHUNKY_DIR / "home"
RENDER_DIR = Path("out/render")
RADIUS = 200  # blocks around the camera whose chunks are loaded


def find_java() -> str | None:
    for candidate in (os.environ.get("CHUNKY_JAVA"), "/opt/homebrew/opt/openjdk@25/bin/java",
                      "/opt/homebrew/opt/openjdk@21/bin/java", "/opt/homebrew/opt/openjdk@17/bin/java",
                      "/opt/homebrew/opt/openjdk/bin/java"):  # Homebrew's unversioned one is new; a PATH java may be 11
        if candidate and Path(candidate).is_file():
            return candidate
    return shutil.which("java")


def core_version(jar: str) -> tuple:
    """`chunky-core-2.5.0-SNAPSHOT.495.g5acb6c2.jar` -> (2, 5, 0, 495): by number, not file date (the
    launcher fetches the stable core and the snapshot together, and only the snapshot reads 26.x)."""
    return tuple(int(n) for n in re.findall(r"(?<![a-z])\d+", jar.removeprefix("chunky-core-").removesuffix(".jar")))


def find_chunky() -> list[Path] | None:
    """The class path of the newest Chunky core the launcher has fetched into its home's lib/
    (run directly, so the heap size given here is the one used)."""
    lib = CHUNKY_HOME / "lib"
    cores = sorted(lib.glob("chunky-core-*.jar"), key=lambda p: core_version(p.name))
    if not cores:
        return None
    others = [p for p in lib.glob("*.jar") if not p.name.startswith("chunky-core-")]
    return [p.resolve() for p in [cores[-1], *sorted(others)]]


def chunky_view(yaw_deg: float, pitch_deg: float) -> tuple[float, float]:
    """Minecraft yaw/pitch (degrees) to Chunky's camera yaw/pitch (radians).

    Chunky looks along (-cos yaw * sin(-pitch), -cos(-pitch), sin yaw * sin(-pitch)): pitch 0 is
    straight down, -pi/2 level, -pi straight up; level yaw 0 is -x, pi/2 is +z.
    Minecraft looks along (-sin yaw * cos pitch, -sin pitch, cos yaw * cos pitch)."""
    pitch = max(-90.0, min(90.0, pitch_deg))
    return math.pi / 2 - math.radians(yaw_deg), math.radians(pitch) - math.pi / 2


def chunky_direction(yaw: float, pitch: float) -> tuple[float, float, float]:
    """The way a Chunky camera looks (its transform applied to (0, 0, 1)), for tests and checks."""
    s = math.sin(-pitch)
    return (-math.cos(yaw) * s, -math.cos(pitch), math.sin(yaw) * s)


def minecraft_direction(yaw_deg: float, pitch_deg: float) -> tuple[float, float, float]:
    y, p = math.radians(yaw_deg), math.radians(pitch_deg)
    return (-math.sin(y) * math.cos(p), -math.sin(p), math.cos(y) * math.cos(p))


def chunky_sun(azimuth_deg: float, altitude_deg: float) -> tuple[float, float]:
    """Compass bearing to the sun (0 north = -z, 90 east = +x) to Chunky's sun azimuth, which
    points the sun along (cos az, -, sin az); altitude stays an angle above the horizon."""
    return (math.radians(azimuth_deg) - math.pi / 2) % (2 * math.pi), math.radians(altitude_deg)


def chunks_around(x: float, z: float, radius: int = RADIUS) -> list[list[int]]:
    """Every chunk whose square comes within `radius` blocks of (x, z)."""
    cx0, cx1 = math.floor((x - radius) / 16), math.floor((x + radius) / 16)
    cz0, cz1 = math.floor((z - radius) / 16), math.floor((z + radius) / 16)
    out = []
    for cx in range(cx0, cx1 + 1):
        for cz in range(cz0, cz1 + 1):
            dx = max(cx * 16 - x, 0, x - (cx * 16 + 16))
            dz = max(cz * 16 - z, 0, z - (cz * 16 + 16))
            if dx * dx + dz * dz <= radius * radius:
                out.append([cx, cz])
    return out


def regions_for(chunks: list[list[int]]) -> list[tuple[int, int]]:
    return sorted({(cx >> 5, cz >> 5) for cx, cz in chunks})


def parse_size(value: str) -> tuple[int, int]:
    w, _, h = value.lower().partition("x")
    if not (w.isdigit() and h.isdigit()) or int(w) < 16 or int(h) < 16:
        raise SystemExit(f"--size is WIDTHxHEIGHT, e.g. 1920x1080, not {value!r}")
    return int(w), int(h)


def sun_colour(altitude: float) -> dict:
    """White high up, warming toward orange as the sun gets low (golden hour under about 20 degrees)."""
    warm = max(0.0, min(1.0, (20.0 - altitude) / 15.0))
    return {"red": 1.0, "green": round(1.0 - 0.18 * warm, 3), "blue": round(1.0 - 0.42 * warm, 3)}


def scene_json(shot: dict, name: str, world: str, size: tuple[int, int], spp: int,
               radius: int = RADIUS) -> dict:
    """A Chunky scene description for one shot of the camera file."""
    for key in ("x", "y", "z", "yaw", "pitch"):
        if key not in shot:
            raise SystemExit(f"Shot {shot.get('name', '?')!r} has no {key!r}")
    yaw, pitch = chunky_view(float(shot["yaw"]), float(shot["pitch"]))
    sun_az, sun_alt = chunky_sun(float(shot.get("sun_azimuth_deg", 135)),
                                 float(shot.get("sun_altitude_deg", 40)))
    return {
        "sdfVersion": 10,
        "name": name,
        "width": size[0],
        "height": size[1],
        "exposure": float(shot.get("exposure", 1.0)),
        "postprocess": "GAMMA",
        "outputMode": "PNG",
        "renderTime": 0,
        "spp": 0,
        "sppTarget": spp,
        "rayDepth": 5,
        "pathTrace": True,
        "dumpFrequency": 0,
        "saveSnapshots": False,
        "emittersEnabled": True,
        "emitterIntensity": 13.0,
        "sunEnabled": True,
        "stillWater": False,
        "biomeColorsEnabled": True,
        "transparentSky": False,
        "world": {"path": world, "dimension": 0},
        # the whole build height: Chunky's default starts at y 0, and Monaco's sea and quays sit below it
        "yClipMin": -64, "yClipMax": 320, "yMin": -64, "yMax": 320,
        "camera": {
            "name": "camera 1",
            "position": {"x": float(shot["x"]), "y": float(shot["y"]), "z": float(shot["z"])},
            "orientation": {"roll": 0.0, "pitch": pitch, "yaw": yaw},
            "projectionMode": "PINHOLE",
            "fov": float(shot.get("fov", 70)),
            "dof": "Infinity",
            "focalOffset": 2.0,
        },
        "sun": {"altitude": sun_alt, "azimuth": sun_az, "intensity": 1.25,
                "color": sun_colour(float(shot.get("sun_altitude_deg", 40))), "drawTexture": True},
        "sky": {"skyMode": "SIMULATED", "mode": "SIMULATED", "simulatedSky": shot.get("sky", "Nishita"), "skyLight": 1.0,
                "cloudsEnabled": bool(shot.get("clouds", False)), "cloudSize": 64,
                "cloudOffset": {"x": 0.0, "y": float(shot.get("cloud_height", 300)), "z": 0.0}},
        # haze for depth: Chunky's uniform fog, pale blue
        "fog": {"mode": "UNIFORM" if shot.get("haze") else "NONE", "uniformDensity": float(shot.get("haze", 0.0)),
                "skyFogDensity": 1.0, "layers": [], "fastFog": True,
                "color": {"red": 0.78, "green": 0.85, "blue": 0.95}},
        "chunkList": chunks_around(float(shot["x"]), float(shot["z"]), radius),
    }


def strip_status_beacons(region_dir: Path) -> int:
    """Take status beacons (a beacon on a 3x3 iron base, stained glass on top) out of the render's
    copy of the world, so a request open in the game while the render runs never shows as a beam.
    The real world is not touched."""
    from . import anvil, beacons
    from .region import World
    rs = [tuple(int(v) for v in f.name.split(".")[1:3]) for f in region_dir.glob("r.*.mca")]
    if not rs:
        return 0
    found = beacons.find(region_dir, min(r[0] for r in rs) * 512, min(r[1] for r in rs) * 512,
                         max(r[0] for r in rs) * 512 + 511, max(r[1] for r in rs) * 512 + 511)
    if not found:
        return 0
    w = World(region_dir)
    cells = {}
    for x, y, z in found:
        top = w.block(x, y + 1, z).split("[")[0]
        base = [w.block(x + a, y - 1, z + b).split("[")[0] for a in (-1, 0, 1) for b in (-1, 0, 1)]
        if top not in beacons.GLASS and base.count("iron_block") < 9:
            continue  # a beacon someone built on purpose: leave it
        cells[(x, y, z)] = "minecraft:air"
        if top in beacons.GLASS:
            cells[(x, y + 1, z)] = "minecraft:air"
        for a in (-1, 0, 1):
            for b in (-1, 0, 1):
                if w.block(x + a, y - 1, z + b).split("[")[0] == "iron_block":
                    cells[(x + a, y - 1, z + b)] = "minecraft:air"
    if cells:
        writer = anvil.Writer(region_dir)
        writer.write(cells, keep_before=False)
        writer.save()
    return len({c for c in cells if cells[c] == 'minecraft:air'} & set(found))


def copy_world(regions: list[tuple[int, int]], dest: Path) -> int:
    """Copy the region files (and level.dat) the shot needs into a scratch world. The server's
    save is flushed first if it runs. Returns how many region files were copied."""
    from . import worlds
    from .common import connect
    from .rcon import RconError
    try:
        with connect() as rcon:
            rcon.command("save-all flush")
    except (RconError, OSError):
        pass  # the server is stopped: the files on disk are already whole
    src = Path(os.environ.get("WORLD_REGION_DIR") or worlds.region_dir())
    level_dat = Path(worlds.SERVER) / worlds.level() / "level.dat"
    if not src.is_dir() or not level_dat.is_file():
        raise SystemExit(f"No saved world {worlds.level()} to render (run `python3 -m bridge world`)")
    if dest.exists():
        shutil.rmtree(dest)
    (dest / "region").mkdir(parents=True)
    shutil.copy2(level_dat, dest / "level.dat")
    copied = 0
    for rx, rz in regions:
        f = src / f"r.{rx}.{rz}.mca"
        if f.is_file():
            shutil.copy2(f, dest / "region" / f.name)
            copied += 1
    return copied


def cmd_render(args) -> None:
    java, chunky = find_java(), find_chunky()
    if not java or not chunky:
        raise SystemExit("Chunky is not installed (an optional tool for path-traced stills). It goes in "
                         "app/downloads/chunky/: download chunky-<version>.jar (the launcher) from "
                         "github.com/chunky-dev/chunky/releases there, then run it with "
                         "-Dchunky.home=app/downloads/chunky/home --updateAlpha (the core, into home/lib/) "
                         "and -download-mc <version> (textures). "
                         "Needs Java 17 or newer (set CHUNKY_JAVA to choose one).")
    if not (CHUNKY_HOME / "resources" / "minecraft.jar").is_file():
        raise SystemExit("Chunky has no Minecraft textures: run it once with "
                         "-Dchunky.home=app/downloads/chunky/home -download-mc 26.3")
    if bool(args.set) == bool(args.camera):
        raise SystemExit("Give --camera FILE --shot NAME for one still, or --set FILE for every shot in a set")
    if args.camera and not args.shot:
        raise SystemExit("--camera needs --shot NAME (or use --set FILE to render every shot)")
    size = parse_size(args.size)
    if args.camera:
        camera = _start_path(args.camera)
        shot = _pick(load_shots(camera), args.shot, camera)
        name = safe_name(args.shot)
        out = _start_path(args.out) if args.out else Path("out") / f"{name}.png"
        render_shot(java, chunky, shot, name, out, size, args.spp,
                    args.radius or shot.get("radius", RADIUS), args.threads, args.memory)
        return
    camera = _start_path(args.set)
    shots = load_shots(camera)
    if args.shot:
        shots = [_pick(shots, n.strip(), camera) for n in args.shot.split(",")]
    out_dir = _start_path(args.out_dir) if args.out_dir else RENDER_DIR / "set" / camera.stem
    out_dir.mkdir(parents=True, exist_ok=True)
    times = {}
    for i, shot in enumerate(shots, 1):
        name = safe_name(str(shot.get("name", "")))
        print(f"[{i}/{len(shots)}] {name}", flush=True)
        times[name] = round(render_shot(java, chunky, shot, name, out_dir / f"{name}.png", size, args.spp,
                                        args.radius or shot.get("radius", RADIUS), args.threads, args.memory))
    (out_dir / "set.json").write_text(json.dumps(set_manifest(camera, shots, size, args.spp, times), indent=2) + "\n")
    print(f"Rendered {len(shots)} shot(s) of {camera.name} into {shown(out_dir)} (set.json records the camera set)")


def _start_path(value: str) -> Path:
    path = Path(value)
    return path if path.is_absolute() else START / path


def safe_name(name: str) -> str:
    return "".join(c if c.isalnum() or c in "-_" else "_" for c in name)


def load_shots(camera: Path) -> list[dict]:
    shots = json.loads(camera.read_text()).get("shots", [])
    names = [s.get("name") for s in shots]
    if len(set(names)) != len(names) or not all(names):
        raise SystemExit(f"Every shot in {camera.name} needs its own name")
    return shots


def _pick(shots: list[dict], name: str, camera: Path) -> dict:
    for s in shots:
        if s.get("name") == name:
            return s
    raise SystemExit(f"No shot {name!r} in {camera.name}: " + ", ".join(str(s.get("name")) for s in shots))


def set_manifest(camera: Path, shots: list[dict], size: tuple[int, int], spp: int, times: dict) -> dict:
    """What a rendered set was made from: the camera file's hash names the baseline, so two
    rounds are comparable only when the hashes match (a new or moved shot is a new baseline)."""
    import hashlib
    from datetime import datetime, timezone
    return {"camera_set": shown(camera), "sha256": hashlib.sha256(camera.read_bytes()).hexdigest(),
            "shots": [s["name"] for s in shots], "size": f"{size[0]}x{size[1]}", "spp": spp,
            "rendered_utc": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"), "seconds": times}


def render_shot(java: str, chunky: list[Path], shot: dict, name: str, out: Path, size: tuple[int, int],
                spp: int, radius: int, threads: int | None, memory: str) -> float:
    """Render one shot with Chunky into `out`; returns the seconds it took."""
    scenes = (RENDER_DIR / "scenes").resolve()
    world = (RENDER_DIR / "world").resolve()
    scene = scene_json(shot, name, str(world), size, spp, radius)
    regions = regions_for(scene["chunkList"])
    copied = copy_world(regions, world)
    gone = strip_status_beacons(world / "region")
    if gone:
        print(f"Left {gone} status beacon(s) out of the render (they mark open requests in the game).", flush=True)
    scenes.mkdir(parents=True, exist_ok=True)
    for old in scenes.glob(f"{name}.*"):
        old.unlink()  # a fresh scene: no octree or samples from a camera that moved
    snapshots = scenes / "snapshots"
    if snapshots.is_dir():
        for old in snapshots.glob(f"{name}-*.png"):
            old.unlink()
    (scenes / f"{name}.json").write_text(json.dumps(scene, indent=2))
    print(f"Rendering {name}: {len(scene['chunkList'])} chunks from {copied} region files, "
          f"{size[0]}x{size[1]} at {spp} spp")
    started = time.monotonic()
    # -f: a new scene has no saved octree yet; -reload-chunks builds it from the world copy.
    cmd = [java, f"-Xmx{memory}", f"-Dchunky.home={CHUNKY_HOME.resolve()}",
           "-cp", os.pathsep.join(map(str, chunky)), "se.llbit.chunky.main.Chunky",
           "-scene-dir", str(scenes), "-reload-chunks", "-f", "-render", name]
    if threads:
        cmd[-2:-2] = ["-threads", str(threads)]
    log = (scenes / f"{name}.log").open("w")
    result = subprocess.run(cmd, stdout=log, stderr=subprocess.STDOUT)
    log.close()
    elapsed = time.monotonic() - started
    pngs = sorted(snapshots.glob(f"{name}-*.png"), key=lambda p: p.stat().st_mtime) if snapshots.is_dir() else []
    if result.returncode != 0 or not pngs:
        tail = (scenes / f"{name}.log").read_text().splitlines()[-15:]
        raise SystemExit(f"Chunky failed (exit {result.returncode}); its log is "
                         f"{shown(scenes / (name + '.log'))}:\n" + "\n".join(tail))
    out.parent.mkdir(parents=True, exist_ok=True)
    shutil.copy2(pngs[-1], out)
    print(f"Wrote {shown(out)} in {elapsed:.0f} s")
    sys.stdout.flush()
    return elapsed


def add_parser(sub) -> None:
    p = sub.add_parser("render", help="a path-traced still of the world with Chunky (optional, "
                                      "in app/downloads/chunky/), from a camera file's shot, or every shot of a set")
    p.add_argument("--set", help="render every shot of this camera file (a fixed review set, e.g. "
                   "app/generators/circuits/monaco05/review_cameras.json) into --out-dir, with set.json naming the set")
    p.add_argument("--out-dir", help="with --set: the folder for the PNGs (default app/out/render/set/<file name>/); "
                   "give each review round its own, e.g. app/out/render/review/r8")
    p.add_argument("--camera", help="camera file: {\"shots\": [{name, x, y, z, yaw, pitch, "
                   "fov, sun_azimuth_deg, sun_altitude_deg}]}, Minecraft's yaw and pitch")
    p.add_argument("--shot", help="the shot's name (with --set: only these, comma-separated)")
    p.add_argument("--spp", type=int, default=256, help="samples per pixel (default 256)")
    p.add_argument("--size", default="1920x1080", help="WIDTHxHEIGHT (default 1920x1080)")
    p.add_argument("--out", help="the PNG (default app/out/<shot>.png)")
    p.add_argument("--radius", type=int, help=f"blocks around the camera loaded (default: the shot's 'radius', else {RADIUS})")
    p.add_argument("--threads", type=int, help="render threads (default: all cores)")
    p.add_argument("--memory", default="8g", help="Java heap for Chunky (default 8g)")
