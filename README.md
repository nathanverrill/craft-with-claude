# Craft with Claude

![Two requests in the game, side by side: a Frank Lloyd Wright bungalow at dusk beside Fallingwater, and giant sheep set on fire on the beach, each with Claude's status bar showing the request](docs/images/bungalow-and-sheep.jpg)

> Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

A POC for using Claude Code to build in Minecraft, live.

I wanted to do builds in Minecraft by voice, while playing on Xbox Minecraft at the same time, and have the ability to make new agents, improve things etc, all by talking to the Claude app on my phone. And it worked :)

## Setting up

You need [Claude Code](https://claude.com/claude-code), [Docker](https://www.docker.com/products/docker-desktop/) running, and Minecraft (Java or Bedrock).

```sh
git clone https://github.com/nathanverrill/craft-with-claude
cd craft-with-claude && claude
```

Then say:

> Let's rock

That's it. Claude checks your computer, starts a local Minecraft server (if it isn't already running) and tells you how to join.

See **[the full guide](docs/guide.md)**.

## License

[MIT](LICENSE). Provided as is, with no warranty or support. See [the fine print](docs/guide.md#the-fine-print).

© 2026 Nathan Verrill · [MIT License](LICENSE) · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude)
