"""Mona Mascot: a layered, full-screen Mona who looks around, reacts to motion and throws parties.

The head is drawn in layers (dark shell, then the pink face sliding over it, then eyes and
mouth) so that small offsets between them read as depth. Everything is drawn from vector
shapes and a handful of sprites, nothing is rotated.

Controls: LEFT/RIGHT backgrounds, UP debug overlay, DOWN party mode, hold SELECT to lock.
"""

import gc
import math
import os
import random
import sys

APP_DIR = "/system/apps/mona_mascot"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

from badgeware import State

# ---------------------------------------------------------------------------
# Palette
# ---------------------------------------------------------------------------

INK = color.rgb(26, 15, 42)
VIOLET = color.rgb(157, 100, 255)
SCLERA = color.rgb(253, 226, 238)
IRIS_GLOW = color.rgb(78, 48, 128)
IRIS_GLOW_LIGHT = color.rgb(112, 78, 170)
WHITE = color.rgb(255, 255, 255)
DROOL = color.rgb(200, 230, 255)
BACK_SHADE = color.rgb(46, 31, 72)
BACK_GLOSS = color.rgb(76, 56, 112)
SHEEP_WOOL = color.rgb(245, 245, 250)
SHEEP_LEG = color.rgb(40, 28, 56)
DROOL_EDGE = color.rgb(110, 165, 225)
WHITE_FAINT = color.rgb(255, 255, 255, 90)
GOLD = color.rgb(255, 205, 40)
HUD_DARK = color.rgb(40, 40, 50)
HUD_LIGHT = color.rgb(170, 175, 180)

SKY_TOP = (196, 214, 240)
SKY_BOTTOM = (240, 228, 244)
BACKGROUND = color.rgb(*SKY_TOP)
BANDS = 16  # vertical gradient steps
WAVE_POINTS = 11  # points per animated wave; more is smoother but slower

# ---------------------------------------------------------------------------
# Layout: positions in screen pixels (the source art was scaled by 0.42)
# ---------------------------------------------------------------------------

HEAD_TOP = 22
HEAD_W = 223
BODY_Y = 179
NECK_OVERLAP = 8  # the neck starts this far above the bottom of the head
NECK_EASE = 60  # rows over which the neck eases back to the fixed body
NECK_STRIP = 2  # the neck is drawn in strips this tall; each strip costs one blit

# the face layer sits inside the shell sprite at this offset
FACE_X = 34
FACE_Y = 30

# Blitting costs time per pixel, so layers skip the rectangles that something opaque covers anyway.
# Each rectangle is (x, y, width, height) inside its sprite, kept a few pixels inside the
# fully opaque part of the art so the edges never show.
SHELL_SOLID = (44, 39, 136, 104)
FACE_SOLID = (19, 17, 118, 92)

EYE_Y = 80
EYE_X = (72, 152)
EYE_RX = 18.0
EYE_RY = 25.0
IRIS_RX = 13.5
IRIS_RY = 19.5
IRIS_DX = 4.0
MOUTH_X = 114.7
MOUTH_DY = 28.6

# ---------------------------------------------------------------------------
# Head motion: a spring chases a look target while swings kick it
# ---------------------------------------------------------------------------

GRAVITY = 16384.0  # IMU counts per g
GRAVITY_SMOOTH_MS = 400  # low-pass time that separates gravity from swinging
LOOK_SMOOTH_MS = 450

SPRING = 55.0
DAMPING = 7.0
KICK = 420.0  # how hard a swing pushes the head the opposite way
TILT_YAW = 38.0  # tilting the badge leans the head
YAW_LIMIT = 40.0
PITCH_LIMIT = 28.0

HEAD_SHIFT_X = 0.7  # screen pixels of head travel per degree
HEAD_SHIFT_Y = 0.55
HEAD_TURN_NARROWING = 0.08  # the head gets this much narrower at full turn

BOUNCE_SPRING = 90.0
BOUNCE_DAMPING = 8.0
BOUNCE_KICK = 40.0
BOUNCE_LIMIT = 0.3
BOUNCE_PIXELS = 6

# idle glances: pick a new target every few seconds
GLANCE_MIN_MS = 1200
GLANCE_MAX_MS = 3800
GLANCE_YAW = 28.0
GLANCE_PITCH = 14.0
GLANCE_CENTRE_CHANCE = 0.3

BLINK_MIN_MS = 2200
BLINK_MAX_MS = 5500
BLINK_MS = 170

# ---------------------------------------------------------------------------
# 2.5D depth: layers shift by different amounts as the head turns
# ---------------------------------------------------------------------------

FACE_SHIFT_X = 0.12
FACE_SHIFT_Y = 0.1
FACE_LIMIT = 5.0  # the shell rim is only a few pixels wide
EYE_SHIFT_X = 0.14
EYE_SHIFT_Y = 0.2
EYE_LOOK_X = 0.12
EYE_LOOK_Y = 0.1
BACKDROP_DRIFT = 0.12  # the logo backdrop moves against the head

# ---------------------------------------------------------------------------
# Dizziness: heavy swinging fills a meter, a full meter makes her head spin
# ---------------------------------------------------------------------------

DIZZY_TRIGGER = 1.0
DIZZY_GAIN = 1.5
DIZZY_DECAY = 0.3
DIZZY_MS = 3500
FLIP_JOLT = 1.1  # sharp up/down jolt (g) that makes her do a flip
FLIP_AXIS_RATIO = 1.6  # the jolt must be this much stronger up/down than sideways
FLIP_MS = 1100
FLIP_COOLDOWN_MS = 1500
FLIP_HOP = 34  # pixels she jumps
FLIP_CROUCH = 9  # pixels she squats before and after
FLIP_PIVOT = 130  # screen y she somersaults around
DIZZY_COOLDOWN_MS = 9000  # after a spell, swinging can't fill the meter
DIZZY_RAMP_MS = 350
DIZZY_FADE_MS = 700
DIZZY_SPIN = 8.0
DIZZY_YAW = 32.0
DIZZY_PITCH = 16.0
FLIP_DOT = -0.5  # a reading this opposed to gravity means the badge was flipped

# ---------------------------------------------------------------------------
# Party mode and waving tentacles
# ---------------------------------------------------------------------------

PARTY_BEAT_MS = 500
PARTY_YAW = 30.0
PARTY_PITCH = -8.0
PARTY_COLORS = (
    (255, 70, 150), (90, 170, 255), (170, 110, 255), (255, 190, 80), (90, 240, 190),
)
PARTY_FLASH_ALPHA = 70
PARTY_IDLE_LIGHT = 0.12

WAVE_FIRST_MS = 4000
WAVE_MIN_GAP_MS = 7000
WAVE_MAX_GAP_MS = 14000
WAVE_MS = 2800
WAVE_RISE_MS = 500
WAVE_SPEED = 8.0

TENTACLE_X = 98  # base distance from the screen centre
TENTACLE_LENGTH = 112
TENTACLE_HALF_WIDTH = 17.0
TENTACLE_SWAY = 13.0
TENTACLE_PARTY_SWAY = TENTACLE_SWAY * 0.9
TENTACLE_LEAN = 24.0
TENTACLE_SEGMENTS = 12

# ---------------------------------------------------------------------------
# Lock screen
# ---------------------------------------------------------------------------

LOCK_HOLD_MS = 1500
UNLOCK_CODE = (BUTTON_UP, BUTTON_UP, BUTTON_DOWN, BUTTON_DOWN)
CODE_TIMEOUT_MS = 3000
LOCK_HINT_MS = 2500
ALL_BUTTONS = (
    BUTTON_UP,
    BUTTON_DOWN,
    BUTTON_LEFT,
    BUTTON_RIGHT,
    BUTTON_SELECT,
    BUTTON_BACK,
    BUTTON_MENU,
)

BACKGROUND_HINT_MS = 1500

# ---------------------------------------------------------------------------
# Setup
# ---------------------------------------------------------------------------

