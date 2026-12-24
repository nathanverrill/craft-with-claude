#!/usr/bin/env python3
"""Is a saved Overpass reply whole? Standard library only; it fetches nothing.

    python3 check_reply.py reply.json [--max-age-days 7] [--show 5] [--lines highway=raceway]

Reads JSON made with [out:json] and says: which program answered, how old its data is,
whether a remark says it was cut short, which ways and relations lack coordinates or
members, which outlines do not close, and what is in there twice.
--lines KEY=VALUE lists where lines of that kind stop without meeting another: how a piece
left outside the asked box shows itself.
Exit code: 0 whole, 1 something to look at, 2 not a reply at all.
"""

import argparse
import collections
import datetime
import json
import sys

AREA_KEYS = ("building", "building:part", "landuse")
CLASS_KEYS = ("building", "building:part", "highway", "railway", "waterway", "barrier", "landuse",
              "natural", "leisure", "amenity", "area:highway")


def name(el):
    return f"{el['type']}/{el['id']}"


def spots(geometry):
    return [None if p is None else (p["lat"], p["lon"]) for p in geometry]


def is_area(tags):
    if tags.get("area") == "no":
        return False
    return tags.get("area") == "yes" or any(k in tags for k in AREA_KEYS) or tags.get("natural") == "water"


def loose_ends(lines):
    """Points where an odd number of lines end: none means every ring closes."""
    ends = collections.Counter()
    for line in lines:
        if len(line) > 1:
            ends[line[0]] += 1
            ends[line[-1]] += 1
    return [p for p, n in ends.items() if n % 2]


def line_stops(elements, tag):
    """[(node, lat, lon)] where a way with this KEY=VALUE ends and no other such way has the node."""
    key, _, value = tag.partition("=")
    ways = {e["id"]: e for e in elements if e["type"] == "way" and e.get("nodes")
            and key in e.get("tags", {}) and value in ("", e["tags"][key])}.values()
    users = collections.Counter(n for e in ways for n in set(e["nodes"]))
    places = {e["id"]: (e["lat"], e["lon"]) for e in elements if e["type"] == "node" and "lat" in e}
    stops = []
    for e in ways:
        if e["nodes"][0] == e["nodes"][-1]:
            continue
        for i in (0, -1):
            node, point = e["nodes"][i], (e.get("geometry") or [None])[i]
            if users[node] == 1:
                stops.append((node, *((point["lat"], point["lon"]) if point else places.get(node, (None, None)))))
    return stops


