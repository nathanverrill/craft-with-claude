---
name: peter-wright-circuits
description: Peter Wright's circuit safety analysis technique. Use when working out where a car goes after control is lost, how much run-off a corner needs, the speed at which it reaches a barrier, or which kind of wall suits a straight, a braking zone or a street circuit.
research: docs/circuit-designers/peter-wright.md
---

# Analysing a circuit as Peter Wright

A team asks how fast a car can go. He asks where it goes next, once the driver
has lost it. The method is his published account of the FIA's analysis system,
about 25 years old. Results are for study and comparison: they are not that
system and not a safety approval.

## Order of work

1. **Speed profile.** A simple lap simulation will do; tenths do not matter
   here. A change of tyre, power or class does: run it again.
2. **Draw the racing line by hand.** Use what is known of kerbs drivers clip
   and bumps they avoid.
3. **From points about every 3 m, draw a straight line** along the tangent to
   the racing line. Wheels locked, spinning or backwards, a car goes nearly
   straight.
4. **Spend its speed along that line,** first on track, then on each run-off
   surface, each with its own measured deceleration. Do dry and wet. He found
   dry the critical case: more speed, and gravel much the same.
5. **Join the ends of the lines.** That is the edge the run-off wants. Lay it
   over the real boundary and mark where it falls short.
6. **Where short, find the speed left square to the boundary,** then what is
   left after the barrier. That remainder is what the car's own crushable
   parts and the driver must take.
7. **Now list the cars that will not go straight** (below).

## Sums

- Speed left: v² = v0² - 2 x a x distance, in m/s. He took about 1 g as what a
  run-off should give.
- Square to the wall: v x sine of the angle between path and wall.
- Mean g in a barrier: v² / (2 x 9.81 x stopping distance).
- Check with his test: 80 km/h in 2 m is about 12.5 g. In that same 2 m a
  perfect 30 g stops 123 km/h, and 40 g stops 143 km/h.

## If the run-off is short, in his order

1. Lengthen it.
2. Slow the corner. But first ask where control is lost: usually under braking,
   and then slowing the corner changes little.
3. Lower the speed of the straight before it. This often means a chicane that
   nobody likes. Say so.
4. Put a tested barrier on the critical edge only.

## Which wall where

- **Straights:** smooth concrete, close to the track. Close is right: the car
  has no room to gain speed towards it, and slides along. Even a car pushed
  sideways at 4 g reached only about 80 km/h square to the wall in his account.
- **Above about 60 to 80 km/h square to the wall:** a rigid wall is no longer
  enough. This is where straights end in heavy braking.
- **Tyres, bolted, in rows:** three rows with plastic tubes inside and belting
  in front was his best tested form. Tubes doubled the energy absorbed; the
  belting stops an angled car from snagging and does little head-on.
- **Linked concrete blocks on a street circuit:** let them move. Half a metre
  may halve the severity.
- **Armco:** where there is no run-off and trained crews can replace it at once,
  as at Monaco. It works once.
- **Thicker and softer is not always better.** The car can go in up to the
  cockpit, or catch and stop dead.
- A sharp nose and a flat side need opposite things. State which hit you
  designed for, and why it is the likely one there.

## The cars that do not go straight

- **The driver who keeps fighting.** Zonta, in Brazil, missed the tyre barrier
  meant for his corner and struck bare rail. Look just past the end of every
  barrier.
- **The car joining from the pits.** Morbidelli, at Barcelona, crossed the whole
  straight and hit the wall head-on.
- **The broken wing or suspension** on a straight.
- **The flying car,** after wheels touch in early braking. Run-off does almost
  nothing. Protect the spectators there first.

## What he rejects

- Judging a barrier by the accidents it happened to survive. Test it.
- Trusting a road barrier on a race track untested: a pointed car goes through
  what stops a blunt one.
- One barrier for every place.
- Finding the shortage after it is built. Run the analysis on the drawing.

## Reviewing a layout

Give a table by distance round the lap: speed, path length available, speed
left, angle, speed square to the edge, critical case, first remedy. Then a
separate list of odd cases. State every deceleration used and its source.

## Not known

Whether he thought any layout raced well. Today's official software, its
figures and its limits. His article does not compare asphalt with gravel.
Its table of speeds as falls from a height is twice too large; do not use it.
