"""Full-screen 2D Mona (from the brand mascot art) that blinks, looks around and reacts to swings."""

import gc
import math
import os
import random
import sys

APP_DIR = "/system/apps/mona_2d"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

SKY_TOP = (196, 214, 240)
SKY_BOTTOM = (240, 228, 244)
BACKGROUND = color.rgb(*SKY_TOP)
BANDS = 16
SKY = [
    color.rgb(*[int(SKY_TOP[c] + (SKY_BOTTOM[c] - SKY_TOP[c]) * i / (BANDS - 1)) for c in range(3)])
    for i in range(BANDS)
]
HALO = color.rgb(248, 245, 252)

INK = color.rgb(26, 15, 42)
VIOLET = color.rgb(155, 107, 255)
SCLERA = color.rgb(253, 226, 238)
IRIS_GLOW = color.rgb(78, 48, 128)
IRIS_GLOW_LIGHT = color.rgb(112, 78, 170)
WHITE = color.rgb(255, 255, 255)
GOLD = color.rgb(255, 205, 40)

# sprite layout (the art was scaled by 0.42, positions are in screen pixels)
HEAD_TOP = 22
HEAD_W = 223
BODY_Y = 179
EYE_Y = 80
EYE_X = (72, 152)
EYE_RX = 19.5
EYE_RY = 23.0
IRIS_RX = 14.5
IRIS_RY = 17.5
IRIS_DX = 4.0
MOUTH_X = 114.7
MOUTH_DY = 28.6

GRAVITY = 16384.0

# spring that drives the head: swings kick it, it settles back to the look target
SPRING = 55.0
DAMPING = 7.0
KICK = 420.0
TILT_YAW = 38.0

# party mode: Mona dances to a steady beat while the case lights chase
PARTY_BEAT_MS = 500
PARTY_YAW = 30.0
PARTY_COLORS = (
    (255, 70, 150), (90, 170, 255), (170, 110, 255), (255, 190, 80), (90, 240, 190),
)
NECK_EASE = 60
NECK_STRIP = 1
YAW_LIMIT = 40.0
PITCH_LIMIT = 28.0
GRAVITY_SMOOTH_MS = 400
LOOK_SMOOTH_MS = 450
HEAD_SHIFT_X = 0.7
HEAD_SHIFT_Y = 0.55
EYE_SHIFT_X = 0.25
EYE_SHIFT_Y = 0.2
EYE_LOOK_X = 0.12
EYE_LOOK_Y = 0.1

# idle glances: pick a new target every few seconds
GLANCE_MIN_MS = 1200
GLANCE_MAX_MS = 3800
GLANCE_YAW = 28.0
GLANCE_PITCH = 14.0

# blinking
BLINK_MIN_MS = 2200
BLINK_MAX_MS = 5500
BLINK_MS = 170

# dizziness: swinging hard for a while makes Mona's head spin
DIZZY_TRIGGER = 1.0
DIZZY_GAIN = 1.5
DIZZY_DECAY = 0.3
DIZZY_MS = 3500
DIZZY_RAMP_MS = 350
DIZZY_FADE_MS = 700
DIZZY_SPIN = 8.0
DIZZY_YAW = 32.0
DIZZY_PITCH = 16.0

# waving: now and then a tentacle rises beside Mona and waves hello
WAVE_FIRST_MS = 4000
WAVE_MIN_MS = 7000
WAVE_MAX_MS = 14000
WAVE_MS = 2800
WAVE_RISE_MS = 500
WAVE_SPEED = 8.0
TENTACLE_X = 98  # base distance from the screen centre
TENTACLE_LENGTH = 112
TENTACLE_HALF = 17.0
TENTACLE_SWAY = 13.0
TENTACLE_LEAN = 24.0

# lock screen: hold SELECT to lock, then enter the code to unlock
LOCK_HOLD_MS = 1500
CODE = (BUTTON_UP, BUTTON_UP, BUTTON_DOWN, BUTTON_DOWN)
CODE_TIMEOUT_MS = 3000
HINT_MS = 2500
ACTIONS = (
    BUTTON_UP,
    BUTTON_DOWN,
    BUTTON_LEFT,
    BUTTON_RIGHT,
    BUTTON_SELECT,
    BUTTON_BACK,
    BUTTON_MENU,
)

