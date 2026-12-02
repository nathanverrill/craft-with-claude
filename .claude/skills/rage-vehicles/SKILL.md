---
name: rage-vehicles
description: Use when designing, building or reviewing a vehicle or large moving contraption in RagePlaysGames' style - a working plane, airship, hot air balloon, walking mech or giant ship built with Create and its physics addons (Create Aeronautics/Simulated, Valkyrien Skies family, Create Propulsion, Create Connected, Create Big Cannons) - covering reference and scale, copycat hulls, physics assembly, mass and balance, lift, self-levelling, thrust, mech gait, landing gear, turrets and controls. Needs those mods; for a parked or static vehicle in a vanilla world use rage-vanilla.
---

# Vehicles and moving contraptions

Sources are in `docs/builders/rage.md`. Mod names are given where he
names them; check the pack before relying on any part.

## Reference and scale

- Pick a reference image and its real dimensions; build at 1:1, compare,
  and scale up (he went to 1.5:1) if the systems won't fit. Compare with
  the reference throughout; "lore accurate" placement of engines, guns and
  plumes is the test.
- Big hulls: outline or skeleton first, filled with WorldEdit.
- Leave room inside for lift, wiring and lights; a full hull has to be
  broken open later.

## Order

- Test the key part alone first (a small balloon before an airship; three
  guns side by side).
- Mechs: mechanism first on a bare frame, body last. Planes and ships:
  shape first, then flight, with a quick test of thruster positions on
  temporary links before detailing.
- Then one system at a time: physics object, lift, balance, thrust and
  steering, gear, weapons, shields, controller. Riskiest last.
- Disassemble to edit, reassemble to test, and check every block is in
  the glue selection. Save a schematic of anything fragile.

## Hull and look

- Copycat blocks for the hull: very light, so it flies and walks. One
  ordinary block can tip a mech; find it by mass.
- Form in plain copycat first, then a separate colour pass with a small
  palette (about six blocks that work together) taken from the reference.
- A working part as the detail: a spinning fan as the intake, a stack at
  the back. Sea lanterns placed irregularly for hull lights.
- Dyed laser pointers (Aeronautics) for plumes and beams; drive plume
  length from a velocity sensor so it grows with speed.
- Moving parts need swing room and stop blocks; some spots can't be
  filled.

## Physics, mass and lift

- Aeronautics: honey glue, physics assembler; raise the glue range in
  config for huge ships; support unsupported corners or they fall off.
- Centre of mass by hitboxes; balance with dense blocks; centre of lift
  over centre of mass, read in the diagram view; a gyro fixes a list.
- Lift: hot air burner and envelope (height capped by envelope volume,
  an altitude sensor making it bob between two heights); several hot air
  pumps on fuelled burners; steam vents from boilers for the heaviest,
  stepped by buttons.
- Self-levelling: separate front and rear lift, a gimbal sensor driving
  an actuator on a slow (5 s) timer to trim each.
- Weight added late breaks the tune: re-balance after every look pass.

## Thrust, steering and gait

- Thrusters (Create Propulsion) fore and aft to travel, on the sides to
  turn; propellers on a propeller bearing with an inverted clutch and
  gearshift for reverse; several long blades over one wide one.
- Aeronautics planes: sails as wings, symmetric sails as drag, torsion
  springs on bearings for control surfaces.
- Mech legs: a physics bearing plus gyro per joint, grown femur, tibia,
  foot with a test after each; stop blocks against hyperextension; a
  gearbox for opposite swing and a gearshift on a pulse timer to reverse;
  lock the bearings; balance bearing RPM against gyro RPM; corner
  thrusters to turn, one up-thruster to jump.

## Parts that move on the vehicle

- A sequenced gearshift (turn, wait for pulse, turn back) behind an energy
  transmitter for gear, arms and flaps; bearings set to place only near
  their initial angle so gear can hide in the hull.
- Swivel bearings for turrets: pan and tilt drives, five keys each.

## Controls

Redstone links bound to keys on a linked controller (or a gamepad
controller for analog axes); expect inverted axes; if all runs backwards,
flip every gearshift rather than relink; keep the key list in view.

## Hazards

Ships can vanish or crash the game when moved by hand; big parked ships
lag the area; a crash breaks terrain; shields and shaders cost frames or
break beams. Never fly near anything that must not be damaged.
