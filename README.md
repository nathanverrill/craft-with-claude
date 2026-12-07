# Craft with Claude

![Two requests in the game, side by side: a Frank Lloyd Wright bungalow at dusk beside Fallingwater, and giant sheep set on fire on the beach, each with Claude's status bar showing the request](docs/images/bungalow-and-sheep.jpg)

> Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

A POC for using Claude Code to build in Minecraft, live.

I wanted to do builds in Minecraft by voice, while playing on Xbox Minecraft at the same time, and have the ability to make new agents, improve things etc, all by talking to the Claude app on my phone. And it worked :)

And it's multilingual! ([talk from your phone in any language](docs/guide.md#talking-from-your-phone-even-offline))

![Giant sheep on a beach. Across the top, the request as it was heard, "make the sheet tiny and rainbow", and below it Claude's progress bar; a beacon marks the spot, with a Frank Lloyd Wright house behind](docs/images/claude-at-work.jpg)

Say it and watch: your words appear in the game straight away, Claude's bar shows it working, and a beacon marks where the build is going up.

## Setting up

You need [Claude Code](https://claude.com/claude-code), [Docker](https://www.docker.com/products/docker-desktop/) running, and Minecraft (Java or Bedrock).

```sh
git clone https://github.com/nathanverrill/craft-with-claude
cd craft-with-claude && claude
```

Then say:

> Let's rock

That's it.

See **[the full guide](docs/guide.md)**, and the **[runbook](docs/runbook.md)** for running, checking and fixing it.

p.s. It really is awesome.

## Some things it built

![A tower from the bottom of the world to the build limit, a different scene on every level: a Japanese garden, a pagoda, a floating street, modern towers, a sky port with an airship, an enchanted garden and a citadel on top](docs/images/showcase-tower.jpg)

Twelve builder agents at once, one layer each, from bedrock to the build limit.

![A wide view over a forest: an ice castle with a tall spire, a giant statue in a red gown, a giant robot, a tall painted mural and an island on pillars in the sky](docs/images/world-panorama.jpg)

A day's requests, side by side.

![A house with red walls and hanging vines under a floating stone island, a waterfall falling past it, with a mural and a giant robot behind](docs/images/floating-island.jpg)

## License

[MIT](LICENSE). Provided as is, with no warranty or support. See [the fine print](docs/guide.md#the-fine-print).

© 2026 Nathan Verrill · [MIT License](LICENSE) · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude)
