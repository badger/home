import os
import sys
import random

APP_DIR = "/system/apps/block_stack"
try:
    os.chdir(APP_DIR)
    sys.path.insert(0, APP_DIR)
except OSError:
    pass  # simulator runs the app under a different folder name

from badgeware import State

try:
    import secrets
except ImportError:
    secrets = None  # simulator has no secrets.py

# Badge mode details. Fill these in to test in the simulator (leave blank when
# submitting); on the badge, secrets.py (CONTACT_NAME, CONTACT_TITLE,
# CONTACT_COMPANY, CONTACT_LINKEDIN, GITHUB_USERNAME) takes over.
CONTACT_NAME = ""
CONTACT_TITLE = ""
CONTACT_COMPANY = ""
CONTACT_LINKEDIN = ""
GITHUB_USERNAME = ""

W = 10
H = 20
CELL = 5
BX = 36
BY = 10

SHAPES = [
    [(0, 1), (1, 1), (2, 1), (3, 1)],
    [(0, 0), (1, 0), (0, 1), (1, 1)],
    [(1, 0), (0, 1), (1, 1), (2, 1)],
    [(1, 0), (2, 0), (0, 1), (1, 1)],
    [(0, 0), (1, 0), (1, 1), (2, 1)],
    [(0, 0), (0, 1), (1, 1), (2, 1)],
    [(2, 0), (0, 1), (1, 1), (2, 1)],
]
SIZES = [4, 2, 3, 3, 3, 3, 3]
COLORS = [
    color.rgb(56, 211, 245),
    color.rgb(255, 214, 10),
    color.rgb(188, 110, 255),
    color.rgb(95, 237, 131),
    color.rgb(255, 99, 132),
    color.rgb(88, 130, 255),
    color.rgb(255, 160, 60),
]
BG = color.rgb(13, 17, 23)
SHADE = color.rgb(0, 0, 0, 150)
WELL = color.rgb(22, 27, 34)
GRID = color.rgb(33, 40, 50)
COLUMN = color.rgb(26, 32, 40)
WHITE = color.rgb(240, 245, 250)
DIM = color.rgb(140, 150, 165)

DAS = 170
ARR = 50
LINE_POINTS = [0, 100, 300, 500, 800]

big = font.ziplock
small = font.nope

score = {"best": 0}
State.load("block_stack", score)
if not isinstance(score.get("best"), int):
    score["best"] = 0


PIN_SQUARE = "GPIO10"
PIN_RIGHT_PILL = "GPIO22"


def flipped():
    try:
        return bool(badge.upside_down())
    except Exception:
        return False


def read_inputs():
    # Directions and Circle use the firmware's orientation-aware logical
    # actions. Only GPIO10 (Enter) and GPIO22 (right pill) are read as raw
    # pins, since the logical actions can't tell them from their neighbors.
    pins = " ".join(str(p) for p in badge.pressed())
    square = PIN_SQUARE in pins
    # The enter key and the diamond touch pad share GPIO10: upright it rotates
    # clockwise, upside down counter-clockwise.
    key = square or bool(badge.pressed(BUTTON_SELECT))
    back = bool(badge.pressed(BUTTON_BACK))
    turn = flipped()
    usr = PIN_RIGHT_PILL in pins
    other = not usr and bool(badge.pressed(BUTTON_MENU))
    return {
        "rotate": back or (key and not turn),
        "ccw": key and turn,
        "drop": bool(badge.pressed(BUTTON_UP)),
        "start": key or back,
        "soft": bool(badge.held(BUTTON_DOWN)) and not square,
        # GPIO22 is the physical left pill, and the pills trade places when
        # the badge is upside down. Pause stays on the pill on the right.
        "pause": usr if turn else other,
        "select": other if turn else usr,
        "pill": usr or other,
    }


def rotate(cells, n, ccw=False):
    if ccw:
        return [(y, n - 1 - x) for x, y in cells]
    return [(n - 1 - y, x) for x, y in cells]


