"""World releases for Apex: one full release, then small updates of only what changed (`bridge release`).

    python3 -m bridge release f1 v1 --from app/backups/world-v10-....tar.gz   # first, full release
    python3 -m bridge release f1 v1.1                                         # later: only what changed

A release is made from a backup of the active world (the backup pauses saving, so no file is
half-written; give `--from` to use one already taken, otherwise `scripts/backup.sh` runs first).
Every file in the world folder is hashed, and the list is kept as `app/releases/<name>-<version>.json`
(small, committed). The first release of a name zips the whole world folder; a later one zips only
files that are new or changed since the previous release of that name, and lists files removed.
Zips go to `app/out/release/<name>-<version>.zip` with the world folder at the top, so unzipping one
into the server's folder on Apex (the server stopped) adds or replaces exactly those files. Each zip
carries RELEASE.txt: what it is, what it builds on, and the files it replaces and removes.

Left out: players' own data (`players/`: each player's inventory, stats and position under their
account id, which is theirs and not needed on another server), session.lock and macOS `._` files.
"""
import hashlib
import json
import subprocess
import tarfile
import time
import zipfile
from pathlib import Path

from . import worlds
from .common import shown

RELEASES = Path("releases")
REPO = "nathanverrill/craft-with-claude-worlds"  # private: world releases live only there
PART = 1900 * 1024 * 1024  # GitHub release assets must be under 2 GiB
OUT = Path("out/release")


def keep(member: str, level: str) -> bool:
    base = member.rsplit("/", 1)[-1]
    private = member.startswith((f"{level}/players/", f"{level}/playerdata/", f"{level}/stats/"))
    return member.startswith(level + "/") and not private and not base.startswith("._") and base != "session.lock"


def version_key(version: str) -> tuple:
    return tuple(int(p) for p in version.lstrip("v").split("."))


def previous(name: str, before: str) -> Path | None:
    """The newest release manifest of `name` older than version `before`."""
    found = []
    for path in RELEASES.glob(f"{name}-v*.json"):
        v = path.stem[len(name) + 1:]
        try:
            if version_key(v) < version_key(before):
                found.append((version_key(v), path))
        except ValueError:
            continue
    return max(found)[1] if found else None


def needs_base(name: str, version: str, prev: Path | None) -> bool:
    """A point version with nothing older to build on is refused, except as the name's very first
    release (`monaco v0.9`), which is always the whole world."""
    return prev is None and "." in version.lstrip("v") and any(RELEASES.glob(f"{name}-v*.json"))


def diff(old: dict, new: dict) -> tuple[list, list]:
    """(files new or changed, files removed) between two {path: sha256} lists."""
    changed = sorted(p for p, h in new.items() if old.get(p) != h)
    removed = sorted(p for p in old if p not in new)
    return changed, removed


def build(tar_path: Path, name: str, version: str, base: dict | None, level: str, out: Path = OUT) -> dict:
    """Hash every world file in the backup, zip the changed ones; return the manifest."""
    out.mkdir(parents=True, exist_ok=True)
    zpath = out / f"{name}-{version}.zip"
    files = {}
    with tarfile.open(tar_path) as tar:
        members = [m for m in tar if m.isfile() and keep(m.name, level)]
        for m in members:
            files[m.name] = hashlib.sha256(tar.extractfile(m).read()).hexdigest()
        changed, removed = diff(base or {}, files)
        want = set(changed)
        with zipfile.ZipFile(zpath, "w", zipfile.ZIP_DEFLATED, compresslevel=9) as z:
            for m in members:
                if m.name in want:
                    info = zipfile.ZipInfo(m.name, date_time=time.localtime()[:6])
                    info.compress_type = zipfile.ZIP_DEFLATED
                    z.writestr(info, tar.extractfile(m).read(), compresslevel=9)
            note = [f"{name} {version}: world {level}",
                    "full release" if base is None else f"update: unzip over the previous release, server stopped",
                    f"{len(changed)} files added or replaced, {len(removed)} to delete", ""]
            note += [f"replace {p}" for p in changed] if base is not None else []
            note += [f"delete  {p}" for p in removed]
            z.writestr(f"{level}/RELEASE-{name}-{version}.txt", "\n".join(note) + "\n")
    return {"name": name, "version": version, "world": level, "made": time.strftime("%Y-%m-%d"),
            "from": tar_path.name, "builds_on": None, "changed": len(changed), "removed": removed,
            "zip": zpath.name, "zip_bytes": zpath.stat().st_size,
            "zip_sha256": hashlib.sha256(zpath.read_bytes()).hexdigest(), "files": files}


