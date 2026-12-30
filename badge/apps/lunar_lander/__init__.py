"""Lunar Lander: tilt the badge to steer, hold SELECT to fire the main thruster."""

import math
import os
import random
import sys

from badgeware import State

APP_DIR = "/system/apps/lunar_lander"
os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

badge.mode(HIRES | VSYNC)
screen.antialias = image.X2

W = 320
H = 240
HUD_H = 26
MAX_FRAME_MS = 60

# Tilt steering. The accelerometer gravity vector gives the badge's roll in the
# screen plane; 16384 counts is about 1 g. Flip TILT_SIGN if steering is mirrored.
IMU_G = 16384.0
TILT_SIGN = 1
TILT_GAIN = 1.0
TILT_SMOOTH_MS = 30
MIN_TILT_G = 0.35
MAX_ANGLE = 90.0
BUTTON_TURN_DPS = 120.0

# Physics, in HIRES pixels and seconds. Speeds are shown halved on the HUD so
# the readout matches the 160x120 design numbers (safe V 15, H 10).
SPEED_DISPLAY = 0.5
SAFE_VY = 30.0
SAFE_VX = 20.0
SAFE_ANGLE = 12.0
BURN_RATE = 10.0
LOW_FUEL = 0.15
LANDER_SPAN = 16

LIVES = 3
BASE_POINTS = 100
FUEL_POINTS = 3

TITLE, PLAY, LANDED, CRASHED, GAME_OVER = range(5)

TITLE_FONT = font.ziplock
BODY_FONT = font.nope
SMALL_FONT = font.sins

BLACK = color.rgb(4, 6, 14)
WHITE = color.rgb(240, 244, 250)
GREY = color.rgb(150, 156, 170)
GROUND = color.rgb(46, 48, 58)
CRATER = color.rgb(32, 34, 42)
OUTLINE = color.rgb(214, 218, 228)
PAD = color.rgb(60, 230, 210)
GREEN = color.rgb(80, 230, 110)
YELLOW = color.rgb(250, 215, 60)
RED = color.rgb(250, 70, 60)
AMBER = color.rgb(255, 160, 40)
HULL = color.rgb(200, 204, 214)
GOLD = color.rgb(225, 175, 60)
WINDOW = color.rgb(90, 180, 255)
PANEL = color.rgb(8, 12, 26, 215)

save = {"highscore": 0}
State.load("lunar_lander", save)
if not isinstance(save.get("highscore"), int) or save["highscore"] < 0:
    save["highscore"] = 0


def clamp(v, lo, hi):
    return lo if v < lo else hi if v > hi else v


def wrap180(a):
    while a > 180:
        a -= 360
    while a < -180:
        a += 360
    return a


def level_params(level):
    if level <= 2:
        return {"g": 9.0 + 0.5 * (level - 1), "fuel": 100.0, "pads": 5 - level,
                "width": 3.2 - 0.2 * (level - 1), "rough": 35 + 15 * (level - 1), "expert": False}
    if level <= 5:
        return {"g": 10.5 + 0.5 * (level - 3), "fuel": 85.0 - 5 * (level - 3), "pads": 2,
                "width": 2.0, "rough": 70 + 10 * (level - 3), "expert": False}
    return {"g": min(15.0, 12.0 + 0.3 * (level - 6)), "fuel": max(55.0, 70.0 - 3 * (level - 6)),
            "pads": 2 if level < 9 else 1, "width": 1.3, "rough": 100, "expert": True}


def pad_multiplier(width):
    ratio = width / LANDER_SPAN
    if ratio >= 4.5:
        return 1
    if ratio >= 3:
        return 2
    if ratio >= 2:
        return 3
    if ratio >= 1.5:
        return 4
    return 5


