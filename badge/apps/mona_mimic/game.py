"""Mona Mimic rules: sequence timing, input checking and case-light mapping."""

UP, DOWN, LEFT, RIGHT = range(4)
NAMES = ("UP", "DOWN", "LEFT", "RIGHT")
VECTORS = ((0, -1), (0, 1), (-1, 0), (1, 0))

START_LENGTH = 4
BRIGHTNESS = 0.7

# badge.caselights() indices, measured with the screen facing you:
# 0 top-right, 1 top-left, 2 bottom-left, 3 bottom-right.
PAIRS = (
    (0, 1),  # UP: top
    (2, 3),  # DOWN: bottom
    (1, 2),  # LEFT: screen-facing left
    (0, 3),  # RIGHT: screen-facing right
)
# Upside down, every LED takes the place of its diagonally opposite corner.
ROTATED = (2, 3, 0, 1)
# Someone reading the lights from behind sees left and right swapped.
MIRRORED = (UP, DOWN, RIGHT, LEFT)


def light_levels(direction, upside_down=False, rear_view=False):
    """Return the four caselights levels that show `direction` (None = off)."""
    levels = [0.0, 0.0, 0.0, 0.0]
    if direction is None:
        return levels
    if rear_view:
        direction = MIRRORED[direction]
    for index in PAIRS[direction]:
        levels[ROTATED[index] if upside_down else index] = BRIGHTNESS
    return levels


class Game:
    """Play back a growing direction sequence and check the player's repeat.

    Phases: ready -> lead -> (cue -> gap) x length -> input -> success | fail.
    """

    LEAD_MS = 900
    CUE_MS = 650
    GAP_MS = 260
    SUCCESS_MS = 1200
    NOD_MS = 420

    def __init__(self, choose):
        self.choose = choose
        self.reset()

    def reset(self):
        """Return to the start screen and forget the current game."""
        self.sequence = []
        self.completed = 0
        self.phase = "ready"
        self._restart_round()

    def _restart_round(self):
        self.cursor = 0
        self.entered = 0
        self.elapsed = 0
        self.last_input = None
        self.nod_ms = 0

    def _play(self):
        self._restart_round()
        self.phase = "lead"

    def select(self):
        """Start a new game, or replay the same sequence after a mistake."""
        if self.phase == "ready":
            self.sequence = [self.choose() for _ in range(START_LENGTH)]
            self._play()
        elif self.phase == "fail":
            self._play()

    def press(self, direction):
        """Check one direction entered by the player."""
        if self.phase != "input":
            return
        self.last_input = direction
        self.nod_ms = self.NOD_MS
        self.elapsed = 0
        if direction != self.sequence[self.entered]:
            self.phase = "fail"
            return
        self.entered += 1
        if self.entered == len(self.sequence):
            self.completed = len(self.sequence)
            self.phase = "success"

    def tick(self, dt):
        """Advance timers by `dt` milliseconds."""
        self.elapsed += dt
        self.nod_ms = max(0, self.nod_ms - dt)
        if self.phase == "lead" and self.elapsed >= self.LEAD_MS:
            self.phase = "cue"
        elif self.phase == "cue" and self.elapsed >= self.CUE_MS:
            self.phase = "gap"
        elif self.phase == "gap" and self.elapsed >= self.GAP_MS:
            self.cursor += 1
            self.phase = "cue" if self.cursor < len(self.sequence) else "input"
        elif self.phase == "success" and self.elapsed >= self.SUCCESS_MS:
            self.sequence.append(self.choose())
            self._play()
            return
        else:
            return
        # Restart the timer rather than carrying overflow, so a slow frame
        # never skips a cue or the dark gap between two identical cues.
        self.elapsed = 0

    def cue(self):
        """The direction to light right now, or None."""
        return self.sequence[self.cursor] if self.phase == "cue" else None
