# Mona Mimic

Mona Mimic is a memory game where you repeat the badge's rear-light directions with Mona.

![Mona Mimic showing a RIGHT cue](mona_mimic_screenshot.png)

## Controls

| Button | Action |
| --- | --- |
| **LEFT** / **RIGHT** (start screen) | Choose **1 PLAYER** or **2 PLAYERS** |
| **SELECT** | Start a game, or retry the same sequence after a mistake |
| **UP** / **DOWN** / **LEFT** / **RIGHT** | Repeat the sequence when **YOUR TURN** appears |
| **MENU** (1 player) | Toggle on-screen hints (**HINTS ON** / **LIGHTS ONLY**) |
| **BACK** | Return to the start screen |
| **HOME** | Leave the app |

## How to play

On the start screen, press **LEFT** or **RIGHT** to choose **1 PLAYER** or
**2 PLAYERS**, then press **SELECT**.

Pairs of case lights on the back of the badge show a sequence of directions:
top two for UP, bottom two for DOWN, and the left or right pair for LEFT and
RIGHT. While the lights play, Mona waits with a gentle idle animation. When
**YOUR TURN** appears, repeat the sequence with the arrows. Mona, in white mime
make-up, a Breton striped top and a red bow tied under her chin, nods in each
direction you enter.

The game starts with four directions. Every correct round replays the same
sequence plus one new direction. After a mistake, press **SELECT** to retry
the same sequence, or **BACK** to return to the start screen. **BEST** shows
the longest sequence completed in the current game.

Tap and release between directions: holding an arrow counts once, and
pressing two arrows together is ignored.

### One player

The screen shows hint arrows and corner dots so you can learn the cues
without turning the badge over. Press **MENU** to switch to **LIGHTS ONLY**
for a harder game.

### Two players

P1 holds the badge facing the screen. P2 stands behind it and watches the
lights, then calls out the directions for P1 to enter. Nothing on the screen
gives the sequence away, so P1 has to trust P2.

Each player uses their own left and right: a RIGHT cue lights the pair on
P2's right, and P1 presses their own RIGHT arrow.

## Case lights

Viewed from the screen side, the `badge.caselights()` indices are 0 top-right,
1 top-left, 2 bottom-left and 3 bottom-right. This layout was measured on a
badge one LED at a time.

| Direction | 1 player (screen-side view) | 2 players (rear view) |
| --- | --- | --- |
| UP | 0 + 1 | 0 + 1 |
| DOWN | 2 + 3 | 2 + 3 |
| LEFT | 1 + 2 | 0 + 3 |
| RIGHT | 0 + 3 | 1 + 2 |

When the badge is upside down, each LED is swapped with its diagonally
opposite corner, so the cues keep matching the flipped screen. The mapping
lives in `game.py`.

## Requirements

No network, credentials or extra hardware are needed. Turn the badge over (or
use two players) to see the case lights.

## Credits

All code and artwork were created for this app and are released under the
repository's MIT License. The mime Mona artwork is adapted from the author's
own Mona Mascot drawings; the menu icon shows the same mime Mona.

## Versioning

Mona Mimic uses `MAJOR.MINOR.PATCH` versions, tagged as
`mona-mimic-vX.Y.Z`. New features bump the minor number (1.1.0); fixes and
tweaks that add nothing new bump the patch number (1.0.1). The current
version is `__version__` in `__init__.py`, and changes are listed in
`CHANGELOG.md`.
