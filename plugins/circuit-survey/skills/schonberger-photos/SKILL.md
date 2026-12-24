---
name: schonberger-photos
description: Taking, choosing and judging photographs or video frames for a 3D reconstruction - overlap, parallax, light, texture, locked zoom and exposure, moving cars and people, glass and repeating grandstands, motion blur, onboard and broadcast video, masks, location data and picture rights - with a script that measures sharpness and overlap, picks frames, masks fixed logos, works out spacing and best-case depth error, and strips private data. Use when planning a photo shoot or drone flight, when handed a folder of photos or a video, or when a reconstruction fails and the pictures may be why.
research: docs/circuit-survey/schonberger.md
---

# Pictures that can become a model

Lines marked **(practice)** are general practice, not from his material.

## The script

Needs numpy and Pillow. JPEG, PNG and TIFF; convert HEIC first.

```sh
PY=<python with numpy and Pillow>; S=<this skill>/scripts/photoset.py
$PY $S look FOLDER --json look.json     # cameras, focal in pixels, soft or dark pictures, neighbour overlap
$PY $S plan --distance 25 --width 4032 --focal35 26 --overlap 0.8 --length 120   # spacing, count, best-case depth error
$PY $S plan --distance 40 --width 1920 --hfov 60 --speed 60 --fps 50 --shutter 0.002   # from a moving camera
$PY $S frames FOLDER keep.txt --low 0.75 --high 0.9    # sharp frames, evenly spread, from ordered frames
$PY $S mask FOLDER mask.png             # what never moves: logos, captions, the car's own body
$PY $S strip FOLDER CLEAN_FOLDER        # copies with camera and focal kept, place, names and dates gone
```

`fit` is explained in `schonberger-scale`. What the figures mean:

- **Overlap** is how far neighbouring pictures shifted, for pictures in order.
  On 11 real pairs it agreed with COLMAP's own result to 1 point on average and 3 at
  worst. It cannot tell a sideways step from a turn on the spot, which looks the
  same and is useless. Look at near and far things: they must move against each other.
- **Soft** means under 0.4 of the set's middle value. A plain wall also scores
  low: look before you delete.
- No focal length stated is common in video and saved web pictures. It can be
  solved, but less surely.

## Taking them

From COLMAP's guide, with reasons:

- **Move between shots.** A few steps, then shoot. Never stand and turn: rays from
  one spot are parallel in effect and give no depth.
- **Small steps.** Each part in three pictures at least, more is better. Apple's
  guide asks for 70% overlap and warns under 50%. In COLMAP's own South Building set
  the first dozen neighbours sit 3 to 6 degrees apart.
- **But some wide angles too.** Neighbours match well and measure depth
  poorly; `plan` shows the difference. Walk an arc so that pictures 15 to 30 degrees
  apart still share a surface (practice).
- **Same light.** Overcast is best. No sun in the lens, no views through doors.
  Shiny surfaces move their highlights as you move.
- **Detail.** A blank wall needs something beside it in frame.

And (practice): one camera, **zoom, focus and exposure locked**; fast shutter; full
resolution, unedited, uncropped, no portrait or panorama mode. Three rings for a
building: whole, half, close, with in-between distances so they join. Turn corners in
small steps, about 10 degrees. Go round and end where you began. A drone or an upper
stand gives the roof; without it the roof is missing, so say so. Put or find
**known lengths** in view and measure them that day.

## Hard things at a circuit

| Thing | Trouble | What to do |
|---|---|---|
| Grandstands, arches, garage doors in rows | Look-alike bays match the wrong bay; sides merge or shorten | Keep an end, a stair, a sign in each view; take long views; **count the bays in a photo and in the model** |
| Symmetrical tower or gantry | Front and back fold together | Include different surroundings; test sides apart |
| Glass, wet ground, polished metal | Matches reflections, which lie behind the glass | Overcast, mask it, draw it flat from the frame |
| Cars, people, flags, leaves | Move between pictures | Empty times, or masks. Few small ones are thrown out by the checks |
| Mesh fences, wires, thin posts | No surface, and they hide what is behind | Shoot over or through a gap; draw them from measures |
| Shadows moving through the day | Shadow edges match as if solid | One short session, or overcast |
| Banners changed between years | Same place, other picture | Sort by date first; one date for each model |

## Frames from video

1. Take frames out: `ffmpeg -i in.mp4 -vf fps=5 -q:v 2 dir/f%05d.jpg`. Several a
   second at a walk; all of them from a fast car or drone.
2. `frames` keeps the sharpest in each step. **Fewer good frames beat all of them:**
   he advises lowering the frame rate, since near copies only cost time.
3. Aim for 100 to 300 kept frames for one building (practice).
4. **Blur** is speed times shutter: `plan` gives pixels. Over 2 pixels, details go
   (practice). At 60 m/s and 1/500 s, a wall 40 m to the side smears 5 pixels.
5. Most sensors read line by line, so from a fast car uprights lean (rolling shutter)
   (practice). No setting here cures it.
6. Video is compressed, small and often stabilised, which changes the lens from frame
   to frame. A photograph from the same place is better (practice).

**Onboard**: the camera goes straight towards what it sees. Things ahead shift
little, so depth is poor there; things passing at the side blur. The car's own body
never moves: mask it. Expect a line of rough positions, not a building.
**Broadcast**: a camera on a tower only turns and zooms: no depth from it, however
long the shot. Use different towers, a helicopter pass, a moving crane. Logos and
clocks link pictures that share nothing else; his software tests for such marks, but
mask them anyway. Cut at each change of shot.

Masks: black means ignore. One for all pictures, or one each named `photo.jpg.png`.

## People and rights

- `look` says only whether a location is inside, never where. If the shoot's own
  positions are wanted for placing, read them on this computer first, then
  `strip`. File names, faces and number plates are not touched by `strip`.
- Taking a photograph needs a right of way; a drone needs permission, and near a
  race usually cannot have it (practice).
- **Each picture's licence comes with it.** Keep a list: file, maker, source,
  licence, date read. A model made from pictures may count as an adaptation of them;
  with share-alike or no-derivatives terms, ask before publishing (practice).
- Buildings can be protected too. Wikimedia Commons' table lists no general freedom
  to publish pictures of protected buildings for Italy, France and Monaco, and one for
  Britain, Germany, Belgium and the United States. This is not legal advice.
