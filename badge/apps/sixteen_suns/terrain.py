import math
import random

import sprites

GROUND_Y = 210
TOP = 108
SLAB = 4
HEIGHT = GROUND_Y - TOP

COLUMN = 2
PER_TILE = 16
TILE_W = COLUMN * PER_TILE
TILES = 12
COLUMNS = TILES * PER_TILE

TAPER = 44
SIGN_W = 56
CENTRE = 60
TUNNEL_SPACING = 192

# length, guaranteed clear gap, sway of the centre line, sway period
TUNNELS = (
    (640, 46, 3, 400),
    (980, 38, 11, 330),
    (1500, 31, 17, 290),
)

STRUCTURE_INTERVAL = 7
# Solid rectangles: x within the tile, y above the foundation, width, height.
STRUCTURES = (
    # Water tower
    ((8, -32, 16, 3), (4, -29, 24, 6), (8, -23, 16, 3),
     (8, -20, 2, 20), (22, -20, 2, 20), (10, -9, 12, 2)),
    # Observatory
    ((12, -21, 8, 3), (8, -18, 16, 3), (4, -15, 24, 8),
     (4, -7, 8, 7), (20, -7, 8, 7), (20, -25, 2, 7), (22, -25, 4, 2)),
    # Relay mast
    ((14, -33, 4, 33), (6, -28, 20, 2), (8, -26, 16, 3),
     (10, -18, 12, 2), (10, -7, 12, 7)),
    # Panel array
    ((6, -24, 20, 2), (4, -22, 2, 12), (26, -22, 2, 12),
     (14, -22, 4, 12), (6, -17, 8, 2), (18, -17, 8, 2),
     (6, -10, 20, 2), (10, -8, 2, 8), (20, -8, 2, 8)),
)


class Tunnel:
    def __init__(self, start, kind):
        self.start = start
        self.kind = kind
        self.length, self.gap, self.sway, self.period = TUNNELS[kind]
        self.end = start + self.length
        self.available = True
        self.entered = False
        self.fuelled = False

    def centre(self, along):
        middle = self.length / 2
        ease = min(1, along / 130, (self.length - along) / 130)
        return CENTRE + self.sway * ease * math.cos((along - middle) * 2 * math.pi / self.period)

    def in_sign(self, along):
        return abs(along - self.length / 2) <= SIGN_W / 2

    def sign_y(self):
        return TOP + self.centre(self.length / 2) - self.gap / 2


