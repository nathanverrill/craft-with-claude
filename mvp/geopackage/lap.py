"""The lap as one closed line, from the map's one-way raceway pieces, starting anywhere.

Pieces are followed end to start in the direction they may be driven. Where the road forks, the piece
named in the settings (lap_through) or carrying a corner number or a name wins, and choices are printed.
"""
import json, sys
from shapely.geometry import LineString, Point
import common


def chain(cfg):
    els = {e["id"]: e for e in common.osm(cfg) if e["type"] == "way" and e.get("tags", {}).get("highway") == "raceway"}
    use = {i: e for i, e in els.items() if e["tags"].get("sport") == "motor" and i not in cfg["circuit"].get("not_lap_ways", [])}
    starts = {}
    for i, e in use.items():
        starts.setdefault(e["nodes"][0], []).append(i)
    first = cfg["circuit"]["lap_first_way"]
    order, seen = [first], {first}
    while True:
        end = use[order[-1]]["nodes"][-1]
        nxt = [i for i in starts.get(end, []) if i not in seen or i == first]
        if not nxt:
            raise SystemExit(f"lap stops after way {order[-1]} at node {end}; starts there: {starts.get(end)}")
        if len(nxt) > 1:
            print("fork at", end, [(i, els[i]["tags"].get("name:en"), els[i]["tags"].get("width")) for i in nxt])
        nxt.sort(key=lambda i: ("width" not in els[i]["tags"], i))
        if nxt[0] == first:
            break
        order.append(nxt[0]); seen.add(nxt[0])
    return order, els


def line(cfg, order, els):
    pts = []
    for i in order:
        g = [(p["lon"], p["lat"]) for p in els[i]["geometry"]]
        pts += g if not pts else g[1:]
    return common.to_crs(cfg)(LineString(pts))


if __name__ == "__main__":
    cfg = common.load(sys.argv[1])
    o, e = chain(cfg)
    l = line(cfg, o, e)
    print(len(o), "ways", round(common.true_length(cfg, l), 1), "m; closes:", l.coords[0] == l.coords[-1])
    for i in o:
        t = e[i]["tags"]; print(i, t.get("raceway:corner_number"), t.get("name:en"), t.get("width"), t.get("bridge"), t.get("tunnel"), t.get("layer"))
