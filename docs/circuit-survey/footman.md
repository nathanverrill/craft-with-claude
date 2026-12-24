# Rebuilding a real circuit: research on Q3D Studios' method

> Craft with Claude · © 2026 Nathan Verrill · [github.com/nathanverrill/craft-with-claude](https://github.com/nathanverrill/craft-with-claude) · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

What the `footman` agent and its skills (`footman-method`, `footman-surface`,
`footman-edges`, `footman-check`) are built on. Read 23 December 2026. Not
affiliated with or endorsed by Andy Footman, George Pennyfather or Q3D Studios;
built from what they have said in public.

A code in bold is a source below, with the minute for a video. Captions are
machine-made or lightly edited. In the skills **[Q]** is Q3D, **[O]** another maker
named here, **[P]** general practice that nobody named here is claimed to have said.

## Who, and why this studio

Andy Footman founded Q3D Studios in 2003 and runs it **[C at 0:09]**; he worked
before at McLaren International on an early driver-in-the-loop simulator **[A,
description]**. The studio has modelled circuits for one top Formula 1 team for about
20 years **[A at 0:49]**, which it does not name in the talks. George Pennyfather is
its technical artist and made most of the tools; he gives two of the four talks alone
and wrote the article. The agent has the founder's name; the tracing, kerb and barrier
tools are Pennyfather's work.

Chosen because it is first hand, about real circuits only, made for the most
demanding users, and explained step by step in about two hours of talks.

## What they say

**Aim.** A digital twin at a given time, with no licence to liven it up **[A at 4:44 to
5:25]**. If a kerb feels wrong and the kerb is proved right, the engineers know to look
at the tyre model **[A at 6:55 to 7:42]**. Everything to 1 cm **[B at 1:51]**.

**References.** CAD drawings at first, laser scans for about 15 years **[A at 2:04,
2:19]**. Scanner on a car, joined with inertial sensors and GPS **[A at 4:02]**, about
20 km/h for density, usually one pass **[A at 29:45 to 30:07]**. Two to three billion
points; five or six zones **[A at 11:12, 11:34]**. Without a new scan they work from FIA
drawings, sometimes in days **[A at 30:32]**. About eight weeks a circuit **[A at 8:17]**.

**Ground.** Classify, filter noise, fill holes keeping the contours, mesh, view at 20
times height **[A at 11:42 to 13:39]**; extend it behind the barriers from the slope of
the surface **[A at 13:39 to 14:18]**; plaster over spikes from the rim inwards **[A at
14:25 to 15:09]**. All later geometry takes its height from it **[A at 15:09]**.

**Lines.** Plan-view curves for white lines, barriers and gravel **[A at 15:26]**. Reading
the whole track for contrast from the centre line failed on noise **[A at 16:47 to
17:20]**. A tracer reads about 20 cm ahead for the brightest points from one side and
carries straight on if it loses them; pebbles cause detours **[A at 18:25 to 20:16]**. Two
days by hand fell to an hour and a half **[A at 20:23]**. Barriers are traced the same
way from flattened non-ground points **[A at 21:05; D]**. The lines drive about 90% of the
geometry **[A at 27:11]**.

**Order.** White lines, pit openings, track, barriers, fences, run-off, materials cut in,
gravel raking, tyre marks **[B at 4:40 to 9:33]**. The tyre marks sit in braking zones so
that drivers know where to brake **[B at 9:33]**.

**Kerbs.** Strips going away from the track, lengths along it, positive or negative teeth,
hump or paint; about 95% of cases; some Italian circuits are awkward **[B at 31:22 to
32:46]**. Days became minutes **[B at 14:03]**.

**Barriers.** Fixed-length units: widen gaps, else extend, else trim; no logo cut; none on
hidden walls; orange ends at recovery gaps **[D]**. Slight irregularity as a forklift would
leave **[A at 23:29]**.

**What is left out.** Backs of buildings the driver never sees **[A at 8:42 to 9:11]**.

**Two surfaces.** Picture and physics models differ but align **[A at 37:18]**. They supply
the low-frequency ground; the client adds fine bumps **[B at 27:59 to 28:18]**. This
narrows the 2024 remark that scans let them pull out every bump **[A at 5:41]**.

**Year to year.** Barriers are rebuilt before each race **[D]**. Point numbers change with
each new scan while places hardly do, so settings are carried over by location **[E at
1:27, 51:06 to 53:04]**.

**Tests.** Drivers correct the model at debriefs, two or three weeks after a race **[A at
32:22; B at 25:11 to 25:47]**. Engineers compare data from the car on track and in the
simulator **[B at 26:45 to 27:17]**; Q3D itself does not.

**Tools.** No tool for a ten-minute job **[A at 25:41]**; small samples first **[A at
26:46]**; no do-everything nodes, and reliability over all **[B at 15:05, 18:21]**.

## From other makers

- Collect photographs, satellite pictures, point cloud; one cloud from a car and one from
  a drone; terrain, a first ribbon of road wrapped to the cloud, kerbs and run-off, lines
  and barriers; big buildings first; noise grows away from the cloud's middle; track walk
  photographs; driver comments on kerbs; not over-refining. Alex Sawczuk, Studio 397. **[F]**
- Five phases; a loft made by hand over the scan; a plain one into the game early; square-on
  photographs; surface kinds tagged. Rod Chong, Slightly Mad Studios. **[G]**
- Surfaces drawn from above in curved pieces, then conformed to the scan by a tool; driven
  after about a week; a dull object may be a braking point. Greg Hill, an associate
  producer (name garbled in captions), iRacing. **[H at 2:54, 6:01 to 7:35, 8:44 to 9:24,
  11:59]** Paint shows by reflection. **[H at 1:51]**
- Wrong scale feels odd at speed; before scanning, tracks were made by measuring wheel, level
  and photographs. Tony Gardner, iRacing. **[I]**
- Before scans, proportions rested on the artist; drivers' feel matters even with a correct
  layout. David Rezac. **[J]**
- Near-point precision matters more than absolute position; 1 cm spacing and under a
  millimetre for ride, 5 cm and under 2 mm for handling; 1 cm data fed to the tyre model.
  Chris Hoyle, rFpro. **[K]**
- What the driver uses comes before the landmark. Dennis Marcus, Cruden. **[L]**
- Historic versions need period objects, which are most of the work. Studio 397. **[M]**

## Runners-up

| Who | Why not |
|---|---|
| Alex Sawczuk, Studio 397 | Right order of work, first hand, but one interview |
| Greg Hill and iRacing | A good film of one circuit; tools are private, detail thin after the surface |
| Chris Hoyle, rFpro | Best on surface precision; nothing on edges, kerbs or looks |
| David Rezac | Best on working without scans; one short interview |
| Rod Chong, Slightly Mad Studios | Clear phases from a manager, no method inside them |
| Cruden; Unity with Mercedes-AMG F1 Academy | Principles and promotion |
| Forum modders (overtake.gg) | Site refused automated reading; authors use handles |
| Reiza, Kunos, Live for Speed | No detailed first-hand account found in the searches made |

## The script

`track_sections.py` is ours; Q3D has published no such tool. Its eight tests use made
surfaces of known slope, crown, grade, spike, hole and bump, and pass. A separate trial used
12 m of road at 3% with a 40 mm crown and random noise, 76 sections each:

| Cell | Noise | Cross slope error (RMS) | Crown error (RMS) |
|---|---|---|---|
| 0.1 m | 2 mm | under 0.01% | 1 mm |
| 0.1 m | 20 mm | 0.04% | 4 mm |
| 0.25 m | 20 mm | 0.06% | 7 mm |
| 0.5 m | 50 mm | 0.21% | 17 mm |
| 1 m | 50 mm | 0.25% | 23 mm |
| 1 m | 100 mm | 0.45% | 48 mm |

Not tried on a real surveyed road. Real errors are not random from cell to cell.

## Limits

- 1 cm is Q3D's stated aim. No public test of a Q3D circuit against a survey was found.
- They do not say how they filter noise, how large a hole they will fill, how they match
  onboard video, or how lap traces are compared. Those parts of the skills are general
  practice and marked so.
- The studio works from private scans. With only open height data the kerb and bump advice
  cannot be met; the skills say what is lost.
- Name and place words in captions are often wrong. **E** was read to about minute 53 of
  its captions; the rest is code for storing settings.

## Sources

| Code | Source |
|---|---|
| A | Footman and Pennyfather, "Lidar to Level", Everything Procedural Conference 2024: [YouTube](https://www.youtube.com/watch?v=1WGunFj1hMk), [Vimeo](https://vimeo.com/982762999) |
| B | Pennyfather, "Optimizing F1 Track Modelling in Houdini", HIVEalt (2026, from its mention of the first Madrid race that weekend): [YouTube](https://www.youtube.com/watch?v=TawJSLpylCk) |
| C | Footman and Pennyfather, "Flying Laps", Houdini Connect: [YouTube](https://www.youtube.com/watch?v=byin9e8iFd0) |
| D | Pennyfather, "F1 Simulator Track Modelling - Barrier Generation", 20 March 2025: [SideFX](https://www.sidefx.com/community/f1-simulator-track-modelling-barrier-generation/) |
| E | Pennyfather, "HDA Development for High-Precision Environments", EPC 2025: [YouTube](https://www.youtube.com/watch?v=r37VFPsFPNg) |
| F | Alex Sawczuk interview, 8 September 2023: [Le Mans Ultimate](https://lemansultimate.com/?p=979) |
| G | Rod Chong in Jack Leslie, "Here's How Game Developers Create Virtual Race Tracks": [CarThrottle](https://www.carthrottle.com/news/heres-how-game-developers-create-virtual-race-tracks) |
| H | "Behind the Scenes // Building the Circuit of the Americas", iRacing: [YouTube](https://www.youtube.com/watch?v=mq0MK6aXaV0) |
| I | Tony Gardner interview, 18 November 2011: [iRacing](https://www.iracing.com/scanning-whats-in-store-for-iracing-with-tony-gardner/) |
| J | David Rezac interview, 3 July 2023: [Straight4](https://straight4.com/news/david-rezac-lead-environment-artist) |
| K | Chris Hoyle, "How Mobile Lidar is Revolutionising Automotive Testing", 30 September 2014: [LIDAR Magazine](https://lidarmag.com/2014/09/30/how-mobile-lidar-is-revolutionising-automotive-testing/) |
| L | Cruden, "How we build 3D tracks and geographic databases for driving simulators", 3 September 2019: [Cruden](https://www.cruden.com/article/how-we-build-3d-tracks-and-geographic-databases-for-driving-simulators) |
| M | Studio 397, "The rFactor 2 Blog: Tracks", 14 October 2021: [Studio 397](https://www.studio-397.com/2021/10/the-rfactor-2-blog-tracks/) |

Also read, not used: Unity's Mercedes-AMG F1 Academy case study (2 October 2026), iRacing's
track technology page, the rFactor 2 Track Technology document (January 2012: materials and
export, not shape).