class Terrain:
    def __init__(self, level, seed):
        random.seed(seed)
        rnd = random
        p = level_params(level)
        self.pads = []
        count = p["pads"]
        slot = W / count
        for i in range(count):
            pad_w = int(LANDER_SPAN * p["width"] * (1 + 0.6 * rnd.random()))
            pad_w = min(pad_w, int(slot) - 24)
            lo = int(i * slot + 12)
            hi = int((i + 1) * slot - 12 - pad_w)
            x0 = rnd.randint(lo, max(lo, hi))
            y = rnd.randint(150, 218)
            kind = None
            if p["expert"]:
                kind = rnd.choice(("valley", "plateau"))
                y = rnd.randint(205, 222) if kind == "valley" else rnd.randint(138, 158)
            self.pads.append([x0, x0 + pad_w, y, pad_multiplier(pad_w), kind])
        if p["expert"]:
            for pad in self.pads:
                pad[3] += 1

        pts = []
        x = 0
        base = rnd.randint(165, 205)
        rough = p["rough"]

        def jag(x, y_hint):
            y = y_hint + rnd.randint(-rough // 2, rough // 2)
            return (x, clamp(y, 112, 234))

        for x0, x1, py, _, kind in self.pads:
            if kind == "valley":
                edge_y = py - rnd.randint(55, 80)
            elif kind == "plateau":
                edge_y = py + rnd.randint(45, 70)
            else:
                edge_y = None
            while x < x0 - 10:
                pts.append(jag(x, base))
                x += rnd.randint(8, 18)
            if edge_y is not None:
                pts.append((max(x, x0 - 8), clamp(edge_y, 112, 234)))
            pts.append((x0, py))
            pts.append((x1, py))
            if edge_y is not None:
                pts.append((x1 + 8, clamp(edge_y + rnd.randint(-10, 10), 112, 234)))
                x = x1 + 18
            else:
                x = x1 + 10
            base = rnd.randint(165, 205)
        while x < W:
            pts.append(jag(x, base))
            x += rnd.randint(8, 18)
        pts.append(jag(W, base))
        self.pts = self.tidy(pts)
        self.poly = shape.custom([vec2(px, py) for px, py in self.pts] + [vec2(W, H), vec2(0, H)])

        self.craters = []
        for _ in range(9):
            cx = rnd.randint(10, W - 10)
            r = rnd.randint(3, 9)
            cy = self.height(cx) + r + rnd.randint(8, 30)
            if cy + r < H:
                self.craters.append((cx, cy, r))

        self.stars = []
        for _ in range(rnd.randint(30, 50)):
            sx = rnd.randint(0, W - 1)
            sy = rnd.randint(HUD_H, 200)
            b = rnd.randint(110, 255)
            tint = rnd.choice(((b, b, b), (b, b, b), (int(b * 0.8), int(b * 0.9), b)))
            self.stars.append((sx, sy, color.rgb(*tint)))
        random.seed(badge.ticks ^ (seed << 8))

    def tidy(self, pts):
        """Keep x strictly increasing within the screen, never dropping pad corners."""
        corners = set()
        for x0, x1, y, _, _ in self.pads:
            corners.add((x0, y))
            corners.add((x1, y))
        out = []
        for x, y in pts:
            x = clamp(x, 0, W)
            while out and x <= out[-1][0]:
                if (x, y) in corners and out[-1] not in corners:
                    out.pop()
                else:
                    break
            if not out or x > out[-1][0]:
                out.append((x, y))
        if out[-1][0] < W:
            out.append((W, out[-1][1]))
        return out

    def height(self, x):
        pts = self.pts
        if x <= pts[0][0]:
            return pts[0][1]
        for i in range(1, len(pts)):
            x1, y1 = pts[i]
            if x <= x1:
                x0, y0 = pts[i - 1]
                if x1 == x0:
                    return min(y0, y1)
                return y0 + (y1 - y0) * (x - x0) / (x1 - x0)
        return pts[-1][1]

    def peak_between(self, xa, xb):
        top = H
        for x, y in self.pts:
            if xa < x < xb and y < top:
                top = y
        return top

    def pad_under(self, xa, xb):
        for pad in self.pads:
            if pad[0] <= xa and xb <= pad[1]:
                return pad
        return None


class Tilt:
    def __init__(self):
        self.zero = 0.0
        self.raw = 0.0
        self.value = 0.0

    def read_raw(self):
        ax, ay = badge.imu()[:2]
        if math.sqrt(ax * ax + ay * ay) >= MIN_TILT_G * IMU_G:
            self.raw = math.degrees(math.atan2(ax, -ay)) * TILT_SIGN
        return self.raw

    def calibrate(self):
        self.zero = self.read_raw()
        self.value = 0.0

    def update(self, dt_ms):
        target = clamp(wrap180(self.read_raw() - self.zero) * TILT_GAIN, -MAX_ANGLE, MAX_ANGLE)
        self.value += (target - self.value) * (1 - math.exp(-dt_ms / TILT_SMOOTH_MS))
        return self.value


class Game:
    def __init__(self):
        self.tilt = Tilt()
        self.state = TITLE
        self.score = 0
        self.level = 1
        self.lives = LIVES
        self.terrain = Terrain(1, random.getrandbits(16))
        self.particles = []
        self.shooting = None
        self.next_shoot = badge.ticks + random.randint(4000, 10000)
        self.paused = False
        self.reason = ""
        self.result = None
        self.event_at = 0
        self.shake_until = 0
        self.new_high = False
        self.reset_ship()

    # ---- flow -----------------------------------------------------------
    def new_game(self):
        self.score = 0
        self.level = 1
        self.lives = LIVES
        self.new_high = False
        self.start_level(new_terrain=True)

    def start_level(self, new_terrain):
        if new_terrain:
            self.seed = random.getrandbits(16)
            self.terrain = Terrain(self.level, self.seed)
        self.tilt.calibrate()
        self.reset_ship()
        self.particles = []
        self.paused = False
        self.need_release = True
        self.state = PLAY

    def reset_ship(self):
        p = level_params(self.level)
        self.g = p["g"]
        self.thrust = max(26.0, 2.4 * self.g)
        self.fuel_max = p["fuel"]
        self.fuel = self.fuel_max
        left = random.getrandbits(1) == 0
        self.x = 34.0 if left else W - 34.0
        self.y = 48.0
        self.vx = (1 if left else -1) * random.randint(14, 30)
        self.vy = 0.0
        self.angle = 0.0
        self.button_angle = 0.0
        self.thrusting = False
        self.need_release = True

    def crash(self, reason, now):
        self.reason = reason
        self.state = CRASHED
        self.event_at = now
        self.shake_until = now + 550
        self.thrusting = False
        self.lives -= 1
        for _ in range(36):
            a = random.random() * 6.283
            s = random.randint(30, 150)
            self.particles.append([self.x, self.y, math.cos(a) * s, math.sin(a) * s - 40,
                                   random.randint(700, 1400), random.choice((HULL, GOLD, AMBER, RED, WHITE)), 3])
        if self.lives <= 0:
            self.finish_run()

    def finish_run(self):
        self.save_high_score()

    def save_high_score(self):
        if self.score > save["highscore"]:
            save["highscore"] = self.score
            self.new_high = True
            try:
                State.save("lunar_lander", save)
            except OSError as e:
                print("lunar_lander: could not save high score", e)

    def land(self, pad, now):
        mult = pad[3]
        fuel_bonus = int(self.fuel * FUEL_POINTS)
        total = (BASE_POINTS + fuel_bonus) * mult
        self.result = (BASE_POINTS, fuel_bonus, mult, total)
        self.score += total
        self.save_high_score()
        self.state = LANDED
        self.event_at = now
        self.angle = 0.0
        self.y = pad[2] - 9
        self.thrusting = False
        self.vx = self.vy = 0.0

    # ---- update ---------------------------------------------------------
    def update(self, now, dt_ms):
        if self.state == PLAY and badge.pressed(BUTTON_MENU):
            self.paused = not self.paused
        if self.state == PLAY and self.paused:
            return
        dt = dt_ms / 1000
        tilt = self.tilt.update(dt_ms)

        if self.state == TITLE:
            if badge.pressed(BUTTON_SELECT):
                self.new_game()
        elif self.state == PLAY:
            self.fly(now, dt, tilt)
        elif self.state == LANDED:
            if now - self.event_at > 900 and badge.pressed(BUTTON_SELECT):
                self.level += 1
                self.start_level(new_terrain=True)
        elif self.state == CRASHED:
            if now - self.event_at > 1300 and badge.pressed(BUTTON_SELECT):
                if self.lives > 0:
                    self.start_level(new_terrain=False)
                else:
                    self.state = GAME_OVER
                    self.event_at = now
            elif self.lives <= 0 and now - self.event_at > 1800:
                self.state = GAME_OVER
                self.event_at = now
        elif self.state == GAME_OVER:
            if now - self.event_at > 600 and badge.pressed(BUTTON_SELECT):
                self.new_game()

        self.update_particles(dt)
        self.update_sky(now, dt)

    def fly(self, now, dt, tilt):
        if badge.held(BUTTON_LEFT):
            self.button_angle -= BUTTON_TURN_DPS * dt
        if badge.held(BUTTON_RIGHT):
            self.button_angle += BUTTON_TURN_DPS * dt
        self.button_angle = clamp(self.button_angle, -2 * MAX_ANGLE, 2 * MAX_ANGLE)
        self.angle = clamp(tilt + self.button_angle, -MAX_ANGLE, MAX_ANGLE)
        self.button_angle = clamp(self.button_angle, -MAX_ANGLE - tilt, MAX_ANGLE - tilt)

        if self.need_release and not badge.held(BUTTON_SELECT):
            self.need_release = False
        self.thrusting = (not self.need_release and badge.held(BUTTON_SELECT) and self.fuel > 0)

        rad = math.radians(self.angle)
        ax, ay = 0.0, self.g
        if self.thrusting:
            ax += self.thrust * math.sin(rad)
            ay -= self.thrust * math.cos(rad)
            self.fuel = max(0.0, self.fuel - BURN_RATE * dt)
            self.emit_exhaust(rad)
        self.vx += ax * dt
        self.vy += ay * dt
        self.x += self.vx * dt
        self.y += self.vy * dt

        if self.x < -12 or self.x > W + 12 or self.y < -40:
            self.crash("Drifted Off-Screen!", now)
            return
        self.check_contact(now, rad)

    def check_contact(self, now, rad):
        c, s = math.cos(rad), math.sin(rad)
        feet = [(self.x + fx * c - fy * s, self.y + fx * s + fy * c) for fx, fy in ((-8, 9), (8, 9))]
        hull = [(self.x + px * c - py * s, self.y + px * s + py * c)
                for px, py in ((-7, -9), (7, -9), (-8, 3), (8, 3))]
        t = self.terrain
        foot_hit = any(fy >= t.height(fx) for fx, fy in feet)
        hull_hit = any(py >= t.height(px) for px, py in hull)
        left, right = sorted(feet, key=lambda foot: foot[0])
        xa, xb = left[0], right[0]
        poke = False
        if xb - xa > 1e-6:
            for px, py in t.pts:
                if xa < px < xb:
                    foot_line_y = left[1] + (right[1] - left[1]) * (px - xa) / (xb - xa)
                    if py < foot_line_y - 1:
                        poke = True
                        break
        if not (foot_hit or hull_hit or poke):
            return
        pad = t.pad_under(xa, xb)
        if pad is None or hull_hit or poke:
            self.crash("Hit Jagged Terrain!", now)
        elif abs(self.angle) > SAFE_ANGLE:
            self.crash("Bad Angle!", now)
        elif self.vy > SAFE_VY:
            self.crash("Too Fast!", now)
        elif abs(self.vx) > SAFE_VX:
            self.crash("Sideways Drift!", now)
        else:
            self.land(pad, now)

    def emit_exhaust(self, rad):
        if len(self.particles) > 70:
            return
        c, s = math.cos(rad), math.sin(rad)
        nx, ny = self.x - 12 * s, self.y + 12 * c
        for _ in range(2):
            spread = (random.random() - 0.5) * 0.6
            sp = random.randint(50, 90)
            dx, dy = -math.sin(rad + spread) * sp, math.cos(rad + spread) * sp
            self.particles.append([nx, ny, self.vx + dx, self.vy + dy, random.randint(200, 420),
                                   random.choice((AMBER, YELLOW, RED)), 2])

    def update_particles(self, dt):
        alive = []
        for p in self.particles:
            p[4] -= dt * 1000
            if p[4] <= 0:
                continue
            p[3] += self.g * dt
            p[0] += p[2] * dt
            p[1] += p[3] * dt
            if p[1] >= self.terrain.height(p[0]):
                p[1] = self.terrain.height(p[0]) - 1
                p[2] *= 0.4
                p[3] *= -0.3
            alive.append(p)
        self.particles = alive

    def update_sky(self, now, dt):
        if self.shooting is None and now >= self.next_shoot:
            x = random.randint(20, W - 60)
            d = random.choice((-1, 1))
            self.shooting = [x, random.randint(HUD_H + 4, 80), d * 230, 120, 0.7]
        if self.shooting:
            s = self.shooting
            s[0] += s[2] * dt
            s[1] += s[3] * dt
            s[4] -= dt
            if s[4] <= 0:
                self.shooting = None
                self.next_shoot = now + random.randint(4000, 10000)

    # ---- feedback -------------------------------------------------------
    def feedback(self, now):
        """Return (glow colour, alpha 0..1) and set the case LEDs."""
        glow, level, leds = None, 0.0, 0.0
        if self.state == PLAY and not self.paused:
            low = self.fuel <= self.fuel_max * LOW_FUEL
            if low and (now // 250) % 2 == 0:
                glow, level, leds = RED, 0.8, 1.0
            elif self.thrusting:
                f = 0.55 + 0.35 * random.random()
                glow, level, leds = AMBER, f, f
        elif self.state == CRASHED and now - self.event_at < 1400:
            on = (now // 90) % 2 == 0
            glow, level, leds = RED, 1.0 if on else 0.3, 1.0 if on else 0.0
        elif self.state == LANDED:
            pulse = 0.5 + 0.5 * math.sin((now - self.event_at) / 260)
            glow, level, leds = GREEN, 0.25 + 0.6 * pulse, pulse
        badge.caselights(leds)
        return glow, level

    # ---- drawing --------------------------------------------------------
    def draw(self, now):
        ox = oy = 0
        if now < self.shake_until:
            mag = 4 * (self.shake_until - now) / 550
            ox = int((random.random() - 0.5) * 2 * mag)
            oy = int((random.random() - 0.5) * 2 * mag)

        screen.pen = BLACK
        screen.clear()
        self.draw_sky(ox, oy)
        self.draw_terrain(now, ox, oy)
        if self.state in (PLAY, LANDED) or (self.state == TITLE):
            self.draw_lander(ox, oy, now)
        self.draw_particles(ox, oy)

        glow, level = self.feedback(now)
        if glow is not None:
            self.draw_glow(glow, level)

        if self.state == TITLE:
            self.draw_title(now)
        else:
            self.draw_hud(now)
            if self.state == PLAY and self.paused:
                self.draw_paused()
            elif self.state == LANDED and now - self.event_at > 500:
                self.draw_landed()
            elif self.state == CRASHED and now - self.event_at > 900:
                self.draw_crashed()
            elif self.state == GAME_OVER:
                self.draw_game_over()

    def draw_sky(self, ox, oy):
        for sx, sy, c in self.terrain.stars:
            screen.pen = c
            screen.put(sx + ox, sy + oy)
        s = self.shooting
        if s:
            for i in range(4):
                fade = int(255 * (1 - i / 4) * min(1, s[4] / 0.3))
                screen.pen = color.rgb(255, 255, 255, max(0, fade))
                k = i * 0.012
                screen.shape(shape.circle(s[0] - s[2] * k + ox, s[1] - s[3] * k + oy, 1.2 - i * 0.2))

    def draw_terrain(self, now, ox, oy):
        t = self.terrain
        screen.pen = GROUND
        t.poly.transform = mat3().translate(ox, oy)
        screen.shape(t.poly)
        screen.pen = CRATER
        for cx, cy, r in t.craters:
            screen.shape(shape.circle(cx + ox, cy + oy, r))
        screen.pen = OUTLINE
        pts = t.pts
        for i in range(1, len(pts)):
            x0, y0 = pts[i - 1]
            x1, y1 = pts[i]
            screen.shape(shape.line(x0 + ox, y0 + oy, x1 + ox, y1 + oy, 1.5))
        blink = (now // 400) % 2 == 0
        screen.font = SMALL_FONT
        for x0, x1, y, mult, _ in t.pads:
            screen.pen = PAD
            screen.shape(shape.line(x0 + ox, y + oy, x1 + ox, y + oy, 3))
            for bx in (x0, x1):
                screen.pen = GREY
                screen.shape(shape.line(bx + ox, y - 7 + oy, bx + ox, y + oy, 1))
                screen.pen = RED if blink else color.rgb(110, 30, 30)
                screen.shape(shape.circle(bx + ox, y - 8 + oy, 1.6))
            label = "%dx" % mult
            tw, _ = screen.measure_text(label)
            screen.pen = PAD
            screen.text(label, (x0 + x1 - tw) / 2 + ox, y + 4 + oy)

    def draw_lander(self, ox, oy, now):
        if self.state == TITLE:
            x, y, ang = W / 2, 92 + 4 * math.sin(now / 500), 8 * math.sin(now / 900)
            thrust = True
        else:
            x, y, ang, thrust = self.x, self.y, self.angle, self.thrusting
        x += ox
        y += oy
        rad = math.radians(ang)
        c, s = math.cos(rad), math.sin(rad)

        def p(px, py):
            return vec2(x + px * c - py * s, y + px * s + py * c)

        if thrust:
            flick = 9 + random.random() * 7
            screen.pen = AMBER
            screen.shape(shape.custom([p(-4, 5), p(4, 5), p(0, 5 + flick)]))
            screen.pen = YELLOW
            screen.shape(shape.custom([p(-2, 5), p(2, 5), p(0, 5 + flick * 0.55)]))
        screen.pen = GREY
        for side in (-1, 1):
            screen.shape(shape.line(p(side * 5, 2).x, p(side * 5, 2).y, p(side * 8, 9).x, p(side * 8, 9).y, 1.2))
            screen.shape(shape.line(p(side * 10, 9).x, p(side * 10, 9).y, p(side * 6, 9).x, p(side * 6, 9).y, 1.2))
        screen.pen = GOLD
        screen.shape(shape.custom([p(-7, -1), p(7, -1), p(6, 4), p(-6, 4)]))
        screen.pen = HULL
        screen.shape(shape.custom([p(-4, -10), p(4, -10), p(7, -5), p(5, -1), p(-5, -1), p(-7, -5)]))
        screen.pen = WINDOW
        screen.shape(shape.circle(p(0, -5), 2))
        screen.pen = GREY
        screen.shape(shape.custom([p(-3, 4), p(3, 4), p(2, 6), p(-2, 6)]))

    def draw_particles(self, ox, oy):
        for px, py, _, _, life, c, size in self.particles:
            screen.pen = c
            if life < 200:
                screen.alpha = int(255 * life / 200)
            screen.rectangle(int(px + ox), int(py + oy), size, size)
            screen.alpha = 255

    def draw_glow(self, c, level):
        a = int(200 * clamp(level, 0, 1))
        r, g, b = c.r, c.g, c.b
        for i, alpha in ((0, a), (3, a // 2), (6, a // 4)):
            screen.pen = color.rgb(r, g, b, alpha)
            screen.rectangle(i, i, W - 2 * i, 3)
            screen.rectangle(i, H - 3 - i, W - 2 * i, 3)
            screen.rectangle(i, i + 3, 3, H - 6 - 2 * i)
            screen.rectangle(W - 3 - i, i + 3, 3, H - 6 - 2 * i)

    def draw_hud(self, now):
        screen.pen = color.rgb(0, 0, 0, 150)
        screen.rectangle(0, 0, W, HUD_H - 4)
        screen.font = SMALL_FONT
        frac = self.fuel / self.fuel_max if self.fuel_max else 0
        bar = GREEN if frac > 0.5 else YELLOW if frac > LOW_FUEL else RED
        screen.pen = GREY
        screen.text("FUEL", 6, 3)
        screen.pen = color.rgb(40, 44, 56)
        screen.rectangle(36, 5, 64, 7)
        screen.pen = bar
        screen.rectangle(36, 5, int(64 * frac), 7)
        screen.pen = WHITE
        screen.text("SCORE %05d" % self.score, 6, 12)

        mid = "LV %d" % self.level
        tw, _ = screen.measure_text(mid)
        screen.pen = GREY
        screen.text(mid, (W - tw) / 2, 3)
        for i in range(max(0, self.lives)):
            lx = W / 2 - (self.lives - 1) * 6 + i * 12
            screen.pen = HULL
            screen.shape(shape.custom([vec2(lx - 3, 14), vec2(lx + 3, 14), vec2(lx + 4, 18), vec2(lx - 4, 18)]))
            screen.shape(shape.line(lx - 4, 18, lx - 5, 21, 1))
            screen.shape(shape.line(lx + 4, 18, lx + 5, 21, 1))

        vy, vx = self.vy * SPEED_DISPLAY, self.vx * SPEED_DISPLAY
        for label, val, ok, row in (("V-SPD", vy, self.vy <= SAFE_VY, 3),
                                     ("H-SPD", vx, abs(self.vx) <= SAFE_VX, 12)):
            txt = "%s %+3d" % (label, int(round(val)))
            tw, _ = screen.measure_text(txt)
            screen.pen = GREEN if ok else RED
            screen.text(txt, W - 6 - tw, row)
        txt = "ANG %+3d" % int(round(self.angle))
        screen.pen = GREEN if abs(self.angle) <= SAFE_ANGLE else RED
        screen.text(txt, W - 128, 3)

    def panel(self, y, h):
        screen.pen = PANEL
        screen.shape(shape.rounded_rectangle(36, y, W - 72, h, 6))
        screen.pen = color.rgb(90, 100, 130)
        screen.shape(shape.rounded_rectangle(36, y, W - 72, h, 6).stroke(1))

    def centred(self, text, y, typeface, pen):
        screen.font = typeface
        screen.pen = pen
        tw, _ = screen.measure_text(text)
        screen.text(text, (W - tw) / 2, y)

    def draw_title(self, now):
        self.centred("LUNAR LANDER", 34, TITLE_FONT, WHITE)
        self.centred("HIGH SCORE %05d" % save["highscore"], 66, BODY_FONT, YELLOW)
        self.panel(124, 64)
        self.centred("Hold badge comfortably and press", 132, BODY_FONT, WHITE)
        self.centred("SELECT to calibrate & launch", 148, BODY_FONT, PAD if (now // 500) % 2 == 0 else WHITE)
        self.centred("Tilt or L/R steer - hold SELECT thrust", 168, SMALL_FONT, GREY)

    def draw_paused(self):
        self.panel(86, 64)
        self.centred("PAUSED", 94, TITLE_FONT, WHITE)
        self.centred("MENU resume  -  HOME exit", 126, SMALL_FONT, GREY)

    def draw_landed(self):
        base, fuel, mult, total = self.result
        self.panel(58, 124)
        self.centred("TOUCHDOWN!", 64, TITLE_FONT, GREEN)
        rows = (("Landing", "%d" % base), ("Fuel bonus", "+%d" % fuel),
                ("Pad multiplier", "x%d" % mult), ("Level score", "%d" % total))
        screen.font = BODY_FONT
        for i, (k, v) in enumerate(rows):
            y = 94 + i * 15
            screen.pen = GREY if i < 3 else WHITE
            screen.text(k, 60, y)
            tw, _ = screen.measure_text(v)
            screen.text(v, W - 60 - tw, y)
        self.centred("SELECT: next level", 160, SMALL_FONT, PAD)

    def draw_crashed(self):
        self.panel(76, 84)
        self.centred("CRASHED", 82, TITLE_FONT, RED)
        self.centred(self.reason, 112, BODY_FONT, WHITE)
        if self.lives > 0:
            self.centred("Lives left: %d   SELECT to retry" % self.lives, 136, SMALL_FONT, PAD)
        else:
            self.centred("Out of landers...", 136, SMALL_FONT, GREY)

    def draw_game_over(self):
        self.panel(56, 128)
        self.centred("GAME OVER", 62, TITLE_FONT, RED)
        self.centred(self.reason, 92, BODY_FONT, WHITE)
        self.centred("Final score %05d" % self.score, 112, BODY_FONT, YELLOW)
        if self.new_high:
            self.centred("NEW HIGH SCORE!", 132, BODY_FONT, GREEN)
        else:
            self.centred("High score %05d" % save["highscore"], 132, BODY_FONT, GREY)
        self.centred("SELECT to play again", 162, SMALL_FONT, PAD)


game = Game()


def update():
    now = badge.ticks
    dt_ms = min(badge.ticks_delta, MAX_FRAME_MS)
    game.update(now, dt_ms)
    game.draw(now)


def on_exit():
    badge.caselights(0)


run(update)
