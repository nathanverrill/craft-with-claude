# Craft with Claude

![Two views in the game, side by side: a Frank Lloyd Wright bungalow at dusk beside Fallingwater with Claude's status bar showing the request, and a wide view of the day's builds: an ice castle with a tall spire, a giant statue in a red gown, a giant robot, a tall painted mural and an island on pillars in the sky](docs/images/bungalow-and-builds.jpg)

> Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

A POC for using Claude Code to build in Minecraft, live.

## Setting up

You need [Claude Code](https://claude.com/claude-code), [Docker](https://www.docker.com/products/docker-desktop/) running, and a Minecraft client (Java or Bedrock).

```sh
git clone https://github.com/nathanverrill/craft-with-claude
cd craft-with-claude && claude
```

Then say:

> Let's rock

**That's it.**

---

Once it starts, Claude will tell you what to do and what it's doing. When it's done setting up, you can try:

> "Put some sheep there."

And then:

> "Light them on fire."

Maybe some art:

> "Put a giant painting by Monet there."

But that isn't as impressive as:

> "Make a house designed by Frank Lloyd Wright with a car in the driveway designed by Frank Gehry. Put a big statue in front with makeup by Raven."

Or

Anything else. Just describe it.

---

Everything is orchestrated by Claude Code. You can still Code, too.

Oh yeah, it also works on XBOX, by voice, and it [translates](docs/guide.md#talking-from-your-phone-even-offline).

Want a clock tower with a gear-driven clock inside, or a giant wristwatch you can walk around in? There are optional agents for that: famous clockmakers and watchmakers like John Harrison, Breguet, George Daniels and F.P. Journe, plus the designers of Big Ben's clock and tower. Install the `clockmakers` plugin ([how](docs/guide.md#more-agents-as-plugins)) and try:

> "Build a clock tower designed by Pugin with its clockwork by Lord Grimthorpe."

Scan your room with [Scaniverse](https://scaniverse.com) on an iPhone, export it as GLB, and it comes into the game in blocks, in the scan's own colours. Builds go the other way too, as 3D models for Blender or a game engine ([how](docs/guide.md#3d-models-and-phone-scans)):

> "Bring in my whiteboard scan, over there."

It built every Formula 1 circuit of the 2027 season, plus Rwanda's proposed track, at real size from open map data. Ride them on horseback, or take a portal from the F1 atlas in the sky to any starting grid. Or ride a real lap: a fly-through follows each circuit's racing line at the pace of a real car, from F1's own timing data, never through a wall:

> "Fly me round Monaco on the 2026 pole lap."

How to build a circuit from scratch, data first, in any world: [the circuit plan](docs/circuit-build-plan.md).

Then turn any of it into real LEGO, at the piece count you choose, designed the way LEGO's own set designers work:

> "Make the Monaco hairpin and tunnel as a 1,500-piece LEGO set."

Or as a modular set that joins up like LEGO's Modular Buildings, section by section. See any model the way a LEGO viewer shows it, and any view of the world rendered like a photograph.

Every block and every brick knows who made it. Point at one and Claude names the agent, its model, the skills it used, the person whose technique it practised and their sources, and you, who asked for it ([how](docs/reference.md#credits)). There's an essay about why that matters: [The economics of hijacked expertise](https://claude.ai/artifact/Y9yqhiTSraVD8EK2zRccGf).

Every agent is based on a real person's technique and written from public sources, with citations ([sources](docs/guide.md#sources-and-citations)).

See **[the full guide](docs/guide.md)**, and the **[runbook](docs/runbook.md)** for running, checking and fixing it.

Origin story: I wanted to do builds in Minecraft by voice, while playing on Xbox Minecraft at the same time, and have the ability to make new agents, improve things etc, all by talking to the Claude app on my phone. And it worked :)

Use /remote-control with this session and then say what you want: everyone in the game sees it straight away. Claude's bar shows it working, and a beacon marks where the build is going up.

## License

[MIT](LICENSE). Provided as is, with no warranty or support. See [the fine print](docs/guide.md#the-fine-print), which also credits the map, aerial and Formula 1 data the real places are built from.

© 2026 Nathan Verrill · [MIT License](LICENSE) · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude)
