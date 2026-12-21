"""The private reference-data repo: every fetched source kept where its licence allows, and an
exact way to get back everything that is not.

    PYTHONPATH=app python3 app/generators/data_repo.py sync      # copy app/out/ sources into app/data/
    PYTHONPATH=app python3 app/generators/data_repo.py lookup spa  # how to get anything about spa

app/data/ is a checkout of the private repo nathanverrill/craft-with-claude-data (gitignored here).
`sync` copies what may be kept, then writes there:

  catalogue.csv     one row per file: where it is (or was), source, circuit, licence, kept, bytes,
                    SHA-256, date fetched, and the exact command or URL that gets it again
  catalogue.sqlite  the same rows plus the source register, for queries
  LOOKUP.md         by source and by circuit: licence, credit, kept or not, and how to get it

Nothing is fetched here. A source is kept unless its terms forbid keeping copies (Esri imagery, the
OpenStreetMap drawn tiles) or it only duplicates a kept file (the raw HTTP cache). Every row that is
not kept carries how to get it, and the tests hold that rule.
"""
from __future__ import annotations

import csv
import hashlib
import json
import re
import shutil
import sqlite3
import sys
from datetime import datetime, timezone
from pathlib import Path

APP = Path(__file__).resolve().parents[1]
OUT = APP / "out"
DATA = APP / "data"
HEADER = ("Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · "
          "MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.")
GO = "only with the person's go"