badge.mode(HIRES | VSYNC)
previous_clear = badge.default_clear
badge.default_clear = BACKGROUND
screen.antialias = image.X2

shell_image = image.load("assets/shell.png")
face_image = image.load("assets/face.png")
body_image = image.load("assets/body.png")
logo_image = image.load("assets/bg_logo.png")
unit_circle = shape.circle(0, 0, 1)


# ---------------------------------------------------------------------------
# Drawing helpers
# ---------------------------------------------------------------------------

def clamp(value, limit):
    return max(-limit, min(limit, value))


def ribbon(points, widths):
    """Closed outline around a centre line, used for tentacles, lids and the mouth."""
    left = []
    right = []
    last = len(points) - 1
    for i, (x, y) in enumerate(points):
        ax, ay = points[max(i - 1, 0)]
        bx, by = points[min(i + 1, last)]
        dx, dy = bx - ax, by - ay
        length = math.sqrt(dx * dx + dy * dy) or 1.0
        nx, ny = -dy / length, dx / length
        left.append(vec2(x + nx * widths[i], y + ny * widths[i]))
        right.append(vec2(x - nx * widths[i], y - ny * widths[i]))
    right.reverse()
    return shape.custom(left + right)


def disc(x, y, rx, ry, pen):
    unit_circle.transform = mat3().translate(x, y).scale(rx, ry)
    screen.pen = pen
    screen.shape(unit_circle)


def eye_outline(cx, cy, rx, ry, side):
    """Round top, flatter bottom and a pointed outer corner, like the brand art.

    `side` is -1 for the left eye and 1 for the right one (the outer corner).
    """
    points = []
    for i in range(28):
        angle = i / 28 * math.pi * 2
        c, s = math.cos(angle), math.sin(angle)
        if s > 0:
            y = cy + ry * 0.9 * s ** 0.55
            x = cx + rx * c * (1 + 0.1 * s) + side * 2.5 * s * max(0.0, c * side)
        else:
            y = cy + ry * s
            x = cx + rx * c
        points.append(vec2(x, y))
    return shape.custom(points)


# Building these polygons in Python every frame was a large part of the frame time, so each one
# is built once, centred on the origin, and only transformed (moved and squashed) when drawn.
EYE_INK_SHAPES = {side: eye_outline(0, 0, EYE_RX + 1.6, EYE_RY + 1.6, side) for side in (-1, 1)}
EYE_SCLERA_SHAPES = {side: eye_outline(0, 1.0, EYE_RX - 0.4, EYE_RY - 0.6, side) for side in (-1, 1)}


def draw_eye_whites(cx, cy, squash, side):
    """Draw the inked outline and the white of an eye, squashed vertically while blinking."""
    placement = mat3().translate(cx, cy).scale(1, squash)
    for outline, pen in ((EYE_INK_SHAPES[side], INK), (EYE_SCLERA_SHAPES[side], SCLERA)):
        outline.transform = placement
        screen.pen = pen
        screen.shape(outline)


def gradient(top, bottom):
    return [
        color.rgb(*[int(top[c] + (bottom[c] - top[c]) * i / (BANDS - 1)) for c in range(3)])
        for i in range(BANDS)
    ]


def fill_bands(bands):
    band_height = screen.height / BANDS
    for i, pen in enumerate(bands):
        screen.pen = pen
        screen.rectangle(0, int(i * band_height), screen.width, int(band_height) + 2)


# ---------------------------------------------------------------------------
# Mona: motion and state
# ---------------------------------------------------------------------------

class Mona:
    """Head physics, glances, blinking and dizziness. Drawing lives in draw_mona()."""

    def __init__(self):
        now = badge.ticks
        self.last_tick = now

        # head angles (degrees) and their spring velocities
        self.yaw = self.pitch = 0.0
        self.yaw_v = self.pitch_v = 0.0
        self.look_yaw = self.look_pitch = 0.0  # where the head is trying to look
        self.aim_yaw = self.aim_pitch = 0.0  # current idle glance
        self.next_glance = now + 800
        self.bounce = self.bounce_v = 0.0

        # slow estimate of gravity, in g, from the accelerometer
        self.gx = self.gy = self.gz = None
        self.was_inverted = False

        self.blink_start = -BLINK_MS
        self.blink_next = now + 1800

        self.dizzy_meter = 0.0
        self.dizzy_start = 0
        self.dizzy_until = 0
        self.dizzy_phase = 0.0
        self.dizzy_env = 0.0  # 0..1 strength of the current dizzy spell

        self.party = False
        self.party_since = 0

        self.energy = 0.0  # latest swing size, in g
        self.sleepy = 0.0  # 0 awake .. 1 asleep
        self.droop = 0.0  # pixels the head sinks while sleepy
        self.shake = 0.0  # extra yaw target while shaking off sleep
        self.walk_x = 0.0  # pixels Mona has strolled off to the right
        self.walk_y = 0.0  # pixels the head is shifted vertically while peeking in
        self.peek = 0  # 0 none, 1 head only from below, 2 hanging upside down from the top
        self.hop = 0.0
        self.flip_ok = True  # the app clears this while a flip would look wrong
        self.flip_start = -FLIP_MS * 3
        self.flip_t = None  # None, or 0..1 progress through a somersault

    # -- sensing ----------------------------------------------------------

    def read_motion(self, dt):
        """Return (swing_x, swing_y, swing_z, flipped) from the accelerometer."""
        ax, ay, az = (v / GRAVITY for v in badge.imu()[:3])
        if self.gx is None:
            self.gx, self.gy, self.gz = ax, ay, az

        # a reading pointing against our gravity estimate means the badge was turned over
        flipped = ax * self.gx + ay * self.gy + az * self.gz < FLIP_DOT
        # a slow turn drags the gravity estimate along, so also catch the firmware's orientation change
        inverted = badge.upside_down()
        flipped = flipped or (inverted and not self.was_inverted)
        self.was_inverted = inverted

        follow = 1 - math.exp(-dt * 1000 / GRAVITY_SMOOTH_MS)
        self.gx += (ax - self.gx) * follow
        self.gy += (ay - self.gy) * follow
        self.gz += (az - self.gz) * follow
        return clamp(ax - self.gx, 2.0), ay - self.gy, clamp(az - self.gz, 2.0), flipped

    # -- behaviours -------------------------------------------------------

    def update_dizzy(self, now, dt, energy, flipped):
        """Fill the meter and run a dizzy spell. Returns True while she is dizzy."""
        if now >= self.dizzy_until:
            self.dizzy_env = 0.0
            if flipped:
                self.dizzy_meter = DIZZY_TRIGGER
            elif now >= self.dizzy_until + DIZZY_COOLDOWN_MS:
                self.dizzy_meter = max(0.0, self.dizzy_meter + (energy * DIZZY_GAIN - DIZZY_DECAY) * dt)
            if self.dizzy_meter >= DIZZY_TRIGGER:
                self.dizzy_meter = 0.0
                self.dizzy_start = now
                self.dizzy_until = now + DIZZY_MS
            return False

        env = min(1.0, (now - self.dizzy_start) / DIZZY_RAMP_MS, (self.dizzy_until - now) / DIZZY_FADE_MS)
        self.dizzy_env = env
        self.dizzy_phase += dt * DIZZY_SPIN
        self.look_yaw = DIZZY_YAW * env * math.sin(self.dizzy_phase)
        self.look_pitch = DIZZY_PITCH * env * math.cos(self.dizzy_phase)
        self.aim_yaw = self.aim_pitch = 0.0
        self.next_glance = max(self.next_glance, now + 600)
        return True

    def step_flip(self, now, swing_x, swing_y, flipped):
        """A sharp up/down jolt, not a sideways swing, sends her into a somersault."""
        t = (now - self.flip_start) / FLIP_MS
        if t < 1.0:
            self.flip_t = t
            return
        self.flip_t = None
        if (
            self.flip_ok
            and not flipped
            and self.dizzy_env == 0.0
            and now - self.flip_start > FLIP_MS + FLIP_COOLDOWN_MS
            and abs(swing_y) > FLIP_JOLT
            and abs(swing_y) > FLIP_AXIS_RATIO * abs(swing_x)
        ):
            self.flip_start = now
            self.flip_t = 0.0
            self.dizzy_meter = 0.0

    def pick_glance(self, now):
        if now < self.next_glance:
            return
        self.next_glance = now + random.randint(GLANCE_MIN_MS, GLANCE_MAX_MS)
        if random.random() < GLANCE_CENTRE_CHANCE:
            self.aim_yaw = self.aim_pitch = 0.0
        else:
            self.aim_yaw = random.uniform(-GLANCE_YAW, GLANCE_YAW)
            self.aim_pitch = random.uniform(-GLANCE_PITCH, GLANCE_PITCH)

    def follow_look_target(self, dt, swing_x, swing_z):
        # busy movement quiets the random glances so she follows the badge instead
        busy = min(abs(swing_x) + abs(swing_z), 1.0)
        target_yaw = self.aim_yaw * (1 - busy) - self.gx * TILT_YAW
        target_pitch = self.aim_pitch * (1 - busy)
        ease = 1 - math.exp(-dt * 1000 / LOOK_SMOOTH_MS)
        self.look_yaw += (target_yaw - self.look_yaw) * ease
        self.look_pitch += (target_pitch - self.look_pitch) * ease

    def step_spring(self, dt, swing_x, swing_z):
        # the head lags behind a swing, so it is pushed the opposite way
        self.yaw_v -= swing_x * KICK * dt * 10
        self.pitch_v += swing_z * KICK * dt * 10
        self.yaw_v += (SPRING * (self.look_yaw + self.shake - self.yaw) - DAMPING * self.yaw_v) * dt
        self.pitch_v += (SPRING * (self.look_pitch - self.pitch) - DAMPING * self.pitch_v) * dt

    def step_party(self, now, dt):
        half_beat = now * math.pi / PARTY_BEAT_MS
        self.yaw_v += SPRING * (PARTY_YAW * math.sin(half_beat) - self.yaw) * dt
        self.pitch_v += SPRING * (PARTY_PITCH * abs(math.sin(half_beat)) - self.pitch) * dt

    def step_bounce(self, dt, swing_z):
        accel = -BOUNCE_SPRING * self.bounce - BOUNCE_DAMPING * self.bounce_v + swing_z * BOUNCE_KICK
        self.bounce_v += accel * dt
        self.bounce = clamp(self.bounce + self.bounce_v * dt, BOUNCE_LIMIT)

    def step_blink(self, now):
        if now >= self.blink_next:
            self.blink_start = now
            self.blink_next = now + random.randint(BLINK_MIN_MS, BLINK_MAX_MS)

    def blink_amount(self, now):
        """0 with eyes open, up to 1 at the middle of a blink."""
        t = now - self.blink_start
        if 0 <= t < BLINK_MS:
            return 1 - abs(2 * t / BLINK_MS - 1)
        return 0.0

    def update(self, now):
        dt = min(now - self.last_tick, 50) / 1000
        self.last_tick = now
        if dt <= 0:
            return

        swing_x, swing_y, swing_z, flipped = self.read_motion(dt)
        energy = math.sqrt(swing_x * swing_x + swing_y * swing_y + swing_z * swing_z)
        self.energy = energy
        self.step_flip(now, swing_x, swing_y, flipped)
        dizzy = self.update_dizzy(now, dt, 0.0 if self.flip_t is not None else energy, flipped)
        if not dizzy:
            self.pick_glance(now)
            self.follow_look_target(dt, swing_x, swing_z)

        self.step_spring(dt, swing_x, swing_z)
        self.yaw = clamp(self.yaw + self.yaw_v * dt, YAW_LIMIT)
        self.pitch = clamp(self.pitch + self.pitch_v * dt, PITCH_LIMIT)
        if self.party and not dizzy:
            self.step_party(now, dt)

        self.step_bounce(dt, swing_z)
        if self.party and not dizzy:
            self.bounce = BOUNCE_LIMIT * abs(math.sin(now * math.pi / PARTY_BEAT_MS))

        self.step_blink(now)


