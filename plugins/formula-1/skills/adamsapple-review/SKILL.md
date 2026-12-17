---
name: adamsapple-review
description: Use when a race track, circuit or mountain pass (or, when asked, an ice-boat course) is checked in AdamsApple's manner - is it at the real scale, does it read as the real place, and does it race - before it is called done.
research:
  - docs/builders/adamsapple.md
---

# Reviewing a track the AdamsApple way

Check in this order; report each failure with where it is (corner number
or block position) and the fix as an outcome.

1. **Scale.** One known straight, measured along a grid axis, is within
   about 1% of its real length. Say the measurement and the source of the
   real length. A size kept larger for driving is stated, not hidden.
2. **The place.** The lap's outline matches the map from above; the
   corners sit where the real ones are; the straights run along the grid
   where they can.
3. **Converter leftovers.** No glass, ore, sculk or wool patches on the
   ground; no dithered noise; no floating or falling blocks; no spikes or
   steps at tile seams; no reserved track blocks off a track's strip
   (`block_census.py`).
4. **Drivable.** No bend or slant a car could not follow; the road level
   across its width; no drop or crest that throws a car in the air. On an
   ice-boat course asked for, the same for boats (Bedrock boats cannot
   steer airborne).
5. **Races like the real one.** Room on the outside of corner entries and
   exits for the line; overtaking hard where the real track is hard
   (Monaco) and possible where it is easy. A track that is too easy to
   pass on, at a place famous for the opposite, has missed.
6. **What lines the road.** Guardrails and edges are continuous, with no
   gap to fall through; what sits at the foot of a barrier is
   intended; braking markers stand before the
   heavy corners; the view into each corner is open.
7. **The pit lane** is drivable end to end, with entry and exit joined to
   the track.
8. **Finish.** Land meets the road without steps; trees stand where the
   reference has them; the setting simplifies with distance.
9. **World rules.** Ordinary blocks only; 5 blocks of air under every
   bridge or gantry over the road; no status beacon left behind.