badge.mode(HIRES | VSYNC)
previous_clear = badge.default_clear
badge.default_clear = BACKGROUND
screen.antialias = image.X2

head_image = image.load("head.png")
body_image = image.load("body.png")
logo_image = image.load("bg_logo.png")
unit_circle = shape.circle(0, 0, 1)


def clamp(value, limit):
    return max(-limit, min(limit, value))


def ribbon(points, widths):
    """Closed outline around a centre line, for tapered tentacles and lids."""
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


class Mona:
    def __init__(self):
        self.yaw = self.pitch = 0.0
        self.yaw_v = self.pitch_v = 0.0
        self.look_yaw = self.look_pitch = 0.0
        self.aim_yaw = self.aim_pitch = 0.0
        self.next_glance = badge.ticks + 800
        self.gx = self.gy = self.gz = None
        self.bounce = 0.0
        self.bounce_v = 0.0
        self.last = badge.ticks
        self.dizzy_meter = 0.0
        self.dizzy_until = 0
        self.dizzy_start = 0
        self.dizzy_phase = 0.0
        self.dizzy_env = 0.0
        self.party = False
        self.party_lit = False
        self.party_since = 0
        self.blink_next = badge.ticks + 1800
        self.blink_start = -BLINK_MS

    def update_dizzy(self, now, dt, energy):
        if now >= self.dizzy_until:
            self.dizzy_env = 0.0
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

    def glance(self, now):
        if now < self.next_glance:
            return
        self.next_glance = now + random.randint(GLANCE_MIN_MS, GLANCE_MAX_MS)
        if random.random() < 0.3:
            self.aim_yaw = self.aim_pitch = 0.0
        else:
            self.aim_yaw = random.uniform(-GLANCE_YAW, GLANCE_YAW)
            self.aim_pitch = random.uniform(-GLANCE_PITCH, GLANCE_PITCH)

    def step(self):
        now = badge.ticks
        dt = min(now - self.last, 50) / 1000
        self.last = now
        if dt <= 0:
            return
        ax, ay, az = badge.imu()[:3]
        ax, ay, az = ax / GRAVITY, ay / GRAVITY, az / GRAVITY
        if self.gx is None:
            self.gx, self.gy, self.gz = ax, ay, az
        # slow low-pass is gravity; what is left is the badge being swung
        follow = 1 - math.exp(-dt * 1000 / GRAVITY_SMOOTH_MS)
        self.gx += (ax - self.gx) * follow
        self.gy += (ay - self.gy) * follow
        self.gz += (az - self.gz) * follow
        swing_x = clamp(ax - self.gx, 2.0)
        swing_z = clamp(az - self.gz, 2.0)

        dizzy = self.update_dizzy(now, dt, math.sqrt(swing_x * swing_x + (ay - self.gy) ** 2 + swing_z * swing_z))
        if not dizzy:
            self.glance(now)
            # tilting the badge leans her head, and busy movement quiets the random glances
            busy = min(abs(swing_x) + abs(swing_z), 1.0)
            target_yaw = self.aim_yaw * (1 - busy) - self.gx * TILT_YAW
            target_pitch = self.aim_pitch * (1 - busy)
            ease = 1 - math.exp(-dt * 1000 / LOOK_SMOOTH_MS)
            self.look_yaw += (target_yaw - self.look_yaw) * ease
            self.look_pitch += (target_pitch - self.look_pitch) * ease

        # the head lags behind the swing, so it is pushed the opposite way
        self.yaw_v += -swing_x * KICK * dt * 10
        self.pitch_v += swing_z * KICK * dt * 10
        self.yaw_v += (SPRING * (self.look_yaw - self.yaw) - DAMPING * self.yaw_v) * dt
        self.pitch_v += (SPRING * (self.look_pitch - self.pitch) - DAMPING * self.pitch_v) * dt
        self.yaw = clamp(self.yaw + self.yaw_v * dt, YAW_LIMIT)
        self.pitch = clamp(self.pitch + self.pitch_v * dt, PITCH_LIMIT)

        if self.party and not dizzy:
            beat = now * math.pi * 2 / PARTY_BEAT_MS
            self.yaw_v += (SPRING * (PARTY_YAW * math.sin(beat / 2) - self.yaw)) * dt
            self.pitch_v += (SPRING * (-8.0 * abs(math.sin(beat / 2)) - self.pitch)) * dt

        # the head bobs a little when the badge jolts up and down
        self.bounce_v += (-90.0 * self.bounce - 8.0 * self.bounce_v + swing_z * 40.0) * dt
        self.bounce = clamp(self.bounce + self.bounce_v * dt, 0.3)
        if self.party and not dizzy:
            self.bounce = 0.3 * abs(math.sin(now * math.pi / PARTY_BEAT_MS))

        if now >= self.blink_next:
            self.blink_start = now
            self.blink_next = now + random.randint(BLINK_MIN_MS, BLINK_MAX_MS)

    def draw_eye(self, cx, cy, closed):
        if closed > 0.6:
            points = []
            widths = []
            for i in range(9):
                u = i / 4 - 1
                points.append((cx + u * 18, cy + 4 + 5 * (1 - u * u)))
                widths.append(1.3 + 1.2 * (1 - u * u))
            screen.pen = INK
            screen.shape(ribbon(points, widths))
            return
        squash = 1.0 - closed * 1.3
        top = cy - EYE_RY * squash
        disc(cx, cy, EYE_RX + 1.6, EYE_RY * squash + 1.6, INK)
        disc(cx, cy + 1.2, EYE_RX - 0.4, EYE_RY * squash - 0.6, SCLERA)
        # the open eyes sit on the cheek, so hide the lower rim like the art
        ix = cx + IRIS_DX + self.yaw * EYE_LOOK_X
        iy = cy + 1 + self.pitch * EYE_LOOK_Y
        ry = IRIS_RY * squash
        disc(ix, iy, IRIS_RX, ry, INK)
        disc(ix, iy + ry * 0.5, IRIS_RX * 0.78, ry * 0.42, IRIS_GLOW)
        disc(ix, iy + ry * 0.58, IRIS_RX * 0.5, ry * 0.22, IRIS_GLOW_LIGHT)
        disc(ix - 1, max(iy - ry * 0.55, top + 3), 7.2, 4.6 * squash, VIOLET)
        disc(ix - 1, max(iy - ry * 0.55, top + 3), 6.4, 3.8 * squash, WHITE)
        if self.dizzy_env > 0.4 and closed == 0.0:
            self.draw_swirl(ix, iy)
        else:
            disc(ix + 6, iy + ry * 0.1, 1.6, 1.6 * squash, WHITE)

    def draw_mouth(self, cx, cy, scale):
        env = self.dizzy_env
        half = (12.5 - 3.0 * env) * scale
        points = []
        widths = []
        for i in range(13):
            u = i / 6 - 1
            smile = 4.0 * (1 - u * u) - 3.0
            queasy = 2.6 * math.sin(u * 7.0 + self.dizzy_phase * 1.6) + 1.0 * (u * u)
            points.append((cx + u * half, cy + smile + (queasy - smile) * env))
            widths.append(1.6 + 0.5 * env - 0.6 * u * u)
        screen.pen = INK
        screen.shape(ribbon(points, widths))

    def draw_swirl(self, cx, cy):
        # hypnotic spiral over the iris
        points = []
        widths = []
        for i in range(20):
            s = i / 19
            a = self.dizzy_phase * 1.5 + s * 9.0
            r = 1.5 + (IRIS_RX - 2.5) * s
            points.append((cx + math.cos(a) * r, cy + math.sin(a) * r * 1.1))
            widths.append(1.1)
        screen.pen = WHITE
        screen.shape(ribbon(points, widths))

    def draw_body(self, hx):
        # the neck follows the head sideways and eases back to the fixed body
        bx = (screen.width - HEAD_W) / 2
        neck_y = HEAD_TOP + head_image.height - 8
        saved = screen.clip
        y = neck_y
        while y < screen.height:
            k = min(1.0, (y - neck_y) / NECK_EASE)
            screen.clip = rect(0, y, screen.width, NECK_STRIP)
            screen.blit(body_image, vec2(bx + hx * (1 - k), BODY_Y))
            y += NECK_STRIP
        screen.clip = rect(0, 0, screen.width, neck_y)
        screen.blit(body_image, vec2(bx + hx, BODY_Y))
        screen.clip = saved

    def render(self):
        self.step()
        now = badge.ticks
        hx = self.yaw * HEAD_SHIFT_X
        hy = self.pitch * HEAD_SHIFT_Y - self.bounce * 6
        # turning the head narrows it a touch, which sells the turn
        width = HEAD_W * (1 - 0.08 * abs(self.yaw) / YAW_LIMIT)
        x = (screen.width - width) / 2 + hx
        self.draw_body(hx)
        screen.blit(head_image, rect(x, HEAD_TOP + hy, width, head_image.height))

        t = now - self.blink_start
        closed = 0.0
        if 0 <= t < BLINK_MS:
            closed = 1 - abs(2 * t / BLINK_MS - 1)
        scale = width / HEAD_W
        ox = hx + self.yaw * EYE_SHIFT_X
        oy = HEAD_TOP + hy + EYE_Y + self.pitch * EYE_SHIFT_Y
        base = (screen.width - HEAD_W) / 2 + (HEAD_W - width) / 2
        for ex in EYE_X:
            self.draw_eye(base + ex * scale + ox, oy, closed)
        self.draw_mouth(base + MOUTH_X * scale + ox, oy + MOUTH_DY, scale)