# ---------------------------------------------------------------------------
# Mona: drawing, back to front
# ---------------------------------------------------------------------------

def draw_body(head_dx, walk_x=0.0, hop=0.0):
    """Draw the body; the neck follows the head sideways and eases back to the fixed body."""
    body_x = (screen.width - HEAD_W) / 2 + walk_x
    neck_y = HEAD_TOP + shell_image.height - NECK_OVERLAP
    saved_clip = screen.clip
    for y in range(neck_y, screen.height, NECK_STRIP):
        k = min(1.0, (y - neck_y) / NECK_EASE)
        screen.clip = rect(0, y, screen.width, NECK_STRIP)
        screen.blit(body_image, vec2(body_x + head_dx * (1 - k), BODY_Y - hop))
    screen.clip = rect(0, 0, screen.width, neck_y)
    screen.blit(body_image, vec2(body_x + head_dx, BODY_Y - hop))
    screen.clip = saved_clip


def draw_eye(mona, cx, cy, closed):
    if closed > 0.6:
        draw_closed_eye(cx, cy)
        return

    squash = 1.0 - closed * 1.3
    top = cy - EYE_RY * squash
    side = -1 if cx < screen.width / 2 else 1
    draw_eye_whites(cx, cy, squash, side)

    # the iris follows where the head is turned
    # keep the iris inside the eye outline, which is ink too
    ix = min(cx + IRIS_DX + mona.yaw * EYE_LOOK_X, cx + EYE_RX + 1.0 - IRIS_RX)
    iy = cy - 1 + mona.pitch * EYE_LOOK_Y
    ry = IRIS_RY * squash
    disc(ix, iy, IRIS_RX, ry, INK)
    disc(ix, iy + ry * 0.5, IRIS_RX * 0.78, ry * 0.42, IRIS_GLOW)
    disc(ix, iy + ry * 0.58, IRIS_RX * 0.5, ry * 0.22, IRIS_GLOW_LIGHT)

    # big highlight near the top, then a small one that gives way to the dizzy swirl
    highlight_y = max(iy - ry * 0.6, top + 3)
    disc(ix - 2, highlight_y, 8.2, 4.4 * squash, VIOLET)
    disc(ix - 2, highlight_y, 7.4, 3.6 * squash, WHITE)
    if mona.dizzy_env > 0.4 and closed == 0.0:
        draw_swirl(mona, ix, iy)
    else:
        disc(ix + 6, iy + ry * 0.1, 1.6, 1.6 * squash, WHITE)


def draw_closed_eye(cx, cy):
    points = []
    widths = []
    for i in range(9):
        u = i / 4 - 1
        points.append((cx + u * 18, cy + 4 + 5 * (1 - u * u)))
        widths.append(1.3 + 1.2 * (1 - u * u))
    screen.pen = INK
    screen.shape(ribbon(points, widths))


def draw_swirl(mona, cx, cy):
    """Hypnotic spiral over the iris."""
    points = []
    widths = []
    for i in range(20):
        s = i / 19
        angle = mona.dizzy_phase * 1.5 + s * 9.0
        radius = 1.5 + (IRIS_RX - 2.5) * s
        points.append((cx + math.cos(angle) * radius, cy + math.sin(angle) * radius * 1.1))
        widths.append(1.1)
    screen.pen = WHITE
    screen.shape(ribbon(points, widths))