show_next = [True]


class Game:
    TITLE = 0
    PLAY = 1
    PAUSE = 2
    OVER = 3

    def __init__(self):
        self.mode = Game.TITLE
        self.bag = []
        self.bot = False
        self.bx = BX
        self.serial = 0

    def next_kind(self):
        if not self.bag:
            self.bag = list(range(7))
            for i in range(6, 0, -1):
                j = random.randint(0, i)
                self.bag[i], self.bag[j] = self.bag[j], self.bag[i]
        return self.bag.pop()

    def start(self, bot=False):
        # Badge mode plays itself, with the well on the left of the screen.
        self.bot = bot
        self.bx = 8 if bot else BX
        self.grid = [[-1] * W for _ in range(H)]
        self.score = 0
        self.lines = 0
        self.level = 1
        self.fall = 0
        self.hold_dir = 0
        self.hold_time = 0
        self.next = self.next_kind()
        self.spawn()
        self.mode = Game.PLAY

    def spawn(self):
        self.kind = self.next
        self.next = self.next_kind()
        self.cells = list(SHAPES[self.kind])
        self.n = SIZES[self.kind]
        self.px = (W - self.n) // 2
        self.py = 0
        self.fall = 0
        self.serial += 1
        if self.collides(self.cells, self.px, self.py):
            self.finish()

    def collides(self, cells, px, py):
        for x, y in cells:
            gx = px + x
            gy = py + y
            if gx < 0 or gx >= W or gy >= H:
                return True
            if gy >= 0 and self.grid[gy][gx] >= 0:
                return True
        return False

    def try_move(self, dx, dy):
        if not self.collides(self.cells, self.px + dx, self.py + dy):
            self.px += dx
            self.py += dy
            return True
        return False

    def try_rotate(self, ccw=False):
        if self.kind == 1:
            return
        cells = rotate(self.cells, self.n, ccw)
        for kick in (0, -1, 1, -2, 2):
            if not self.collides(cells, self.px + kick, self.py):
                self.cells = cells
                self.px += kick
                return

    def lock(self):
        for x, y in self.cells:
            gy = self.py + y
            if gy >= 0:
                self.grid[gy][self.px + x] = self.kind
        cleared = 0
        y = H - 1
        while y >= 0:
            if all(c >= 0 for c in self.grid[y]):
                del self.grid[y]
                self.grid.insert(0, [-1] * W)
                cleared += 1
            else:
                y -= 1
        if cleared:
            self.lines += cleared
            self.score += LINE_POINTS[cleared] * self.level
            self.level = 1 + self.lines // 10
        if self.mode == Game.PLAY:
            self.spawn()

    def drop_distance(self):
        d = 0
        while not self.collides(self.cells, self.px, self.py + d + 1):
            d += 1
        return d

    def finish(self):
        self.mode = Game.OVER
        if not self.bot and self.score > score["best"]:
            score["best"] = self.score
            State.save("block_stack", score)

    def interval(self):
        level = min(self.level, 4) if self.bot else self.level
        return max(60, 700 - (level - 1) * 60)

    def update(self, dt, inp):
        direction = 0
        if badge.held(BUTTON_LEFT):
            direction -= 1
        if badge.held(BUTTON_RIGHT):
            direction += 1
        if direction != self.hold_dir:
            self.hold_dir = direction
            self.hold_time = 0
            if direction:
                self.try_move(direction, 0)
        elif direction:
            self.hold_time += dt
            while self.hold_time >= DAS:
                self.hold_time -= ARR
                self.try_move(direction, 0)

        if inp["rotate"]:
            self.try_rotate()
        elif inp["ccw"]:
            self.try_rotate(True)

        if inp["drop"]:
            d = self.drop_distance()
            self.py += d
            self.score += 2 * d
            self.lock()
            return

        self.gravity(dt, inp["soft"])

    def gravity(self, dt, soft):
        step = max(30, self.interval() // 10) if soft else self.interval()
        if soft:
            # Don't cash in gravity time banked before the press as a jump.
            self.fall = min(self.fall, step - 1)
        self.fall += dt
        while self.fall >= step:
            self.fall -= step
            if self.try_move(0, 1):
                if soft:
                    self.score += 1
            else:
                self.lock()
                return

    def cell(self, x, y, kind, size=CELL):
        screen.pen = COLORS[kind]
        screen.rectangle(rect(x, y, size - 1, size - 1))
        screen.pen = WHITE
        screen.rectangle(rect(x, y, size - 1, 1))

    def draw(self):
        screen.pen = BG
        screen.rectangle(screen.clip)
        screen.pen = WELL
        screen.rectangle(rect(self.bx, BY, W * CELL, H * CELL))
        screen.pen = DIM
        bw, bh = W * CELL, H * CELL
        screen.rectangle(rect(self.bx - 2, BY - 2, bw + 4, 1))
        screen.rectangle(rect(self.bx - 2, BY + bh + 1, bw + 4, 1))
        screen.rectangle(rect(self.bx - 2, BY - 2, 1, bh + 4))
        screen.rectangle(rect(self.bx + bw + 1, BY - 2, 1, bh + 4))
        screen.pen = COLUMN
        for x in range(1, W):
            screen.rectangle(rect(self.bx + x * CELL - 1, BY, 1, H * CELL))

        if self.mode == Game.TITLE:
            return

        for y in range(H):
            for x in range(W):
                k = self.grid[y][x]
                if k >= 0:
                    self.cell(self.bx + x * CELL, BY + y * CELL, k)

        if self.mode != Game.OVER:
            d = self.drop_distance()
            screen.pen = GRID
            for x, y in self.cells:
                gy = self.py + y + d
                if gy >= 0:
                    screen.rectangle(rect(self.bx + (self.px + x) * CELL,
                                          BY + gy * CELL, CELL - 1, CELL - 1))
            for x, y in self.cells:
                gy = self.py + y
                if gy >= 0:
                    self.cell(self.bx + (self.px + x) * CELL, BY + gy * CELL,
                              self.kind)

        if self.bot:
            return

        screen.font = small
        px = self.bx + W * CELL + 10
        dy = BY - 9
        screen.pen = DIM
        if show_next[0]:
            screen.text("NEXT", px, 6 + dy)
            for x, y in SHAPES[self.next]:
                self.cell(px + x * 5, 22 + dy + y * 5, self.next, 5)
        screen.pen = DIM
        screen.text("SCORE", px, 44 + dy)
        screen.pen = WHITE
        screen.text(str(self.score), px, 54 + dy)
        screen.pen = DIM
        screen.text("LINES", px, 66 + dy)
        screen.pen = WHITE
        screen.text(str(self.lines), px, 76 + dy)
        screen.pen = DIM
        screen.text("LEVEL", px, 88 + dy)
        screen.pen = WHITE
        screen.text(str(self.level), px, 98 + dy)


game = Game()


def centered(text, y, cx=None):
    w, _ = screen.measure_text(text)
    screen.text(text, (cx if cx else screen.width // 2) - w // 2, y)


FIT_FONTS = ("nope", "sins", "ark", "winds", "kobold", "match", "yolk",
             "torch", "loser", "teatime")
fit_cache = {}
ICON = 7


def label_width(tokens):
    # Tokens starting with "@" are drawn arrows; the rest are text.
    total = 0
    for i, t in enumerate(tokens):
        total += ICON if t[0] == "@" else screen.measure_text(t)[0]
        if i:
            total += screen.measure_text("/")[0]
    return total + screen.measure_text(":")[0]


def arrow(kind, x, y):
    for i in range(4):
        if kind == "U":
            screen.rectangle(rect(x + 3 - i, y + i, 2 * i + 1, 1))
        elif kind == "D":
            screen.rectangle(rect(x + i, y + i, 7 - 2 * i, 1))
        elif kind == "L":
            screen.rectangle(rect(x + i, y + 3 - i, 1, 2 * i + 1))
        else:
            screen.rectangle(rect(x + 6 - i, y + 3 - i, 1, 2 * i + 1))


def fit_table(rows, avail=136, gap=6):
    # Pick the largest built-in font whose colon-aligned table fits.
    key = tuple(rows)
    if key in fit_cache:
        return fit_cache[key]
    choice = None
    for name in FIT_FONTS:
        f = getattr(font, name, None)
        if f is None:
            continue
        screen.font = f
        lw = max(label_width(l) for l, _ in rows)
        aw = max(screen.measure_text(a)[0] for _, a in rows)
        choice = (f, lw, aw)
        if lw + gap + aw <= avail:
            break
    f, lw, aw = choice
    colon_x = (screen.width - (lw + gap + aw)) // 2 + lw
    fit_cache[key] = (f, colon_x, gap)
    return fit_cache[key]


def keyed(tokens, action, y, colon_x, gap):
    # Right-align the label against the colon so the colons line up.
    x = colon_x - label_width(tokens)
    screen.pen = DIM
    for i, t in enumerate(tokens):
        if i:
            screen.text("/", x, y + 2)
            x += screen.measure_text("/")[0]
        if t[0] == "@":
            arrow(t[1], x, y + (5 if len(tokens) > 1 else 7 if t[1] == "D" else 6))
            x += ICON
        else:
            screen.text(t, x, y)
            x += screen.measure_text(t)[0]
    screen.text(":", x, y)
    screen.pen = WHITE
    screen.text(action, colon_x + gap, y)


def overlay(lines, top):
    screen.font = big
    widest = max(screen.measure_text(lines[0])[0], 80)
    screen.font = small
    for text in lines[1:]:
        widest = max(widest, screen.measure_text(text)[0])
    height = 20 + 12 * (len(lines) - 1) + 12
    left = (screen.width - widest) // 2 - 6
    screen.pen = BG
    screen.rectangle(rect(left, top - 4, widest + 12, height))
    screen.pen = GRID
    screen.rectangle(rect(left, top - 4, widest + 12, 1))
    screen.rectangle(rect(left, top - 4 + height - 1, widest + 12, 1))
    screen.pen = WHITE
    screen.font = big
    centered(lines[0], top)
    screen.font = small
    for i, text in enumerate(lines[1:]):
        centered(text, top + 20 + 12 * i)


ACT_MS = 190
RESTART_MS = 3000
EMPTY_ROW = [-1] * W
bot = {"serial": -1, "rot": 0, "px": 0, "acc": 0, "wait": 0, "style": 0}
info = {"lines": None, "qr": False, "qr_img": None, "qr_url": None}


def evaluate(cells, px, py):
    # Score a landing spot: low stack, few holes, flat surface, cleared rows.
    grid = game.grid
    for x, y in cells:
        grid[py + y][px + x] = 9
    rows = [r for r in grid if -1 in r]
    cleared = H - len(rows)
    view = [EMPTY_ROW] * cleared + rows
    total = holes = bumps = 0
    last = -1
    for x in range(W):
        y = 0
        while y < H and view[y][x] < 0:
            y += 1
        h = H - y
        total += h
        if last >= 0:
            bumps += abs(h - last)
        last = h
        for yy in range(y + 1, H):
            if view[yy][x] < 0:
                holes += 1
    for x, y in cells:
        grid[py + y][px + x] = -1
    return 0.76 * cleared - 0.51 * total - 0.36 * holes - 0.18 * bumps


def plan_piece():
    cells = game.cells
    options = []
    seen = []
    for r in range(4):
        key = sorted(cells)
        if key not in seen:
            seen.append(key)
            lo = min(x for x, _ in cells)
            hi = max(x for x, _ in cells)
            for px in range(-lo, W - hi):
                py = 0
                if game.collides(cells, px, py):
                    continue
                while not game.collides(cells, px, py + 1):
                    py += 1
                options.append((evaluate(cells, px, py), r, px))
        cells = rotate(cells, game.n)
    if not options:
        return 0, game.px
    options.sort(reverse=True)
    # The bot gets sloppier as the level climbs, so every game ends.
    sloppy = min(0.85, 0.015 + 0.02 * game.level)
    if random.random() < sloppy:
        choice = random.choice(options[:8])
    elif random.random() < 0.1 and len(options) > 1:
        choice = options[1]
    else:
        choice = options[0]
    return choice[1], choice[2]


def bot_update(dt):
    g = game
    if g.mode == Game.OVER:
        bot["wait"] += dt
        if bot["wait"] >= RESTART_MS:
            g.start(True)
            bot["serial"] = -1
        return
    if bot["serial"] != g.serial:
        bot["serial"] = g.serial
        bot["rot"], bot["px"] = plan_piece()
        bot["acc"] = -random.randint(0, 350)
        bot["wait"] = 0
        # Mostly gravity, sometimes a soft drop, rarely a hard drop.
        r = random.random()
        bot["style"] = 2 if r < 0.15 else 1 if r < 0.8 else 0
    bot["acc"] += dt
    while bot["acc"] >= ACT_MS and g.mode == Game.PLAY:
        bot["acc"] -= ACT_MS
        if bot["rot"] > 0:
            bot["rot"] -= 1
            g.try_rotate()
        elif g.px != bot["px"]:
            if not g.try_move(1 if g.px < bot["px"] else -1, 0):
                bot["px"] = g.px
        elif bot["style"] == 2:
            d = g.drop_distance()
            g.py += d
            g.score += 2 * d
            g.lock()
            return
    if g.mode == Game.PLAY:
        placed = g.px == bot["px"] and bot["rot"] == 0
        g.gravity(dt, placed and bot["style"] == 1)


def setting(key):
    value = getattr(secrets, key, "") if secrets else ""
    if not value and not use_secrets():
        value = globals()[key]
    return str(value or "").strip()


def use_secrets():
    # Once secrets.py defines any badge mode detail, it replaces the defaults.
    keys = ("CONTACT_NAME", "CONTACT_TITLE", "CONTACT_COMPANY",
            "CONTACT_LINKEDIN")
    return any(getattr(secrets, k, "") for k in keys) if secrets else False


def load_profile():
    handle = setting("GITHUB_USERNAME")
    name = setting("CONTACT_NAME")
    company = setting("CONTACT_COMPANY")
    cached = {}
    if handle and not (name and company):
        try:
            import json
            with open("/state/badge_user.json", "r") as f:
                cached = json.load(f)
            if str(cached.get("login", "")).lower() != handle.lower():
                cached = {}
        except Exception:
            cached = {}
    name = name or str(cached.get("name") or "") or handle
    company = company or str(cached.get("company") or "")
    jobtitle = setting("CONTACT_TITLE")
    tag = "@" + handle if handle else ""
    return [name, jobtitle, company, tag]


def wrap(text, f, width, limit):
    screen.font = f
    lines = []
    line = ""
    for word in text.split():
        trial = word if not line else line + " " + word
        if screen.measure_text(trial)[0] <= width or not line:
            line = trial
        else:
            lines.append(line)
            line = word
    if line:
        lines.append(line)
    return lines[:limit]


FONT_H = {"ziplock": 16, "nope": 11, "sins": 9, "teatime": 8, "loser": 7}
ACCENT = color.rgb(96, 165, 250)


def fit_lines(text, width, names, limit=1):
    # Largest font that holds the text on one line; wrap only as a last resort.
    for n in names:
        f = getattr(font, n)
        screen.font = f
        if screen.measure_text(text)[0] <= width:
            return [(text, f, FONT_H[n])]
    n = names[-1]
    f = getattr(font, n)
    return [(t, f, FONT_H[n]) for t in wrap(text, f, width, limit)]


def linkedin_url():
    value = setting("CONTACT_LINKEDIN")
    if not value:
        return ""
    host = value.split("://", 1)[-1].partition("/")[0].lower()
    if host == "linkedin.com" or host.endswith(".linkedin.com"):
        return "https://" + value.split("://", 1)[-1]
    if "." in value:
        return ""
    return "https://www.linkedin.com/in/" + value.strip("/")


def draw_qr():
    url = linkedin_url()
    if not url:
        return
    if info["qr_url"] != url:
        info["qr_img"] = image.qr(url, image.QR_LOW, 1)
        info["qr_url"] = url
    qr = info["qr_img"]
    size = qr.width * max(1, 88 // qr.width)
    box = size + 8
    left = (screen.width - box) // 2
    screen.pen = SHADE
    screen.rectangle(screen.clip)
    screen.pen = color.rgb(255, 255, 255)
    screen.rectangle(rect(left, 3, box, box))
    screen.blit(qr, rect(0, 0, qr.width, qr.height), rect(left + 4, 7, size, size))
    caption = url.split("://")[-1].replace("www.", "")
    avail = screen.width - 32
    fonts = ("sins", "teatime", "loser")
    t, f, h = fit_lines(caption, avail, fonts)[0]
    if measure(t, f) > avail:
        # Still too wide: drop the host and keep the profile path.
        t, f, h = fit_lines(caption.partition("/")[2], avail, fonts)[0]
    while len(t) > 1 and measure(t, f) > avail:
        t = t[:-1]
    screen.font = f
    screen.pen = WHITE
    screen.text(t, (screen.width - screen.measure_text(t)[0]) // 2, box + 7)


def measure(text, f):
    screen.font = f
    return screen.measure_text(text)[0]


def draw_profile():
    if info["lines"] is None:
        info["lines"] = load_profile()
    name, jobtitle, company, tag = info["lines"]
    x0 = game.bx + W * CELL + 12
    width = screen.width - 8 - x0
    SMALLS = ("sins", "teatime", "loser")
    TINY = ("teatime", "loser")
    top = ("ziplock", "nope", "sins", "teatime", "loser")
    rows = []  # (text, font, pen, height, gap above)
    if not (name or jobtitle or company or tag):
        for text in ("Add to secrets.py:", "CONTACT_NAME", "CONTACT_TITLE",
                     "CONTACT_COMPANY"):
            for t, f, h in fit_lines(text, width, SMALLS):
                rows.append((t, f, DIM, h, 4))
    else:
        words = name.split()
        parts = [words[0], " ".join(words[1:])] if len(words) > 1 else words
        for part in parts:
            if part:
                for t, f, h in fit_lines(part, width, top):
                    rows.append((t, f, WHITE, h, 2))
        first = True
        for text, pen in ((jobtitle, WHITE), (company, DIM)):
            for t, f, h in fit_lines(text, width, SMALLS, 2) if text else []:
                rows.append((t, f, pen, h, 11 if first else 5))
                first = False
    y = max(6, (screen.height - 24 - sum(r[3] + r[4] for r in rows)) // 2)
    for text, f, pen, h, gap in rows:
        y += gap
        if gap == 11:
            screen.pen = ACCENT
            screen.rectangle(rect(x0, y - 6, 18, 2))
        screen.font = f
        screen.pen = pen
        screen.text(text, x0, y)
        y += h
    screen.pen = DIM
    score = str(game.score)
    tiny = getattr(font, "teatime")
    screen.font = tiny
    score_w = screen.measure_text(score)[0]
    room = width - score_w - 8
    # Handle keeps priority: shrink it, drop the score, then truncate.
    fits = fit_lines(tag, room, TINY)[0] if tag else None
    if tag and measure(tag, fits[1]) > room:
        fits = fit_lines(tag, width, TINY)[0]
        score = ""
    if fits:
        text = fits[0]
        while len(text) > 1 and measure(text, fits[1]) > width:
            text = text[:-1]
        screen.font = fits[1]
        screen.text(text, x0, 104)
    if score:
        screen.font = tiny
        screen.text(score, x0 + width - score_w, 104)
    if game.mode == Game.OVER:
        screen.pen = SHADE
        screen.rectangle(rect(game.bx - 2, BY - 2, W * CELL + 4, H * CELL + 4))
        screen.pen = WHITE
        screen.font = small
        for i, text in enumerate(("GAME", "OVER")):
            screen.text(text, game.bx + W * CELL // 2 - screen.measure_text(text)[0] // 2,
                        BY + 36 + 12 * i)


def update():
    dt = min(badge.ticks_delta, 50)
    inp = read_inputs()
    if game.bot:
        if inp["pill"]:
            game.bot = False
            game.bx = BX
            game.mode = Game.TITLE
        else:
            if badge.pressed(BUTTON_LEFT) or badge.pressed(BUTTON_RIGHT):
                info["qr"] = not info["qr"]
            bot_update(dt)
        game.draw()
        if game.bot:
            draw_profile()
            if info["qr"]:
                try:
                    draw_qr()
                except Exception:
                    info["qr"] = False
        return
    if game.mode == Game.PLAY:
        if inp["select"]:
            show_next[0] = not show_next[0]
        if inp["pause"]:
            game.mode = Game.PAUSE
        else:
            game.update(dt, inp)
    elif game.mode == Game.PAUSE and inp["pause"]:
        game.mode = Game.PLAY
    game.draw()

    confirm = inp["pill"]
    if game.mode == Game.TITLE:
        screen.pen = BG
        screen.rectangle(screen.clip)
        screen.pen = WHITE
        screen.font = big
        centered("BLOCK STACK", 4)
        screen.font = small
        if flipped():
            rows = ((("@L", "@R"), "move"), (("Circle",), "rotate"),
                    (("Diamond",), "rotate back"), (("@D",), "soft drop"),
                    (("@U",), "hard drop"))
        else:
            rows = ((("@L", "@R"), "move"), (("Circle", "Enter"), "rotate"),
                    (("@D",), "soft drop"), (("@U",), "hard drop"),
                    (("Left pill",), "next on/off"))
        table_font, colon_x, gap = fit_table(rows)
        screen.font = table_font
        for i, (label, action) in enumerate(rows):
            keyed(label, action, 26 + 11 * i, colon_x, gap)
        screen.font = small
        screen.pen = WHITE
        centered("Best: %d" % score["best"], 87)
        if int(badge.ticks / 1500) % 2:
            centered("Down: badge mode", 100)
        else:
            centered("Pill or Enter to start", 100)
        if confirm or inp["start"]:
            game.start()
        elif badge.pressed(BUTTON_DOWN):
            info["lines"] = None
            info["qr"] = False
            game.start(True)
    elif game.mode == Game.PAUSE:
        screen.pen = SHADE
        screen.rectangle(screen.clip)
        overlay(("PAUSED", "Up: title", "Down: badge mode"), 34)
        if badge.pressed(BUTTON_UP):
            game.mode = Game.TITLE
        elif badge.pressed(BUTTON_DOWN):
            info["lines"] = None
            info["qr"] = False
            game.start(True)
    elif game.mode == Game.OVER:
        screen.pen = SHADE
        screen.rectangle(screen.clip)
        overlay(("GAME OVER", "Score %d" % game.score,
                 "Best %d" % score["best"], "Pill or Enter to start"), 26)
        if confirm or inp["start"]:
            game.start()


run(update)