def cmd_release(args) -> None:
    if args.name in ("fingerprint", "verify", "prove"):
        return cmd_credits(args)
    level = worlds.level()
    if args.from_backup:
        tar_path = Path(args.from_backup.removeprefix("app/"))
    else:
        got = subprocess.run(["scripts/backup.sh"], capture_output=True, text=True)
        line = (got.stdout.strip().splitlines() or [""])[-1]
        if got.returncode or ".tar.gz" not in line:
            raise SystemExit(f"Backup failed: {got.stderr.strip() or line}")
        tar_path = Path(line.split(" to ", 1)[1].removeprefix("app/"))
    path = RELEASES / f"{args.name}-{args.version}.json"
    if args.publish_only:
        manifest = json.loads(path.read_text())
        print(f"Published {publish(manifest, path)} to {REPO} (private)")
        return
    prev = previous(args.name, args.version)
    base = json.loads(prev.read_text())["files"] if prev else None
    if needs_base(args.name, args.version, prev):
        raise SystemExit(f"No earlier {args.name} release to build {args.version} on: make the full one first")
    manifest = build(tar_path, args.name, args.version, base, level)
    manifest["builds_on"] = prev.stem if prev else None
    RELEASES.mkdir(exist_ok=True)
    path.write_text(json.dumps(manifest, indent=1, sort_keys=True))
    kind = "full release" if prev is None else f"update on {prev.stem}"
    summary = fingerprint(args.name, args.version)
    print(f"Credit record: {summary['leaves']:,} placements, root {summary['root']}")
    print(f"{args.name} {args.version} ({kind}): {manifest['changed']} files, {len(manifest['removed'])} removed; "
          f"{shown(OUT / manifest['zip'])} {manifest['zip_bytes']:,} bytes, sha256 {manifest['zip_sha256'][:16]}...; "
          f"list in {shown(path)}")
    _publish_after(args, manifest, path)


def parts(zpath: Path) -> list[Path]:
    """The zip as it is if small enough, else pieces of PART bytes: <zip>.part1, .part2 ..."""
    if zpath.stat().st_size <= PART:
        return [zpath]
    out, n = [], 0
    with open(zpath, "rb") as src:
        while chunk := src.read(PART):
            n += 1
            piece = zpath.with_name(f"{zpath.name}.part{n}")
            piece.write_bytes(chunk)
            out.append(piece)
    return out


def publish(manifest: dict, manifest_path: Path, repo: str = REPO) -> str:
    """A GitHub Release on the private repo with the zip (in parts if large) and the file list."""
    files = parts(OUT / manifest["zip"])
    tag = f"{manifest['name']}-{manifest['version']}"
    join = "" if len(files) == 1 else (
        f"\n\nDownload all {len(files)} parts, then join them: `cat {manifest['zip']}.part* > {manifest['zip']}` "
        f"(Windows: `copy /b {manifest['zip']}.part1+{manifest['zip']}.part2 {manifest['zip']}`).")
    kind = ("Full release: upload and unzip on Apex, then set the World field to " + manifest["world"] + "."
            if not manifest.get("builds_on") else
            f"Update on {manifest['builds_on']}: stop the server, unzip over the {manifest['world']} folder, "
            f"delete the files listed under 'delete' in RELEASE-{tag}.txt, start the server.")
    notes = (f"{kind}\n\n{manifest['changed']} files, {len(manifest['removed'])} removed. "
             f"Zip: {manifest['zip_bytes']:,} bytes, sha256 {manifest['zip_sha256']}.{join}\n\n"
             "No player data. Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.")
    credits = [p for p in credit_paths(manifest["name"], manifest["version"]) if p.exists()]
    if credits:
        root = json.loads(credits[0].read_text())["root"]
        notes += (f"\n\nCredit record: {credits[0].name} (root {root}) and {credits[1].name} (its leaves); "
                  f"check with `python3 -m bridge release verify {manifest['name']} {manifest['version']}`.")
    got = subprocess.run(["gh", "release", "create", tag, "--repo", repo, "--title", f"{manifest['name']} {manifest['version']}",
                          "--notes", notes, *map(str, files), str(manifest_path), *map(str, credits)],
                         capture_output=True, text=True)
    if got.returncode:
        raise SystemExit(f"Publishing failed: {got.stderr.strip()[:300]}")
    for f in files:
        if f.name != manifest["zip"]:
            f.unlink()
    return tag


