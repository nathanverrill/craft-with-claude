"""The library over MCP, at http://127.0.0.1:8766/mcp on this computer (see app/docker-compose.yml).
It re-indexes changed markdown on start and every minute. It only answers: what to do with an
answer (start an agent, load a skill) is the caller's choice."""
import threading
import time

import uvicorn
from mcp.server.mcpserver import MCPServer

import library

ABOUT = (
    "Who can help, which techniques exist, and what they know: the agents, skills and research of "
    "every person in Craft with Claude (architects, Minecraft builders, look designers, painters, makeup "
    "artists, film designers, Formula 1). Agents and skills come from their own front matter; `installed` "
    "says whether the harness has one now."
)

server = MCPServer(name="craft-library", instructions=ABOUT)


@server.tool(description=(
    "Agents ranked for a need, by their description and by what their instructions and skills say. "
    "Each has invoke_as (the exact name to start it by), description, references_skills and installed "
    "(1 available now, 0 its plugin is not installed, null unknown). "
    "`namespace` limits to 'project' or plugins (one, a list or comma-separated); `provenance` adds "
    "research files."))
def search_agents(query: str, limit: int = 5, namespace: str | list[str] | None = None,
                  installed_only: bool = False, provenance: bool = False) -> list[dict]:
    return library.find("agent", query, max(1, min(limit, 30)), namespace, installed_only, provenance=provenance)


@server.tool(description=(
    "Skills (techniques) ranked for a need, from any discipline, by description and content. Any agent "
    "may use any skill. Each has invoke_as (the exact name to load it with the Skill tool), description, "
    "referenced_by (agents that list it) and installed (1 available now, 0 its plugin is not installed, "
    "null unknown); `provenance` adds attribution and research files."))
def search_skills(query: str, limit: int = 5, namespace: str | list[str] | None = None,
                  installed_only: bool = False, provenance: bool = False) -> list[dict]:
    return library.find("skill", query, max(1, min(limit, 30)), namespace, installed_only, provenance=provenance)


@server.tool(description=(
    "Passages of research, skills and agent instructions that answer a question, by words and meaning, "
    "with file, heading and person. `person` and `kind` ('research', 'skill', 'agent') each take one "
    "value or a list; `provenance` adds the sources each passage cites."))
def search_library(query: str, person: str | list[str] | None = None, kind: str | list[str] | None = None,
                   k: int = 6, provenance: bool = False) -> list[dict]:
    return library.search(query, person=person, kind=kind, k=max(1, min(k, 30)), provenance=provenance)


@server.tool(description="The views query_library can read (agents, skills, relationships, passages, "
                         "sources, files, passages_fts), their columns and the query limits.")
def library_schema() -> dict:
    return library.schema()


@server.tool(description="One read-only SQL SELECT over the views in library_schema, with ? parameters. "
                         "Bounded in rows and time.")
def query_library(sql: str, params: list | None = None) -> dict:
    return library.query(sql, params)


def keep_indexed(every: float = 60) -> None:
    while True:
        try:
            library.index(log=lambda m: print("index:", m, flush=True))
        except Exception as e:  # an indexing problem must not stop the server
            print("index failed:", e, flush=True)
            library.log_event("index", error=str(e)[:500])
        time.sleep(every)


if __name__ == "__main__":
    threading.Thread(target=keep_indexed, daemon=True).start()
    app = server.streamable_http_app(streamable_http_path="/mcp")
    uvicorn.run(app, host="0.0.0.0", port=8765, log_level="warning")
