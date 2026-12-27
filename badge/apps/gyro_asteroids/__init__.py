"""Motion-controlled asteroid fields for the Universe 2026 badge."""

import math
import os
import random
import sys

APP_DIR = "/system/apps/gyro_asteroids"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

from flight import Motion, World

badge.mode(HIRES | VSYNC)
previous_autorotate = badge.autorotate()
badge.autorotate(False)
screen.font = font.nope

INK = color.rgb(6, 12, 26)
WHITE = color.rgb(220, 237, 248)
CYAN = color.rgb(67, 231, 221)
DIM = color.rgb(76, 110, 140)
ROCK = color.rgb(148, 166, 188)
ORANGE = color.rgb(255, 171, 83)
RED = color.rgb(255, 99, 123)
IMU_PAUSE_MS = 500

world = World(screen.width, screen.height)
motion = Motion()
state = "title"
practice = False
paused = False
imu_loss_ms = 0
stars = [(random.randrange(screen.width), random.randrange(screen.height))
         for _ in range(48)]


def on_exit():
    badge.autorotate(previous_autorotate)


def centre(text, y, pen=WHITE):
    screen.pen = pen
    width, _ = screen.measure_text(text)
    screen.text(text, (screen.width - width) / 2, y)


def outline(points, pen):
    screen.pen = pen
    for i in range(len(points)):
        a = points[i - 1]
        b = points[i]
        screen.line(a[0], a[1], b[0], b[1])


def ship_at(x, y, angle, thrust=0):
    c, s = math.cos(angle), math.sin(angle)
    points = [(x + c * a - s * b, y + s * a + c * b)
              for a, b in ((0, -11), (7, 8), (0, 4), (-7, 8))]
    outline(points, CYAN)
    if thrust > 0.02:
        length = 9 + 12 * thrust + random.random() * 4
        outline([(x - c * 3 - s * 7, y - s * 3 + c * 7),
                 (x - s * length, y + c * length),
                 (x + c * 3 - s * 7, y + s * 3 + c * 7)], ORANGE)


def draw_hud(imu_unavailable):
    screen.pen = WHITE
    screen.text("%06d" % world.score, 8, 5)
    centre("WAVE %02d" % world.wave, 5, CYAN)
    screen.text("LIVES %d" % world.lives, screen.width - 68, 5)
    screen.pen = DIM
    screen.text("THR", 8, screen.height - 16)
    screen.rectangle(33, screen.height - 13, 61, 4)
    screen.pen = ORANGE
    screen.rectangle(33, screen.height - 13, int(world.throttle * 61), 4)
    screen.pen = DIM
    screen.text("NO GYRO" if practice else "GYRO", screen.width - 62, screen.height - 16)
    if imu_unavailable:
        centre("NO IMU DATA", screen.height - 16, RED)
    elif state == "play" and not paused:
        centre("DOWN: pause", screen.height - 16, DIM)


def draw_field(imu_unavailable):
    screen.pen = INK
    screen.rectangle(screen.clip)
    screen.pen = DIM
    for x, y in stars:
        screen.line(x, y, x + 1, y)
    if state in ("play", "over"):
        draw_hud(imu_unavailable)
    for rock in world.rocks:
        c, s = math.cos(rock["angle"]), math.sin(rock["angle"])
        # Draw wrapped copies only when the outline crosses a screen edge.
        xs = [0]
        ys = [0]
        r = rock["radius"]
        if rock["x"] < r:
            xs.append(world.width)
        elif rock["x"] > world.width - r:
            xs.append(-world.width)
        if rock["y"] < r:
            ys.append(world.height)
        elif rock["y"] > world.height - r:
            ys.append(-world.height)
        points = [(c * x - s * y, s * x + c * y)
                  for x, y in rock["outline"]]
        for dx in xs:
            for dy in ys:
                outline([(rock["x"] + dx + x, rock["y"] + dy + y)
                         for x, y in points], ROCK)
    screen.pen = ORANGE
    for shot in world.shots:
        screen.line(shot["x"], shot["y"],
                    shot["x"] - shot["vx"] * 0.018,
                    shot["y"] - shot["vy"] * 0.018)
    for p in world.sparks:
        screen.pen = ORANGE if p[4] > 0.18 else DIM
        screen.line(p[0], p[1], p[0] - p[2] * 0.025, p[1] - p[3] * 0.025)
    if state == "play" and world.lives > 0:
        if world.shield <= 0 or int(world.shield * 8) % 2:
            ship_at(world.x, world.y, world.angle, world.throttle)


def panel():
    screen.pen = INK
    screen.rectangle(16, 29, screen.width - 32, screen.height - 58)
    screen.pen = DIM
    screen.line(24, 30, screen.width - 24, 30)
    screen.line(24, screen.height - 30, screen.width - 24, screen.height - 30)


def start_game():
    global state, paused
    world.reset()
    state = "play"
    paused = False


