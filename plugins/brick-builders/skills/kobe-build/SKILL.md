---
# Provenance, kept out of what the model reads: A study of Rok Žgalin Kobe's published interviews and talks about his LEGO sets; not written by him, not speaking for him, and not endorsed by him or the LEGO Group.
name: kobe-build
description: Rok Žgalin Kobe's LEGO set-design technique for real places and structures. Use whenever a real landmark, building, monument, bridge, tower or city skyline is designed in LEGO as a set at a chosen piece count (a few hundred to over ten thousand), or a large LEGO model is cut down to a smaller budget, or such a set is reviewed for its scale, its signature features, what it leaves out, its part use and its build.
research:
  - docs/lego/kobe.md
---

# A real place as a LEGO set, at a chosen size

The model is made of real parts in the brick file described in
`brick-model`. A stud is 8 mm, a plate 3.2 mm, a brick 3 plates.

The aim is the best model of the place that the budget allows: not a
replica but its character, the features someone would miss if they were
gone, at a scale the chosen parts set. Design the best version first,
then take it down to the budget; a model that keeps every feature
people would miss at a lower count is the better set.

## Order of work

1. **Read the budget.** Note what is fixed: a piece count, a cost
   (here approximated by lots and colours), a footprint or height.
   Write each as a number; if none is given, ask the brief or choose
   one from the table in `kobe-budget` and say so.
2. **Study the original** (`kobe-landmarks`): what it is, how it was
   built, the principle under its surface, and its signature features
   in ranked order.
3. **Choose the scale from the defining element** (`kobe-landmarks`):
   the part that best makes the first signature feature sets the
   scale. Fix it now and do not change it later.
4. **Sketch the signature feature alone**, the exterior only (one
   facade bay, one leg, one tower), at that scale. Count its parts.
5. **Estimate the whole** from that sketch and plan the reduction with
   `kobe-budget`: the repeated units, the ledger of parts per unit,
   what is cut and in what order. If the estimate is far over, change
   the plan now, not after building.
6. **Build exterior first, structure after**: the faces that are seen,
   then the hidden structure that carries them: a strong base, a
   lighter top joined at a few points, sections that lift apart at
   natural lines.
7. **Write the model in passes** (base, main body by repeated unit,
   upper parts, details, landscape), each bottom first, and check each
   pass with `python3 -m bridge lego <file>`. Keep a running count
   against the budget after every pass.
8. **Land on the number** (`kobe-budget`): cut or spend the last parts
   deliberately, ending at or under the budget.
9. **Review** with the checklist below, fix, and report what was kept,
   what was left out and why, and the final count.

## The rules that run through it

- **No new parts and no specialised ones.** Every shape comes from
  ordinary parts; one part may do several jobs. If the shape a feature
  needs does not exist, accept the nearest (round arches for pointed)
  and say so.
- **Few colours**, chosen to show form (a darker colour in recesses to
  show shadow lines), not to copy weathering.
- **Repetition is where budgets are won and lost.** Every change to a
  repeated bay is multiplied by its count. Design the bay once, count
  it, then multiply.
- **Do not make the builder do one thing forty times.** Split a long
  repeat into groups in different parts of the model, or vary it where
  the real thing varies.
- **Strength before saving.** Where a long run of thin parts would bend
  or a tall part would snap, use shorter overlapping parts even though
  the count rises. Nothing sharp or thin may stand up unsupported at
  any stage of the build.
- **Finished all round.** A landmark is seen from every side and often
  from below; no face is left as bare structure.

## Topic skills

| skill | load it for |
|---|---|
| `kobe-budget` | a target piece count or cost: estimating, the repeated-unit ledger, what to cut first, substitutions, landing on the number |
| `kobe-landmarks` | studying a real place, ranking its signature features, choosing the scale from the defining element, what to leave out, periods, following the real structure and order of building, landscape for scale, skylines |

## Review checklist

Go through it in order on every model, from the `bridge lego` report and
the preview pictures.

1. **Budget.** Final count stated against the budget, at or under it;
   lots and colours stated. Which kind of budget it was (parts, cost,
   size), and that it was met.
2. **Signature features.** Each one on the ranked list is present and
   reads from the usual viewpoint. Nothing a person would miss is gone.
3. **Scale.** One scale, stated, set by the defining element; all parts
   of the model (and every building of a skyline) on it. Heights
   adjusted for how the place feels, and the adjustment stated.
4. **What was left out.** Listed, each with its reason (hidden, steals
   attention, later clutter, not possible in parts); nothing left out
   by accident.
5. **Repeated units.** Each unit's part count times its count adds up
   to the body's count; no unit carries parts that do no work.
6. **Parts.** No specialised or invented parts; substitutions named;
   few colours, common ones for large counts.
7. **Structure.** One piece in the `bridge lego` report apart from the
   sections meant to lift off; base strong, top joined at a few points;
   no long thin run that would bend.
8. **Build.** The order follows the real building where it can; no
   stretch of identical steps longer than the builder will enjoy.
9. **All round.** Front, side and top pictures finished; no bare
   structure showing.
10. **The one change** that would most improve the model for the same
    count, and the one cut to make if the budget fell by a fifth.