# The source register: what each source is, its terms, whether copies may be kept, and how to get it.
# `how` may hold {slug}, {bbox}, {scale}, {zoom}; it runs from the repo root.
SOURCES: dict[str, dict] = {
    "osm": {"name": "OpenStreetMap via Overpass", "licence": "ODbL 1.0",
            "credit": "© OpenStreetMap contributors", "url": "https://www.openstreetmap.org/copyright",
            "keep": True,
            "how": "python3 -m bridge geo osm --bbox {bbox} --name {slug} --online"},
    "terrain": {"name": "Terrarium elevation tiles (Tilezen joerd) on AWS", "licence": "per contributing source (SRTM, national DEMs)",
                "credit": "Terrain: Tilezen joerd sources via AWS Open Data",
                "url": "https://registry.opendata.aws/terrain-tiles/", "keep": True,
                "how": "python3 -m bridge geo terrain --bbox {bbox} --scale {scale} --name {slug} --online"},
    "ign_lidar": {"name": "IGN LiDAR HD, 50 cm (France and Monaco)", "licence": "Etalab Open Licence 2.0",
                  "credit": "IGN LiDAR HD", "url": "https://geoservices.ign.fr/lidarhd", "keep": True,
                  "how": "python3 -m bridge geo ign --bbox {bbox} --scale {scale} --name {slug} --online"},
    "tumftm": {"name": "TUMFTM racetrack-database", "licence": "LGPL-3.0",
               "credit": "TUM Institute of Automotive Technology", "url": "https://github.com/TUMFTM/racetrack-database",
               "keep": True, "how": "PYTHONPATH=app python3 app/generators/fetch_sources.py tumftm"},
    "bacinger": {"name": "bacinger/f1-circuits", "licence": "MIT", "credit": "Tomislav Bacinger",
                 "url": "https://github.com/bacinger/f1-circuits", "keep": True,
                 "how": "PYTHONPATH=app python3 app/generators/fetch_sources.py bacinger"},
    "multiviewer": {"name": "MultiViewer circuit data (F1 live timing, unofficial)", "licence": "unofficial; no stated licence; private use only",
                    "credit": "api.multiviewer.app", "url": "https://api.multiviewer.app/api/v1/circuits/{key}/{year}",
                    "keep": True, "how": "PYTHONPATH=app python3 app/generators/fetch_sources.py multiviewer"},
    "openf1": {"name": "OpenF1 historical timing", "licence": "CC BY-NC-SA 4.0; F1 owns the underlying data",
               "credit": "openf1.org", "url": "https://openf1.org/docs/", "keep": True,
               "how": "python3 app/generators/openf1.py fetch-race <year> \"<circuit short name>\" "
                      "(then frame-laps, pit-passes, car-laps <session_key>); the file name is the query"},
    "f1_reference": {"name": "F1's own line per circuit, made from the OpenF1 cache", "licence": "derived from OpenF1 (CC BY-NC-SA 4.0)",
                     "credit": "openf1.org", "url": "", "keep": True,
                     "how": "PYTHONPATH=app python3 app/generators/f1_reference.py {slug}"},
    "fia": {"name": "FIA Race Director's event notes (circuit map, pit lane drawing, marshal posts)",
            "licence": "© Formula One World Championship Ltd / FIA; reference only, never published",
            "credit": "FIA Formula 1 Race Director", "url": "https://www.fia.com/documents", "keep": True,
            "how": "the PDF's address is in its catalogue row's url (fia.com decision documents; only with the person's go)"},
    "sim": {"name": "Simulation pack per circuit", "licence": "derived; includes OpenF1 (CC BY-NC-SA 4.0)",
            "credit": "see track.json sources", "url": "", "keep": True,
            "how": "PYTHONPATH=app python3 app/generators/sim_pack.py {slug}"},
    "raw_cache": {"name": "bridge geo's raw HTTP cache (one file per request, named by hash)",
                  "licence": "as the request's source", "credit": "", "url": "", "keep": False,
                  "why": "duplicates the parsed <slug>.osm.json and <slug>.terrain.json files, which are kept",
                  "how": "rerun the circuit's osm or terrain command above; the cache refills itself"},
    # Pictures from above: the tile index is kept; the tiles only where the terms allow copies.
    "esri": {"name": "Esri World Imagery tiles", "licence": "reference for tracing only",
             "credit": "Imagery © Esri, Maxar, Earthstar Geographics and the GIS user community",
             "url": "https://server.arcgisonline.com/ArcGIS/rest/services/World_Imagery/MapServer", "keep": False,
             "why": "Esri's terms allow looking and tracing, not keeping copies; keep the measurements instead",
             "how": "python3 -m bridge geo pictures --source esri --zoom {zoom} --bbox {bbox} --name {slug} --online"},
    "osm_tiles": {"name": "OpenStreetMap drawn map tiles", "licence": "tile usage policy: light use, no bulk copies",
                  "credit": "© OpenStreetMap contributors", "url": "https://operations.osmfoundation.org/policies/tiles/",
                  "keep": False, "why": "the tile policy forbids bulk downloads and keeping them",
                  "how": "python3 -m bridge geo pictures --source osm --zoom {zoom} --bbox {bbox} --name {slug} --online"},
    "usgs": {"name": "USGS National Map imagery", "licence": "US public domain", "credit": "USGS The National Map",
             "url": "https://basemap.nationalmap.gov/", "keep": True,
             "how": "python3 -m bridge geo pictures --source usgs --zoom {zoom} --bbox {bbox} --name {slug} --online"},
    "ign": {"name": "IGN orthophotos (France)", "licence": "Etalab Open Licence 2.0", "credit": "IGN-F / Géoportail",
            "url": "https://geoservices.ign.fr/", "keep": True,
            "how": "python3 -m bridge geo pictures --source ign --zoom {zoom} --bbox {bbox} --name {slug} --online"},
    "pdok": {"name": "PDOK aerial photos (Netherlands)", "licence": "Dutch open data (CC BY 4.0)",
             "credit": "PDOK / Beeldmateriaal Nederland", "url": "https://www.pdok.nl/", "keep": True,
             "how": "python3 -m bridge geo pictures --source pdok --zoom {zoom} --bbox {bbox} --name {slug} --online"},
    "gsi": {"name": "GSI seamless photos (Japan)", "licence": "free with credit", "credit": "Geospatial Information Authority of Japan",
            "url": "https://maps.gsi.go.jp/development/ichiran.html", "keep": True,
            "how": "python3 -m bridge geo pictures --source gsi --zoom {zoom} --bbox {bbox} --name {slug} --online"},
    "s2": {"name": "Sentinel-2 cloudless by EOX", "licence": "CC BY-NC-SA 4.0", "credit": "Sentinel-2 cloudless by EOX (Copernicus data)",
           "url": "https://s2maps.eu/", "keep": True,
           "how": "python3 -m bridge geo pictures --source s2 --zoom {zoom} --bbox {bbox} --name {slug} --online"},
}

