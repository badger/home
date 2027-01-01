APP_DIR = "/system/apps/sixteen_suns"

import os
import sys

os.chdir(APP_DIR)
sys.path.insert(0, APP_DIR)

import gc
import random

from badgeware import State

import foes
import sprites
import terrain

badge.mode(HIRES | VSYNC)
badge.autorotate(False)
badge.rotate_180(True)
screen.antialias = image.OFF

STATE_KEY = "sixteen_suns"

# The physical buttons share logical names with the touch pads, so they are read
# as raw pins. Upside down they run Select, Right, Left from left to right.
LIFT_BUTTONS = ((BUTTON_SELECT, 1), (BUTTON_RIGHT, 2), (BUTTON_LEFT, 3))
FIRE = BUTTON_BACK
PAUSE = BUTTON_MENU
# The Home touch pad, read through badge.pad; the physical Home button still quits.
RESET = BUTTON_HOME

BLACK = color.rgb(0, 0, 0)
WHITE = color.rgb(240, 240, 240)
GREY = color.rgb(110, 116, 130)
CYAN = color.rgb(70, 225, 235)
GREEN = color.rgb(60, 220, 95)
RED = color.rgb(235, 75, 65)
YELLOW = color.rgb(245, 220, 90)
ORANGE = color.rgb(250, 150, 50)
MAGENTA = color.rgb(225, 100, 225)
BLUE = color.rgb(110, 140, 255)

GROUNDS = (
    (212, 194, 78), (64, 170, 84), (196, 84, 66), (72, 128, 216),
    (178, 96, 200), (56, 178, 172), (226, 138, 54), (150, 158, 170),
    (214, 104, 150), (138, 190, 58), (112, 100, 220), (190, 140, 96),
    (90, 200, 140), (228, 92, 92), (120, 186, 232), (236, 226, 200),
)
# At least as many colors as the largest wave, so no two enemies in it match.
FOE_PENS = (GREEN, CYAN, YELLOW, RED, BLUE, ORANGE, WHITE)
# Marks enemies that have taken a hit, so keep it out of FOE_PENS.
DAMAGED = MAGENTA
ROCK_PENS = FOE_PENS + (DAMAGED,)

HUD_Y = terrain.GROUND_Y
HUD_H = 240 - HUD_Y
HUD_FONT = font.ark
BODY_FONT = font.sins
TITLE_FONT = font.futile

TITLE, PLAY, DYING, OVER = range(4)

SHIPS = 5
FIRST_BONUS = 5000
BONUS_EVERY = 10000
LIFT_SPEED = (0, 46, 88, 138)
LIFT_GRIP = (0, 260, 560, 1100)
THRUST = 92
FUEL_SECONDS = 135
REFUEL_RATE = 0.25
LOW_FUEL = 0.3
FIRE_MS = 170
BEAM_MS = 110
HEAT_PER_SHOT = 5.88
HEAT_COOLING = 15
HOT = 70
ASTEROIDS = 6
TUNNEL_POINTS = (1000, 2000, 3000)
ROCK_POINTS = 25
MAX_ROCKS = 12

ship_sprite = sprites.bitmap(sprites.SHIP, GREEN, WHITE)
hot_ship_sprite = sprites.bitmap(sprites.SHIP, GREEN, WHITE, outline=RED)
ship_icon = sprites.bitmap(sprites.SHIP_SMALL, CYAN)
rock_sprites = [[sprites.bitmap(rows, pen, fill=BLACK) for rows in sprites.ROCKS] for pen in ROCK_PENS]
swoopers, trackers, darts, strikers, saucers, cruisers, satellites = (
    [sprites.bitmap(rows, pen, BLACK) for pen in FOE_PENS]
    for rows in (sprites.SWOOPER, sprites.TRACKER, sprites.DART, sprites.STRIKER, sprites.SAUCER,
                 sprites.CRUISER, sprites.SATELLITE)
)
FOE_SPRITES = (swoopers, trackers, darts, strikers, saucers, cruisers, satellites)
damaged_swooper, damaged_tracker, damaged_dart, damaged_striker, damaged_saucer = (
    sprites.bitmap(rows, DAMAGED, BLACK)
    for rows in (sprites.SWOOPER, sprites.TRACKER, sprites.DART, sprites.STRIKER, sprites.SAUCER)
)
# Stalkers and satellites are missing: one turns invisible, the other takes a single hit.
DAMAGED_SPRITES = {
    foes.SWOOPER: damaged_swooper,
    foes.TRACKER: damaged_tracker,
    foes.DART: damaged_dart,
    foes.STRIKER: damaged_striker,
    foes.SAUCER: damaged_saucer,
}
STAR_PENS = (WHITE, GREY, RED, GREEN, BLUE, MAGENTA, YELLOW, CYAN)