def _publish_after(args, manifest, path):
    if args.publish:
        print(f"Published {publish(manifest, path)} to {REPO} (private)")


# ---- the credit record's fingerprint -------------------------------------------------------
#
# Every placement in a release's world up to the release's backup becomes one *leaf*: a small JSON
# object of who made it and from what, with no prompt and nothing personal:
#
#     {"v": 1, "world", "entry", "ts", "words" (the build's own --say or label), "kind"
#      ("placed" | "box" | "scripted"), "box" [lo, hi], "circuit", "by" (the agents who signed it),
#      "credited" (where that is known from), "coordinator" (Claude's models in that turn),
#      "agent_model", "skills" (of the agent run, when the logs have it), "file", "file_sha256"}
#
# Keys with no value are left out. A leaf's canonical bytes are its JSON with sorted keys,
# separators "," and ":", UTF-8 (ensure_ascii off). Leaves are sorted by (ts, canonical bytes).
# The tree (RFC 6962 style domain separation, sha256):
#
#     leaf hash = sha256(0x00 || canonical bytes)
#     node hash = sha256(0x01 || left || right)
#
# built level by level from the leaf hashes in order; a level of odd length carries its last
# node up unchanged. The root of no leaves is sha256 of nothing. A proof lists, from the leaf up,
# each sibling hash and whether it sits on the left ("L") or right ("R").

ALGORITHM = ("sha256 Merkle tree; leaf = sha256(0x00 || canonical JSON), node = sha256(0x01 || left || right); "
             "canonical JSON: sorted keys, separators ',' ':', UTF-8; leaves sorted by (ts, canonical bytes); "
             "an odd node is carried up unchanged; no leaves: sha256('')")
LEAF_VERSION = 1


def canonical(leaf: dict) -> bytes:
    return json.dumps(leaf, sort_keys=True, separators=(",", ":"), ensure_ascii=False).encode("utf-8")


def leaf_hash(leaf: dict) -> bytes:
    return hashlib.sha256(b"\x00" + canonical(leaf)).digest()


def node_hash(left: bytes, right: bytes) -> bytes:
    return hashlib.sha256(b"\x01" + left + right).digest()


def sort_leaves(leaves: list[dict]) -> list[dict]:
    return sorted(leaves, key=lambda leaf: (leaf.get("ts") or "", canonical(leaf)))


def levels(hashes: list[bytes]) -> list[list[bytes]]:
    """Every level of the tree, the leaf hashes first, the root's level last."""
    out = [list(hashes)]
    while len(out[-1]) > 1:
        cur = out[-1]
        out.append([node_hash(cur[i], cur[i + 1]) if i + 1 < len(cur) else cur[i] for i in range(0, len(cur), 2)])
    return out


def merkle_root(leaves: list[dict]) -> str:
    """The root (hex) of leaves already in order."""
    if not leaves:
        return hashlib.sha256(b"").hexdigest()
    return levels([leaf_hash(x) for x in leaves])[-1][0].hex()


def proof(leaves: list[dict], index: int) -> list[list[str]]:
    """[[side, sibling hex], ...] from leaf `index` up to the root."""
    out = []
    for level in levels([leaf_hash(x) for x in leaves])[:-1]:
        sib = index ^ 1
        if sib < len(level):
            out.append(["L" if sib < index else "R", level[sib].hex()])
        index //= 2
    return out


