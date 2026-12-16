---
# Provenance, kept out of what the model reads: A study of Rok Žgalin Kobe's published interviews about pricing and reducing his LEGO sets, with BrickLink Designer Program rules from a Brick Fanatics tutorial; the step order and all budget figures are working values, not his.
name: kobe-budget
description: Use when a LEGO model must come in at a chosen piece count or cost - a real place or structure as a set of 500, 1,500, 4,000 or 10,000 pieces, a big model cut down to a smaller budget, a model priced or estimated before it is built, or a model over budget that must lose parts without losing what matters.
research:
  - docs/lego/kobe.md
---

# Taking a model to a chosen piece count

A budget is a number fixed early and kept to while the model changes
around it. The method: know what must survive, estimate from a counted
sample, cut in a set order from what nobody would miss towards what
everybody would, and land on the number on purpose.

Throughout, the budget is a set of variables. Write them at the top of
the brick file as comments and report against them:

```
# budget: PARTS=<target piece count>  TOL=<how far under is fine>  LOTS=<max lots, optional>
#         COLOURS=<max colours, optional>  SIZE=<max footprint or height in studs/plates, optional>
```

## Which budget

- **Piece count** (PARTS) is what `bridge lego` reports and what most
  requests name. It falls when parts are merged or cut.
- **Cost** cannot be priced here. Approximate it with fewer lots, fewer
  and commoner colours, and common parts. Cost and count move apart
  when parts are substituted: swapping a large, complex part for
  several small cheap ones lowers cost and raises count. Say which
  budget a choice serves.
- **Size** (SIZE) is the box or the shelf: a footprint or a height.
- If the request gives none, pick PARTS from the table below and say
  so. TOL working value: finish between 95% and 100% of PARTS; going
  a few parts over to reach a round or meaningful number is allowed
  when the brief allows it.

## Reference points

His sets, for scale of ambition (counts are published):

| pieces | set | what that count bought |
|---|---|---|
| 346 | Big Ben (Architecture) | one tower, microscale |
| 596 | UN Headquarters | one slab and its plaza, small |
| 1,188 | Imperial Hotel | a low complex with roofs and terraces |
| 4,383 | Notre-Dame de Paris | full structure inside and out, about 55 x 37 cm |
| 9,036 | Colosseum | full ellipse, three column orders all round |
| 10,001 | Eiffel Tower | about 1.5 m tall, every lattice face |

Working values, not his, for what a budget holds:

| PARTS | what fits |
|---|---|
| about 500 | one landmark at microscale or a skyline of 5 or 6 buildings; signature silhouette and one or two features; no interior |
| about 1,500 | one building with its main facade rhythm and roof, a small setting |
| about 4,000 | a large building complete on every side, some interior or structure shown, a modest setting |
| about 10,000 | a major landmark at large scale with full detail and its setting |

## The method, step by step

1. **Fix the budget variables** and write them down. Do not change them
   later; change the model instead.
2. **Rank the features** with `kobe-landmarks`: signature (must
   survive), supporting (keep if possible), optional (first to go).
   This ranking decides every cut below.
3. **Have the unlimited version, or imagine it.** Cutting down an
   existing large model: that model is the study. Starting fresh: know
   what the model would have with no limit, so the cuts are chosen, not
   accidental. Do not build it in full unless asked.
4. **Choose the scale from the defining element** (`kobe-landmarks`).
   If two scales are possible (the element in a 1x1, 2x2 or 3x3
   version), estimate both.
5. **Count a sample.** Build one repeated unit (a facade bay, a leg
   panel, a window module, one storey of a tower) and count its parts
   with `bridge lego`. List every repeated unit with its count:

   ```
   unit               parts each   times   total
   arcade bay              46        40    1,840
   ...
   ```

   Add the one-off parts (base, roofs, crown, landscape) as estimates.
   The sum is the estimate. Working value: allow a fifth extra for
   joins, seams and structure not yet drawn.
6. **Compare and plan.** If the estimate is within TOL, build. If it is
   over, take the cuts below in order, writing each one's saving
   (parts per unit x times) in the ledger, until the estimate fits.
   If it is far under, spend the surplus last (step 10), not first.
