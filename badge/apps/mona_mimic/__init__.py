"""Mona Mimic: watch the case lights, then repeat the directions with Mona."""

__version__ = "1.0.1"

import math
import os
import random
import sys

APP_DIR = "/system/apps/mona_mimic"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

from game import LEFT, NAMES, RIGHT, VECTORS, Game, light_levels

badge.mode(HIRES | VSYNC)
screen.antialias = image.X2

# Palette
INK = color.rgb(26, 15, 42)
BG = color.rgb(20, 17, 36)
PANEL = color.rgb(37, 30, 58)
HALO = color.rgb(56, 42, 78)
DIM = color.rgb(156, 145, 182)
WHITE = color.rgb(249, 242, 255)
PINK = color.rgb(255, 164, 205)
GOLD = color.rgb(255, 215, 115)
MINT = color.rgb(139, 242, 199)
RED = color.rgb(255, 126, 149)
EYE_WHITE = color.rgb(253, 226, 238)
VIOLET = color.rgb(157, 100, 255)
MIME_RED = color.rgb(226, 34, 52)
BOW_KNOT = color.rgb(180, 20, 40)
CHEEK = color.rgb(255, 170, 190)

previous_clear = badge.default_clear
badge.default_clear = BG

# Layout (HIRES 320x240)
MONA_Y = 47
BODY_Y = 141
ARROW_X, ARROW_Y = 43, 103
STATUS_Y, HELP_Y, FOOTER_Y = 191, 207, 226
# On-screen hint dots, one per caselights index: TR, TL, BL, BR.
HINT_DOTS = (
    (screen.width - 18, 45),
    (18, 45),
    (18, 172),
    (screen.width - 18, 172),
)

# Artwork
shell = image.load("assets/shell.png")
face = image.load("assets/face.png")
body = image.load("assets/body.png")
circle = shape.circle(0, 0, 1)
panel = shape.rounded_rectangle(8, 33, screen.width - 16, 151, 14)
# Mime make-up: a red smile, a thin diamond and a red bow.
smile = shape.custom([
    vec2(-9, -2), vec2(0, 1), vec2(9, -2),
    vec2(6, 3), vec2(0, 5), vec2(-6, 3),
])
diamond = shape.custom([vec2(0, -1), vec2(1, 0), vec2(0, 1), vec2(-1, 0)])
bow_wing = shape.custom([vec2(0, 0), vec2(-1, -0.55), vec2(-1.1, 0.05), vec2(-0.95, 0.6)])
# An up arrow, rotated to face each direction.
ARROW_POINTS = ((0, -13), (11, -2), (5, -2), (5, 11),
                (-5, 11), (-5, -2), (-11, -2))
arrows = [
    shape.custom([vec2(-dy * x - dx * y, dx * x - dy * y)
                  for x, y in ARROW_POINTS])
    for dx, dy in VECTORS
]

ARROW_BUTTONS = (BUTTON_UP, BUTTON_DOWN, BUTTON_LEFT, BUTTON_RIGHT)

game = Game(lambda: random.randrange(4))
two_player = False
hints = True
clock = 0
head_x = 0.0
head_y = 0.0
# Arrows must be fully released before the next one counts.
arrows_released = True


# Drawing helpers

def disc(x, y, rx, ry, pen):
    circle.transform = mat3().translate(x, y).scale(rx, ry)
    screen.pen = pen
    screen.shape(circle)


def text(label, x, y, pen=WHITE):
    screen.pen = pen
    screen.text(label, x, y)


def centred(label, y, pen=WHITE):
    width, _ = screen.measure_text(label)
    text(label, (screen.width - width) / 2, y, pen)


def draw_arrow(direction, pen):
    arrows[direction].transform = mat3().translate(ARROW_X, ARROW_Y)
    screen.pen = pen
    screen.shape(arrows[direction])
    label = NAMES[direction]
    width, _ = screen.measure_text(label)
    text(label, ARROW_X - width / 2, ARROW_Y + 22, pen)


# Mona

def draw_shape(item, transform, pen):
    item.transform = transform
    screen.pen = pen
    screen.shape(item)


def draw_bow(x, y):
    for side in (-1, 1):
        draw_shape(bow_wing, mat3().translate(x, y).scale(side * -20, 12), MIME_RED)
    disc(x, y, 5, 5, BOW_KNOT)


def draw_mona(dt):
    """Mime Mona: idle bob and sway, or nod towards the direction just entered."""
    global head_x, head_y
    bob = math.sin(clock / 780) * 1.4
    target_x = math.sin(clock / 1700) * 1.6
    target_y = bob
    if game.nod_ms and game.last_input is not None:
        dx, dy = VECTORS[game.last_input]
        pulse = math.sin(game.nod_ms / game.NOD_MS * math.pi)
        target_x = dx * 14 * pulse
        target_y = dy * 11 * pulse + bob
    ease = 1 - math.exp(-dt / 65)
    head_x += (target_x - head_x) * ease
    head_y += (target_y - head_y) * ease

    left = screen.width / 2 - shell.width / 2
    screen.blit(body, vec2(left + head_x * 0.2, BODY_Y))
    screen.blit(shell, vec2(left + head_x, MONA_Y + head_y))
    # The face moves slightly further than the head for a little parallax.
    fx = left + head_x * 1.15
    fy = MONA_Y + head_y * 1.15
    screen.blit(face, vec2(fx + 20, fy + 18))
    # The bow is tied under the chin, so it follows the head.
    draw_bow(screen.width / 2 + head_x * 0.8, BODY_Y + 10 + head_y)

    blink = clock % 3600
    squash = max(0.12, abs(blink - 110) / 110) if blink < 220 else 1
    for eye_x in (43, 91):
        x, y = fx + eye_x, fy + 48
        draw_shape(diamond, mat3().translate(x, y - 24).scale(3, 7), INK)
        draw_shape(diamond, mat3().translate(x, y + 24).scale(3, 7), INK)
        disc(x, y, 11.6, 15.8 * squash, INK)
        disc(x, y, 10.2, 14.3 * squash, EYE_WHITE)
        px, py = x + 2 + head_x * 0.16, y + head_y * 0.16
        disc(px, py, 8, 11.6 * squash, INK)
        disc(px, py + 5 * squash, 5.6, 4.2 * squash, VIOLET)
        disc(px - 2, py - 6 * squash, 4, 2.2 * squash, WHITE)

    for cheek_x in (31, 107):
        disc(fx + cheek_x, fy + 70, 7, 4, CHEEK)
    draw_shape(smile, mat3().translate(fx + 69, fy + 67), MIME_RED)