# Sources named in "Sourcing data for real F1 circuits" that no script fetches yet: where to get them.
PLANNED: list[dict] = [
    {"source": "Environment Agency LiDAR, 1 m", "circuits": "silverstone", "licence": "Open Government Licence",
     "how": "https://environment.data.gov.uk/dataset/13787b9a-26a4-4775-8523-806d13af58fc (download the tiles over the circuit's bbox)"},
    {"source": "Wallonia LiDAR", "circuits": "spa", "licence": "CC BY 4.0 (point clouds)",
     "how": "https://geoportail.wallonie.be/lidar"},
    {"source": "Austria open DEM, 1 m", "circuits": "red_bull_ring", "licence": "CC BY 4.0",
     "how": "https://www.data.gv.at/datasets/d88a1246-9684-480b-a480-ff63286b35b7"},
    {"source": "São Paulo city LiDAR 2017 and 2020", "circuits": "interlagos", "licence": "registry lists GPL v3 (check)",
     "how": "https://registry.opendata.aws/pmsp-lidar/ (public S3, sa-east-1; no AWS account needed)"},
    {"source": "USGS 3DEP, 1 m", "circuits": "cota, miami, las_vegas", "licence": "public domain",
     "how": "https://www.usgs.gov/3d-elevation-program (The National Map downloader, or the 3DEP COGs on AWS)"},
    {"source": "GSI 5 m DEM", "circuits": "suzuka", "licence": "free with credit",
     "how": "https://service.gsi.go.jp/kiban/ (free registration)"},
    {"source": "DGT LiDAR, 0.5 m terrain model", "circuits": "portimao", "licence": "free via DGT CDD (check)",
     "how": "https://www.generic-mapping-tools.org/GMTjl_doc/tutorials/dgt_lidar/dgt_lidar.html (CDD portal steps)"},
    {"source": "PNOA LiDAR", "circuits": "madring", "licence": "CC BY 4.0",
     "how": "https://centrodedescargas.cnig.es/CentroDescargas/ortofotos-expeditas-lidar"},
    {"source": "Québec LiDAR", "circuits": "montreal", "licence": "CC BY 4.0",
     "how": "https://donneesquebec.ca/recherche/dataset/donnees-lidar-du-quebec"},
    {"source": "Lombardy 5 m DTM (LiDAR on request)", "circuits": "monza", "licence": "IODL 2.0 or CC BY-NC-SA 3.0, per product",
     "how": "https://www.geoportale.regione.lombardia.it/en/download-dati ; LiDAR: ask sit_rl@regione.lombardia.it"},
    {"source": "Vicmap Elevation 1 m (licensed) or 10 m DEM (open)", "circuits": "albert_park", "licence": "1 m paid; 10 m CC BY 4.0",
     "how": "https://www.land.vic.gov.au/maps-and-spatial/spatial-data/vicmap-catalogue/vicmap-elevation"},
    {"source": "Copernicus DEM GLO-30", "circuits": "all, fallback", "licence": "free with acknowledgement",
     "how": "https://dataspace.copernicus.eu/explore-data/data-collections/copernicus-contributing-missions/collections-description/COP-DEM"},
    {"source": "Overture Maps buildings", "circuits": "jeddah, baku, shanghai, lusail", "licence": "ODbL (buildings theme)",
     "how": "https://docs.overturemaps.org/getting-data/ (GeoParquet on S3 or Azure, clip to the bbox)"},
    {"source": "Mapillary street photos", "circuits": "street circuits", "licence": "CC BY-SA 4.0",
     "how": "https://www.mapillary.com/developer/api-documentation (free token); look, don't copy"},
    {"source": "A2RL V-max autonomous racing LiDAR", "circuits": "yas_marina", "licence": "non-commercial (check the dataset card)",
     "how": "https://arxiv.org/abs/2607.17813 (links the dataset)"},
    {"source": "SkyFi archive scene, 50 cm, about $80", "circuits": "madring", "licence": "vendor EULA",
     "how": "https://www.skyfi.com/ (5 km² minimum; keep only what the EULA allows)"},
]