def draw_mouth(mona, cx, cy, scale):
    """A smile that shrinks and wobbles into a queasy wave while dizzy."""
    env = mona.dizzy_env
    half = (12.5 - 3.0 * env - 4.0 * mona.sleepy) * scale
    # a plain smile needs few points; the queasy wave needs more
    steps = 12 if env > 0 else 6
    points = []
    widths = []
    for i in range(steps + 1):
        u = i * 2 / steps - 1
        smile = 4.0 * (1 - u * u) - 3.0
        queasy = 2.6 * math.sin(u * 7.0 + mona.dizzy_phase * 1.6) + 1.0 * (u * u)
        points.append((cx + u * half, cy + smile + (queasy - smile) * env))
        widths.append(1.6 + 0.5 * env - 0.6 * u * u)
    screen.pen = INK
    screen.shape(ribbon(points, widths))
    if mona.sleepy >= 1.0:
        draw_drool(cx + half * 0.5, cy + 1.5, scale)


def draw_drool(x, y, scale):
    """A drop of drool that swells from the corner of her mouth, drips and starts again."""
    t = (badge.ticks % DROOL_MS) / DROOL_MS
    length = 14 * scale * min(1.0, t / 0.7)
    drop = 3.2 * scale * (0.4 + 0.6 * min(1.0, t / 0.7))
    fall = max(0.0, t - 0.7) / 0.3 * 10 * scale
    if t > 0.7:
        # the drop lets go and falls while a new bead forms
        disc(x, y + length + fall, drop * 0.8, drop, DROOL_EDGE)
        disc(x, y + length + fall, drop * 0.8 - 1, drop - 1, DROOL)
        length = 4 * scale
        drop = 2 * scale
    screen.pen = DROOL_EDGE
    screen.shape(ribbon([(x, y), (x, y + length)], [2.4, 2.4]))
    screen.pen = DROOL
    screen.shape(ribbon([(x, y), (x, y + length)], [1.2, 1.2]))
    disc(x, y + length, drop, drop * 1.2, DROOL_EDGE)
    disc(x, y + length, drop - 1, drop * 1.2 - 1, DROOL)


def head_layout(mona):
    """Where the head sits on screen: x, y, width, width scale, and the face's shift inside the shell."""
    head_dx = mona.yaw * HEAD_SHIFT_X
    head_dy = mona.pitch * HEAD_SHIFT_Y - mona.bounce * BOUNCE_PIXELS

    # turning the head narrows it a touch, which sells the turn
    width = HEAD_W * (1 - HEAD_TURN_NARROWING * abs(mona.yaw) / YAW_LIMIT)
    head_x = (screen.width - width) / 2 + head_dx + mona.walk_x
    head_y = HEAD_TOP + head_dy - mona.hop + mona.droop + mona.walk_y

    # the face slides a few pixels inside the shell, which gives the parallax
    face_dx = clamp(mona.yaw * FACE_SHIFT_X, FACE_LIMIT)
    face_dy = clamp(mona.pitch * FACE_SHIFT_Y, FACE_LIMIT * 0.6)
    return head_x, head_y, width, width / HEAD_W, face_dx, face_dy


def solid_hole(x, y, scale, solid):
    """Screen rectangle (left, top, right, bottom) of a sprite's opaque core drawn at x, y."""
    sx, sy, sw, sh = solid
    return int(x + sx * scale), int(y + sy), int(x + (sx + sw) * scale), int(y + sy + sh)


def blit_around(sprite, x, y, width, hole):
    """Blit a sprite but leave out `hole`, which a later opaque layer paints over anyway."""
    left, top, right, bottom = hole
    target = rect(x, y, width, sprite.height)
    saved_clip = screen.clip
    for clip in (
        rect(0, 0, screen.width, top),
        rect(0, bottom, screen.width, screen.height - bottom),
        rect(0, top, left, bottom - top),
        rect(right, top, screen.width - right, bottom - top),
    ):
        screen.clip = clip
        screen.blit(sprite, target)
    screen.clip = saved_clip


def flip_blit(sprite, x, y, width=None):
    """Blit a sprite upside down with its top-left at x, y."""
    screen.blit(sprite, rect(x, y, width or sprite.width, -sprite.height))


def draw_upside_down(mona, now):
    """Mona hanging head first from the top edge, her face turned the right way for the viewer."""
    top = mona.walk_y
    left = (screen.width - HEAD_W) / 2 + mona.walk_x
    flip_blit(body_image, left, top + (HEAD_TOP + shell_image.height - BODY_Y) - body_image.height)
    flip_blit(shell_image, left, top)
    flip_blit(face_image, left + FACE_X, top + shell_image.height - FACE_Y - face_image.height)

    eye_y = top + shell_image.height - EYE_Y
    closed = mona.blink_amount(now)
    for eye_x in EYE_X:
        cx = left + eye_x
        if closed > 0.6:
            screen.pen = INK
            screen.shape(ribbon([(cx - 18 + k * 4.5, eye_y - 4 - 5 * (1 - (k / 4 - 1) ** 2)) for k in range(9)], [2.0] * 9))
            continue
        side = -1 if cx < screen.width / 2 else 1
        draw_eye_whites(cx, eye_y, -(1.0 - closed * 1.3), side)
        iy = eye_y + 1
        disc(cx + IRIS_DX, iy, IRIS_RX, IRIS_RY * (1 - closed), INK)
        disc(cx + IRIS_DX, iy - IRIS_RY * 0.5, IRIS_RX * 0.78, IRIS_RY * 0.42, IRIS_GLOW)
        disc(cx + IRIS_DX - 2, iy + IRIS_RY * 0.6, 7.4, 3.6, WHITE)
    mouth_y = top + shell_image.height - (EYE_Y + MOUTH_DY)
    points = []
    widths = []
    for k in range(7):
        u = k / 3 - 1
        points.append((left + MOUTH_X + u * 12.5, mouth_y - (4.0 * (1 - u * u) - 3.0)))
        widths.append(1.6 - 0.6 * u * u)
    screen.pen = INK
    screen.shape(ribbon(points, widths))


def flip_pose(t):
    """(rotation in radians, lift in pixels) for a somersault: squat, jump and spin, land."""
    if t < 0.15:
        return 0.0, -FLIP_CROUCH * math.sin(t / 0.15 * math.pi / 2)
    if t < 0.85:
        u = (t - 0.15) / 0.7
        return 2 * math.pi * u * u * (3 - 2 * u), FLIP_HOP * math.sin(math.pi * u)
    return 0.0, -FLIP_CROUCH * 0.7 * math.sin((t - 0.85) / 0.15 * math.pi)


def draw_flip(mona, now):
    """Mona turning head over heels: the art is squashed about a pivot and flips once it passes edge-on."""
    angle, lift = flip_pose(mona.flip_t)
    s = math.cos(angle)

    def place(y):
        return FLIP_PIVOT + (y - FLIP_PIVOT) * s - lift

    def draw_layer(sprite, x, y):
        top, bottom = place(y), place(y + sprite.height)
        height = abs(bottom - top)
        if height >= 1:
            screen.blit(sprite, rect(x, min(top, bottom), sprite.width, height if s >= 0 else -height))

    left = (screen.width - HEAD_W) / 2
    draw_layer(body_image, left, BODY_Y)
    draw_layer(shell_image, left, HEAD_TOP)
    if s < -0.1:
        # fur shading on the back of the head
        cx, cy = left + HEAD_W / 2, HEAD_TOP + 96
        disc(cx, place(cy), 74, 50 * -s, BACK_SHADE)
        disc(cx - 16, place(cy - 28), 38, 13 * -s, BACK_GLOSS)
    if s <= 0.1:
        return
    draw_layer(face_image, left + FACE_X, HEAD_TOP + FACE_Y)

    # happy squinting eyes and a wide grin, squashed with the face
    screen.pen = INK
    eye_y = place(HEAD_TOP + EYE_Y)
    for eye_x in EYE_X:
        cx = left + eye_x
        screen.shape(ribbon([(cx - 14 + k * 3.5, eye_y - 7 * s * (1 - ((k - 4) / 4) ** 2)) for k in range(9)], [2.2] * 9))
    mouth_y = place(HEAD_TOP + EYE_Y + MOUTH_DY)
    mouth = [(left + MOUTH_X + (k / 3 - 1) * 14, mouth_y + s * (6 * (1 - (k / 3 - 1) ** 2) - 1)) for k in range(7)]
    screen.shape(ribbon(mouth, [1.8] * 7))


