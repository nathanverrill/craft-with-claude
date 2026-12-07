---
name: anatomy-pose
description: Use when posing a human figure or statue, or checking its pose - contrapposto and the tilts of hips and shoulders, balance over the feet, natural joint angles and resting bends, hands and feet, the figure's own left and right, and writing the pose as a joint table in cube coordinates.
research:
  - docs/designers/anatomy.md
---

# Posing a human figure

The research with sources is `docs/designers/anatomy.md`. Values marked
**working** are chosen for building; everything else is sourced there.
Proportions are in `anatomy-proportions`.

## Left and right: the figure's own

- Left and right always mean the figure's own sides [WAT, WDO]. Write
  "the figure's right arm", never "the right arm" alone.
- When the figure faces the viewer, its right is on the viewer's left.
- In a cube grid, `right` runs from the player's left to their right
  and `forward` runs away from the player. A figure facing the player
  (looking toward the near edge) has its **own right at negative
  `right`** (the low columns) and its own left at positive `right`. A
  figure with its back to the player has its own right at positive
  `right`.
- Check it in every preview: in the front view the figure's right hand
  is on the picture's left. In the back view the two sides swap.
- Name the sides in the joint table once (`R` = figure's right) and
  never mix in the viewer's sides.

## Contrapposto

The pose of almost every classical standing statue [WCP, WDO, WDV]:

1. **One leg takes the weight.** The engaged leg is straight or very
   slightly bent; the free leg is bent and its foot often drawn back
   onto its ball, or set forward [WCP, GAC, WDV].
2. **The hips tilt**: the hip over the engaged leg rises, the other
   drops [WDO].
3. **The shoulders tilt the other way**: the shoulder over the engaged
   leg drops [WCP, BAL].
4. **The torso** is shortened on the engaged side and lengthened on the
   free side, a slight S-curve through the trunk [WDO, WDV].
5. **The head turns toward the engaged leg** [GAC].
6. **The arms cross over**: the arm on the engaged side hangs relaxed;
   the arm on the free side works (bent, raised or holding) [GAC, WDO].
7. **The engaged leg is never vertical**: it slopes from its hip joint
   in toward the foot under the pit of the neck [LDA].

Angles (working; no source gives them in degrees):

| Part | Natural | Too much |
|---|---|---|
| Hip line tilt | 5-10° | over 15° |
| Shoulder line tilt, opposite | 3-8°, less than the hips | the same way as the hips |
| Free knee bend | 10-25° | over 40° standing |
| Engaged knee | 0-5° | locked past straight |
| Engaged leg from vertical | 3-8°, foot toward the midline | vertical, or foot outside the hip |
| Head turn toward the engaged side | 10-30° | over 60° |
| Head tilt | 0-10° | over 20° |

A pose with the weight split evenly on both feet is allowed (a soldier,
a monument): then hips and shoulders are level and the figure is
symmetrical on purpose [BAL].

## Balance and the gravity line

- Drop a vertical line from the pit of the neck. Standing on one leg,
  it lands on or just beside the supporting foot [LDA]. Standing on two
  legs with the weight shared, it lands between the feet, nearer the
  foot that carries more [BAL, JM].
- A cross-check: the line from the middle of the rib cage and pelvis
  masses lands in the same place [BAL].
- The edges of the shoulders sit roughly above the edges of the pelvis
  [LDA].
- Anything held out (an arm, a raised sword, a heavy head) moves the
  mass that way; the hips push the other way to keep the line over the
  foot [JM].
- Only a static figure must balance. A figure caught mid-step, mid-throw
  or diving may be off balance on purpose [BAL]; say so in the spec, or
  the reviewer will call it falling.
- Marble statues hide a prop behind the supporting leg (a stump) [WDO,
  WDV]. In blocks the legs need none; use one only if a pose leaves the
  weight line outside the feet.

## Joint ranges and resting bends

The limits are clinical maximums [WIKEM, CDC]. A pose that touches a
limit looks strained; a natural one stays well inside. Resting bends
are working values, reasoned from the limits and from the relaxed
postures measured in weightlessness, where no joint was straight
(elbow 45-94°, knee 11-87°) [NASA].

| Joint | Limit | Natural range in a pose (working) | At rest (working) |
|---|---|---|---|
| Neck rotation | 80° | up to 45° | 0-30° |
| Neck bend forward / back / side | 60 / 75 / 45° | up to 30 / 30 / 15° | 5-15° forward |
| Trunk twist / side bend | 30 / 25° | up to 20 / 15° | 0-10° |
| Shoulder: arm forward and up | 170-180° | up to 160° | 0-20° |
| Shoulder: arm out to the side and up | 180° | up to 160° | 5-15° (the arm clears the hip) |
| Shoulder: arm back | 50° | up to 30° | |
| Elbow | 0-150° | 10-140° | 10-20° hanging |
| Elbow past straight | 0-5° | never | |
| Forearm turn (palm down / up) | 80 / 80° | up to 60° | palm toward the thigh |
| Wrist up / down | 60 / 60° | up to 40° | 0-15° down |
| Wrist toward thumb / little finger | 20 / 30° | up to 15 / 20° | in line, a little to the little finger |
| Hip: leg forward / back / out | 100-130 / 30 / 40° | up to 90 / 20 / 30° | |
| Knee | 0-140° | 5-130° | 5-25° |
| Ankle: toes up / down | 15 / 55° | up to 10 / 40° | |

Rules that come up again and again (working, from the limits above):

- **A raised arm keeps a soft elbow of about 10-25°**, unless it is
  pushing or reaching to the limit on purpose. A straight arm reads as
  a pole.
- **A raised arm lifts its shoulder.** Above about 90° the shoulder
  and collarbone rise and the trapezius bunches toward the neck; the
  upper arm then starts above the shoulder line, not at its corner
  (inferred from the shoulder's range; not stated in a source read).
- **Hanging arms** bend 10-20° at the elbow and hang a little forward
  of the hip, palms toward the thighs; the wrist reaches the crotch
  [ANSUR].
- **No joint is at 0° or at its limit** except the engaged knee (which
  may be straight) and a held weight.
- **Two arms or two legs never mirror** in a natural pose: change at
  least one joint by 15° or more between the sides [WDO].

## Hands and feet

- **The resting hand curls**: the fingers bend through about 70-90° in
  total, the index least and the little finger most, the tips pointing
  toward the base of the thumb, so the fingers are not parallel and
  overlap a little [JCDR, YALE].
- **A hanging hand** is in line with the forearm, palm toward the thigh,
  the thumb forward (working).
- **A held object** is gripped with the fingers wrapped round it and the
  wrist bent a little toward the little finger (working).
- **Hand length** is about the face's length, 0.11 H; a hand built
  shorter than the face looks like a paw [WBP, ANSUR].
- **Feet**: the foot is 0.15 H long [ANSUR]. Standing feet turn out a
  little, about 10-20° each from straight ahead (working). The engaged
  foot is flat; the free foot is flat and forward, or back on its ball
  [GAC, WDV].
- In blocks, a hand under about 3 blocks long is a mitten: the thumb is
  the one part worth showing.

## Gesture before detail

- Give the pose one **line of action**: a single curve from the head
  through the spine to the engaged foot, never an S-squiggle; more
  curve means more force [LOA]. A second line may run through the arms
  [LOA].
- Check it from the main viewpoint. A limb along the line of sight
  looks shorter (foreshortening) [WPS]: a statue seen from below makes
  the legs look long and the head small, which is one reason to enlarge
  the head [WDV, UVU].

## Writing a joint table

A pose spec is a joint table in the builder's cube coordinates
(`right`, `up`, `forward`; `right` 0 is the middle column, `up` 0 the
bottom layer, `forward` 0 the near row). Give each joint centre, the
figure's facing, and the angles that make the pose:

```
figure: facing the player (toward forward 0); canon 8 heads; H = 48 (u 0-47)
sides: figure's R at negative right, figure's L at positive right
engaged leg: L; free leg and working arm: R
gravity line: pit of the neck (r +1, f 6) over the L ankle (r +1, f 6)

joint            side  r    u    f    angle
head top          -   +1   47    6    turned 20° toward L, tilt 5°
chin              -   +1   41    5
pit of the neck   -   +1   39    6
shoulder          R   -5   38    6    high (opposite the hips)
shoulder          L   +7   37    6    low
elbow             R   -9   46    5    arm raised to about 150°
wrist             R  -10   53    3    elbow bend 20°
elbow             L   +8   28    5    hanging
wrist             L   +8   21    3    elbow bend 12°
hip joint         R   -3   23    6    free side: low
hip joint         L   +4   24    6    engaged side: high
knee              R   -3   12    4    bend 20°, knee forward
ankle             R   -3    1    6    foot drawn back onto its ball
knee              L   +3   13    6    bend 4°
ankle             L   +1    1    6    under the pit of the neck
```

- Name sides as the figure's own (`R`, `L`) and say once which sign of
  `right` each is on.
- Lengths between joints must match `anatomy-proportions` (upper arm
  0.21 H, forearm 0.15 H, hip joint to knee about 0.24 H, knee to
  ankle about 0.24 H) within one block. Check them by subtracting coordinates.
- Give each bend as the angle away from straight (0° is a straight
  limb).
- In a generator, keep the table as named constants and derive the
  limb shapes from it, so a pose can be changed in one place.