COLUMNS = ["path", "kept", "source", "circuit", "licence", "bytes", "sha256", "fetched", "how", "why"]
SLUG = re.compile(r"^[a-z][a-z0-9_]*$")


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1 << 20), b""):
            h.update(block)
    return h.hexdigest()


def _bbox(path: Path) -> str:
    """The bbox a parsed geo file was fetched for, as the command wants it."""
    try:
        data = json.loads(path.read_text())
    except (OSError, ValueError):
        return "S W N E"
    box = data.get("bbox") if isinstance(data, dict) else None
    return " ".join(f"{v:.6f}" for v in box) if box and len(box) == 4 else "S W N E"


def _frame_bbox(slug: str) -> str:
    """A circuit's area from its frame, for commands whose own file holds no bbox."""
    frame = APP / "generators" / "circuits" / slug / "frame.json"
    try:
        area = json.loads(frame.read_text()).get("area")
    except (OSError, ValueError):
        return "S W N E"
    return " ".join(f"{v:.6f}" for v in area) if area and len(area) == 4 else "S W N E"


def classify(rel: str, out: Path = OUT) -> dict | None:
    """What a file under app/out/ is: source, circuit, where it goes in the data repo (None: not
    kept), and how to get it again. None for files that are not source data."""
    path = out / rel
    parts = rel.split("/")
    row = {"path": rel, "source": "", "circuit": "", "dest": None, "fill": {}}
    if parts[0] == "geo":
        name = parts[-1]
        if parts[1:2] == ["tiles"] and len(parts) >= 5:  # geo/tiles/<source>/<z>/...
            source, zoom = parts[2], parts[3]
            row.update(source="osm_tiles" if source == "osm" else source, fill={"zoom": zoom})
            if SOURCES.get(row["source"], {}).get("keep"):
                row["dest"] = "tiles/" + "/".join(parts[2:])
            return row
        if re.fullmatch(r"[0-9a-f]{24}", name):
            row["source"] = "raw_cache"
            return row
        m = re.fullmatch(r"(.+)\.(osm|terrain|ign_surface|ign_ground)\.json", name)
        if m:
            slug, kind = m.groups()
            source = {"osm": "osm", "terrain": "terrain"}.get(kind, "ign_lidar")
            scale = ""
            if kind != "osm":
                try:
                    scale = str(json.loads(path.read_text()).get("scale", 4))
                except (OSError, ValueError):
                    scale = "4"
            row.update(source=source, circuit=slug, dest=f"circuits/{slug}/{kind}.json",
                       fill={"slug": slug, "bbox": _bbox(path), "scale": scale or "4"})
            return row
        m = re.fullmatch(r"(.+)\.([a-z0-9]+)\.z(\d+)\.json", name)  # a picture index: kept, small
        if m:
            slug, source, zoom = m.groups()
            source = "osm_tiles" if source == "osm" else source
            row.update(source=source, circuit=slug, dest=f"circuits/{slug}/pictures/{name}",
                       fill={"slug": slug, "zoom": zoom, "bbox": _frame_bbox(slug)})
            row["index"] = True
            return row
        return None
    if parts[0] == "sources" and len(parts) >= 3:
        source = parts[1]
        if source in ("tumftm", "bacinger"):
            row.update(source=source, dest=f"shared/{source}/" + "/".join(parts[2:]))
            return row
        if source == "fia" and len(parts) >= 4:  # sources/fia/<slug>/<file>
            row.update(source=source, circuit=parts[2], dest=f"circuits/{parts[2]}/fia/" + "/".join(parts[3:]))
            return row
        if source == "multiviewer":
            slug = parts[-1].removesuffix(".json")
            row.update(source=source, circuit=slug, dest=f"circuits/{slug}/multiviewer.json")
            return row
        return None  # compare/ and the like: derived checks, rebuilt by their scripts
    if parts[0] == "openf1":
        if parts[1:2] == ["reference"]:
            slug = parts[-1].split(".")[0]
            row.update(source="f1_reference", circuit=slug, dest="openf1/" + "/".join(parts[1:]),
                       fill={"slug": slug})
        else:
            row.update(source="openf1", dest="openf1/" + "/".join(parts[1:]))
        return row
    if parts[0] == "sim" and len(parts) >= 3:
        row.update(source="sim", circuit=parts[1], dest="circuits/" + parts[1] + "/sim/" + "/".join(parts[2:]),
                   fill={"slug": parts[1]})
        return row
    return None