def draw_mona(mona, now):
    if mona.flip_t is not None:
        draw_flip(mona, now)
        return
    if mona.peek == 2:
        draw_upside_down(mona, now)
        return
    head_x, head_y, width, scale, face_dx, face_dy = head_layout(mona)
    head_dx = mona.yaw * HEAD_SHIFT_X

    face_x = head_x + FACE_X * scale + face_dx
    face_y = head_y + FACE_Y + face_dy

    if mona.peek == 0:
        draw_body(head_dx, mona.walk_x, mona.hop)
    blit_around(shell_image, head_x, head_y, width, solid_hole(face_x, face_y, scale, FACE_SOLID))
    screen.blit(face_image, rect(face_x, face_y, face_image.width * scale, face_image.height))

    # eyes and mouth ride on the face and shift a little more than it does
    features_dx = head_dx + face_dx + mona.yaw * EYE_SHIFT_X
    features_y = head_y + face_dy + EYE_Y + mona.pitch * EYE_SHIFT_Y
    features_x = (screen.width - HEAD_W) / 2 + (HEAD_W - width) / 2 + mona.walk_x
    closed = max(mona.blink_amount(now), mona.sleepy * 1.2)
    for eye_x in EYE_X:
        draw_eye(mona, features_x + eye_x * scale + features_dx, features_y, closed)
    draw_mouth(mona, features_x + MOUTH_X * scale + features_dx, features_y + MOUTH_DY, scale)


def draw_dizzy_stars(mona):
    spin = mona.dizzy_phase * 0.6
    for i in range(3):
        angle = spin + i * 2.094  # a third of a turn apart
        x = screen.width / 2 + math.cos(angle) * 52
        y = 16 + math.sin(angle) * 9
        radius = (7 + 3 * math.sin(angle + 1.0)) * mona.dizzy_env
        screen.pen = GOLD
        screen.shape(shape.star(x, y, 5, radius * 0.5, radius))


# ---------------------------------------------------------------------------
# Tentacles: an occasional wave, or both raised in party mode
# ---------------------------------------------------------------------------

def draw_tentacle(side, env, phase, sway):
    """One tentacle growing from a bottom corner. `side` is -1 (left) or 1 (right)."""
    base_x = screen.width / 2 + side * TENTACLE_X
    base_y = screen.height + 12  # the base is off screen and never moves
    length = TENTACLE_LENGTH * (0.25 + 0.75 * env)
    points = []
    widths = []
    for i in range(TENTACLE_SEGMENTS + 1):
        s = i / TENTACLE_SEGMENTS
        bend = sway * env * s * math.sin(phase - s * 4.5)
        x = base_x - side * (TENTACLE_LEAN * s * s + 6 * s) + bend
        points.append((x, base_y - length * s))
        widths.append(TENTACLE_HALF_WIDTH * (1 - s) ** 0.7 + 1.0 * s)

    # the violet edge is the same tentacle offset down and outwards, drawn first
    screen.pen = VIOLET
    screen.shape(ribbon([(x + side * 5, y + 7) for x, y in points], widths))
    screen.pen = INK
    screen.shape(ribbon(points, widths))


class Tentacles:
    def __init__(self):
        self.next_wave = badge.ticks + WAVE_FIRST_MS
        self.wave_start = 0
        self.wave_until = 0
        self.side = 1

    def waving(self, now):
        return now < self.wave_until

    def rest(self, now):
        """Hold off the next wave for a moment, e.g. after Mona walks back in."""
        self.next_wave = max(self.next_wave, now + WAVE_REST_MS)

    def update(self, now, mona, locked):
        if now < self.wave_until or now < self.next_wave:
            return
        if locked or mona.party or mona.dizzy_env > 0:
            self.next_wave = now + 1000
            return
        self.wave_start = now
        self.wave_until = now + WAVE_MS
        self.side = random.choice((-1, 1))
        self.next_wave = self.wave_until + random.randint(WAVE_MIN_GAP_MS, WAVE_MAX_GAP_MS)

    def draw(self, now, mona):
        if mona.party:
            rise = min(1.0, (now - mona.party_since) / WAVE_RISE_MS)
            phase = now * math.pi * 2 / PARTY_BEAT_MS
            draw_tentacle(-1, rise, phase, TENTACLE_PARTY_SWAY)
            draw_tentacle(1, rise, phase + math.pi, TENTACLE_PARTY_SWAY)
        elif now < self.wave_until:
            t = now - self.wave_start
            rise = min(1.0, t / WAVE_RISE_MS, (self.wave_until - now) / WAVE_RISE_MS)
            draw_tentacle(self.side, rise, t / 1000 * WAVE_SPEED, TENTACLE_SWAY)


# ---------------------------------------------------------------------------
# Backgrounds: LEFT/RIGHT cycles through them
# ---------------------------------------------------------------------------

