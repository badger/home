# Block Stack

Block Stack is a falling-block puzzle where you clear lines by fitting shapes together.

## Usage

Open **Block Stack** from the badge menu and press ENTER or the right pill button to start. Fit the
falling shapes together to complete rows; full rows clear and the pace picks up
every 10 lines.

- LEFT / RIGHT: move (hold to repeat)
- Circle button: rotate clockwise
- ENTER key / diamond pad (they share one signal): rotate clockwise when upright, counter-clockwise when upside down
- UP: hard drop
- DOWN: soft drop (bonus points)
- Right pill button: pause (the pill on your right in either orientation)
- While paused: UP returns to the title screen, DOWN starts badge mode
- Left pill button: toggle the NEXT piece display
- Any pill or ENTER: start, and play again from the game over screen
- HOME: return to the menu

Your best score is saved.

## Badge mode

Press DOWN on the title screen for a conversation-piece mode: the game plays itself, restarts
after every loss, and shows your details beside the well. Either pill button returns to the
title; HOME exits.
LEFT or RIGHT shows or hides a QR code for your LinkedIn profile (`CONTACT_LINKEDIN`, a
profile name or URL).

Details come from `secrets.py` on the badge:

```python
CONTACT_NAME = "Ada Lovelace"
CONTACT_TITLE = "Chief Engineer"
CONTACT_COMPANY = "Analytical Engines"
GITHUB_USERNAME = "ada"
```

The name falls back to the cached GitHub profile name and the company to the GitHub profile
company. Badge mode never changes your saved best score.

For the simulator, which has no `secrets.py`, edit the `CONTACT_*` and `GITHUB_USERNAME`
variables at the top of `__init__.py`. On the badge, `secrets.py` is used instead.
