// Craft with Claude: run the bridge's game feedback from opencode, the same
// way Claude Code does through .claude/settings.json.
//
// opencode does not read Claude Code's hooks, so without this the status boss
// bar never appears and RCON command feedback leaks into chat. On every user
// message we show the request in the game (and set the quiet gamerules); when
// the session goes idle we close the request and collect stats.
//
// The fast path is left to the model here (CRAFT_BAR_ONLY): opencode cannot
// hand the hook's "already done" note back to the model, so running phrases
// from the hook would make them happen twice.

import { spawnSync } from "node:child_process"
import type { Plugin } from "@opencode-ai/plugin"

export default (async ({ directory }) => {
  const run = (args: string[], input?: string) => {
    try {
      spawnSync("python3", ["-m", "bridge", ...args], {
        cwd: `${directory}/app`,
        env: { ...process.env, PYTHONPATH: `${directory}/app`, CRAFT_BAR_ONLY: "1" },
        input,
        timeout: 15000,
        stdio: ["pipe", "ignore", "ignore"],
      })
    } catch {
      // the server or the world may be down: never let feedback break a turn
    }
  }

  return {
    "chat.message": async (_input, output) => {
      const text = output.parts
        .filter((p) => p.type === "text")
        .map((p) => ("text" in p ? p.text : ""))
        .join("\n")
        .trim()
      if (!text) return
      run(["heard"], JSON.stringify({ prompt: text }))
    },
    event: async ({ event }) => {
      if (event.type === "session.idle") {
        run(["status", "end"])
        run(["stats", "collect"])
      }
    },
  }
}) satisfies Plugin
