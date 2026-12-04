"""The library's search over MCP, at http://127.0.0.1:8766/mcp on this computer (see app/docker-compose.yml).
It re-indexes changed markdown on start and every minute."""
import threading
import time

import uvicorn
from mcp.server.mcpserver import MCPServer

import library

ABOUT = (
    "Search the research, skills and instructions behind every Craft with Claude agent: architects, "
    "Minecraft builders, look designers, painters, makeup artists, film designers and the Formula 1 agents. "
    "Each result has the passage, its file and heading, who it is about, and the sources it cites."
)

server = MCPServer(name="craft-library", instructions=ABOUT)


@server.tool(description=(
    "Search every agent's research, skills and instructions by words and meaning. `person` limits it to "
    "one person (e.g. 'wright', 'trixie', 'grian'), `kind` to 'research', 'skill' or 'agent'. Returns up "
    "to k passages with file, heading, person and sources."))
def search_library(query: str, person: str | None = None, kind: str | None = None, k: int = 6) -> list[dict]:
    return library.search(query, person=person, kind=kind, k=max(1, min(k, 20)))


@server.tool(description="Who is in the library, with how many passages of research, skills and "
                         "agent instructions each has.")
def library_people() -> list[dict]:
    return library.people()


def keep_indexed(every: float = 60) -> None:
    while True:
        try:
            library.index(log=lambda m: print("index:", m, flush=True))
        except Exception as e:  # an indexing problem must not stop the server
            print("index failed:", e, flush=True)
        time.sleep(every)


if __name__ == "__main__":
    threading.Thread(target=keep_indexed, daemon=True).start()
    app = server.streamable_http_app(streamable_http_path="/mcp")
    uvicorn.run(app, host="0.0.0.0", port=8765, log_level="warning")