mona = Mona()

locked = False
hold_start = None
entered = []
last_key = 0
hint_until = 0


def show_hint(now):
    global hint_until
    hint_until = now + HINT_MS


def draw_lock(cx, cy, size, shade):
    screen.pen = shade
    screen.rectangle(cx - size, cy, size * 2, size * 1.5)
    screen.pen = BACKGROUND
    screen.rectangle(cx - size * 0.45, cy + size * 0.45, size * 0.9, size * 0.4)
    screen.pen = shade
    screen.shape(shape.circle(cx, cy, size * 0.7).stroke(max(2, size * 0.25)))
    screen.pen = BACKGROUND
    screen.rectangle(cx - size, cy, size * 2, 1)


def update_lock(now):
    global locked, hold_start, entered, last_key
    if not locked:
        if badge.held(BUTTON_SELECT):
            if hold_start is None:
                hold_start = now
            elif now - hold_start >= LOCK_HOLD_MS:
                locked = True
                hold_start = None
                entered = []
                show_hint(now)
        else:
            hold_start = None
        return

    if entered and now - last_key > CODE_TIMEOUT_MS:
        entered = []
    for action in ACTIONS:
        if badge.pressed(action):
            show_hint(now)
            last_key = now
            entered.append(action)
            if tuple(entered[-len(CODE):]) == CODE:
                locked = False
                entered = []
                hold_start = None
            elif len(entered) > len(CODE):
                entered = entered[-len(CODE):]


