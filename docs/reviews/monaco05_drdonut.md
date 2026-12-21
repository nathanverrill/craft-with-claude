Craft with Claude · © 2026 Nathan Verrill · github.com/nathanverrill/craft-with-claude · MIT License · Not affiliated with, endorsed by or supported by Anthropic, Microsoft or Mojang.

# Monaco 0.5 m: DrDonut-style rating

Looked at these renders: crit_establish_harbour, crit_harbour_water, crit_casino_district, crit_condamine. Not looked at: the other renders, interiors, night, or the cars up close.

**Score: 7.6/10. It is huge and clearly the right place, but from the air the harbour reads as broken: stepped water and white scan blobs floating in it.**

Size, effort and "is it what was asked" are all high. Wow and finish let it down in the frames a flythrough opens on.

## Fixes, biggest raise first
1. **Scan slivers in the harbour** (crit_establish_harbour, the middle and the lower left; crit_harbour_water, the middle). Loose white and grey LiDAR islands sit in open water, and some of them are boats that got melted into rock. Clear every solid patch of fewer than about 200 cells that is not joined to a quay or a hull. Fill it with water. (+0.6)
2. **Stepped water** (crit_establish_harbour, the whole lower half). The seabed shows through as diamond contour bands. Lay one flat bed at y -24 to -28 in a single dark block across the harbour and the open sea. (+0.4)
3. **Map edge** (crit_establish_harbour, the right and the bottom). The sea stops at a cut cliff in the sky. Carry the water about 300 blocks further out, or keep the cameras off the edge. (+0.3)
4. **Condamine towers** (crit_condamine). Plain white-and-brick slabs crowd the track, with blank tops and grass squares in between. Give the roofs terraces or parapets, and fill the gaps with paving. (+0.2)
5. **Casino gardens** (crit_casino_district, the middle). The blob trees hide the Casino and the rubble in front looks unfinished. Clip the canopies, and pave and plant the slope. (+0.2)
6. **Clean skyline edges** (crit_harbour_water, the lower left). The rock's flat grey cap reads as unfinished. Add texture or garden there. (+0.1)

Builder agents' work judged: the landmark builders as listed by the coordinator. The town and harbour come from the map and LiDAR scripts.

## Round 2

Looked at these renders: crit_establish_harbour and crit_condamine (both new), m05_palace_harbour, m05_hotel_de_paris_aerial and m05_sainte_devote_track4.

**Score: 8.3/10. The harbour now lands, with clean moored yachts and flat dark water, but the roofs and squares still show contour bands from the scan, and the world ends at the frame.**

The harbour fix worked. The Palace seen from the harbour reads well. The Condamine render looks the same as in round 1: the towers are still flat-topped and there are grass squares between them.