def check_proof(leaf: dict, path: list, root: str) -> bool:
    h = leaf_hash(leaf)
    for side, sib in path:
        h = node_hash(bytes.fromhex(sib), h) if side == "L" else node_hash(h, bytes.fromhex(sib))
    return h.hex() == root


def cutoff(manifest: dict) -> str:
    """The release's moment (UTC, as the logs keep it): the backup's local time in its name
    (`world-v10-20261213-121622.tar.gz`), else the end of the day it was made."""
    import re
    from datetime import datetime, timezone
    m = re.search(r"(\d{8}-\d{6})", manifest.get("from") or "")
    if m:
        local = datetime.strptime(m.group(1), "%Y%m%d-%H%M%S").astimezone()
        return local.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.999Z")
    return f"{manifest['made']}T23:59:59.999Z"


_SHA: dict = {}


def file_sha(path: str | None) -> str | None:
    from . import whomade
    p = whomade.resolve(path)
    if p is None:
        return None
    if path not in _SHA:
        h = hashlib.sha256()
        with p.open("rb") as fh:
            while chunk := fh.read(1 << 20):
                h.update(chunk)
        _SHA[path] = h.hexdigest()
    return _SHA[path]


class Runs:
    """whomade.turn_of over only the turns near a placement's time (the full walk is slow for
    tens of thousands of placements); falls back to every turn when none is near."""

    def __init__(self, turns: list[dict]):
        import bisect
        self.turns = sorted(turns, key=lambda t: t.get("start") or 0)
        self.starts = [t.get("start") or 0 for t in self.turns]
        self.longest = max(((t.get("end") or t.get("start") or 0) - (t.get("start") or 0) for t in self.turns), default=0)
        self.bisect = bisect

    def of(self, t: float, say: str | None, kind: str | None):
        from . import whomade
        hi = self.bisect.bisect_right(self.starts, t + 5)
        lo = self.bisect.bisect_left(self.starts, t - 60 - self.longest)
        near = self.turns[lo:hi]
        turn, run = whomade.turn_of(near, t, say, kind)
        if turn is None:
            turn, run = whomade.turn_of(self.turns[:hi], t, say, kind)
        return turn, run


def leaf_of(index: dict, item: dict, runs: Runs) -> dict:
    """A placement's leaf: who made it and from what; nothing from any prompt."""
    from . import stats, whomade
    by, known = whomade.signers(index, item)
    kinds = [whomade.agent_type(b) for b in by]
    turn, run = runs.of(whomade.epoch(item["ts"]), item.get("say"), next((k for k in kinds if k != "claude"), None))
    kind = "scripted" if item.get("scripted") else ("placed" if item.get("file") else "box")
    if not by and item.get("scripted"):
        by, known = ["claude"], "the coordinator's scripted pass"
    if not by and run and run.get("type"):
        by, known = [run["type"].rpartition(":")[2]], "the agent run whose words match"
    if not by:
        by, known = ["claude"], "unsigned: the coordinator or a script"
    leaf = {"v": LEAF_VERSION, "world": item.get("world"), "entry": item.get("entry"), "ts": item["ts"],
            "words": stats.private(item.get("say") or item.get("label") or ""), "kind": kind,
            "box": [item["lo"], item["hi"]] if "lo" in item else None, "circuit": item.get("circuit"),
            "by": by, "credited": known,
            "coordinator": sorted(m for m in ((turn or {}).get("models") or {}) if not m.startswith("<")) or None}
    agent = next((k for k in kinds if k != "claude"), None) or (run or {}).get("type", "").rpartition(":")[2] or None
    mine = run if run and agent and (run.get("type") or "").rpartition(":")[2] == agent else None
    if agent and agent != "claude":
        leaf["agent_model"] = (mine or {}).get("model") or whomade.definition_model(agent)
        skills = (mine or {}).get("skills") or {}
        got = list(dict.fromkeys(list(skills.get("preloaded") or []) + list(skills.get("invoked") or {})
                                 + list(skills.get("read") or {})))
        leaf["skills"] = got or None
    if item.get("file"):
        leaf["file"] = item["file"]
        leaf["file_sha256"] = file_sha(item["file"])
    return {k: v for k, v in leaf.items() if v not in (None, [], "")}


