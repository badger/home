import os
import sys
import math
import random

APP_DIR = "/system/apps/mystic_8_ball"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

import missing_details
from personalities import PERSONALITIES

badge.mode(HIRES | VSYNC)
screen.antialias = image.X2
screen.fill_rule = image.EVEN_ODD

text_font = missing_details.mona_sans()

SHAKE_MS = 1500
SETTLE_MS = 700
REVEAL_MS = 800
GRAVITY = 16384.0
JOLT_SQUARED = (0.55 * GRAVITY) ** 2
SMOOTH_MS = 150  # Matches the previous 0.2 smoothing weight at 30 FPS.

BALL_X = 160
BALL_Y = 128
BALL_R = 86
WINDOW_R = 50
TEXT_WIDTH = 74
TEXT_HEIGHT = 64
UP_HINT_Y = 60
DOWN_HINT_Y = 120

background = color.rgb(16, 10, 34)
ball_pen = color.rgb(8, 8, 12)
ball_rim = color.rgb(46, 46, 58)
shine = color.rgb(255, 255, 255, 40)
window_pen = color.rgb(10, 18, 70)
window_rim = color.rgb(30, 40, 110)
white = color.rgb(255, 255, 255)
dim_white = color.rgb(255, 255, 255, 140)
eight_pen = color.rgb(8, 8, 12)

IDLE, SHAKING, REVEALED = 0, 1, 2

state = IDLE
personality = 0
shake_started = 0
last_motion = 0
revealed_at = 0
answer_lines = []
answer_size = 16
smooth_accel = None


def measure(text, size):
    return screen.measure_text(text, font_size=size)


def wrap(text, size):
    lines = []
    line = ""
    for word in text.split():
        candidate = word if not line else line + " " + word
        if measure(candidate, size)[0] <= TEXT_WIDTH or not line:
            line = candidate
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines


def layout(text):
    screen.font = text_font
    for size in (17, 15, 13, 11):
        lines = wrap(text, size)
        fits = all(measure(line, size)[0] <= TEXT_WIDTH for line in lines)
        if fits and len(lines) * size <= TEXT_HEIGHT:
            return lines, size
    return lines, size


def centred(text, x, y, size):
    width, _ = measure(text, size)
    screen.text(text, x - width / 2, y, size)


def start_shake():
    global state, shake_started, last_motion
    state = SHAKING
    shake_started = badge.ticks
    last_motion = badge.ticks


def reveal():
    global state, revealed_at, answer_lines, answer_size
    responses = PERSONALITIES[personality][1]
    answer_lines, answer_size = layout(random.choice(responses))
    revealed_at = badge.ticks
    state = REVEALED


def jolted():
    global smooth_accel
    ax, ay, az = badge.imu()[:3]
    if smooth_accel is None:
        smooth_accel = (ax, ay, az)
        return False
    sx, sy, sz = smooth_accel
    dx, dy, dz = ax - sx, ay - sy, az - sz
    weight = 1 - math.exp(-badge.ticks_delta / SMOOTH_MS)
    smooth_accel = (sx + dx * weight, sy + dy * weight, sz + dz * weight)
    return dx * dx + dy * dy + dz * dz > JOLT_SQUARED


def change_personality(step):
    global personality, state
    personality = (personality + step) % len(PERSONALITIES)
    if state != SHAKING:
        state = IDLE


def handle_input():
    global last_motion
    shook = jolted()
    if badge.pressed(BUTTON_UP):
        change_personality(-1)
    if badge.pressed(BUTTON_DOWN):
        change_personality(1)

    if state == SHAKING:
        if shook:
            last_motion = badge.ticks
        now = badge.ticks
        if now - shake_started >= SHAKE_MS and now - last_motion >= SETTLE_MS:
            reveal()
    elif shook:
        start_shake()


def draw_title():
    screen.font = text_font
    screen.pen = white
    centred(PERSONALITIES[personality][0], 160, 6, 18)
    screen.pen = dim_white
    centred("{}/{}".format(personality + 1, len(PERSONALITIES)), 160, 26, 11)
    chevron(UP_HINT_Y, -1)
    chevron(DOWN_HINT_Y, 1)


def chevron(y, direction):
    x = 308
    tip = y + 4 * direction
    base = y - 4 * direction
    screen.shape(shape.line(x - 6, base, x, tip, 2))
    screen.shape(shape.line(x, tip, x + 6, base, 2))


def draw_window(x, y):
    screen.pen = window_rim
    screen.shape(shape.circle(x, y, WINDOW_R + 3))
    screen.pen = window_pen
    screen.shape(shape.circle(x, y, WINDOW_R))

    if state == IDLE:
        screen.pen = white
        screen.shape(shape.circle(x, y, WINDOW_R - 8))
        screen.pen = eight_pen
        screen.font = text_font
        centred("8", x, y - 30, 56)
        return

    if state != REVEALED:
        return

    fade = min(1.0, (badge.ticks - revealed_at) / REVEAL_MS)
    alpha = int(255 * fade)
    rise = (1 - fade) * 10
    screen.pen = color.rgb(40, 60, 200, int(170 * fade))
    screen.shape(shape.regular_polygon(vec2(x, y + 4 + rise), WINDOW_R - 4, 3))

    screen.font = text_font
    screen.pen = color.rgb(200, 220, 255, alpha)
    top = y - len(answer_lines) * answer_size / 2 - 2 + rise
    for i, line in enumerate(answer_lines):
        centred(line, x, top + i * answer_size, answer_size)


def draw_ball():
    x, y = BALL_X, BALL_Y
    if state == SHAKING:
        t = badge.ticks - shake_started
        x += math.sin(t / 28) * 9
        y += math.cos(t / 37) * 5

    screen.pen = ball_rim
    screen.shape(shape.circle(x, y, BALL_R + 2))
    screen.pen = ball_pen
    screen.shape(shape.circle(x, y, BALL_R))
    screen.pen = shine
    screen.shape(shape.circle(x - 34, y - 38, 30))
    draw_window(x, y)


def draw_hint():
    screen.font = text_font
    screen.pen = dim_white
    if state == SHAKING:
        text = "Concentrating..."
    else:
        text = "Ask a question, then shake the badge"
    centred(text, 160, 220, 12)


def update():
    handle_input()
    screen.pen = background
    screen.rectangle(screen.clip)
    draw_title()
    draw_ball()
    draw_hint()


run(update)