### Remaining fixes
1. **Contour bands on the Casino and Hotel de Paris roofs and on the square** (m05_hotel_de_paris_aerial: the green roof on the lower left and the paving on the lower right). Height steps from the scan show as rings. Lay each roof flat at one level in copper, with a parapet line along the edge. Pave the square flat in a single stone. (+0.4)
2. **Map edge** (crit_establish_harbour, the right and the bottom). Extend the sea about 300 blocks out, or frame the flythrough so the edge never shows. (+0.3)
3. **Scan rubble in front of the camera** (m05_sainte_devote_track4, the lower half; crit_harbour_water, the Rock's cap). Noisy white and red stair cells. Rebuild these as flat roofs or plain rock. (+0.2)
4. **Condamine** (crit_condamine). Pave the grass gaps and put a cornice on each tower top. (+0.2)

## Round 3

Looked at these renders: crit_casino_district and crit_condamine (new), m05_fairmont_sea, m05_pool_aerial_nw, m05_oceanographic_town and m05_yacht_club_track.

**Score: 8.1/10. The harbour and the town now land, but up close the landmarks are the weak part: flat grey walls and blotchy stone, not the showpieces a flythrough stops on.** The score is lower than round 2 because this is the first time the close-ups were seen. Nothing got worse.

### Remaining fixes
1. **Fairmont** (m05_fairmont_sea). A flat, stepped grey wall with loose rock patches in the water in front of it. Give it the real curved white tiers with planted terraces and a dark glass band. Clear the rocks out of the water. (+0.5)
2. **Oceanographic Museum** (m05_oceanographic_town). The stone is blotchy with grey patches, and the windows are slots. Use one clean palette, with columns and arched windows on the front and a clear cornice. (+0.3)
3. **Swimming Pool** (m05_pool_aerial_nw, right of centre). A grey slab blocks the pit side, and the pool water is striped. Cut the slab back to the real building height, and make the water level and even. (+0.3)

## Round 4

Looked at these new renders: m05_fairmont_sea, m05_oceanographic_town, m05_pool_aerial_nw and m05_hotel_de_paris_aerial.

**Score: 8.2/10. The whole place lands: the harbour, the town and the track. The Fairmont and the Hotel de Paris roof are still the frames that pull it down.**

The water in front of the Fairmont is mostly clear, and the museum's colour is better. I accept that the grey block by the pool is the grandstand.

### Remaining fixes
1. **Fairmont** (m05_fairmont_sea). Whatever the light, it reads as a flat grey striped wall with no tiers. Step each floor back 1 or 2 blocks, put planters along each edge, and add a top band of white quartz. Clear the last 3 or 4 stubs in the water in the middle of the frame. (+0.4)
2. **Hotel de Paris roof** (m05_hotel_de_paris_aerial, lower left). It still has the scan's contour rings and patches of grey. Put flat copper planes on 2 or 3 levels, with grey only along the ridges. (+0.3)
3. **Museum front** (m05_oceanographic_town). Grey streaks remain in the upper bays, and the long dark slots read as cuts in the wall. Clear the remaining grey, and replace the slots with paired arched windows. (+0.2)

## Round 5

Looked at these new renders: r5_fairmont_sea, r5_hotel_de_paris_aerial, r5_oceanographic_front and r5_oceanographic_town. I compared them with the round-4 renders m05_fairmont_sea, m05_hotel_de_paris_aerial and m05_oceanographic_town. The camera positions are new, so the comparison is close but not exact. Builders: Keralis (Fairmont, Hotel de Paris) and BdoubleO100 (Oceanographic Museum).

**Score: 8.6/10. The Fairmont is now a showpiece and the Hotel de Paris roof is clean, but the museum's town front still looks noisy up close.**

### What worked
- **Fairmont** (r5_fairmont_sea). It is the biggest jump of this round. The white terraces step back, the green planter lines run along them, and the lights reflect in clear water. It reads at first glance as the real hotel. The water in front is clean.
- **Hotel de Paris** (r5_hotel_de_paris_aerial, centre). The roof is one flat copper deck with a crisp parapet and the green dome. The contour rings are gone.
- **Museum from above** (r5_oceanographic_town). The mass, the dome and the long side wing read well at a distance.

### Remaining fixes
1. **Museum town front, up close** (r5_oceanographic_front). The sandstone wall is covered in stair and slab bumps that read as scan noise, not stonework. The central bays above the door are a broken pattern of black and white cells, and from above they still look like pixel art. Make the wall flat smooth sandstone, keep only the pilasters and the cornice in relief, and rebuild the central upper windows as 3 or 4 clean arched openings. About 2,000 cells. (+0.3)
2. **Hotel de Paris surroundings** (r5_hotel_de_paris_aerial, foreground). The pale grey roofs in front are scattered with green and grey dots. Clear the dots, or group them into a few rooftop plant boxes. (+0.1)
3. **Fairmont top** (r5_fairmont_sea). The top storeys are a little busy where the tiers meet. Run one unbroken white crown line across the full length. (+0.05)

What I could not judge: night lighting, the interiors, and the far sides of these buildings.

## Round 6

Looked at these new renders: r6_fairmont_sea, r6_hotel_de_paris_aerial, r6_oceanographic_front and r6_oceanographic_town, taken from the same cameras as round 5 (critic_cameras.json). Builders: Keralis (Fairmont, Hotel de Paris) and BdoubleO100 (Oceanographic Museum).

**Score: 8.8/10. All three fixes landed and the museum front now reads as a museum, but up close it is still a wall of thin vertical ribs with pale smudges, and that keeps it short of a 9.**

### What worked
- **Museum front** (r6_oceanographic_front). The stair bumps and the black-and-white cells are gone. The three arched windows over the portal are clean and evenly spaced, and the portal, lamps and planters give the front a centre.
- **Hotel de Paris** (r6_hotel_de_paris_aerial). The foreground roofs are calm now, so the eye goes straight to the copper deck and the dome. Only a few small vents are left, and they read as real roof furniture.
- **Fairmont** (r6_fairmont_sea). The crown is one white line along the top, and the terraced front is still the best frame in the set.

### Remaining fixes
1. **Museum front ribbing** (r6_oceanographic_front, centre block and both wings). Too many thin full-height pilasters sit side by side. Up close they read as corrugation, not columns. Keep one pair of pilasters at each bay edge and make the rest flat smooth sandstone. Remove the pale white patches on the upper centre block and on the right wing. About 1,000 cells. (+0.15)
2. **Museum roof and side wing** (r6_oceanographic_town). The flat roof is a patchy white and grey sheet, and the side wing's small windows are a dotted strip. Make the roof one even surface with a clear parapet line, and line up the wing's windows in pairs with the string course. (+0.1)
3. **Fairmont middle** (r6_fairmont_sea, centre left and right). Two pale vertical shafts cut through the terraces and break the stepped lines. Run the green planter lines across them, or set them back 1 block. (+0.05)

What I could not judge: night lighting, the interiors, and the far sides of these buildings.

## Round 7

Looked at these new renders: r7_fairmont_sea, r7_hotel_de_paris_aerial (unchanged since round 6), r7_oceanographic_front and r7_oceanographic_town, taken from the same cameras as rounds 5 and 6, and compared them with r6_*. Builders: Keralis (Fairmont, Hotel de Paris) and BdoubleO100 (Oceanographic Museum).

**Score: 9.0/10. The museum front is now calm and reads as one cut-stone wall with a clear centre. A loose patch on the west wing roof is the one flaw left.**

### What worked
- **Museum front** (r7_oceanographic_front). The corrugated ribs and the pale smudges are gone. The fine vertical lines left come from the sandstone texture, not from geometry. The three light-framed arches, the string courses and the portal with its lamps now carry the front, and both wings sit flat in the wall plane.
- **Museum wing** (r7_oceanographic_town). The attic windows now stand in pairs over the pairs below, so the long side reads as ordered bays and not as a dotted strip. The centre block's roof and parapet are clean.
- **Fairmont** (r7_fairmont_sea). The planter lines now run across the old pale shafts, so each terrace reads as one unbroken green band from end to end. It is still the strongest frame in the set.

### Remaining fixes
1. **West wing roof** (r7_oceanographic_town, the left wing's deck next to the parapet). A scatter of pale cells and grey blocks still breaks the deck along the inner parapet. Make it the same even smooth stone as the rest. About 60 to 100 cells. (+0.1)
2. **Museum front upper centre** (r7_oceanographic_front, between the string courses on either side of the three arches). Now that it is clean, the wall is a little blank for its height. Add a thin sill or panel line under each arch and a small carved plaque (chiseled sandstone) on the axis above the portal. About 40 cells. (+0.05)

What I could not judge: night lighting, the interiors, and the far sides of these buildings.