def contribution_tiles(palette, weights, cell=22, gap=3):
    """Contribution-graph squares as (shape, pen) pairs, built once.

    A fixed pseudo-random sequence keeps the pattern identical on every run.
    """
    tiles = []
    seed = 7
    for row in range(screen.height // cell + 1):
        for col in range(screen.width // cell + 1):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            roll = (seed >> 8) % 100
            level = sum(roll >= limit for limit in weights)
            if level:
                square = shape.rounded_rectangle(
                    col * cell + gap // 2, row * cell + gap // 2, cell - gap, cell - gap, 4
                )
                tiles.append((square, palette[level - 1]))
    return tiles


GREEN_PALETTE = [color.rgb(172, 238, 187), color.rgb(74, 194, 107), color.rgb(45, 164, 78), color.rgb(17, 99, 41)]
GREEN_WEIGHTS = (45, 70, 88, 96)
NIGHT_PALETTE = [color.rgb(104, 64, 168), color.rgb(139, 92, 214), color.rgb(214, 96, 172), color.rgb(255, 160, 120)]
NIGHT_WEIGHTS = (40, 66, 86, 95)
# (cell, gap) pairs for the contribution squares; bigger cells draw fewer shapes
TILE_SIZES = ((22, 3), (28, 4), (34, 5), (44, 6))
# six quick SELECT taps on the sky make Mona wander off (and back)
WALK_TAPS = 6
WALK_TAP_GAP_MS = 600
WALK_MS = 1800
WALK_HOP = 5
PEEK_EVERY_MS = 30000  # how long she stays away before each peek
PEEK_MS = 3600
PEEK_SHOW = 0.6  # fraction of the head that pokes in from below
PEEK_TOP_SHOW = 0.85  # fraction of the upside-down head that hangs in
PEEK_SIDE_SHOW = 0.5  # fraction of her that leans in from a side
SHEEP_AFTER_MS = 60000  # asleep this long before she starts counting sheep
SHEEP_JUMP_MS = 2600
SHEEP_GAP_MS = 500
# falling asleep after a minute of stillness, waking with a startle
SLEEP_AFTER_MS = 60000
SLEEP_FALL_MS = 3500
SLEEP_WAKE_MS = 350
SLEEP_MOTION = 0.08  # swing energy (g) that counts as being picked up
WAKE_SHAKE_MS = 1100  # head shake while trying to stay awake
WAKE_SHAKE_YAW = 25.0
WAKE_SHAKE_HZ = 3.0
SLEEP_DROOP = 9  # pixels the head sinks
DROOL_MS = 3200
SLEEP_DIM = 0.3  # backlight multiplier while asleep
SETTINGS_KEY = "mona_mascot"
WAVE_REST_MS = 2000  # no waving for this long after Mona walks back
WALK_STEP_MS = 260
TILE_TAP_MS = 500  # shorter than the lock hold, so a tap never fights it

# SELECT on the waves background steps through these colour schemes:
# (gradient top, gradient bottom, five ribbon colours)
WAVE_PALETTES = (
    ((22, 18, 64), (92, 40, 130),
     ((255, 120, 170), (120, 200, 255), (190, 140, 255), (255, 190, 120), (120, 240, 200))),
    ((6, 24, 64), (12, 96, 128),
     ((64, 160, 255), (40, 200, 220), (110, 232, 232), (120, 180, 255), (186, 242, 255))),
    ((54, 14, 66), (170, 54, 74),
     ((255, 140, 90), (255, 96, 120), (255, 192, 110), (222, 90, 154), (255, 218, 140))),
    ((8, 40, 34), (22, 104, 72),
     ((120, 240, 170), (70, 200, 140), (184, 250, 204), (90, 222, 202), (214, 255, 170))),
)


class Backgrounds:
    # the order LEFT/RIGHT steps through them
    SKY, GREEN, NIGHT, WAVES = range(4)
    COUNT = 4

    WAVE_LAYERS = (  # phase, resting height, amplitude
        (0.0, 58.0, 22.0),
        (1.4, 92.0, 26.0),
        (2.8, 128.0, 30.0),
        (4.2, 166.0, 26.0),
        (5.6, 204.0, 22.0),
    )

    def __init__(self):
        self.current = self.SKY
        self.hint_until = 0
        self.sky = gradient(SKY_TOP, SKY_BOTTOM)
        self.wave_skies = [gradient(top, bottom) for top, bottom, _ in WAVE_PALETTES]
        self.wave_pens = [[color.rgb(*rgb) for rgb in pens] for _, _, pens in WAVE_PALETTES]
        self.wave_palette = 0
        self.light = gradient((248, 250, 252), (236, 241, 247))
        self.night = gradient((38, 20, 78), (88, 38, 120))
        self.tile_size = 0
        self.select_down = 0
        self.load()
        self.build_tiles()

    def load(self):
        """Restore the background, tile size and wave palette from the last visit."""
        saved = {"background": 0, "tile": 0, "palette": 0}
        try:
            State.load(SETTINGS_KEY, saved)
        except Exception:
            return
        self.current = saved["background"] % self.COUNT
        self.tile_size = saved["tile"] % len(TILE_SIZES)
        self.wave_palette = saved["palette"] % len(WAVE_PALETTES)

    def save(self):
        try:
            State.save(SETTINGS_KEY, {"background": self.current, "tile": self.tile_size, "palette": self.wave_palette})
        except Exception:
            pass

    def update(self, now):
        step = 0
        if badge.pressed(BUTTON_RIGHT):
            step = 1
        elif badge.pressed(BUTTON_LEFT):
            step = -1
        if step:
            self.current = (self.current + step) % self.COUNT
            self.hint_until = now + BACKGROUND_HINT_MS
            self.save()
        self.update_variant(now)

    def update_variant(self, now):
        """A quick SELECT tap changes the look of the current background.

        The tile backgrounds step through TILE_SIZES and the waves step through
        WAVE_PALETTES; the sky has a single look.
        """
        if self.current == self.SKY:
            return
        if badge.pressed(BUTTON_SELECT):
            self.select_down = now
        elif badge.released(BUTTON_SELECT) and now - self.select_down < TILE_TAP_MS:
            if self.current == self.WAVES:
                self.wave_palette = (self.wave_palette + 1) % len(WAVE_PALETTES)
            else:
                self.tile_size = (self.tile_size + 1) % len(TILE_SIZES)
                self.build_tiles()
            self.hint_until = now + BACKGROUND_HINT_MS
            self.save()

    def build_tiles(self):
        cell, gap = TILE_SIZES[self.tile_size]
        self.green_tiles = contribution_tiles(GREEN_PALETTE, GREEN_WEIGHTS, cell, gap)
        self.night_tiles = contribution_tiles(NIGHT_PALETTE, NIGHT_WEIGHTS, cell, gap)

    def draw(self, now, mona):
        if self.current == self.SKY:
            fill_bands(self.sky)
            # the logo drifts against the head to add depth
            logo_x = (screen.width - logo_image.width) / 2 - mona.yaw * BACKDROP_DRIFT
            logo_y = screen.height / 2 - 6 - logo_image.height / 2 - mona.pitch * BACKDROP_DRIFT
            head_x, head_y, _, scale, _, _ = head_layout(mona)
            # while she somersaults the head no longer covers that part of the logo
            hole = (0, 0, 0, 0) if mona.flip_t is not None else solid_hole(head_x, head_y, scale, SHELL_SOLID)
            blit_around(logo_image, logo_x, logo_y, logo_image.width, hole)
        elif self.current == self.GREEN:
            fill_bands(self.light)
            self.draw_tiles(self.green_tiles)
        elif self.current == self.NIGHT:
            fill_bands(self.night)
            self.draw_tiles(self.night_tiles)
        else:
            fill_bands(self.wave_skies[self.wave_palette])
            self.draw_waves(now)
        if now < self.hint_until:
            self.draw_page_dots()

    @staticmethod
    def draw_tiles(tiles):
        for tile, pen in tiles:
            screen.pen = pen
            screen.shape(tile)

    def draw_waves(self, now):
        t = now / 1000
        pens = self.wave_pens[self.wave_palette]
        for pen, (phase, height, amplitude) in zip(pens, self.WAVE_LAYERS):
            points = []
            widths = []
            for i in range(WAVE_POINTS):
                x = i * screen.width / (WAVE_POINTS - 1)
                points.append((x, height + amplitude * math.sin(x / 38 + t * 0.9 + phase)))
                widths.append(7 + 3 * math.sin(x / 55 + phase))
            screen.pen = pen
            screen.shape(ribbon(points, widths))

    def draw_page_dots(self):
        for i in range(self.COUNT):
            screen.pen = WHITE if i == self.current else WHITE_FAINT
            x = screen.width / 2 + (i - (self.COUNT - 1) / 2) * 12
            screen.shape(shape.circle(x, 8, 3 if i == self.current else 2))


# ---------------------------------------------------------------------------
# Lock screen: hold SELECT to lock, enter the code to unlock
# ---------------------------------------------------------------------------

class Walkabout:
    """Easter egg: six quick SELECT taps on the sky send Mona strolling off screen; six more bring her back."""

    def __init__(self):
        self.taps = 0
        self.last_tap = 0
        self.select_down = 0
        self.away = False
        self.pending = False
        self.progress = 0.0  # 0 = home, 1 = off screen
        self.gone_at = 0
        self.peek_start = None
        self.peek_edge = 0
        self.next_peek = 0
        self.last_tick = badge.ticks

    def update(self, now, mona, on_sky):
        dt = min(now - self.last_tick, 50)
        self.last_tick = now

        if on_sky:
            if badge.pressed(BUTTON_SELECT):
                self.select_down = now
            elif badge.released(BUTTON_SELECT) and now - self.select_down < TILE_TAP_MS:
                self.taps = self.taps + 1 if now - self.last_tap < WALK_TAP_GAP_MS else 1
                self.last_tap = now
                if self.taps >= WALK_TAPS:
                    self.taps = 0
                    if self.away:
                        self.away = False
                    elif self.pending:
                        self.pending = False
                    elif tentacles.waving(now):
                        self.pending = True  # let the current wave finish first
                    else:
                        self.away = True

        if self.pending and not tentacles.waving(now):
            self.pending = False
            self.away = True

        goal = 1.0 if self.away else 0.0
        was_away = self.progress > 0.0
        step = dt / WALK_MS
        self.progress = min(goal, self.progress + step) if goal > self.progress else max(goal, self.progress - step)

        if was_away and self.progress == 0.0:
            tentacles.rest(now)

        eased = self.progress * self.progress * (3 - 2 * self.progress)
        mona.walk_x = eased * (screen.width / 2 + HEAD_W)
        mona.walk_y = 0.0
        mona.peek = 0
        if self.progress >= 1.0:
            self.update_peek(now, mona)
        else:
            self.peek_start = None
            self.next_peek = now + PEEK_EVERY_MS
        walking = 0.0 < self.progress < 1.0
        mona.hop = WALK_HOP * abs(math.sin(now * math.pi / WALK_STEP_MS)) if walking else 0.0

    def update_peek(self, now, mona):
        """Every 30 s while she is away Mona pokes her head in from a random edge to see if she is wanted."""
        if self.peek_start is None and now >= self.next_peek:
            edges = [e for e in range(4) if e != self.peek_edge]
            self.peek_edge = edges[random.randint(0, len(edges) - 1)]
            self.peek_start = now
            self.next_peek = now + PEEK_EVERY_MS
        if self.peek_start is None:
            return
        t = now - self.peek_start
        if t >= PEEK_MS:
            self.peek_start = None
            return
        slide = PEEK_MS * 0.2
        a = min(1.0, t / slide, (PEEK_MS - t) / slide)
        a = a * a * (3 - 2 * a)
        # a gentle look-around while she is in view
        bob = math.sin(t / 300) * 3 * a

        edge = self.peek_edge  # 0 left, 1 right, 2 top, 3 bottom
        head_h = shell_image.height
        if edge < 2:
            # she leans in around the corner, body and all, looking at the screen
            shown = HEAD_W * (PEEK_SIDE_SHOW - 0.5)
            hidden = -HEAD_W * 0.55
            x = hidden + (shown - hidden) * a
            mona.walk_x = x - screen.width / 2 if edge == 0 else screen.width / 2 - x
            mona.hop = 0.0
            mona.aim_yaw = GLANCE_YAW if edge == 0 else -GLANCE_YAW
        elif edge == 2:
            # hanging upside down from the top edge
            mona.peek = 2
            shown, hidden = -head_h * (1 - PEEK_TOP_SHOW), -head_h - 6
            mona.walk_y = hidden + (shown - hidden) * a
            mona.walk_x = bob * 3
            mona.aim_yaw = 0.0
        else:
            mona.peek = 1
            shown, hidden = screen.height - head_h * PEEK_SHOW, screen.height + 6
            mona.walk_y = hidden + (shown - hidden) * a - HEAD_TOP
            mona.walk_x = bob * 3
            mona.aim_yaw = 0.0
        mona.aim_pitch = 0.0
        mona.next_glance = now + 500

    @property
    def peeking(self):
        return self.peek_start is not None

    @property
    def gone(self):
        return self.progress >= 1.0 and not self.peeking

    @property
    def busy(self):
        return self.away or self.progress > 0.0


def set_dim(factor):
    """Scale the backlight; a quiet no-op if the firmware has no backlight control."""
    global base_backlight
    try:
        from badgeware import get_backlight, set_backlight

        if base_backlight is None:
            base_backlight = get_backlight()
        set_backlight(base_backlight * factor)
    except Exception:
        pass


base_backlight = None


def draw_sheep(x, y, scale, step):
    """A small side-on sheep facing right; its legs dangle and sway as it leaps."""
    screen.pen = SHEEP_LEG
    for i, hip in enumerate((-9, -3, 4, 10)):
        sway = math.sin(step + i * 1.6) * 5 * scale
        top = (x + hip * scale, y + 6 * scale)
        knee = (top[0] + sway * 0.5, top[1] + 5 * scale)
        foot = (top[0] + sway, top[1] + 11 * scale)
        screen.shape(ribbon([top, knee, foot], [2.4 * scale, 2.2 * scale, 3.2 * scale]))
    disc(x + 17 * scale, y - 1 * scale, 5.5 * scale, 5 * scale, SHEEP_LEG)
    for ox, oy, r in ((-10, 0, 7), (-3, -4, 8), (5, -3, 8), (11, 1, 7), (0, 3, 9), (-6, 3, 8)):
        disc(x + ox * scale, y + oy * scale, r * scale, r * scale, SHEEP_WOOL)


class Sleepy:
    """After a minute without buttons or movement Mona nods off; picking her up wakes her with a startle."""

    BUTTONS = (BUTTON_UP, BUTTON_DOWN, BUTTON_LEFT, BUTTON_RIGHT, BUTTON_SELECT)

    def __init__(self):
        self.last_active = badge.ticks
        self.dimmed = False
        self.nodded_off = False
        self.shake_start = -WAKE_SHAKE_MS
        self.asleep_since = None
        self.sheep_count = 0
        self.sheep_start = 0
        self.sheep_counted = False
        self.last_tick = badge.ticks

    def active(self, mona):
        if mona.energy > SLEEP_MOTION or mona.party or walkabout.away:
            return True
        for button in self.BUTTONS:
            if badge.pressed(button) or badge.held(button):
                return True
        return False

    def drowsy(self, now):
        return now - self.last_active > SLEEP_AFTER_MS

    def update(self, now, mona):
        dt = min(now - self.last_tick, 50)
        self.last_tick = now

        if self.active(mona):
            self.asleep_since = None
            self.sheep_count = 0
            if self.nodded_off:
                self.nodded_off = False
                self.shake_start = now  # shakes her head to stay awake
            self.last_active = now
            if self.dimmed:
                self.dimmed = False
                set_dim(1.0)

        if self.drowsy(now) and (mona.sleepy > 0 or not tentacles.waving(now)):
            mona.sleepy = min(1.0, mona.sleepy + dt / SLEEP_FALL_MS)
        else:
            mona.sleepy = max(0.0, mona.sleepy - dt / SLEEP_WAKE_MS)

        if mona.sleepy > 0.5:
            self.nodded_off = True
            mona.aim_yaw = mona.aim_pitch = 0.0
            mona.next_glance = now + 1000
        t = now - self.shake_start
        if 0 <= t < WAKE_SHAKE_MS:
            fade = 1 - t / WAKE_SHAKE_MS
            mona.shake = WAKE_SHAKE_YAW * fade * math.sin(t / 1000 * WAKE_SHAKE_HZ * 2 * math.pi)
        else:
            mona.shake = 0.0
        breathing = 1.5 * math.sin(now / 700)
        mona.droop = mona.sleepy * (SLEEP_DROOP + breathing)

        if mona.sleepy >= 1.0:
            if self.asleep_since is None:
                self.asleep_since = now
            elif now - self.asleep_since > SHEEP_AFTER_MS:
                self.update_sheep(now)
        else:
            self.asleep_since = None

        if mona.sleepy >= 1.0 and not self.dimmed:
            self.dimmed = True
            set_dim(SLEEP_DIM)

    def counting(self, now):
        return self.asleep_since is not None and now - self.asleep_since > SHEEP_AFTER_MS

    def update_sheep(self, now):
        """One sheep at a time leaps over her head; the count goes up as it clears her."""
        cycle = SHEEP_JUMP_MS + SHEEP_GAP_MS
        phase = (now - self.asleep_since - SHEEP_AFTER_MS) % cycle
        self.sheep_phase = phase / SHEEP_JUMP_MS
        index = (now - self.asleep_since - SHEEP_AFTER_MS) // cycle
        if self.sheep_phase >= 0.5 and index >= self.sheep_count:
            self.sheep_count = index + 1

    def draw_sheep_counter(self, now):
        phase = (now - self.asleep_since - SHEEP_AFTER_MS) % (SHEEP_JUMP_MS + SHEEP_GAP_MS) / SHEEP_JUMP_MS
        if phase < 1.0:
            x = -24 + phase * (screen.width + 48)
            lift = math.sin(phase * math.pi)
            y = 74 - 52 * lift
            draw_sheep(x, y, 1.0, phase * 14)
        label = "x %d" % self.sheep_count
        screen.font = font.nope
        width = 36 + screen.measure_text(label)[0]
        screen.pen = color.rgb(255, 255, 255, 235)
        screen.shape(shape.rounded_rectangle(3, 3, width + 2, 26, 9))
        screen.pen = color.rgb(96, 78, 170, 245)
        screen.shape(shape.rounded_rectangle(5, 5, width - 2, 22, 7))
        draw_sheep(20, 15, 0.55, 0)
        screen.pen = color.rgb(240, 244, 255)
        screen.text(label, 36, 10)

    def draw(self, now, mona):
        """Little Zs drifting up from her head while she sleeps."""
        if mona.sleepy < 1.0 or mona.walk_x != 0:
            return
        if self.counting(now):
            self.draw_sheep_counter(now)
            return
        for i in range(3):
            t = ((now + i * 1000) % 3000) / 3000
            size = 6 + 8 * t
            x = screen.width - 62 + t * 20 + i * 4
            y = 96 - t * 70
            screen.pen = color.rgb(26, 15, 42, int(255 * (1 - t)))
            screen.shape(ribbon([(x, y), (x + size, y), (x, y + size), (x + size, y + size)], [2.2] * 4))


class Lock:
    def __init__(self):
        self.locked = False
        self.hold_start = None
        self.entered = []
        self.last_press = 0
        self.hint_until = 0

    def show_hint(self, now):
        self.hint_until = now + LOCK_HINT_MS

    def update(self, now):
        if self.locked:
            self.read_code(now)
        else:
            self.read_hold(now)

    def read_hold(self, now):
        if not badge.held(BUTTON_SELECT):
            self.hold_start = None
            return
        if self.hold_start is None:
            self.hold_start = now
        elif now - self.hold_start >= LOCK_HOLD_MS:
            self.locked = True
            self.hold_start = None
            self.entered = []
            self.show_hint(now)

    def read_code(self, now):
        if self.entered and now - self.last_press > CODE_TIMEOUT_MS:
            self.entered = []
        for button in ALL_BUTTONS:
            if not badge.pressed(button):
                continue
            self.show_hint(now)
            self.last_press = now
            self.entered = (self.entered + [button])[-len(UNLOCK_CODE):]
            if tuple(self.entered) == UNLOCK_CODE:
                self.locked = False
                self.entered = []
                self.hold_start = None

    def draw(self, now):
        if self.locked:
            if now < self.hint_until:
                self.draw_lock_icon(screen.width - 18, 8, 6)
                for i in range(len(UNLOCK_CODE)):
                    screen.pen = HUD_DARK if i < len(self.entered) else HUD_LIGHT
                    screen.rectangle(screen.width - 34 + i * 7, 26, 5, 5)
        elif self.hold_start is not None:
            fraction = min(1.0, (now - self.hold_start) / LOCK_HOLD_MS)
            screen.pen = HUD_DARK
            screen.rectangle(0, screen.height - 4, screen.width * fraction, 4)

    @staticmethod
    def draw_lock_icon(cx, cy, size):
        screen.pen = HUD_DARK
        screen.rectangle(cx - size, cy, size * 2, size * 1.5)
        screen.pen = BACKGROUND
        screen.rectangle(cx - size * 0.45, cy + size * 0.45, size * 0.9, size * 0.4)
        screen.pen = HUD_DARK
        screen.shape(shape.circle(cx, cy, size * 0.7).stroke(max(2, size * 0.25)))
        screen.pen = BACKGROUND
        screen.rectangle(cx - size, cy, size * 2, 1)


# ---------------------------------------------------------------------------
# Party mode: colour flashes and chasing case lights, toggled with DOWN
# ---------------------------------------------------------------------------

class Party:
    def __init__(self):
        self.lights_on = False

    def update(self, now, mona, locked):
        if locked:
            mona.party = False
        elif badge.pressed(BUTTON_DOWN):
            mona.party = not mona.party
            mona.party_since = now

        if not mona.party:
            self.lights_off()
            return

        beat = now // PARTY_BEAT_MS
        fade = 1 - (now % PARTY_BEAT_MS) / PARTY_BEAT_MS
        lights = [PARTY_IDLE_LIGHT] * 4
        lights[beat % 4] = fade
        lights[(beat + 2) % 4] = fade * 0.5
        badge.caselights(*lights)
        self.lights_on = True

        r, g, b = PARTY_COLORS[beat % len(PARTY_COLORS)]
        screen.pen = color.rgb(r, g, b, int(PARTY_FLASH_ALPHA * fade))
        screen.rectangle(0, 0, screen.width, screen.height)

    def lights_off(self):
        if self.lights_on:
            badge.caselights(0)
            self.lights_on = False


# ---------------------------------------------------------------------------
# Debug overlay: memory and frame time, toggled with UP
# ---------------------------------------------------------------------------

class DebugOverlay:
    # Each gc query takes ~48 ms on the 8 MB heap, so sample rarely.
    REFRESH_MS = 2000

    def __init__(self):
        self.enabled = False
        self.frames = 0
        self.frame_ms = 0.0
        self.stamp = 0
        self.min_free = 1 << 30
        self.total = 0
        self.lines = ("", "")

    def update(self, now, frame_ms, locked):
        if not locked and badge.pressed(BUTTON_UP):
            self.enabled = not self.enabled
            self.min_free = 1 << 30
            self.frames = 0
            self.frame_ms = 0.0
            self.stamp = now
        if not self.enabled:
            return

        self.frames += 1
        self.frame_ms += frame_ms
        # gc queries walk the heap, so sample them once per refresh only.
        if now - self.stamp >= self.REFRESH_MS:
            self.refresh(now)
        self.draw()

    def refresh(self, now):
        free = gc.mem_free()
        self.min_free = min(self.min_free, free)
        if not self.total:
            self.total = free + gc.mem_alloc()
        used = self.total - free
        elapsed = max(now - self.stamp, 1)
        self.lines = (
            "RAM %dK/%dK free %dK" % (used // 1024, self.total // 1024, free // 1024),
            "min %dK %dfps %.1fms" % (
                self.min_free // 1024, self.frames * 1000 // elapsed, self.frame_ms / max(self.frames, 1)
            ),
        )
        self.frames = 0
        self.frame_ms = 0.0
        self.stamp = now

    def draw(self):
        screen.pen = color.rgb(0, 0, 0, 170)
        screen.rectangle(0, 0, screen.width, 26)
        screen.font = font.nope
        screen.pen = color.rgb(120, 255, 140)
        screen.text(self.lines[0], 3, 2)
        screen.text(self.lines[1], 3, 14)


# ---------------------------------------------------------------------------
# Main loop
# ---------------------------------------------------------------------------

mona = Mona()
lock = Lock()
backgrounds = Backgrounds()
tentacles = Tentacles()
walkabout = Walkabout()
sleepy = Sleepy()
party = Party()
debug = DebugOverlay()


def update():
    now = badge.ticks
    was_locked = lock.locked  # the press that unlocks must not also act as a command
    lock.update(now)
    if not was_locked and not lock.locked:
        backgrounds.update(now)

    walkabout.update(now, mona, backgrounds.current == backgrounds.SKY and not lock.locked)
    sleepy.update(now, mona)
    mona.flip_ok = not (lock.locked or walkabout.away or mona.party or mona.walk_x != 0)
    mona.update(now)
    backgrounds.draw(now, mona)
    if not walkabout.gone:
        draw_mona(mona, now)
        tentacles.update(now, mona, lock.locked or walkabout.busy or sleepy.drowsy(now))
        if mona.walk_x == 0 and not walkabout.peeking and mona.flip_t is None:
            tentacles.draw(now, mona)

    party.update(now, mona, lock.locked or was_locked)
    if mona.dizzy_env > 0 and mona.walk_x == 0:
        draw_dizzy_stars(mona)
    sleepy.draw(now, mona)
    lock.draw(now)
    debug.update(now, badge.ticks - now, lock.locked or was_locked)


def on_exit():
    badge.caselights(0)
    if sleepy.dimmed:
        set_dim(1.0)
    badge.default_clear = previous_clear
    badge.mode(LORES | VSYNC)


run(update)