def draw_calibration(reading, dt):
    global state
    motion.calibrate(reading, dt, badge.pressed(BUTTON_SELECT))
    panel()
    centre("MOTION SETUP", 43, CYAN)
    instructions = {
        "still": ("Hold still in a comfortable pose", "Settling / measuring gyro drift..."),
        "turn": ("Turn CLOCKWISE a quarter turn", "Like a steering wheel, then SELECT"),
        "turn_retry": ("Return to your starting pose", "SELECT to try the turn again"),
        "neutral": ("Return to your comfortable pose", "SELECT sets neutral tilt"),
        "tilt": ("Tip the TOP EDGE AWAY from you", "About 25 degrees, then SELECT"),
        "ready": ("Test steering and tilt now", "SELECT to launch"),
    }
    if motion.stage == "done":
        start_game()
        return
    first, second = instructions[motion.stage]
    centre(first, 80)
    centre(second, 101, ORANGE)
    if motion.stage == "turn":
        centre("Rotation recorded: %.1f s" % motion.turn_active, 137, CYAN)
        centre("GYRO Z: %+d" % int(reading[5] - motion.bias), 157, DIM)
    elif motion.stage == "ready":
        controls = motion.read(reading, dt)
        throttle = 0
        if controls is not None:
            turn, throttle = controls
            world.angle += turn
        ship_at(screen.width / 2, 147, world.angle, throttle)
        centre("THRUST %d%%" % int(throttle * 100), 176, CYAN)
    else:
        ship_at(screen.width / 2, 151, 0)
    if motion.error:
        centre(motion.error, 194, RED)
    screen.pen = INK
    screen.rectangle(0, screen.height - 24, screen.width, 24)
    centre("DOWN: retry / LEFT: title", 219, DIM)
    if badge.pressed(BUTTON_DOWN):
        motion.reset()
    elif badge.pressed(BUTTON_LEFT):
        state = "title"


def update():
    global state, practice, paused, imu_loss_ms
    elapsed_ms = max(badge.ticks_delta, 0)
    dt = min(elapsed_ms, 50) / 1000
    imu_unavailable = False
    controls = None
    if state in ("play", "over") and not practice:
        controls = motion.read(badge.imu(), elapsed_ms / 1000, dt)
        imu_unavailable = controls is None
    imu_loss_ms = imu_loss_ms + elapsed_ms if imu_unavailable else 0
    was_paused = paused
    if state == "play":
        if badge.pressed(BUTTON_DOWN):
            if not paused or not imu_unavailable:
                paused = not paused
        elif paused:
            if badge.pressed(BUTTON_SELECT):
                if not imu_unavailable:
                    paused = False
            elif badge.pressed(BUTTON_LEFT):
                state = "title"
            elif badge.pressed(BUTTON_RIGHT):
                practice = False
                motion.reset()
                state = "calibrate"
        if imu_loss_ms >= IMU_PAUSE_MS:
            paused = True
        if state == "play" and not paused and not was_paused and not imu_unavailable:
            if practice:
                turn = int(bool(badge.held(BUTTON_RIGHT))) - int(bool(badge.held(BUTTON_LEFT)))
                world.angle = (world.angle + turn * 3 * dt) % (2 * math.pi)
                throttle = float(bool(badge.held(BUTTON_UP)))
            else:
                turn, throttle = controls
                world.angle = (world.angle + turn) % (2 * math.pi)
            world.advance(dt, throttle,
                          badge.pressed(BUTTON_SELECT) or badge.held(BUTTON_SELECT))
            if world.lives == 0:
                state = "over"
    draw_field(imu_unavailable)
    if state == "title":
        panel()
        centre("GYRO ASTEROIDS", 49, CYAN)
        centre("Hold left/right tilt to turn", 82)
        centre("Tilt away to thrust", 102)
        centre("Hold SELECT to fire", 122, ORANGE)
        centre("SELECT: motion setup", 157, CYAN)
        centre("RIGHT: practice (NO GYRO)", 181, DIM)
        if badge.pressed(BUTTON_SELECT):
            practice = False
            motion.reset()
            state = "calibrate"
        elif badge.pressed(BUTTON_RIGHT):
            practice = True
            start_game()
    elif state == "calibrate":
        draw_calibration(badge.imu(), dt)
    else:
        if world.wave_wait > 0 and state == "play" and not paused:
            centre("SECTOR CLEAR", 87, CYAN)
        if paused:
            panel()
            centre("PAUSED", 72, CYAN)
            if imu_unavailable:
                centre("Waiting for motion sensor", 103, RED)
            else:
                centre("SELECT / DOWN: resume", 103)
            centre("RIGHT: motion setup", 126)
            centre("LEFT: title", 149)
            centre("BUTTON PRACTICE - NO GYRO" if practice else "MOTION CONTROLS", 179, DIM)
        if state == "over":
            panel()
            centre("SHIP LOST", 64, RED)
            centre("SCORE %06d  /  WAVE %02d" % (world.score, world.wave), 99)
            centre("Select: Fly Again", 137, CYAN)
            centre("Left: Title", 165, DIM)
            centre("Right: Motion Setup", 185, DIM)
            if badge.pressed(BUTTON_SELECT):
                start_game()
            elif badge.pressed(BUTTON_LEFT):
                state = "title"
            elif badge.pressed(BUTTON_RIGHT):
                practice = False
                motion.reset()
                state = "calibrate"


run(update)
