"""Ask the running server whether it knows every block and state the volume uses. Prints only those it refuses."""
import json, os, sys
from kit import VOLUME
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../app"))
from bridge.common import connect, load_env
pal = json.load(open(os.path.join(VOLUME, "volume.json")))["palette"]; bad = []
os.chdir(os.path.join(os.path.dirname(os.path.abspath(__file__)), "../../app")); load_env()          # its settings lie there
with connect() as c:
    for b in pal:
        r = c.command("execute if block 0 0 0 " + b)
        if not any(t in r for t in ("Test failed", "Test passed", "not loaded")):   # it read the name
            bad.append((b, r[:120]))
print(f"{len(pal) - len(bad)} of {len(pal)} known"); [print(" ", *q) for q in bad]