def how(row: dict) -> str:
    src = SOURCES[row["source"]]
    fill = {"slug": row["circuit"] or "<slug>", "bbox": "S W N E", "scale": "4", "zoom": "18"}
    fill.update({k: v for k, v in row.get("fill", {}).items() if v})
    return src["how"].format(**fill) + f"  ({GO})"


def scan(out: Path = OUT) -> list[dict]:
    rows = []
    for top in ("geo", "sources", "openf1", "sim"):
        base = out / top
        if not base.exists():
            continue
        for path in sorted(p for p in base.rglob("*") if p.is_file() and p.name != ".DS_Store"):
            rel = path.relative_to(out).as_posix()
            row = classify(rel, out)
            if row is None:
                continue
            src = SOURCES[row["source"]]
            kept = row["dest"] is not None and (src["keep"] or row.get("index", False))
            stat = path.stat()
            rows.append({
                "path": row["dest"] if kept else f"app/out/{rel}",
                "kept": "yes" if kept else "no",
                "source": row["source"], "circuit": row["circuit"], "licence": src["licence"],
                "bytes": stat.st_size, "sha256": sha256(path),
                "fetched": datetime.fromtimestamp(stat.st_mtime, timezone.utc).strftime("%Y-%m-%d"),
                "how": how(row), "why": "" if kept else src.get("why", ""),
                "_from": path,
            })
    return rows


def write_lookup(rows: list[dict], dest: Path) -> None:
    lines = [f"# Reference data lookup", "", f"> {HEADER}", "",
             "How to get every source this project uses. A file marked **not kept** is not in this repo",
             "because its terms forbid keeping copies, or it duplicates a kept file; the command beside it",
             "gets it again. Every command runs from the main repo's root and fetches " + GO + ".",
             "Find one fast: `PYTHONPATH=app python3 app/generators/data_repo.py lookup <circuit|source|file>`,",
             "or query `catalogue.sqlite`.", "",
             "## By source", "", "| Source | Licence | Credit | Kept here | How to get it |", "| --- | --- | --- | --- | --- |"]
    for key, src in SOURCES.items():
        kept = "yes" if src["keep"] else f"no: {src.get('why', '')}"
        cmd = src["how"].replace("|", "\\|")
        lines.append(f"| {src['name']} (`{key}`) | {src['licence']} | {src['credit']} | {kept} | `{cmd}` |")
    lines += ["", "## By circuit", ""]
    circuits = sorted({r["circuit"] for r in rows if r["circuit"] and SLUG.match(r["circuit"])})
    for slug in circuits:
        lines += [f"### {slug}", "", "| File | Source | Kept | How to get it again |", "| --- | --- | --- | --- |"]
        for r in (r for r in rows if r["circuit"] == slug):
            cmd = r["how"].replace("|", "\\|")
            lines.append(f"| `{r['path']}` | {r['source']} | {r['kept']} | `{cmd}` |")
        lines.append("")
    loose = [r for r in rows if r["kept"] == "no" and not r["circuit"]]
    if loose:
        lines += ["## Not kept, not tied to one circuit", "",
                  f"{len(loose)} files, {sum(r['bytes'] for r in loose) / 1e6:.0f} MB. Each one's checksum is in "
                  "`catalogue.csv`.", ""]
        for key in sorted({r["source"] for r in loose}):
            src = SOURCES[key]
            n = sum(1 for r in loose if r["source"] == key)
            lines.append(f"- **{src['name']}**, {n} files: {src.get('why', '')}. Get them: {src['how']}.")
        lines.append("")
    lines += ["## Not fetched yet", "", "From \"Sourcing data for real F1 circuits\". No script fetches these yet; "
              "a fetched copy goes in `circuits/<slug>/elevation/` with a catalogue row.", "",
              "| Source | Circuits | Licence | Where to get it |", "| --- | --- | --- | --- |"]
    for p in PLANNED:
        lines.append(f"| {p['source']} | {p['circuits']} | {p['licence']} | {p['how']} |")
    dest.write_text("\n".join(lines) + "\n")


