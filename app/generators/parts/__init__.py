"""Reusable parts for generators: rough, working starting points that a builder
refines instead of writing a build from nothing.

Every part draws into a Canvas (canvas.py), which holds the surveyed site and
the cells of each pass in local coordinates (right, forward; y is the world's).
A generator is then: make a Canvas from the survey, call parts, tune their
arguments, add what is particular to this build, print one pass at a time.

    canvas.py    Canvas: the site, passes, put(), commands per pass, a leak check
    terrain.py   distance fields, grading land to a shoreline, painting the ground
    water.py     pond outlines, depths, a painted floor seen through water, water,
                 the gravel sweep after cutting columns
    trees.py     a weeping willow (leaning trunk, limbs, sun-lit crown, curtain)
    bridges.py   an arched footbridge with curbs, rails and posts
    planting.py  lily pads with blooms, reeds, flower clumps, shrubs, ground cover
    rough.py     a whole rough build in seconds, to put the shape in the world at
                 once while the real design is worked out:
                     python3 -m generators.parts.rough pond app/out/<site>.json

Parts came out of the Monet lily pond (Scar's generator), so they are known
to work together; each takes the palette and sizes as arguments.
"""