def release_items(index: dict, world: str, until: str) -> list[dict]:
    return [it for it in index["items"] if it.get("world") == world and it["ts"] <= until]


def private_names() -> list[str]:
    """Player names and gamertags from the settings (read, never shown), to keep out of leaves."""
    import os
    names = []
    for key in ("MC_PLAYER", "DEV_GAMERTAG", "APEX_GAMERTAG"):
        names += [n.strip().lstrip(".") for n in os.environ.get(key, "").split(",") if len(n.strip().lstrip(".")) >= 3]
    return names


def leak(leaves: list[dict], names: list[str] | None = None) -> list[str]:
    """What in the leaves looks personal: an email, a network address, a secret, a player name,
    or a prompt. Empty when clean. Never echoes the value found."""
    import re
    from . import stats
    from .serverlog import IPV4
    names = [n.lower() for n in (names if names is not None else private_names())]
    found = []
    for n, leaf in enumerate(leaves):
        if "prompt" in leaf or "prompts" in leaf:
            found.append(f"leaf {n}: has a prompt")
        text = canonical(leaf).decode("utf-8")
        if stats.EMAIL.search(text) or IPV4.search(text) or stats.KEYLIKE.search(text) or stats.SECRET.search(text):
            found.append(f"leaf {n}: an email, address or secret")
        low = text.lower()
        if any(re.search(rf"(?<![a-z0-9_]){re.escape(name)}(?![a-z0-9_])", low) for name in names):
            found.append(f"leaf {n}: a player name")
    return found


def credit_paths(name: str, version: str) -> tuple[Path, Path]:
    return RELEASES / f"{name}-{version}.credits.json", RELEASES / f"{name}-{version}.credits.jsonl.gz"


def fingerprint(name: str, version: str, until: str | None = None) -> dict:
    """Write the release's credit record (leaves) and its fingerprint (the root); return the summary."""
    import gzip
    from collections import Counter
    from . import stats, whomade
    from .common import DIRECTOR
    from .credit_report import HEADER
    manifest = json.loads((RELEASES / f"{name}-{version}.json").read_text())
    until = until or cutoff(manifest)
    index = whomade.build_index()
    runs = Runs(stats.read(stats.TURNS))
    leaves = sort_leaves([leaf_of(index, it, runs) for it in release_items(index, manifest["world"], until)])
    problems = leak(leaves)
    if problems:
        raise SystemExit(f"Not written: {len(problems)} leaves look personal ({'; '.join(problems[:5])})")
    makers = Counter(b for leaf in leaves for b in leaf["by"])
    coord = Counter(m for leaf in leaves for m in leaf.get("coordinator") or ["not recorded"])
    agent = Counter("inherited from the coordinator" if leaf.get("agent_model") in (None, "inherit") and leaf["by"] != ["claude"]
                    else leaf.get("agent_model") or "the coordinator's own script" for leaf in leaves)
    types = Counter(whomade.agent_type(b) for leaf in leaves for b in leaf["by"])
    summary = {"notice": HEADER, "release": f"{name}-{version}", "world": manifest["world"],
               "root": merkle_root(leaves), "leaves": len(leaves), "algorithm": ALGORITHM, "leaf_version": LEAF_VERSION,
               "made": time.strftime("%Y-%m-%d"), "placements_until": until, "director": DIRECTOR,
               "coordinator": "Claude",
               "models": {"coordinator": dict(coord.most_common()), "agents": dict(agent.most_common())},
               "makers_by_agent": dict(types.most_common()), "makers": dict(makers.most_common()),
               "leaves_file": f"{name}-{version}.credits.jsonl.gz",
               "world_zip_sha256": manifest.get("zip_sha256"),
               "recompute": f"python3 -m bridge release verify {name} {version}"}
    jpath, lpath = credit_paths(name, version)
    with gzip.GzipFile(lpath, "wb", mtime=0) as gz:
        for leaf in leaves:
            gz.write(canonical(leaf) + b"\n")
    jpath.write_text(json.dumps(summary, indent=1, ensure_ascii=False) + "\n", encoding="utf-8")
    return summary


def read_leaves(path: Path) -> list[dict]:
    import gzip
    with gzip.open(path, "rb") as gz:
        return [json.loads(line) for line in gz if line.strip()]


