# Sixteen Suns

Sixteen Suns is a side-scrolling space shooter with sixteen colorful levels, played with the badge upside down.

Destroy every wave without being shot, hitting anything, running out of fuel or
overheating your laser. The game is silent, so warnings appear on screen and
flash the case lights.

## Controls

Hold the badge upside down, with the direction pad under your left thumb. The
screen stays locked in this orientation.

| Control | Action |
| --- | --- |
| Direction pad (touch) | Fly |
| Far right pad (Back) | Fire; start the game |
| First small pad from the direction pad (Menu) | Pause |
| Second small pad, right of Pause (Home touch pad) | Reset |
| Three buttons on the top edge | Lift 1, 2 and 3, left to right |
| Home button (not the touch pad) | Quit |

Lift sets how fast the ship climbs and dives. Lift 3 is the most responsive;
lower settings give finer control in tunnels.

Press Reset once during a run to pause and show the confirmation. Press Reset
again to start over at level 1, or press Fire to resume the current run without
shooting. The top score is kept when you restart.

In the Badge Simulator press **Rotate** first, then use K to fire, U to pause,
and Enter, Right and Left for lift 1, 2 and 3. Its W/A/S/D keys follow the
unrotated badge, so they are reversed here: S climbs, W dives, A flies right
and D flies left. The simulator draws the two small pads in the opposite order
and treats the Home touch pad as the Home button, which restarts the app, so
Reset can only be tried on a real badge.

## Each level

Every enemy in a wave has its own color. From level 2 every enemy ship takes two
hits: the first turns it magenta and the second destroys it. Asteroids and Killer
Satellites always take one.

Swoopers, Darts, Bladewings and Killer Satellites hold their own course instead of
chasing you, and any that leave on the left return on the right at the same height.

1. Swoopers (5): bob up and down, speeding up until destroyed.
2. Trackers (4): fire twin lasers.
3. Darts (5): thin and fast, speeding up until destroyed.
4. Strikers (4): aim ahead of you and fire a single fast laser.
5. Bladewings (6): arrive from behind, then swing back.
6. Stalkers (4): fire photon clusters. From level 2 the first hit makes them
   invisible instead of magenta.
7. Asteroid belt: rocks in every enemy color plus magenta. Lasts longer on each
   level.

From level 4, Killer Satellites arrive without warning. After level 16 the
colors repeat and the game continues.

Water towers, observatories, relay masts, and panel arrays dot the ridges in
the current ground color. Like the terrain, they block lasers, cannot be
destroyed, and will wreck your ship on contact.

## Fuel, heat and ships

- Below 30% fuel, two refueling tunnels appear until you've refueled twice.
  From then on, only one appears. Fly into a tunnel and your ship stops at
  the FUEL sign until the tank is full. Enemies hold still and your flight
  controls are locked meanwhile. Fly out the other end to score 1000, 2000,
  then 3000 points. Tunnels get longer and tighter until the third kind
  repeats.
- When two tunnels appear, refueling in the first leaves the second as
  terrain, with no fuel stop or points. Miss all available tunnels and
  you'll run out of fuel.
- Every shot heats the laser by the same amount on every level. When the heat
  gauge turns red, the ship's outline flashes red until the laser cools. At
  full heat your ship explodes.
- Ramming an enemy costs you a ship without destroying the enemy or earning
  points.
- You start with five ships and earn another at 5,000 points, at 15,000, and
  every 10,000 after that. The HUD shows a count when you have more than four
  ships in reserve.

No network or extra hardware is needed. The top score is kept in
`/state/sixteen_suns.json`.
