import math
import random

SWOOPER, TRACKER, DART, STRIKER, SAUCER, STALKER, SATELLITE = range(7)

NAMES = ("SWOOPERS", "TRACKERS", "DARTS", "STRIKERS", "BLADEWINGS", "STALKERS")
COUNTS = (5, 4, 5, 4, 6, 4)
POINTS = (100, 200, 150, 250, 200, 300, 300)
ARMED = (TRACKER, STRIKER, STALKER)

SKY_TOP = 6
SKY_BOTTOM = 156
TUNNEL_BOTTOM = 92
RIGHT = 322

LASER, PHOTON = range(2)


def towards(value, target, step):
    if abs(target - value) <= step:
        return target
    return value + step if value < target else value - step


class Foe:
    def __init__(self, kind, sprite, level):
        self.kind = kind
        self.sprite = sprite
        self.w = sprite.width
        self.h = sprite.height
        self.level = min(level, 16)
        self.age = 0.0
        self.hits = 2 if level >= 2 and kind != SATELLITE else 1
        self.visible = True
        self.returning = False
        self.swing = 0
        self.cooldown = random.uniform(0.7, 1.3)
        self.offset = 0.0
        self.x = float(RIGHT)
        self.y = float(random.randint(SKY_TOP, SKY_BOTTOM - self.h))
        self.vx = 0.0
        if kind == SAUCER:
            self.x = float(-self.w)
            self.vx = 135.0 + self.level * 5

    def update(self, dt, ship, bottom, shots):
        """Armed ships chase the player; the rest hold their own course."""
        self.age += dt
        level = self.level
        kind = self.kind

        if kind == SWOOPER:
            self.vx = -min(260, 62 + level * 5 + self.age * (9 + level))
            self.y += math.sin(self.age * 2.6) * 55 * dt
        elif kind == DART:
            self.vx = -min(310, 85 + level * 5 + self.age * (15 + level))
        elif kind == SATELLITE:
            self.vx = -(120 + level * 5)
        elif kind == SAUCER:
            if not self.returning and self.x > 236:
                self.returning = True
                # Turn towards the open side of the sky to come back at a new height.
                self.swing = 1 if self.y + self.h / 2 < (SKY_TOP + bottom) / 2 else -1
            if self.returning:
                if self.vx >= 0:
                    self.y += 70 * dt * self.swing
                self.vx = max(-(165 + level * 5), self.vx - 430 * dt)
            self.y += math.sin(self.age * 5) * 24 * dt
        else:
            self.cruise(dt, ship, shots)

        self.x += self.vx * dt
        self.y = max(SKY_TOP, min(bottom - self.h, self.y))
        if self.x < -self.w - 4 and self.vx < 0:
            self.x = float(RIGHT)
            if kind in ARMED:
                self.y = ship.y + ship.h / 2 - self.h / 2 + random.randint(-55, 55)

    def cruise(self, dt, ship, shots):
        aim = ship.y + ship.h / 2 - self.h / 2
        kind = self.kind
        level = self.level
        if self.x > 262:
            self.vx = -95
        elif self.x < ship.x + 85:
            self.vx = -150
        else:
            self.vx = -(17 + level)

        if kind == STRIKER:
            pace = 58 + level * 3
            aim += ship.vy * 0.35
        elif kind == STALKER:
            pace = 42 + level * 2
        else:
            pace = 36 + level * 2
        self.offset = towards(self.offset, 0, 34 * dt)
        self.y = towards(self.y, aim + self.offset, pace * dt)

        self.cooldown -= dt
        ahead = self.x > ship.x + ship.w + 24 and self.x < 300
        if self.cooldown > 0 or not ahead:
            return
        middle = self.y + self.h / 2
        lined_up = abs(self.y - aim) < (16 if kind == STRIKER else 34)
        if not lined_up:
            return
        if kind == TRACKER:
            shots.append([self.x - 8, middle - 6, -165 - level * 5, 0, LASER])
            shots.append([self.x - 8, middle + 6, -165 - level * 5, 0, LASER])
            self.cooldown = max(0.8, 1.9 - level * 0.07)
        elif kind == STRIKER:
            shots.append([self.x - 8, middle, -225 - level * 6, 0, LASER])
            self.cooldown = max(0.55, 1.25 - level * 0.045)
        else:
            drift = max(-32, min(32, (ship.y + ship.h / 2 - middle) * 0.5))
            shots.append([self.x - 8, middle, -112 - level * 4, drift, PHOTON])
            self.cooldown = max(1.0, 2.2 - level * 0.07)
        # Sidestep after firing, so a cruiser never just sits in the beam.
        self.offset = random.choice((-1, 1)) * random.randint(18, 44)
