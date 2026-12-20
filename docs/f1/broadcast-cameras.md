# Broadcast cameras at Monaco

> Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

The fixed TV cameras of the Monaco world feed, placed on the built circuit so a replay can cut between them the way the broadcast does.

- **Reference:** `app/generators/circuits/monaco05/cameras.json` lists 29 cameras. Each has a mount given against the track model (station, side, distance, height), the stretch it can follow and the stretch where it is on air in the default edit. It also records its lens, why it is there, what it rests on (`basis`) and the sources.
- **Resolved:** `PYTHONPATH=app python3 app/generators/circuit/cameras.py monaco05` writes `app/out/circuit/monaco05/cameras.json`. For each camera it gives the eye in blocks, the feet position for `/tp`, latitude and longitude, and the landmark it stands on. It also gives the yaw and pitch to the car every 5 m, whether each sight line is clear, and the lap edit (`edit`: `[from, to, camera]`). Nothing is written to the world.

## What the research found

No published plan of Monaco's camera positions exists. What is on record:

- **Who directs:** until 2022 the Automobile Club de Monaco ran the world feed through local producers (TMC, with Euromedia's trucks), and chose the camera positions. F1 produced it for the first time in 2023, keeping the familiar angles and adding new ones.
- **How many:** 24 trackside cameras plus 10 slow-motion cameras at the overtaking places (2013). By 2017 there were 51 cameras, including four 500 fps super slow-motion systems. About 50 onboards are run by F1.
- **Named positions:**
  - the tunnel exit looking back into the mouth (2018);
  - a camera inside the Fairmont hairpin, and a jib in front of the hotel (a reader's report, 2018);
  - the elevated Mirabeau view;
  - the Fairmont roof over the hairpin;
  - the Swimming Pool exit, where cars brush the barrier in front of the stand.
- **Viewers on the 2023 feed:** lower angles, wide street shots, the Piscine exit framed too tight, and a helicopter in practice.

## How the positions were set

Each camera's `basis` says how far to trust it:

- **reported** (5): the position is named in a source.
- **on_air** (17): a well-known world-feed shot. Its mount was worked out from the picture, the corner and the LiDAR roof heights.
- **inferred** (7): no source places it. A sight search chose the mount to cover a stretch that the others cannot see, such as the tunnel's curve, the foot of Beau Rivage, the straight under the plane trees and the harbour front.

Rooftop cameras stand on the roof edge facing the track. Any camera may be raised up to 8 m (a mast or tower) until it sees the car on 80% of its range. Sight lines are checked against the IGN LiDAR surface, and inside the tunnel against the road under the roof.

The edit cuts to the planned camera wherever it sees the car, and otherwise to one that does. With it, the car is in view on 96% of the lap. The rest are short stretches of 10 to 35 m.

Not in the file: onboards (`playback.py --view onboard`), the helicopter, pit-lane and grandstand radio cameras, and the static top-down camera praised in 2023, which no source places.

## Sources

SVG Europe (2013, 2017); Motorsport Broadcasting (2018, 2023); GrandPrix.com (2021); Autosport Forums (2023). Mercedes-AMG F1 and Autosport features and grandstand guides were seen only as search summaries. Full references are in the reference file's `sources`.