saved = {"top": 0}
State.load(STATE_KEY, saved)
if not isinstance(saved.get("top"), int):
    saved["top"] = 0


def ground_pens(level):
    r, g, b = GROUNDS[(level - 1) % len(GROUNDS)]
    return color.rgb(r, g, b), color.rgb(r * 5 // 9, g * 5 // 9, b * 5 // 9)


def centred(text, y, pen, typeface=BODY_FONT):
    screen.font = typeface
    width, _height = screen.measure_text(text)
    x = int((screen.width - width) / 2)
    screen.pen = BLACK
    screen.text(text, x + 1, y + 1)
    screen.pen = pen
    screen.text(text, x, y)


class Ship:
    w = ship_sprite.width
    h = ship_sprite.height

    def __init__(self):
        self.lift = 2
        self.place()

    def place(self):
        self.x = 34.0
        self.y = 76.0
        self.vy = 0.0

    def move(self, dt, dx, dy):
        self.vy = foes.towards(self.vy, dy * LIFT_SPEED[self.lift], LIFT_GRIP[self.lift] * dt)
        self.x = max(12, min(210, self.x + dx * THRUST * dt))
        self.y += self.vy * dt
        if self.y < 3:
            self.y = 3.0
            self.vy = 0.0

    def overlaps(self, x, y, w, h):
        return (x < self.x + self.w - 2 and x + w > self.x + 3
                and y < self.y + self.h - 2 and y + h > self.y + 2)


class Hud:
    def __init__(self):
        self.panel = image(screen.width, HUD_H)
        self.panel.antialias = image.OFF
        self.shown = None

    def draw(self, game):
        state = (game.score, max(saved["top"], game.score), game.reserve(), game.ship.lift, game.level)
        if state != self.shown:
            self.shown = state
            self.paint(*state)
        screen.blit(self.panel, vec2(0, HUD_Y))
        screen.pen = RED if game.fuel < LOW_FUEL else GREEN
        screen.rectangle(35, HUD_Y + 5, int(64 * game.fuel), 6)
        screen.pen = RED if game.heat >= HOT else ORANGE
        screen.rectangle(144, HUD_Y + 5, int(44 * min(1, game.heat / 100)), 6)

    def paint(self, score, top, reserve, lift, level):
        panel = self.panel
        panel.pen = BLACK
        panel.clear()
        panel.font = HUD_FONT
        for x, width in ((34, 66), (143, 46)):
            panel.pen = GREY
            panel.rectangle(x, 4, width, 8)
            panel.pen = BLACK
            panel.rectangle(x + 1, 5, width - 2, 6)
        panel.pen = CYAN
        panel.text("FUEL", 4, 2)
        panel.text("HEAT", 112, 2)
        panel.text("SCORE", 214, 2)
        panel.text("LIFT %d" % lift, 74, 16)
        panel.text("LEVEL %d" % level, 126, 16)
        panel.text("TOP", 214, 16)
        panel.pen = WHITE
        panel.text("%06d" % score, 262, 2)
        panel.text("%06d" % top, 262, 16)
        if reserve > SHIPS - 1:
            panel.blit(ship_icon, vec2(6, 19))
            panel.text("x%d" % reserve, 21, 16)
        else:
            for index in range(reserve):
                panel.blit(ship_icon, vec2(6 + index * 15, 19))


class Game:
    def __init__(self):
        self.phase = TITLE
        self.land = terrain.Terrain(ground_pens(1))
        self.hud = Hud()
        self.stars = [[random.uniform(0, 320), random.randint(2, 180), random.choice((5, 9, 14)),
                       random.choice(STAR_PENS)] for _ in range(38)]
        self.light_shown = 0.0
        self.clock = 0.0
        self.restart()

    def restart(self):
        self.ship = Ship()
        self.score = 0
        self.ships = SHIPS
        self.next_bonus = FIRST_BONUS
        self.level = 1
        self.tunnels_done = 0
        self.paused = False
        self.reset_pending = False
        self.fire_needs_release = False
        self.light = 0.0
        self.message = ""
        self.message_pen = WHITE
        self.message_time = 0.0
        self.new_top = False
        self.foes = []
        self.shots = []
        self.rocks = []
        self.sparks = []
        self.fresh_ship()
        self.land.reset(ground_pens(1))
        self.start_level()

    def fresh_ship(self):
        self.ship.place()
        self.fuel = 1.0
        self.refuelling = None
        self.fuel_tunnels_offered = False
        self.heat = 0.0
        self.shield = 2.5
        self.fire_wait = 0.0
        self.beam = None
        self.beam_time = 0.0

    def reserve(self):
        return max(0, self.ships - 1)

    # Level flow

    def start_level(self):
        self.satellites = random.randint(1, 3) if self.level >= 4 else 0
        self.stray_wait = random.uniform(12, 24)
        self.wave = -1
        self.to_spawn = 0
        self.spawn_wait = 1.5
        self.say("LEVEL %d" % self.level, YELLOW, 1.8)
        gc.collect()

    def next_wave(self):
        self.wave += 1
        self.spawn_wait = 1.6
        self.tint = self.level + self.wave
        if self.wave == ASTEROIDS:
            self.belt_time = 18 + min(self.level, 16) * 2
            self.rock_wait = 1.6
            self.alert("ALERT: ASTEROID BELT")
        else:
            self.to_spawn = foes.COUNTS[self.wave]
            self.alert("ALERT: " + foes.NAMES[self.wave])

    def say(self, text, pen, seconds):
        self.message = text
        self.message_pen = pen
        self.message_time = seconds

    def alert(self, text):
        self.say(text, RED, 1.8)
        self.light = 0.5

    def spawn(self, kind):
        if kind == foes.SATELLITE:
            sprite = random.choice(satellites)
        else:
            sprite = FOE_SPRITES[kind][self.tint % len(FOE_PENS)]
            self.tint += 1
        self.foes.append(foes.Foe(kind, sprite, self.level))

    def wave_foes(self):
        return sum(1 for foe in self.foes if foe.kind != foes.SATELLITE)

    def direct(self, dt):
        """Decide what enters the screen next."""
        self.spawn_wait -= dt
        if self.land.tunnel_near():
            return
        if self.wave < 0:
            if self.spawn_wait > 0:
                return
            if self.satellites:
                self.satellites -= 1
                self.spawn(foes.SATELLITE)
                self.spawn_wait = random.uniform(1.0, 2.0)
            elif not self.foes:
                self.next_wave()
            return

        if self.wave == ASTEROIDS:
            self.belt(dt)
            return

        if self.level >= 4:
            self.stray_wait -= dt
            if self.stray_wait <= 0:
                self.stray_wait = random.uniform(12, 24)
                self.spawn(foes.SATELLITE)

        alive = self.wave_foes()
        if self.to_spawn:
            if self.wave in foes.ARMED and alive:
                self.spawn_wait = 0.7
            elif self.spawn_wait <= 0:
                self.to_spawn -= 1
                self.spawn(self.wave)
                self.spawn_wait = max(0.9, 2.5 - self.level * 0.1)
        elif not alive:
            self.next_wave()

    def belt(self, dt):
        self.belt_time -= dt
        if self.belt_time <= 0:
            for rock in self.rocks:
                self.burst(rock[0] + 6, rock[1] + 6, rock[5], 3)
            self.rocks.clear()
            self.level += 1
            self.land.recolour(ground_pens(self.level))
            self.light = 0.7
            self.start_level()
            return
        self.rock_wait -= dt
        if self.rock_wait <= 0 and len(self.rocks) < MAX_ROCKS:
            level = min(self.level, 16)
            # Rocks speed up with the level, so this keeps about 7 to 9 on screen.
            self.rock_wait = 1 / (1.85 + level * 0.2)
            tint = self.tint % len(ROCK_PENS)
            self.tint += 1
            self.rocks.append([326.0, float(random.randint(4, 158)), -random.randint(70, 120) - level * 6,
                               random.randint(-12, 12), random.choice(rock_sprites[tint]), ROCK_PENS[tint]])

    # Scoring and damage

    def add_score(self, points):
        self.score += points
        while self.score >= self.next_bonus:
            self.next_bonus += BONUS_EVERY
            self.ships += 1
            self.say("BONUS SHIP", GREEN, 1.8)

    def burst(self, x, y, pen, count):
        for _ in range(min(count, 60 - len(self.sparks))):
            self.sparks.append([x, y, random.randint(-90, 90), random.randint(-80, 80),
                                random.uniform(0.25, 0.8), pen])

    def destroy(self, foe):
        self.foes.remove(foe)
        self.burst(foe.x + foe.w / 2, foe.y + foe.h / 2, YELLOW, 10)
        self.burst(foe.x + foe.w / 2, foe.y + foe.h / 2, RED, 6)
        self.add_score(foes.POINTS[foe.kind])

    def crash(self, reason):
        if self.phase != PLAY:
            return
        self.phase = DYING
        self.dying = 1.7
        self.refuelling = None
        self.land.close_tunnels()
        self.light = 1.0
        ship = self.ship
        for pen in (WHITE, YELLOW, RED, GREEN):
            self.burst(ship.x + ship.w / 2, ship.y + ship.h / 2, pen, 9)
        self.say(reason, RED, 1.7)

    def after_crash(self):
        self.ships -= 1
        # Survivors go back in the queue so the wave still has to be finished.
        self.to_spawn += self.wave_foes()
        self.foes.clear()
        self.shots.clear()
        self.rocks.clear()
        if self.ships <= 0:
            self.phase = OVER
            self.over_time = 0.0
            self.message_time = 0.0
            self.new_top = self.score > saved["top"]
            save_top(self.score)
            return
        self.phase = PLAY
        self.spawn_wait = 1.4
        self.fresh_ship()

    # Weapons

    def shoot(self):
        ship = self.ship
        self.heat += HEAT_PER_SHOT
        self.fire_wait = FIRE_MS / 1000
        if self.heat >= 100:
            self.crash("LASER OVERHEATED")
            return
        x = int(ship.x) + ship.w
        y = int(ship.y) + 6
        end = self.land.beam_end(x, y)
        nearest = end
        target = None
        for foe in self.foes:
            front = max(x, foe.x)
            if foe.y - 1 <= y <= foe.y + foe.h and foe.x + foe.w > x and front < nearest:
                target = foe
                nearest = front
        for rock in self.rocks:
            sprite = rock[4]
            front = max(x, rock[0])
            if rock[1] - 1 <= y <= rock[1] + sprite.height and rock[0] + sprite.width > x and front < nearest:
                target = rock
                nearest = front
        self.beam_time = BEAM_MS / 1000
        if target is None:
            self.beam = end
            return
        if isinstance(target, foes.Foe):
            end = min(end, max(x, int(target.x) + 4))
            target.hits -= 1
            if target.hits <= 0:
                self.destroy(target)
            elif target.kind == foes.STALKER:
                target.visible = False
                self.burst(end, y, CYAN, 10)
            else:
                target.sprite = DAMAGED_SPRITES[target.kind]
                self.burst(end, y, DAMAGED, 10)
        else:
            end = min(end, max(x, int(target[0]) + 3))
            self.rocks.remove(target)
            self.burst(end + 4, y, target[5], 6)
            self.add_score(ROCK_POINTS)
        self.beam = end

    # Frame updates

    def play(self, dt):
        pad = badge.pad
        ship = self.ship
        for pin, lift in LIFT_BUTTONS:
            if pin.value() == 0:
                ship.lift = lift
        self.heat = max(0.0, self.heat - HEAT_COOLING * dt)
        self.fire_wait -= dt
        if self.refuelling:
            self.fill_tank(dt)
            return

        ship.move(dt, pad.held(BUTTON_RIGHT) - pad.held(BUTTON_LEFT),
                  pad.held(BUTTON_DOWN) - pad.held(BUTTON_UP))
        self.shield = max(0.0, self.shield - dt)
        if (not self.fire_needs_release and self.fire_wait <= 0
                and (pad.held(FIRE) or pad.pressed(FIRE))):
            self.shoot()
            if self.phase != PLAY:
                return

        bounds = (ship.x + 4, ship.y + 2, ship.x + ship.w - 2, ship.y + ship.h - 2)
        self.collide(bounds)
        if self.phase == PLAY:
            self.refuel(dt, bounds)
            if self.phase == PLAY and not self.refuelling:
                self.direct(dt)

    def fill_tank(self, dt):
        self.fuel = min(1.0, self.fuel + REFUEL_RATE * dt)
        if self.fuel >= 1:
            self.refuelling.fuelled = True
            self.land.close_tunnels(keep=self.refuelling)
            self.refuelling = None

    def refuel(self, dt, bounds):
        self.fuel = max(0.0, self.fuel - dt / FUEL_SECONDS)
        if self.fuel <= 0:
            self.crash("OUT OF FUEL")
            return
        land = self.land
        tunnel = land.progress(*bounds)
        if tunnel:
            if tunnel.fuelled:
                self.fuel_tunnels_offered = False
                self.tunnels_done += 1
                points = TUNNEL_POINTS[tunnel.kind]
                self.light = 0.6
                self.say("REFUELED  +%d" % points, GREEN, 1.8)
                self.add_score(points)
            else:
                self.refuelling = tunnel
                self.ship.vy = 0.0
        if self.fuel < LOW_FUEL and not self.fuel_tunnels_offered and not land.tunnels:
            self.fuel_tunnels_offered = True
            land.add_tunnels(min(self.tunnels_done, 2))
            label = "TUNNEL" if len(land.tunnels) == 1 else "TUNNELS"
            self.alert("LOW FUEL: %s AHEAD" % label)

    def collide(self, bounds):
        ship = self.ship
        # The ground is always deadly; the shield only covers flying objects.
        if self.land.hits(*bounds):
            self.crash("SHIP DESTROYED")
            return
        if self.shield > 0:
            return
        for foe in self.foes:
            if ship.overlaps(foe.x + 2, foe.y + 2, foe.w - 4, foe.h - 4):
                self.crash("SHIP DESTROYED")
                return
        for x, y, _vx, _vy, kind in self.shots:
            half_w, half_h = (7, 7) if kind == foes.PHOTON else (6, 1)
            if ship.overlaps(x - half_w, y - half_h, half_w * 2, half_h * 2):
                self.crash("SHIP DESTROYED")
                return
        for rock in self.rocks:
            sprite = rock[4]
            if ship.overlaps(rock[0] + 2, rock[1] + 2, sprite.width - 4, sprite.height - 4):
                self.crash("SHIP DESTROYED")
                return

    def drift(self, dt):
        """Move everything that keeps going whether or not a ship is flying."""
        for spark in self.sparks:
            spark[0] += spark[2] * dt
            spark[1] += spark[3] * dt
            spark[4] -= dt
        self.sparks = [spark for spark in self.sparks if spark[4] > 0]
        # The world holds still at the pump, so nothing can reach the parked ship.
        if self.refuelling:
            return
        self.land.scroll((62 + min(self.level, 16) * 2.5) * dt)
        for star in self.stars:
            star[0] -= star[2] * dt
            if star[0] < 0:
                star[0] += 320
        bottom = foes.TUNNEL_BOTTOM if self.land.tunnel_near(include_closed=True) else foes.SKY_BOTTOM
        for foe in self.foes:
            foe.update(dt, self.ship, bottom, self.shots)
        for shot in self.shots:
            shot[0] += shot[2] * dt
            shot[1] += shot[3] * dt
        self.shots = [shot for shot in self.shots if shot[0] > -16]
        for rock in self.rocks:
            rock[0] += rock[2] * dt
            rock[1] = max(3, min(bottom + 14 - rock[4].height, rock[1] + rock[3] * dt))
        self.rocks = [rock for rock in self.rocks if rock[0] > -20]

    def update(self):
        dt = min(badge.ticks_delta, 50) / 1000
        pad = badge.pad
        if self.fire_needs_release and not (pad.held(FIRE) or pad.pressed(FIRE)):
            self.fire_needs_release = False
        if self.reset_pending:
            if pad.pressed(RESET):
                save_top(self.score)
                self.restart()
                self.phase = PLAY
            elif pad.pressed(FIRE):
                self.reset_pending = False
                self.paused = False
                self.fire_needs_release = True
        elif self.phase in (PLAY, DYING) and pad.pressed(RESET):
            self.reset_pending = True
        elif self.phase == PLAY and pad.pressed(PAUSE):
            self.paused = not self.paused
        if not self.reset_pending:
            self.clock += dt
        if not (self.paused or self.reset_pending):
            self.light = max(0.0, self.light - dt * 1.3)
            self.message_time -= dt
            # The beam outlives a crash so a kill on the fatal frame is still visible.
            self.beam_time -= dt
            if self.beam_time <= 0:
                self.beam = None
            if self.phase == PLAY:
                self.play(dt)
            elif self.phase == DYING:
                self.dying -= dt
                if self.dying <= 0:
                    self.after_crash()
            elif self.phase == TITLE:
                if pad.pressed(FIRE):
                    self.restart()
                    self.phase = PLAY
            elif self.phase == OVER:
                self.over_time += dt
                if self.over_time > 1 and pad.pressed(FIRE):
                    self.phase = TITLE
            self.drift(dt)
        self.draw()
        if self.light != self.light_shown:
            self.light_shown = self.light
            badge.caselights(self.light)

    # Drawing

    def draw(self):
        for star in self.stars:
            screen.pen = star[3]
            screen.put(int(star[0]), star[1])
        self.land.draw()
        self.draw_sign()
        if self.phase == TITLE:
            self.draw_title()
            return
        for rock in self.rocks:
            screen.blit(rock[4], vec2(int(rock[0]), int(rock[1])))
        for foe in self.foes:
            if foe.visible:
                screen.blit(foe.sprite, vec2(int(foe.x), int(foe.y)))
        self.draw_shots()
        heat_flash = self.phase == PLAY and self.heat >= HOT and int(self.clock * 6) % 2
        if self.phase in (PLAY, DYING):
            self.draw_beam()
        if self.phase == PLAY:
            self.draw_ship(heat_flash)
        for spark in self.sparks:
            screen.pen = spark[5]
            screen.rectangle(int(spark[0]), int(spark[1]), 2, 2)
        self.hud.draw(self)
        if self.reset_pending:
            screen.pen = BLACK
            screen.rectangle(0, 72, screen.width, 52)
            centred("Press reset again to restart", 77, YELLOW)
            centred("the game, press fire to resume", 101, WHITE)
        elif self.paused:
            centred("PAUSED", 84, YELLOW, TITLE_FONT)
        elif self.phase == OVER:
            centred("GAME OVER", 52, RED, TITLE_FONT)
            centred("SCORE %06d" % self.score, 88, WHITE)
            if self.new_top:
                centred("NEW TOP SCORE!", 106, YELLOW)
            if self.over_time > 1:
                centred("PRESS FIRE", 128, CYAN)
        elif self.refuelling:
            centred("REFUELING...", 22, GREEN)
        elif self.message_time > 0:
            centred(self.message, 22, self.message_pen)
        elif heat_flash:
            centred("LASER HOT", 22, ORANGE)

    def draw_sign(self):
        for tunnel in self.land.tunnels:
            x = tunnel.start + tunnel.length / 2 - self.land.camera
            if tunnel.available and -40 < x < screen.width + 40:
                screen.font = HUD_FONT
                screen.pen = BLACK
                width, height = screen.measure_text("FUEL")
                screen.text("FUEL", int(x - width / 2), int(tunnel.sign_y() - height))

    def draw_shots(self):
        for x, y, _vx, _vy, kind in self.shots:
            x = int(x)
            y = int(y)
            if kind == foes.LASER:
                screen.pen = RED
                screen.rectangle(x - 7, y - 1, 14, 2)
            else:
                for index in range(12):
                    screen.pen = STAR_PENS[(index * 3) % 8]
                    screen.rectangle(x + random.randint(-8, 6), y + random.randint(-8, 6), 3, 3)

    def draw_beam(self):
        if self.beam is None:
            return
        ship = self.ship
        x = int(ship.x)
        y = int(ship.y)
        screen.pen = RED if self.heat >= HOT else (YELLOW if self.heat >= 35 else CYAN)
        screen.rectangle(x + ship.w, y + 5, max(1, self.beam - x - ship.w), 2)

    def draw_ship(self, heat_flash):
        ship = self.ship
        x = int(ship.x)
        y = int(ship.y)
        if self.shield > 0 and int(self.shield * 12) % 2:
            return
        screen.blit(hot_ship_sprite if heat_flash else ship_sprite, vec2(x, y))
        screen.pen = ORANGE
        for index in range(3):
            screen.rectangle(x - 4 - index * 4, y + 5 + random.randint(-1, 1), 2, 2)

    def draw_title(self):
        centred("SIXTEEN SUNS", 14, YELLOW, TITLE_FONT)
        x = 24
        for index in (0, 1, 2, 4, 6):
            sprite = FOE_SPRITES[index][index]
            bob = int(6 * abs((self.clock * 0.8 + index * 0.37) % 1 - 0.5))
            screen.blit(sprite, vec2(x, 58 + bob - sprite.height // 2))
            x += 62
        screen.font = BODY_FONT
        for row, (name, use) in enumerate((
            ("D-PAD", "FLY"),
            ("TOP BUTTONS", "LIFT 1  2  3"),
            ("FAR RIGHT PAD", "FIRE"),
            ("1ST SMALL PAD", "PAUSE"),
            ("2ND SMALL PAD", "RESET"),
        )):
            y = 80 + row * 14
            screen.pen = CYAN
            screen.text(name, 70, y)
            screen.pen = WHITE
            screen.text(use, 178, y)
        if int(self.clock * 2) % 2:
            centred("PRESS FIRE TO START", 156, GREEN)
        screen.pen = BLACK
        screen.rectangle(0, HUD_Y, 320, HUD_H)
        centred("TOP %06d" % saved["top"], HUD_Y + 8, WHITE)


def save_top(score):
    if score > saved["top"]:
        saved["top"] = score
        State.save(STATE_KEY, saved)


def on_exit():
    save_top(game.score)
    badge.caselights(0)
    badge.autorotate(True)


badge.default_clear = BLACK
game = Game()


def update():
    game.update()


run(update)