def draw_stars():
    env = mona.dizzy_env
    spin = mona.dizzy_phase * 0.6
    for i in range(3):
        a = spin + i * 2.094
        x = screen.width / 2 + math.cos(a) * 52
        y = 16 + math.sin(a) * 9
        radius = (7 + 3 * math.sin(a + 1.0)) * env
        screen.pen = GOLD
        screen.shape(shape.star(x, y, 5, radius * 0.5, radius))


wave_next = badge.ticks + WAVE_FIRST_MS
wave_start = wave_until = 0
wave_side = 1


def update_wave(now):
    global wave_next, wave_start, wave_until, wave_side
    if now < wave_until or now < wave_next:
        return
    if locked or mona.party or mona.dizzy_env > 0:
        wave_next = now + 1000
        return
    wave_start = now
    wave_until = now + WAVE_MS
    wave_side = random.choice((-1, 1))
    wave_next = wave_until + random.randint(WAVE_MIN_MS, WAVE_MAX_MS)


def draw_tentacle(side, env, phase, sway=TENTACLE_SWAY):
    inward = -side
    # tentacles grow out of the bottom corner, their bases never move
    base_x = screen.width / 2 + side * TENTACLE_X
    base_y = screen.height + 12
    grown = TENTACLE_LENGTH * (0.25 + 0.75 * env)
    points = []
    widths = []
    for i in range(13):
        s = i / 12
        bend = sway * env * s * math.sin(phase - s * 4.5)
        x = base_x + inward * (TENTACLE_LEAN * s * s + 6 * s) + bend
        points.append((x, base_y - grown * s))
        widths.append(TENTACLE_HALF * (1 - s) ** 0.7 + 1.0 * s)
    screen.pen = VIOLET
    screen.shape(ribbon([(x + side * 3, y + 5) for x, y in points], widths))
    screen.pen = INK
    screen.shape(ribbon(points, widths))