# Screen sections

def draw_header():
    text(f"MONA MIMIC {'2P' if two_player else '1P'}", 12, 10, PINK)
    best = f"BEST {game.completed}"
    width, _ = screen.measure_text(best)
    text(best, screen.width - width - 12, 10, MINT)


def draw_cue_hints(show_hints):
    """Show the current cue (solo hints) or the direction Mona is nodding to."""
    cue = game.cue()
    shown = cue if show_hints else None
    if game.phase in ("input", "success", "fail") and game.nod_ms:
        shown = game.last_input
    if shown is not None:
        draw_arrow(shown, RED if game.phase == "fail" else GOLD)
    if show_hints:
        levels = light_levels(cue)
        for level, (x, y) in zip(levels, HINT_DOTS):
            disc(x, y, 4, 4, GOLD if level else DIM)


def status_lines():
    """Return (headline, headline colour, help text, help colour)."""
    length = len(game.sequence)
    phase = game.phase
    if phase == "ready":
        players = "2 PLAYERS" if two_player else "1 PLAYER"
        help_text = ("P1: arrows / P2: rear lights" if two_player
                     else "Watch lights. Repeat with arrows.")
        return f"< {players} >  SELECT: START", GOLD, help_text, WHITE
    if phase in ("lead", "cue", "gap"):
        who = "P2: WATCH LIGHTS" if two_player else "WATCH"
        shown = 0 if phase == "lead" else game.cursor + 1
        return (f"{who} / {length} DIRECTIONS", GOLD,
                f"Cue {shown} / {length}  -  remember the order", DIM)
    if phase == "input":
        who = "P1: YOUR TURN" if two_player else "YOUR TURN"
        help_text = ("P2 calls. P1 repeats with arrows." if two_player
                     else "Use arrows. Release between taps.")
        return f"{who} / {game.entered} OF {length}", MINT, help_text, WHITE
    if phase == "success":
        return (f"NICE! {game.completed} REMEMBERED", MINT,
                "Same order + one more...", WHITE)
    return (f"OOPS! MISSED CUE {game.entered + 1}", RED,
            "SELECT: retry same order", WHITE)


def footer_text():
    if game.phase == "ready":
        if two_player:
            return "LEFT/RIGHT: mode / 2P: no hints"
        return "LEFT/RIGHT: mode / MENU: hints"
    if two_player:
        return "2P: P2 calls / BACK: restart"
    return f"MENU: {'HINTS ON' if hints else 'LIGHTS ONLY'} / BACK: restart"


def draw(dt):
    screen.pen = BG
    screen.rectangle(screen.clip)
    screen.font = font.nope
    draw_header()
    screen.pen = PANEL
    screen.shape(panel)
    disc(screen.width / 2, 113, 79, 64, HALO)
    draw_mona(dt)
    # Two-player mode never shows cues on screen: P1 must rely on P2.
    draw_cue_hints(hints and not two_player)

    headline, headline_pen, help_text, help_pen = status_lines()
    centred(headline, STATUS_Y, headline_pen)
    centred(help_text, HELP_Y, help_pen)
    centred(footer_text(), FOOTER_Y, DIM)


# Input and main loop

def read_arrow():
    """Return one freshly pressed arrow, ignoring held keys and chords."""
    global arrows_released
    active = [direction for direction, button in enumerate(ARROW_BUTTONS)
              if badge.held(button) or badge.pressed(button)]
    if not active:
        arrows_released = True
        return None
    if not arrows_released:
        return None
    arrows_released = False
    if len(active) == 1 and badge.pressed(ARROW_BUTTONS[active[0]]):
        return active[0]
    return None


def update():
    global clock, hints, two_player, arrows_released
    dt = max(0, badge.ticks_delta)
    clock += dt
    game.tick(dt)

    if badge.pressed(BUTTON_BACK):
        game.reset()
        arrows_released = False
    elif badge.pressed(BUTTON_SELECT):
        game.select()
        arrows_released = False
    if badge.pressed(BUTTON_MENU) and not two_player:
        hints = not hints

    direction = read_arrow()
    if direction is not None:
        if game.phase == "ready" and direction in (LEFT, RIGHT):
            two_player = not two_player
        else:
            game.press(direction)

    badge.caselights(*light_levels(game.cue(), badge.upside_down(), two_player))
    draw(dt)


def on_exit():
    badge.caselights(0)
    badge.default_clear = previous_clear


run(update)
