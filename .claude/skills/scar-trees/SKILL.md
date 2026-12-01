---
name: scar-trees
description: Use when designing, generating or reviewing custom trees in Scar's style - giant redwoods, leaning wind-blown oaks, pines with roots, stylised fantasy trees, or trees with no leaf blocks (spring, dead, cherry, autumn, snow) - and when scaling trees next to a building for forced perspective. Scar's dirt method, trunk-first order, one-side lighting and leafless foliage palettes.
---

# Custom trees

Source: `docs/builders/scar.md` (dmPC0DtIycw, yc21mKjPUw0,
1TMYtnG9r2Y, U5XDgsiOVFM, SlFH-UYTsXg, 88ODAMKW4K4, fGY2g0jMsVo,
q0Guvw3hFz8).

## Method

- **Mark, then sculpt in dirt.** Place markers at each tree position.
  Build the trunk and limbs in dirt, check proportion and scale, then
  swap the dirt for the permanent wood (yc21mKjPUw0).
- **All trunks, then all leaves.** Judge the bare forest before leafing
  any of it (1TMYtnG9r2Y).
- **No formula, but a direction.** The trunk leans to one side, as if
  toward water, heavier there, or pushed by wind (dmPC0DtIycw,
  U5XDgsiOVFM).
- **Hanging pieces** under the canopy give the tree movement
  (U5XDgsiOVFM). Covered branches are rough placeholders.
- **Imperfect.** Dead or broken branches; no two trees alike; one or two
  dead trees in a forest (1TMYtnG9r2Y, fGY2g0jMsVo). Avoid the trap of
  trees drifting toward symmetry as you build many.
- **Light from one side.** Highlight blocks on the sun side, darker in
  the core and the far side. Trees in open light stay lighter down the
  trunk than trees under canopy (dmPC0DtIycw, 1TMYtnG9r2Y).
- **Scale to the building.** Next to a build, keep trees small so the
  build reads large (forced perspective); remove one that outgrows it
  (SlFH-UYTsXg). Skinny trunks where bridges and tree houses must fit
  (yc21mKjPUw0). Remove a tree that makes a scene busy (q0Guvw3hFz8).

## Types

- **Redwood** (1TMYtnG9r2Y): massive textured trunk, branches
  crisscrossing at the top, gaps that let light shafts through, one
  side shadowed. Leaf-hungry: roughly two and a half shulker boxes of
  leaves each.
- **Pine** with a small visible root system at the base (88ODAMKW4K4).
- **Stylised fantasy** after Eyvind Earle: moss and diorite or granite
  [?] in the crown (88ODAMKW4K4).
- **Japanese maple**: small, along water (fGY2g0jMsVo).

## Leafless trees (dmPC0DtIycw)

Foliage from coloured blocks, interior dark, exterior light:

| Tree | Wood | Foliage dark → light |
|---|---|---|
| Spring | oak, spruce | green terracotta, green wool [?], green concrete powder [?], lime terracotta, lime concrete |
| Dead | dark oak logs → planks, stairs → fences, gates | none; cobwebs; dead coral, cobblestone, coarse dirt below |
| Cherry | dark oak + fences, gates | terracotta, wool, pink concrete powder; pink carpet below |
| Autumn | oak, spruce only | red and orange terracotta; floating concrete powder |
| Snow | oak, spruce | white concrete powder (shadow), snow block (highlight), snow layers on top, carpet on fences |

Scar holds powder up with string. For the cherry tree, flatter foliage
tiers reaching further from the trunk are the stated next step.

## In generator code

- Grow the trunk as a lean vector (a fixed lean direction per tree,
  seeded) with radius tapering by height; limbs branch off with their
  own lean, and the wood block steps down from log to planks and stairs
  to fences and gates as radius falls (dead and cherry recipes).
- Foliage index from exposure: dot product of the cell's offset from
  the crown centre with the sun direction, plus distance from centre;
  sun side and outer shell get the light end of the list.
- Add hanging cells: below the canopy's lower shell, extend short
  downward runs (one to three cells) at a capped count.
- Gravity blocks: concrete powder placed by command falls on the next
  block update. Either give every powder cell a support below (string,
  i.e. `tripwire`) placed first, or substitute concrete or wool.
- Scale constant: cap tree height at a named fraction of the nearest
  building's height so the forced perspective is a reviewable number.
- Seed per tree; vary lean, height and branch count from short lists.
