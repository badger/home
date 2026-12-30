# Lunar Lander

Lunar Lander is a tilt-to-steer arcade game where you guide a lunar module onto flat landing pads before your fuel runs out.

## Usage

Open **Lunar Lander** from the badge menu.

1. Hold the badge at a comfortable viewing angle and press **SELECT**. That
   angle becomes "upright" (the tilt is recalibrated at the start of every
   level and retry).
2. Rotate the badge to rotate the lander (clamped to ±90°). **LEFT/RIGHT** also
   rotate it, as a backup or for the simulator.
3. Hold **SELECT** to fire the main thruster. It burns fuel.
4. Touch down on a cyan pad with both legs, at most 15 V-SPD, 10 H-SPD and
   12° from upright. The HUD values turn green when they are safe.

Landing scores `(100 + fuel bonus) × pad multiplier`, where narrower pads (and
expert valley or plateau pads) have higher multipliers. Hitting the jagged
terrain, landing too fast or at a bad angle, or drifting off-screen costs one of
your three landers. **MENU** pauses, and **HOME** returns to the menu. The high
score is saved in `/state`.

Levels 1–2 have several wide pads and gentle gravity. Levels 3–5 have two
narrower pads and taller peaks. From level 6 the narrow pads sit in deep
valleys or on high plateaus, with stronger gravity and less fuel.

## Hardware

- Uses the onboard LSM6DS3TR-C accelerometer (`badge.imu()`) for steering. If
  rotating the badge clockwise turns the lander the wrong way on your
  firmware, set `TILT_SIGN = -1` in `__init__.py`.
- The four case LEDs are white-only, so they flicker while thrusting, blink on
  low fuel or a crash, and pulse slowly after a safe landing. A coloured
  on-screen border gives the amber, red and green feedback.
- Runs in HIRES (320×240). No Wi-Fi or secrets are needed.