def verify(name: str, version: str) -> tuple[bool, str]:
    """(ok, what was found): the leaves recomputed to the recorded root, in the recorded order."""
    jpath, lpath = credit_paths(name, version)
    summary = json.loads(jpath.read_text())
    leaves = read_leaves(lpath)
    if leaves != sort_leaves(leaves):
        return False, "the leaves are not in their canonical order"
    root = merkle_root(leaves)
    if len(leaves) != summary["leaves"]:
        return False, f"{len(leaves):,} leaves, the record says {summary['leaves']:,}"
    if root != summary["root"]:
        return False, f"root {root} does not match the recorded {summary['root']}"
    return True, f"{len(leaves):,} leaves recompute to root {root}"


def prove(name: str, version: str, p) -> list[str]:
    """The inclusion proof of the placement whoever made block p, in a release's record."""
    from . import stats, whomade, worlds
    jpath, lpath = credit_paths(name, version)
    summary = json.loads(jpath.read_text())
    index = whomade.build_index()
    scoped = dict(index, items=release_items(index, summary["world"], summary["placements_until"]))
    block = whomade.world_block(tuple(p)) if worlds.level() == summary["world"] else None
    how, item, _ = whomade.find(scoped, tuple(p), summary["world"], block)
    if item is None:
        return [f"{p[0]} {p[1]} {p[2]}: generated by the game; no placement in {summary['release']} made it, so there is no proof."]
    leaves = read_leaves(lpath)
    at = next((n for n, leaf in enumerate(leaves) if leaf["ts"] == item["ts"] and leaf.get("entry") == item.get("entry")
               and leaf.get("words", "") == stats.private(item.get("say") or item.get("label") or "")
               and (leaf.get("box") == ([item["lo"], item["hi"]] if "lo" in item else None))), None)
    if at is None:
        return [f"{p[0]} {p[1]} {p[2]}: made by a placement at {item['ts']} that is not in the record (made after it?)"]
    path = proof(leaves, at)
    ok = check_proof(leaves[at], path, summary["root"])
    return [f"{p[0]} {p[1]} {p[2]}: {how} by leaf {at} of {len(leaves):,} in {summary['release']}",
            "leaf: " + canonical(leaves[at]).decode("utf-8"),
            f"leaf hash: {leaf_hash(leaves[at]).hex()}",
            "proof (from the leaf up; L: sibling on the left, node = sha256(0x01 || L || this); "
            "R: on the right, node = sha256(0x01 || this || R)):"] \
        + [f"  {side} {h}" for side, h in path] + [f"root: {summary['root']}", "checks: " + ("yes" if ok else "NO")]


def cmd_credits(args) -> None:
    """`release fingerprint|verify|prove <name> <version> [X Y Z]`."""
    rest = list(args.more or [])
    if not rest:
        raise SystemExit(f"Usage: bridge release {args.name} <name> <version>" + (" X Y Z" if args.name == "prove" else ""))
    name, version = args.version, rest[0]
    if args.name == "fingerprint":
        s = fingerprint(name, version, args.until)
        jpath, lpath = credit_paths(name, version)
        print(f"{name} {version}: {s['leaves']:,} placements in {s['world']} up to {s['placements_until']}; "
              f"root {s['root']}. Wrote {shown(jpath)} and {shown(lpath)}")
        if args.publish:
            tag = f"{name}-{version}"
            got = subprocess.run(["gh", "release", "upload", tag, "--repo", REPO, "--clobber", str(jpath), str(lpath)],
                                 capture_output=True, text=True)
            if got.returncode:
                raise SystemExit(f"Upload failed: {got.stderr.strip()[:300]}")
            print(f"Attached both to the release {tag} on {REPO} (private)")
    elif args.name == "verify":
        ok, what = verify(name, version)
        print(("Verified: " if ok else "FAILED: ") + what)
        if not ok:
            raise SystemExit(1)
    else:
        if len(rest) != 4:
            raise SystemExit("Usage: bridge release prove <name> <version> X Y Z")
        print("\n".join(prove(name, version, [int(v) for v in rest[1:]])))