def write_catalogue(rows: list[dict], repo: Path) -> None:
    with (repo / "catalogue.csv").open("w", newline="") as f:
        w = csv.DictWriter(f, COLUMNS, extrasaction="ignore", lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    db_path = repo / "catalogue.sqlite"
    db_path.unlink(missing_ok=True)
    db = sqlite3.connect(db_path)
    db.execute("CREATE TABLE sources (id TEXT PRIMARY KEY, name TEXT, licence TEXT, credit TEXT, url TEXT, "
               "kept INTEGER, why TEXT, how TEXT)")
    db.executemany("INSERT INTO sources VALUES (?,?,?,?,?,?,?,?)",
                   [(k, s["name"], s["licence"], s["credit"], s["url"], int(s["keep"]), s.get("why", ""), s["how"])
                    for k, s in SOURCES.items()])
    db.execute("CREATE TABLE files (" + ", ".join(f"{c} {'INTEGER' if c == 'bytes' else 'TEXT'}" for c in COLUMNS) + ")")
    db.executemany(f"INSERT INTO files VALUES ({','.join('?' * len(COLUMNS))})",
                   [[r[c] for c in COLUMNS] for r in rows])
    db.execute("CREATE TABLE planned (source TEXT, circuits TEXT, licence TEXT, how TEXT)")
    db.executemany("INSERT INTO planned VALUES (?,?,?,?)", [(p["source"], p["circuits"], p["licence"], p["how"]) for p in PLANNED])
    db.commit()
    db.close()


def sync(repo: Path = DATA, out: Path = OUT) -> list[dict]:
    if not (repo / ".git").exists():
        raise SystemExit(f"{repo} is not a checkout of the data repo; clone nathanverrill/craft-with-claude-data there")
    rows = scan(out)
    for r in rows:
        if r["kept"] == "yes":
            dest = repo / r["path"]
            dest.parent.mkdir(parents=True, exist_ok=True)
            if not dest.exists() or sha256(dest) != r["sha256"]:
                shutil.copy2(r["_from"], dest)
    write_catalogue(rows, repo)
    write_lookup(rows, repo / "LOOKUP.md")
    kept = [r for r in rows if r["kept"] == "yes"]
    print(f"{len(kept)} files kept ({sum(r['bytes'] for r in kept) / 1e6:.0f} MB), "
          f"{len(rows) - len(kept)} not kept with how to get them; see {repo / 'LOOKUP.md'}")
    return rows


def lookup(term: str, repo: Path = DATA) -> None:
    term = term.lower()
    src = [(k, s) for k, s in SOURCES.items() if term in k or term in s["name"].lower()]
    for k, s in src:
        print(f"{s['name']} ({k}): {s['licence']}. Kept: {'yes' if s['keep'] else 'no, ' + s.get('why', '')}.\n  {s['how']}")
    for p in PLANNED:
        if term in p["source"].lower() or term in p["circuits"]:
            print(f"Not fetched yet: {p['source']} ({p['licence']}): {p['how']}")
    path = repo / "catalogue.csv"
    if path.exists():
        with path.open() as f:
            for r in csv.DictReader(f):
                if term in r["circuit"] or term in r["path"].lower() or term == r["source"]:
                    print(f"{r['path']}  kept={r['kept']}  {r['licence']}\n  {r['how']}")


if __name__ == "__main__":
    if len(sys.argv) >= 2 and sys.argv[1] == "sync":
        sync()
    elif len(sys.argv) >= 3 and sys.argv[1] == "lookup":
        lookup(" ".join(sys.argv[2:]))
    else:
        raise SystemExit(__doc__)
