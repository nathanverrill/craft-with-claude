---
name: anatomy-review
description: Use when reviewing a human figure or statue for anatomy - its proportions, pose, balance, joint angles, limb shapes and the figure's own left and right - from preview pictures (front, side, back), a joint table or a built figure, before or after its blocks go in.
research:
  - docs/designers/anatomy.md
---

# Reviewing a figure's anatomy

Rules and numbers are in `anatomy-proportions` and `anatomy-pose`; the
sources are in `docs/designers/anatomy.md`. Review what the figure's
body does. Leave its style, face, hair, makeup, costume and colour to
the builder and the look designer.

## Before you start

- Get the request in words (who the figure is, what the pose should
  say), the figure's height H in blocks, its canon (or infer one), which
  way it faces, and the viewpoint it is seen from.
- Look at every view you are given. Front, side and back each hide a
  different fault: the side shows the weight line front to back and
  bent knees; the back shows the spine curve and the hip tilt.
- If you have a joint table, check it by arithmetic (lengths and angles
  from coordinates). If you have only pictures, measure in blocks
  against a known part (the head or the total height).

## The checklist, in order

Stop at the first item that fails badly enough to change everything
after it (a wrong side, a falling figure); fix that first.

1. **Sides.** Is each limb on the side the request means, as the
   figure's own left or right? In the front view, the figure's right is
   on the picture's left. Is the joint table consistent with the
   pictures? Wrong if any named limb is on the other side.
2. **Gesture.** Is there one clear line of action from the head
   through the spine to the engaged foot? Does the pose say what was
   asked (calm, proud, waving, striding)? Wrong if the figure is stiff
   and symmetrical when it should be relaxed, or reads as a different
   action.
3. **Balance.** Drop a vertical from the pit of the neck. Standing on
   one leg, does it land on or within one block of that foot? On two,
   between the feet? Check it in the front and the side view. Wrong if
   it lands outside the feet by more than a tenth of the foot spread,
   unless the spec says the figure is in motion.
4. **Contrapposto** (if one leg carries the weight). Is the hip over
   the engaged leg higher? Are the shoulders tilted the other way, by
   less than the hips? Is the engaged leg sloping in toward the foot
   under the neck? Is the free knee bent? Does the head turn toward the
   engaged side? Does the arm on the engaged side hang and the other
   work? Wrong if hips and shoulders tilt the same way, or if the free
   leg is straight and the engaged leg bent.
5. **Proportions.** Count heads. Are the landmarks where the canon puts
   them: elbow at the navel, wrist at the crotch, fingertips at
   mid-thigh, crotch near half height, knee at about 0.28 H? Upper arm
   0.21 H, forearm 0.15 H, hand about the face's length, foot 0.15 H?
   Wrong if any length is off by more than 10% of its value or a block,
   whichever is bigger.
6. **Large head** (if the head is enlarged). Do the shoulders span at
   least 1.2 head-widths? Is the neck at least a third of the head's
   width? Is the body below the chin to its own canon? Are the hands and
   feet enlarged a little with the head? Wrong if the head overhangs the
   shoulders, sits on a pin neck, or the body has shrunk into an even
   tube.
7. **Limb shape.** Does every limb taper from root to end: thigh about
   a third narrower at the knee, calf and forearm about two fifths
   narrower at the ankle and wrist? Is each knee and elbow no wider than
   the limb above it? Wrong if a joint is a ball wider than the limb
   ("blob joint"), a limb is the same width all along ("sausage" or
   "pole"), or a limb swells in the middle beyond the girth table
   ("bulbous").
8. **Joint angles.** Is every bend inside the natural range in
   `anatomy-pose`? A raised arm with a soft elbow (10-25°)? No elbow or
   knee past straight? Hanging arms bent 10-20° and clear of the hips?
   Wrong if a joint is at or past its limit, a raised arm is dead
   straight, or the two arms or the two legs mirror each other exactly
   in a relaxed pose.
9. **Shoulder with a raised arm.** Does the shoulder rise and the
   upper arm leave from above the shoulder line? Wrong if a raised arm
   sprouts from the corner of a level shoulder like a flagpole.
10. **Hands and feet.** Is a resting hand curled, index least, little
    finger most? Is a held object gripped? Is the engaged foot flat and
    under the body, the free foot flat or on its ball? Are the feet
    turned out a little? Wrong if hands are flat paddles or feet point
    straight ahead side by side in a relaxed pose.
11. **From the viewpoint.** Seen from where the player stands (often
    below), does anything foreshorten badly: a head that looks tiny, an
    arm pointing at the viewer that vanishes? Wrong if the main read of
    the pose fails from the main viewpoint.
12. **Verdict.** Pass, or the list of fixes, most important first, and
    the one fix that matters most.

## How to write a correction

Every correction names the part with the figure's side, says what is
wrong in one clause, and gives the fix as numbers the builder can
place: a coordinate, a length, a width or an angle. Never "make it more
natural".

- "Figure's R arm is on the viewer's right (figure's L). Move the raised
  arm to negative `right`: R shoulder r -5, elbow r -9 u 46, wrist r -10
  u 53."
- "R elbow is straight (0°). Bend it 20°: move the wrist from r -9 u 55
  to r -10 u 53, f 3."
- "Weight line from the pit of the neck (r 0) lands 3 blocks inside the
  L foot (r +3). Shift the torso and head +2 in `right`, or move the L
  ankle to r +1."
- "Hips and shoulders both drop to the L. Raise the L hip 1 block and
  lower the L shoulder 1 block."
- "Knees are 6 wide, thighs 5 above them (blob joints). Knees 4 wide;
  thighs 6 at the top tapering to 4 at the knee; calf 3-4; ankle 2."
- "Crotch at u 17 of H 48 (0.35 H): legs too short for an 8-head
  figure. Crotch at u 23-24; knee at u 13."
- "Head 12 wide on shoulders 10 wide. Shoulders to at least 15, neck 4
  wide."

## Writing a pose spec (when asked)

When asked to specify a pose rather than review one, write, in this
order and under one screen:

1. The request in one line, the canon, H and the facing.
2. Which leg is engaged and which arm works, as the figure's sides,
   with the sign of `right` each is on.
3. The line of action in one sentence.
4. The joint table, as in `anatomy-pose`, checked by arithmetic.
5. Limb widths at root, middle and end in blocks, from
   `anatomy-proportions`.
6. Hands and feet in one line each.
7. Anything that is deliberately off canon (a big head, a falling
   figure) and why.