7. **Build in passes, recount after each.** Keep the ledger current;
   the model will differ from the estimate, the budget does not.
8. **Check strength** after every cut: a saving that leaves a long run
   of thin parts to bend, or a tall part on one stud, is undone.
9. **Check the ranking**: every signature feature still reads from the
   usual viewpoint in the preview pictures.
10. **Land on the number.** Under budget: spend the remainder on a
    small detail with a story (a plaque, a lamp, a figure of the real
    machinery) or on strength. Over by a little: make one more cut from
    the list. Report the final count, the lots and colours.

## What to cut first

In this order, each step only while the next would cost something that
matters more. Items marked *(his)* are from his sets; the order is a
working order.

1. **Hidden volume.** Make the inside hollow; fill only what is seen or
   carries load; build hidden structure from long common parts in one
   colour. (Exterior first, structure after *(his)*.)
2. **Merge without losing anything.** Wherever several small parts make
   a surface no one reads as several (a floor, a flat wall, a roof
   field), use the fewest larger parts (`fill` does this). Except where
   strength wants short overlapping parts: long plate runs in 1 x 6,
   not 1 x 12, even though that adds parts *(his)*.
3. **Context that steals attention or dates the place**: modern
   railings, signs, kiosks, add-ons that crowd the usual view (the
   Eiffel Tower's restaurants and today's security fences were left
   out *(his)*). Show the place at its best moment, combining periods
   if that helps *(his)*.
4. **Interior and parts not seen** from the usual viewpoints, unless
   the interior is itself a signature feature (as on Notre-Dame).
5. **The repeated unit.** Simplify one bay and the saving multiplies:
   one part fewer in a 40-times bay saves 40. Look for the part doing
   least work in each unit. Every change reverberates round the model
   *(his)*, so settle the unit before copying it.
6. **The setting.** A simpler base, fewer trees, plainer ground; keep
   only enough landscape to give scale. Build the base quickly in
   plain large parts *(his)*.
7. **Optional features**, lowest ranked first.
8. **Scale down one step**, only if the defining element still has a
   version at the smaller scale (a 3x3 detail becomes a 2x2). Re-count
   the sample; working value: a hollow model's count falls roughly with
   the square of the scale, a solid one's with the cube.
9. **Supporting features**, simplified before removed: a column order
   suggested by one part instead of three, a roof field plain instead
   of patterned.
10. **Never the signature features.** If the budget cannot hold them,
    say so and give the smallest budget that can, rather than cutting
    one.

## Substitutions

- **One part, several jobs.** Find a part whose shape answers more
  than one feature and use it for all of them (one candle part made
  both columns and flying buttresses *(his)*). Fewer lots, shorter
  parts list.
- **Common over special.** Use parts made in quantity and in the common
  colours (greys, black, white, tan, reddish brown, red). No new or
  specialised parts; a missing shape is replaced by the nearest
  existing one, and the change named.
- **For cost:** a large, complex part can cost more than the several
  small, common parts that make the same shape; swap it when cost is
  the budget, and accept the higher count *(his)*.
- **For count:** many small parts become one larger one where the
  surface stays the same.
- **For colours:** fewer colours, chosen to show form (recess darker
  than face), not every shade of the real stone.
- **In this project's catalogue** (`brick-model`), only bricks, plates,
  tiles, 45- and 30-degree slopes, 1 x 1 rounds, jumpers and side-stud
  bricks can be placed. Build other shapes from these, and list a part
  that cannot be placed as an `extra` line with its real number.

## Designing for a program's palette

When the model must use a fixed parts palette (for example a BrickLink
Designer Program series), use only parts and colours in that palette;
a single wrong colour gets a design rejected. That program aims at
about 2,500 pieces on average across its finalists, so a design near
that is easiest to place. Count parts from the full model, not a total
that counts a sub-model as one.

## Checks

- Budget variables written at the top of the file; final count, lots and
  colours reported against them.
- The ledger adds up: units x counts + one-offs = the reported count,
  within a few percent.
- Every cut listed with its saving and its reason, in the order taken.
- Every signature feature still present; any supporting feature cut
  is named.
- No saving bought with a weak part: the `bridge lego` report shows one
  piece (and planned sections), no loose parts.
