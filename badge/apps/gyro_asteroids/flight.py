"""Sensor calibration and frame-rate-independent flight, without graphics."""

import math
import random

TAU = math.pi * 2
STEER_DEAD_ZONE = math.pi / 60
STEER_FULL_ANGLE = math.pi / 4
MAX_TURN_RATE = 3.0
NO_IMU_DATA = "No IMU data - check motion sensor"


def pitch(reading):
    ax, ay, az = reading[:3]
    gravity = math.sqrt(ax * ax + ay * ay + az * az)
    if gravity == 0:
        return None
    return math.asin(max(-1, min(1, az / gravity)))


def median(values):
    ordered = sorted(values)
    return ordered[len(ordered) // 2]


class Motion:
    def __init__(self):
        self.reset()

    def reset(self):
        self.stage = "still"
        self.error = ""
        self.elapsed = 0
        self.samples = []
        self.sample_elapsed = 0
        self.bias = 0
        self.noise = 0
        self.clear_turn()
        self.gain = 0
        self.neutral = 0
        self.span = 0
        self.filtered_pitch = 0
        self.steering_angle = 0

    def clear_turn(self):
        self.turn = 0
        self.turn_motion = 0
        self.turn_active = 0

    def calibrate(self, reading, dt, confirm=False):
        tilt = pitch(reading)
        if tilt is None:
            self.error = NO_IMU_DATA
            return
        if self.error == NO_IMU_DATA:
            self.error = ""
        gz = reading[5]
        if self.stage == "still":
            self.elapsed += dt
            # Let the initial button press settle; ignore isolated motion spikes.
            if self.elapsed >= 0.35:
                self.sample_elapsed += dt
                if self.sample_elapsed >= 0.02:
                    self.samples.append(gz)
                    self.sample_elapsed %= 0.02
            if self.elapsed >= 1.55 and self.samples:
                self.bias = median(self.samples)
                self.noise = median([abs(v - self.bias) for v in self.samples]) * 1.4826
                self.samples = []
                self.stage = "turn"
        elif self.stage == "turn":
            rate = gz - self.bias
            if abs(rate) > max(self.noise * 5, 0.000001):
                self.turn += rate * dt
                self.turn_motion += abs(rate) * dt
                self.turn_active += dt
            if confirm:
                # A known physical quarter turn avoids guessing firmware gyro units.
                if self.turn_active < 0.15 or abs(self.turn) < self.turn_motion * 0.5:
                    self.clear_turn()
                    self.error = "Quarter turn not accepted"
                    self.stage = "turn_retry"
                else:
                    self.gain = (math.pi / 2) / self.turn
                    self.error = ""
                    self.stage = "neutral"
        elif self.stage == "turn_retry" and confirm:
            self.error = ""
            self.stage = "turn"
        elif self.stage == "neutral" and confirm:
            self.neutral = tilt
            self.filtered_pitch = self.neutral
            self.steering_angle = 0
            self.stage = "tilt"
        elif self.stage == "tilt" and confirm:
            self.span = tilt - self.neutral
            if abs(self.span) < 0.15:
                self.error = "Tilt farther away, then SELECT"
            else:
                self.error = ""
                self.stage = "ready"
        elif self.stage == "ready" and confirm:
            self.filtered_pitch = tilt
            self.stage = "done"

    def read(self, reading, sensor_dt, control_dt=None):
        tilt = pitch(reading)
        if tilt is None:
            return None
        if control_dt is None:
            control_dt = sensor_dt
        rate = (reading[5] - self.bias) * self.gain
        if abs(rate) <= min(self.noise * 3 * abs(self.gain), 0.015):
            rate = 0
        self.steering_angle = (self.steering_angle + rate * sensor_dt + math.pi) % TAU - math.pi
        steering = max(0, min(1, (abs(self.steering_angle) - STEER_DEAD_ZONE)
                             / (STEER_FULL_ANGLE - STEER_DEAD_ZONE)))
        turn = steering * MAX_TURN_RATE * control_dt * (-1 if self.steering_angle < 0 else 1)
        self.filtered_pitch += (tilt - self.filtered_pitch) * (1 - math.exp(-sensor_dt / 0.10))
        demand = (self.filtered_pitch - self.neutral) / self.span
        return turn, max(0, min(1, (demand - 0.06) / 0.94))


class World:
    def __init__(self, width, height):
        self.width = width
        self.height = height
        self.reset()

    def reset(self):
        self.score = 0
        self.lives = 3
        self.wave = 1
        self.rocks = []
        self.shots = []
        self.sparks = []
        self.cooldown = 0
        self.wave_wait = 0
        self.respawn()
        self.spawn_wave()

    def respawn(self):
        self.x, self.y = self.width / 2, self.height / 2
        self.vx = self.vy = 0
        self.angle = 0
        self.throttle = 0
        self.shield = 2.5

    def distance_squared(self, x, y, ox, oy):
        dx = (x - ox + self.width / 2) % self.width - self.width / 2
        dy = (y - oy + self.height / 2) % self.height - self.height / 2
        return dx * dx + dy * dy

    def rock(self, x, y, size):
        radius = (8, 15, 25)[size] * random.uniform(0.85, 1.15)
        direction = random.random() * TAU
        speed = random.uniform(18, 45) + (2 - size) * 12 + min(self.wave - 1, 12) * 3
        points = []
        for i in range(9):
            angle = i * TAU / 9
            r = radius * random.uniform(0.72, 1)
            points.append((math.cos(angle) * r, math.sin(angle) * r))
        return {"x": x, "y": y, "vx": math.cos(direction) * speed,
                "vy": math.sin(direction) * speed, "size": size, "radius": radius,
                "angle": direction, "spin": random.uniform(-1.3, 1.3),
                "outline": points}

    def spawn_wave(self):
        for i in range(min(4 + self.wave, 10)):
            # Spawn beyond the ship's safety radius without an unbounded retry loop.
            angle = random.random() * TAU
            distance = min(self.width, self.height) * 0.40
            x = (self.x + math.cos(angle) * distance) % self.width
            y = (self.y + math.sin(angle) * distance) % self.height
            self.rocks.append(self.rock(x, y, i % 3))

    def burst(self, x, y, count):
        for _ in range(min(count, 72 - len(self.sparks))):
            a = random.random() * TAU
            speed = random.uniform(18, 85)
            self.sparks.append([x, y, math.cos(a) * speed, math.sin(a) * speed,
                                random.uniform(0.2, 0.6)])

    def fire(self):
        if len(self.shots) >= 12:
            return
        fx, fy = math.sin(self.angle), -math.cos(self.angle)
        self.shots.append({"x": (self.x + fx * 13) % self.width,
                           "y": (self.y + fy * 13) % self.height,
                           "vx": self.vx + fx * 240, "vy": self.vy + fy * 240,
                           "life": 0.85})
        self.cooldown += 0.16

    def destroy(self, rock):
        self.rocks.remove(rock)
        self.score += (100, 50, 20)[rock["size"]]
        self.burst(rock["x"], rock["y"], 8)
        if rock["size"] > 0:
            for _ in range(2):
                self.rocks.append(self.rock(rock["x"], rock["y"], rock["size"] - 1))

    def advance(self, dt, throttle, firing=False):
        if self.lives <= 0 or dt <= 0:
            return
        # Small physics steps prevent fast bullets skipping small asteroids.
        steps = max(1, math.ceil(dt / 0.008))
        step = dt / steps
        self.throttle = max(0, min(1, throttle))
        for _ in range(steps):
            if self.lives <= 0:
                break
            self.tick(step, firing)

    def tick(self, dt, firing):
        self.shield = max(0, self.shield - dt)
        self.cooldown -= dt
        if firing and self.cooldown <= 0:
            self.fire()
        else:
            self.cooldown = max(0, self.cooldown)
        drag = math.exp(-0.25 * dt)
        self.vx = (self.vx + math.sin(self.angle) * self.throttle * 110 * dt) * drag
        self.vy = (self.vy - math.cos(self.angle) * self.throttle * 110 * dt) * drag
        speed = math.sqrt(self.vx * self.vx + self.vy * self.vy)
        if speed > 145:
            self.vx *= 145 / speed
            self.vy *= 145 / speed
        self.x = (self.x + self.vx * dt) % self.width
        self.y = (self.y + self.vy * dt) % self.height
        for rock in self.rocks:
            rock["x"] = (rock["x"] + rock["vx"] * dt) % self.width
            rock["y"] = (rock["y"] + rock["vy"] * dt) % self.height
            rock["angle"] += rock["spin"] * dt
        for shot in self.shots[:]:
            shot["life"] -= dt
            shot["x"] = (shot["x"] + shot["vx"] * dt) % self.width
            shot["y"] = (shot["y"] + shot["vy"] * dt) % self.height
            if shot["life"] <= 0:
                self.shots.remove(shot)
                continue
            for rock in self.rocks[:]:
                if self.distance_squared(shot["x"], shot["y"], rock["x"], rock["y"]) < rock["radius"] ** 2:
                    self.shots.remove(shot)
                    self.destroy(rock)
                    break
        for p in self.sparks[:]:
            p[0] = (p[0] + p[2] * dt) % self.width
            p[1] = (p[1] + p[3] * dt) % self.height
            p[4] -= dt
            if p[4] <= 0:
                self.sparks.remove(p)
        if self.shield <= 0:
            for rock in self.rocks:
                if self.distance_squared(self.x, self.y, rock["x"], rock["y"]) < (rock["radius"] + 6) ** 2:
                    self.burst(self.x, self.y, 24)
                    self.lives -= 1
                    self.shots = []
                    self.respawn()
                    break
        if not self.rocks:
            self.wave_wait += dt
            if self.wave_wait >= 1.6:
                self.wave += 1
                self.wave_wait = 0
                self.shield = max(self.shield, 1.5)
                self.spawn_wave()