def draw_wave(now):
    if mona.party:
        # both tentacles rise and rave in time with the beat
        env = min(1.0, (now - mona.party_since) / WAVE_RISE_MS)
        phase = now * math.pi * 2 / PARTY_BEAT_MS
        draw_tentacle(-1, env, phase, TENTACLE_SWAY * 0.9)
        draw_tentacle(1, env, phase + math.pi, TENTACLE_SWAY * 0.9)
        return
    if now >= wave_until:
        return
    t = now - wave_start
    env = min(1.0, t / WAVE_RISE_MS, (wave_until - now) / WAVE_RISE_MS)
    draw_tentacle(wave_side, env, t / 1000 * WAVE_SPEED)


def draw_overlay(now):
    if mona.dizzy_env > 0:
        draw_stars()
    if locked and now < hint_until:
        draw_lock(screen.width - 18, 8, 6, color.rgb(40, 40, 50))
        progress = len(entered)
        for i in range(len(CODE)):
            screen.pen = color.rgb(40, 40, 50) if i < progress else color.rgb(170, 175, 180)
            screen.rectangle(screen.width - 34 + i * 7, 26, 5, 5)
    elif not locked and hold_start is not None:
        fraction = min(1.0, (now - hold_start) / LOCK_HOLD_MS)
        screen.pen = color.rgb(40, 40, 50)
        screen.rectangle(0, screen.height - 4, screen.width * fraction, 4)


def gradient(top, bottom):
    return [
        color.rgb(*[int(top[c] + (bottom[c] - top[c]) * i / (BANDS - 1)) for c in range(3)])
        for i in range(BANDS)
    ]


def fill_bands(bands):
    w, h = screen.width, screen.height
    band = h / BANDS
    for i in range(BANDS):
        screen.pen = bands[i]
        screen.rectangle(0, int(i * band), w, int(band) + 2)