def check(reply, now=None, max_age_days=7.0):
    """{"facts": {...}, "problems": {kind: [names]}} for a parsed reply."""
    now = now or datetime.datetime.now(datetime.timezone.utc)
    found = collections.defaultdict(list)
    elements = reply.get("elements", [])
    stamp = reply.get("osm3s", {}).get("timestamp_osm_base")
    facts = {"engine": reply.get("generator", "not said"), "data as of": stamp or "not said",
             "elements": dict(collections.Counter(e["type"] for e in elements))}
    if reply.get("remark"):
        found["REMARK, the reply is not whole"].append(reply["remark"].strip())
    if not elements:
        found["empty reply: nothing there, or the question missed"].append("0 elements")
    if stamp:
        try:
            age = (now - datetime.datetime.fromisoformat(stamp.replace("Z", "+00:00"))).total_seconds() / 86400
            facts["age in days"] = round(age, 1)
            if age > max_age_days:
                found["older than wanted (or a past date was asked for)"].append(f"{age:.0f} days")
        except ValueError:
            found["date not readable"].append(stamp)

    nodes = {e["id"] for e in elements if e["type"] == "node" and "lat" in e}
    ways = {}
    for e in elements:
        if e["type"] == "way":
            ways.setdefault(e["id"], e)
    seen = collections.defaultdict(list)
    copies = collections.Counter(name(e) for e in elements if e["type"] in ("node", "way", "relation"))
    found["same object more than once"] += [k for k, n in copies.items() if n > 1]
    if any("user" in e or "uid" in e for e in elements):
        found["holds mappers' names: remove them before sharing"].append("user or uid")

    for e in ways.values():
        tags, refs, geometry = e.get("tags", {}), e.get("nodes", []), spots(e.get("geometry", []))
        if geometry:
            if None in geometry:
                found["way cut at the output box"].append(name(e))
        elif refs:
            lost = [n for n in refs if n not in nodes]
            if lost:
                found["way without coordinates for all its nodes"].append(f"{name(e)} ({len(lost)} of {len(refs)})")
        elif "center" not in e:
            found["way without any geometry"].append(name(e))
        whole = geometry and None not in geometry
        if is_area(tags) and refs and refs[0] != refs[-1]:
            touching = whole and geometry[0] == geometry[-1]
            found["outline looks closed, but its ends are two nodes" if touching
                  else "area that does not close"].append(name(e))
        if whole and len(geometry) > 1:
            kind = next((k for k in CLASS_KEYS if k in tags), None)
            if kind:
                seen[kind, frozenset(geometry)].append(name(e))
    found["same shape and kind drawn twice"] += [" = ".join(v) for v in seen.values() if len(v) > 1]

    done = set()
    for e in elements:
        if e["type"] != "relation" or e["id"] in done:
            continue
        done.add(e["id"])
        tags = e.get("tags", {})
        if "members" not in e or tags.get("type") not in ("multipolygon", "boundary"):
            continue
        rings, whole = collections.defaultdict(list), True
        for m in e["members"]:
            if m["type"] != "way":
                continue
            own, line = ways.get(m["ref"]), spots(m.get("geometry", []))
            if own and own.get("nodes"):  # node numbers are surer than equal coordinates
                line = [("node", n) for n in own["nodes"]]
            if not line:
                found["relation with members missing from the reply"].append(name(e))
                whole = False
                break
            if None in line:
                found["relation cut at the output box"].append(name(e))
                whole = False
                break
            if m.get("role") not in ("outer", "inner"):
                found["ring member with no outer or inner role"].append(f"{name(e)} way/{m['ref']}")
            rings[m.get("role") or "outer"].append(line)
        if whole:
            for role, lines in rings.items():
                if loose_ends(lines):
                    found[f"{role} ring does not close"].append(name(e))
            if not rings["outer"]:
                found["area relation with no outer ring"].append(name(e))
        if tags.get("type") == "multipolygon" and len(tags) == 1:
            found["multipolygon with no other tag (old style: look at its outer way)"].append(name(e))
    return {"facts": facts, "problems": {k: v for k, v in found.items() if v}}


def main(argv=None):
    ap = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    ap.add_argument("file")
    ap.add_argument("--max-age-days", type=float, default=7.0)
    ap.add_argument("--show", type=int, default=5, help="names listed for each problem")
    ap.add_argument("--lines", metavar="KEY=VALUE", help="list where lines of this kind stop")
    args = ap.parse_args(argv)
    try:
        with open(args.file, encoding="utf-8") as f:
            text = f.read()
        reply = json.loads(text)
        if not isinstance(reply, dict) or "elements" not in reply:
            raise ValueError
    except (OSError, UnicodeDecodeError) as err:
        print(f"Cannot read it: {err}")
        return 2
    except ValueError:
        print("Not an Overpass JSON reply. It starts:", " ".join(text.split())[:160])
        return 2
    result = check(reply, max_age_days=args.max_age_days)
    for key, value in result["facts"].items():
        print(f"{key}: {value}")
    for kind, names in result["problems"].items():
        more = f" and {len(names) - args.show} more" if len(names) > args.show else ""
        print(f"- {kind}: {len(names)}: " + ", ".join(names[:args.show]) + more)
    if not result["problems"]:
        print("Whole, as far as the reply itself can show.")
    if args.lines:
        stops = line_stops(reply["elements"], args.lines)
        print(f"Loose ends of {args.lines}: {len(stops)}" + "".join(f"\n  node/{n} at {a}, {b}" for n, a, b in stops))
    return 1 if result["problems"] else 0


if __name__ == "__main__":
    sys.exit(main())
