Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

# Monaco 0.5 m: DrDonut-style rating

Looked at these renders: crit_establish_harbour, crit_harbour_water, crit_casino_district, crit_condamine. Not looked at: the other renders, interiors, night, or the cars up close.

**Score: 7.6/10. It is huge and clearly the right place, but from the air the harbour reads as broken: stepped water and white scan blobs floating in it.**

Size, effort and "is it what was asked" are all high. Wow and finish let it down in the frames a flythrough opens on.

## Fixes, biggest raise first
1. **Scan slivers in the harbour** (crit_establish_harbour, the middle and the lower left; crit_harbour_water, the middle). Loose white and grey LiDAR islands sit in open water, and some of them are boats that got melted into rock. Clear every solid patch of fewer than about 200 cells that is not joined to a quay or a hull. Fill it with water. (+0.6)
2. **Stepped water** (crit_establish_harbour, the whole lower half). The seabed shows through as diamond contour bands. Lay one flat bed at y -24 to -28 in a single dark block across the harbour and the open sea. (+0.4)
3. **Map edge** (crit_establish_harbour, the right and the bottom). The sea stops at a cut cliff in the sky. Carry the water about 300 blocks further out, or keep the cameras off the edge. (+0.3)
4. **Condamine towers** (crit_condamine). Plain white-and-brick slabs crowd the track, with blank tops and grass squares in between. Give the roofs terraces or parapets, and fill the gaps with paving. (+0.2)
5. **Casino gardens** (crit_casino_district, the middle). The blob trees hide the Casino and the rubble in front looks unfinished. Clip the canopies, and pave and plant the slope. (+0.2)
6. **Clean skyline edges** (crit_harbour_water, the lower left). The rock's flat grey cap reads as unfinished. Add texture or garden there. (+0.1)

Builder agents' work judged: the landmark builders as listed by the coordinator. The town and harbour come from the map and LiDAR scripts.