def contribution_tiles(palette, cell=22, gap=3, weights=None):
    """Contribution-graph squares as (shape, pen) pairs, built once."""
    tiles = []
    cols = screen.width // cell + 1
    rows = screen.height // cell + 1
    seed = 7
    for row in range(rows):
        for col in range(cols):
            seed = (seed * 1103515245 + 12345) & 0x7FFFFFFF
            roll = (seed >> 8) % 100
            level = 0
            for i, limit in enumerate(weights or (45, 70, 88, 96)):
                if roll >= limit:
                    level = i + 1
            if level:
                tiles.append((
                    shape.rounded_rectangle(col * cell + gap // 2, row * cell + gap // 2, cell - gap, cell - gap, 4),
                    palette[level - 1],
                ))
    return tiles


SKY_BANDS = SKY
LIGHT_BANDS = gradient((248, 250, 252), (236, 241, 247))
NIGHT_BANDS = gradient((38, 20, 78), (88, 38, 120))
WAVE_BANDS = gradient((22, 18, 64), (92, 40, 130))
GREEN_TILES = contribution_tiles(
    [color.rgb(172, 238, 187), color.rgb(74, 194, 107), color.rgb(45, 164, 78), color.rgb(17, 99, 41)]
)
NIGHT_TILES = contribution_tiles(
    [color.rgb(104, 64, 168), color.rgb(139, 92, 214), color.rgb(214, 96, 172), color.rgb(255, 160, 120)],
    weights=(40, 66, 86, 95),
)
WAVES = (
    (color.rgb(255, 120, 170), 0.0, 58.0, 22.0),
    (color.rgb(120, 200, 255), 1.4, 92.0, 26.0),
    (color.rgb(190, 140, 255), 2.8, 128.0, 30.0),
    (color.rgb(255, 190, 120), 4.2, 166.0, 26.0),
    (color.rgb(120, 240, 200), 5.6, 204.0, 22.0),
)
BACKGROUND_COUNT = 4
background = 0
background_hint_until = 0


def draw_waves(now):
    t = now / 1000
    for pen, offset, y0, amp in WAVES:
        points = []
        widths = []
        for i in range(17):
            x = i * screen.width / 16
            points.append((x, y0 + amp * math.sin(x / 38 + t * 0.9 + offset)))
            widths.append(7 + 3 * math.sin(x / 55 + offset))
        screen.pen = pen
        screen.shape(ribbon(points, widths))


def draw_background(now=0):
    w, h = screen.width, screen.height
    if background == 0:
        fill_bands(SKY_BANDS)
        screen.blit(logo_image, vec2((w - logo_image.width) / 2, h / 2 - 6 - logo_image.height / 2))
    elif background == 1:
        fill_bands(LIGHT_BANDS)
        for tile, pen in GREEN_TILES:
            screen.pen = pen
            screen.shape(tile)
    elif background == 2:
        fill_bands(NIGHT_BANDS)
        for tile, pen in NIGHT_TILES:
            screen.pen = pen
            screen.shape(tile)
    else:
        fill_bands(WAVE_BANDS)
        draw_waves(now)
    if now < background_hint_until:
        for i in range(BACKGROUND_COUNT):
            screen.pen = WHITE if i == background else color.rgb(255, 255, 255, 90)
            screen.shape(shape.circle(w / 2 + (i - (BACKGROUND_COUNT - 1) / 2) * 12, 8, 3 if i == background else 2))


def update_background(now):
    global background, background_hint_until
    if locked:
        return
    step = 0
    if badge.pressed(BUTTON_RIGHT):
        step = 1
    elif badge.pressed(BUTTON_LEFT):
        step = -1
    if step:
        background = (background + step) % BACKGROUND_COUNT
        background_hint_until = now + 1500


debug = False
debug_fps = 0
debug_frames = 0
debug_ms = 0.0
debug_stamp = 0
debug_min_free = 1 << 30
debug_text = ("", "")
debug_font = font.nope


def update_debug(now, frame_ms):
    global debug, debug_fps, debug_frames, debug_ms, debug_stamp, debug_min_free, debug_text
    if not locked and badge.pressed(BUTTON_UP):
        debug = not debug
        debug_min_free = 1 << 30
    if not debug:
        return
    debug_frames += 1
    debug_ms += frame_ms
    free = gc.mem_free()
    debug_min_free = min(debug_min_free, free)
    if now - debug_stamp >= 1000:
        used = gc.mem_alloc()
        total = used + free
        debug_text = (
            "RAM %dK/%dK free %dK" % (used // 1024, total // 1024, free // 1024),
            "min %dK %dfps %.1fms" % (debug_min_free // 1024, debug_frames * 1000 // max(now - debug_stamp, 1), debug_ms / max(debug_frames, 1)),
        )
        debug_frames = 0
        debug_ms = 0.0
        debug_stamp = now
    screen.pen = color.rgb(0, 0, 0, 170)
    screen.rectangle(0, 0, screen.width, 26)
    screen.font = debug_font
    screen.pen = color.rgb(120, 255, 140)
    screen.text(debug_text[0], 3, 2)
    screen.text(debug_text[1], 3, 14)


def update_party(now):
    if locked:
        mona.party = False
    elif badge.pressed(BUTTON_DOWN):
        mona.party = not mona.party
        mona.party_since = now
    if not mona.party:
        if mona.party_lit:
            badge.caselights(0)
            mona.party_lit = False
        return
    mona.party_lit = True
    beat = now // PARTY_BEAT_MS
    fade = 1 - (now % PARTY_BEAT_MS) / PARTY_BEAT_MS
    lights = [0.12, 0.12, 0.12, 0.12]
    lights[beat % 4] = fade
    lights[(beat + 2) % 4] = fade * 0.5
    badge.caselights(*lights)
    r, g, b = PARTY_COLORS[beat % len(PARTY_COLORS)]
    screen.pen = color.rgb(r, g, b, int(70 * fade))
    screen.rectangle(0, 0, screen.width, screen.height)


def update():
    now = badge.ticks
    update_lock(now)
    update_background(now)
    draw_background(now)
    mona.render()
    update_wave(now)
    draw_wave(now)
    update_party(now)
    draw_overlay(now)
    update_debug(now, badge.ticks - now)


def on_exit():
    badge.caselights(0)
    badge.default_clear = previous_clear
    badge.mode(LORES | VSYNC)


run(update)