class Terrain:
    def __init__(self, pens):
        self.tiles = [image(TILE_W, HEIGHT) for _ in range(TILES)]
        self.floor = bytearray(COLUMNS)
        self.ceiling = bytearray(COLUMNS)
        self.reset(pens)

    def reset(self, pens):
        self.pens = pens
        self.camera = 0.0
        self.tunnels = ()
        self.structures = [()] * TILES
        self.level = 12
        self.goal = 20
        self.slope = 1
        self.jag = 2
        self.next_tile = 0
        self.fill()

    def fill(self):
        while self.next_tile * TILE_W < self.camera + screen.width + TILE_W:
            self.build(self.next_tile)
            self.next_tile += 1

    def scroll(self, distance):
        self.camera += distance
        self.fill()
        if self.tunnels and self.tunnels[-1].end < self.camera - 40:
            self.tunnels = ()

    def recolour(self, pens):
        self.pens = pens
        for number in range(self.next_tile - TILES, self.next_tile):
            if number >= 0:
                self.paint(number)

    def add_tunnels(self, kind):
        first = Tunnel(self.next_tile * TILE_W + 128, kind)
        if kind == len(TUNNELS) - 1:
            self.tunnels = (first,)
        else:
            self.tunnels = (first, Tunnel(first.end + TUNNEL_SPACING, kind))

    def close_tunnels(self, keep=None):
        for tunnel in self.tunnels:
            if tunnel is not keep:
                tunnel.available = False

    def tunnel_near(self, include_closed=False):
        """Closed tunnels no longer refuel the ship, but they are still solid."""
        for tunnel in self.tunnels:
            if not (tunnel.available or include_closed):
                continue
            if tunnel.start - self.camera < screen.width + 50 and tunnel.end > self.camera:
                return True
        return False

    def ridge(self):
        if abs(self.level - self.goal) <= self.slope:
            self.goal = random.randint(26, 42) if random.random() < 0.12 else random.randint(4, 20)
            self.slope = random.randint(1, 3)
        elif self.level < self.goal:
            self.level += self.slope
        else:
            self.level -= self.slope
        return self.level

    def build(self, number):
        first = number * PER_TILE
        tile_x = first * COLUMN
        for tunnel in self.tunnels:
            if tile_x + TILE_W > tunnel.start - 100 and tile_x < tunnel.end + 40:
                break
        else:
            tunnel = None
        for column in range(first, first + PER_TILE):
            slot = column % COLUMNS
            x = column * COLUMN
            level = self.ridge()
            ceiling = 0
            floor = HEIGHT - level
            if tunnel and tunnel.start - 100 < x < tunnel.end + 40:
                self.goal = 6
                self.slope = 1
                along = x - tunnel.start
                if 0 <= along <= tunnel.length:
                    self.jag = max(0, min(7, self.jag + random.randint(-2, 2)))
                    signed = tunnel.in_sign(along)
                    jag = 0 if signed else self.jag
                    centre = tunnel.centre(tunnel.length / 2 if signed else along)
                    blend = min(1, along / TAPER, (tunnel.length - along) / TAPER)
                    roof = centre - tunnel.gap / 2 - jag
                    bed = min(HEIGHT - 3, centre + tunnel.gap / 2 + (0 if signed else 7 - jag))
                    ceiling = int(SLAB + 2 + (roof - SLAB - 2) * blend)
                    floor = int(floor + (bed - floor) * blend)
            self.floor[slot] = floor
            self.ceiling[slot] = ceiling
        parts = ()
        if tunnel is None and number % STRUCTURE_INTERVAL == 4:
            base = (number % TILES) * PER_TILE
            left, width = 4, 24
            floors = self.floor[base + left // COLUMN:base + (left + width) // COLUMN]
            top = min(floors) - 2
            template = STRUCTURES[(number // STRUCTURE_INTERVAL) % len(STRUCTURES)]
            parts = ((left, top, width, max(floors) - top),) + tuple(
                (x, top + y, w, h) for x, y, w, h in template
            )
        self.structures[number % TILES] = parts
        self.paint(number)

    def paint(self, number):
        tile = self.tiles[number % TILES]
        sprites.erase(tile)
        base = (number % TILES) * PER_TILE
        ground, shade = self.pens
        tile.pen = ground
        for index in range(PER_TILE):
            floor = self.floor[base + index]
            tile.rectangle(index * COLUMN, floor, COLUMN, HEIGHT - floor)
            ceiling = self.ceiling[base + index]
            if ceiling:
                tile.rectangle(index * COLUMN, SLAB, COLUMN, ceiling - SLAB)
        tile.pen = shade
        for index in range(0, PER_TILE, 2):
            floor = self.floor[base + index]
            depth = HEIGHT - floor
            if depth > 9 and not self.ceiling[base + index]:
                for _ in range(depth // 8):
                    tile.put(index * COLUMN + random.randint(0, 3), floor + random.randint(4, depth - 2))
        tile.pen = ground
        for part in self.structures[number % TILES]:
            tile.rectangle(*part)

    def draw(self):
        number = int(self.camera) // TILE_W
        x = -(int(self.camera) % TILE_W)
        while x < screen.width:
            screen.blit(self.tiles[number % TILES], vec2(x, TOP))
            number += 1
            x += TILE_W

    def hits(self, x0, y0, x1, y1):
        if y1 <= TOP:
            return False
        top = y0 - TOP
        bottom = y1 - TOP
        first = int(self.camera + x0) // COLUMN
        last = int(self.camera + x1) // COLUMN
        for column in range(first, last + 1):
            slot = column % COLUMNS
            if bottom > self.floor[slot]:
                return True
            ceiling = self.ceiling[slot]
            if ceiling and top < ceiling and bottom > SLAB:
                return True
        # Match the integer camera offset used to blit the tiles.
        left = int(self.camera) + x0
        right = int(self.camera) + x1
        for number in range(int(left // TILE_W), int(right // TILE_W) + 1):
            tile_x = number * TILE_W
            for x, y, w, h in self.structures[number % TILES]:
                if left < tile_x + x + w and right >= tile_x + x and top < y + h and bottom > y:
                    return True
        return False

    def beam_end(self, x, y):
        if y < TOP:
            return screen.width
        while x < screen.width:
            if self.hits(x, y, x, y + 1):
                return x
            x += COLUMN
        return screen.width

    def progress(self, x0, y0, x1, y1):
        """Return an available tunnel when the ship reaches its pump or clears its exit."""
        left = self.camera + x0
        middle = self.camera + (x0 + x1) / 2
        for tunnel in self.tunnels:
            if not tunnel.available:
                continue
            if left >= tunnel.end:
                tunnel.available = False
                if tunnel.fuelled:
                    return tunnel
                continue
            if tunnel.fuelled:
                continue
            along = middle - tunnel.start
            if along < 0:
                tunnel.entered = False
            elif along < TAPER:
                tunnel.entered = y0 >= TOP + SLAB + 2
            elif tunnel.entered and along >= tunnel.length / 2 and tunnel.in_sign(along):
                roof = tunnel.sign_y()
                if y0 >= roof and y1 <= roof + tunnel.gap:
                    return tunnel
        return None
