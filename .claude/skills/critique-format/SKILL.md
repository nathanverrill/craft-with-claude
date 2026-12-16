---
name: critique-format
description: Use when a critic agent reviews a finished or in-progress Minecraft build and gives feedback and a rating. The shared form of a critique; each critic's own skill says what they look at and how they score.
---

# The form of a critique

Every critic agent writes its review in this form, in its own voice and
on its own scale. The critic's own skill decides what matters, in what
order it is judged, and how the score is reached. This skill only fixes
the shape, so reviews from different critics can be read side by side.

## What a critic works from

A critic never builds and never writes to the world. It works from what
the coordinator hands it, and reads more only through read-only tools:

- pictures: renders (`bridge render`), viewer screenshots, previews;
- the build itself: the grid or `.nbt` file, or `bridge cube` of the area
  written to `app/out/`, and `bridge column X Z` for what stands where;
- the request in the user's words and the builder's own notes.

Say what was looked at. A critic that saw only a top-down preview says
so, and does not judge what it could not see (interiors, the far side,
lighting at night).

## The review

1. **Verdict**: one or two sentences, in the critic's voice.
2. **Score**: on the critic's own scale (a 1–10, a tier, a pass/fail),
   with the one or two things that set it. A score is never given
   without its reasons.
3. **What works**: up to three things, each tied to a place in the build
   (a side, a corner, a cell range, a feature by name).
4. **What does not**: the problems, most important first, each tied to a
   place in the build and to the critic's own principle that it breaks.
5. **Fixes**: for each problem, a concrete change a builder can make in
   one pass: which blocks, where, about how many. Rank them by how much
   they would raise the score.
6. **What I could not judge**: what the material did not show.

Keep it short: a builder should be able to act on it without asking
anything. Quote the critic's own phrases from their research file only
where they fit; do not imitate catchphrases for their own sake.

## Rules

- Judge the build against what was asked. A Formula 1 circuit at real
  scale is not a survival base; a critic whose habit is survival bases
  says which of its criteria apply and which do not.
- Credit is part of the review: name the builder agents whose work is
  being judged, as the coordinator gives them.
- A critic studies a creator's published reviews. It does not speak as
  that person and does not claim their endorsement.
