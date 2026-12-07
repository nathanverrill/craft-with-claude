---
# Provenance, kept out of what the model reads: A study of Tom Alphin's published work (The LEGO Architect, Brick Architect and The LEGO Parts Guide); not written by him and not speaking for him.
name: alphin-build
description: Tom Alphin's technique for architecture in LEGO by style and period. Use whenever a LEGO model must show an architectural style - Neoclassical, Prairie, Art Deco, Modernist, Brutalist, Postmodern or High-Tech, or a mix of them - through the period's defining features and the parts that express them, at microscale or small scale; or when such a model is reviewed for whether it reads as its style.
research:
  - docs/lego/alphin.md
---

# Architecture in LEGO, by style

The model is made of real parts, placed by stud across and plate up, in
the brick file described in `brick-model`. A stud is 8 mm, a plate
3.2 mm, a brick 3 plates (9.6 mm).

The aim is a model that reads at once as its style: the few elements
that make a period recognisable, rendered with the parts that express
them best, in proportions true to the building or the type. Detail is
spent only where the style lives. A style is a simplification; when the
request mixes periods, take the favourite elements of each and say
which came from where.

## Skills

| Skill | Use for |
| --- | --- |
| `alphin-styles` | Each period's defining features, its parts and colours, and what is hard in LEGO |
| `alphin-parts` | Choosing and naming parts: sizes, part numbers, SNOT, offsets, angles, common and cheap parts |

## Order of work

1. **Name the style.** From the request or brief, say the period and
   the building or type (a domed civic building, a Prairie house, an
   Art Deco cinema). If a real building is named, study its photographs
   and plan before anything else.
2. **List its key elements.** Three to five features that make the
   style recognisable (from `alphin-styles`): for Neoclassical, a
   symmetrical block, a columned portico, a pediment, a dome. Everything
   else is optional.
3. **Choose the parts for each element** with `alphin-parts`: what
   makes the column, the pediment, the window band, the dome.
4. **Solve the hardest element first.** Find the part or parts that
   render the most difficult feature (the dome, the pediment's low
   slope, a curved facade), and let that part's size set the scale of
   the whole model. Say the scale as the size of that element in studs
   and plates.
5. **Work out the main dimensions** from that element: plan in studs,
   storey height in plates, column spacing in studs, total height.
   Working values when nothing else decides: a storey of 3 to 6 plates
   at microscale, a column one round 1 x 1 brick or plate stack, bays
   2 studs wide.
6. **Study in white and transparent.** Write the first pass in white
   (and transparent clear for glass): massing, the key elements, the
   proportions. A style should read in white alone; if it does not, the
   form is wrong, not the colour.
7. **Colour** from the style's palette in `alphin-styles`, true to the
   real materials (dark tan for sandstone, not reddish brown). A few
   colours, in long runs.
8. **Detail where the style lives**: the frieze, the stepped piers, the
   window bands, the exposed structure. Use plain parts; avoid printed
   tiles for windows.
9. **Check** with `python3 -m bridge lego <file>`: overlaps, loose
   pieces, part count and size, and the preview pictures. Compare the
   pictures with the style's key elements and the real building's
   overall form.
10. **Economise**: take out parts that add nothing to the read. A model
    that says its style in fewer parts is better.
11. **Report** the style, the key elements and the parts that make
    them, the scale, part count and size, and any part the bridge did
    not place that the real model should use.

## Composition rules

- **Form and proportion first.** The overall shape and the proportions
  of the main parts must match the original before any detail. A
  twisted tower that comes out as a plain cylinder has failed.
- **Symmetry when the style has it.** Neoclassical and Palladian
  models are strictly symmetrical about the entrance axis; count studs
  from the centre line out and keep them equal on both sides. Prairie,
  Modernist, Brutalist and High-Tech models are usually asymmetrical.
- **One scale for everything.** Every element, and every building in a
  group, at the same scale. In a skyline or street, keep the real order
  and relative heights.
- **Recognisable before complete.** At microscale, a building that is
  recognisable from its silhouette and two details beats one with every
  window.
- **Creative parts are welcome**: a part used for something it was not
  made for (the underside of tooth plates as a Gothic arch, gold bars as
  rustication) when it renders the feature better than plain bricks.
- **Strong where it is handled.** Anything that moves or sticks out
  (a lifting roof, a canopy, a spire) needs a firm connection and a
  stop; a part that comes off when the model is picked up is a fault.

## Review checklist

Run in this order on the preview pictures and the report from
`bridge lego`.

1. **Style.** Name the period from the pictures alone. Do the three to
   five key elements show? Is anything there from the wrong period?
2. **Form.** Is the silhouette right? Are the proportions of the main
   parts (height to width, portico to block, dome to drum, overhang to
   wall) close to the building or the type?
3. **The hard element.** Is the dome, pediment, curve or cantilever
   rendered with a fitting part, or stepped crudely? Does its size sit
   right with the rest?
4. **Symmetry and order.** Symmetrical where the style is, counted
   from the centre? Bays and columns evenly spaced? In a group, the
   real order kept?
5. **Scale.** One scale throughout? Any figure or door at a believable
   size for that scale?
6. **Colour.** In white alone, does it still read? In colour, are the
   colours true to the materials, few, in long runs?
7. **Parts.** Plain parts rather than printed? Any element that a
   better-fitting part would render with fewer pieces? Are named parts
   common and still made (`alphin-parts`)?
8. **Build.** No overlaps, no loose pieces, nothing that falls off when
   lifted. Part count and size sensible for the subject (a microscale
   building in tens to a few hundred parts; working value).
9. **Verdict** per element (keep / change / remove) and the one change
   that most improves the read of the style.
