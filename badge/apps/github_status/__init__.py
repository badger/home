"""GitHub Status for the Universe 2026 badge."""

import math
import os
import time

import fetch
import missing_details
import wifi

os.chdir("/system/apps/github_status")
badge.mode(HIRES | VSYNC)
screen.font = missing_details.mona_sans()
W, H = screen.width, screen.height

URL = "https://www.githubstatus.com/api/v2/summary.json"
POLL = 60000
RETRY = 30000
TIMEOUT = 25000
ROWS = 6

BG = color.rgb(10, 15, 23)
PANEL = color.rgb(22, 31, 44)
RULE = color.rgb(35, 46, 60)
WHITE = color.rgb(241, 246, 252)
MUTED = color.rgb(155, 174, 195)
GREEN = color.rgb(72, 228, 150)
BLUE = color.rgb(100, 187, 255)
AMBER = color.rgb(255, 193, 77)
RED = color.rgb(255, 101, 111)

OK, MAINT, UNKNOWN, SLOW, PARTIAL, DOWN = range(6)
COLOURS = (GREEN, BLUE, MUTED, AMBER, RED, RED)
LABELS = ("Operational", "Maintenance", "Unknown", "Degraded", "Partial outage", "Major outage")
HEADLINES = ("All operational", "Maintenance", "Status uncertain",
             "Degraded service", "Partial outage", "Major outage")
LEVEL = {"operational": OK, "under_maintenance": MAINT,
         "degraded_performance": SLOW, "partial_outage": PARTIAL, "major_outage": DOWN}
IMPACT = {"none": OK, "maintenance": MAINT, "minor": SLOW, "major": PARTIAL, "critical": DOWN}

services = []
level = UNKNOWN
headline = ""
detail = ""
page = 0
lights = True
missing = bool(missing_details.missing("WIFI_SSID"))
notice = "Set up Wi-Fi" if missing else "Connecting"
request = None
started = None
updated = None
due = time.ticks_ms()


def read_status(data):
    rows = []
    for item in data["components"]:
        name = item["name"]
        if not isinstance(name, str) or not name:
            raise ValueError("Invalid service name")
        if name.startswith("Visit www.githubstatus.com"):
            continue
        rows.append((LEVEL.get(item["status"], UNKNOWN), name))
    if not rows:
        raise ValueError("Empty service list")
    rows.sort(key=lambda row: (-row[0], row[1]))
    overall = IMPACT.get(data["status"]["indicator"], UNKNOWN)
    worst = max(overall, rows[0][0])
    title = HEADLINES[worst]
    if overall > rows[0][0] and overall >= SLOW:
        title = "Active incident"
    subtitle = "%d of %d services operational" % (sum(s == OK for s, _ in rows), len(rows))
    if data.get("incidents"):
        subtitle = data["incidents"][0]["name"]
        if worst <= MAINT:
            worst, title = SLOW, "Active incident"
    if not isinstance(subtitle, str):
        raise ValueError("Invalid incident name")
    return rows, worst, title, subtitle


def close_request():
    global request, started
    # The hardware fetch wrapper owns a persistent socket; the simulator doesn't.
    transport = getattr(request, "_fetch", None)
    if transport is not None:
        transport.reset()
    request = started = None


def poll(now):
    global request, started, due, updated, services, level, headline, detail, notice, page
    if missing:
        return
    if updated is not None and not wifi.is_connected() and not notice:
        notice = "Wi-Fi offline"
        due = now
    if started is None:
        if time.ticks_diff(now, due) < 0:
            return
        started = now
    try:
        if time.ticks_diff(now, started) >= TIMEOUT:
            raise OSError("Timeout")
        if not wifi.is_connected() and not wifi.connect(timeout=12, retries=1000):
            return
        if request is None:
            request = fetch.url(URL)
            if updated is None:
                notice = "Checking GitHub"
        # Truth-testing fetch.url advances the transfer one step per frame.
        if not request:
            if request.error:
                raise OSError("Fetch failed")
            return
        rows, severity, title, subtitle = read_status(request.json())
        if rows != services or severity != level:
            page = 0
        services, level, headline, detail = rows, severity, title, subtitle
        updated = time.ticks_ms()
        due = time.ticks_add(updated, POLL)
        notice = ""
    except (OSError, ValueError, TypeError, KeyError, AttributeError, IndexError, MemoryError):
        notice = "Feed unavailable" if wifi.is_connected() else "Wi-Fi offline"
        due = time.ticks_add(now, RETRY)
    close_request()


def light_pattern(now):
    if not lights or notice or level in (OK, UNKNOWN):
        return 0
    if level == MAINT:
        return 0.16
    if level == SLOW:
        phase = (now % 4000) / 4000
        return (1 - math.cos(2 * math.pi * phase)) / 2
    return 1.0 if now % 1000 < 500 else 0


def text(value, x, y, size, ink, right=False, limit=None):
    if limit and screen.measure_text(value, size)[0] > limit:
        value = value[:48]
        while value and screen.measure_text(value + "...", size)[0] > limit:
            value = value[:-1]
        value += "..."
    if x is None:
        x = (W - screen.measure_text(value, size)[0]) / 2
    elif right:
        x -= screen.measure_text(value, size)[0]
    screen.pen = ink
    screen.text(value, x, y, size)


def draw(now, pages):
    accent = MUTED if notice else COLOURS[level]
    screen.pen = BG
    screen.rectangle(screen.clip)
    screen.pen = accent
    for x, y, w, h in ((14, 15, 4, 6), (21, 9, 4, 18), (28, 12, 4, 12), (35, 15, 4, 6)):
        screen.rectangle(x, y, w, h)
    text("GitHub Status", 48, 8, 17, WHITE)
    age = max(0, time.ticks_diff(now, updated) // 1000) if updated is not None else 0
    if started is not None:
        stamp = "Checking..."
    elif updated is None:
        stamp = "No data"
    else:
        stamp = ("Last good " if notice else "Updated ") + ("%ds ago" % age if age < 60 else "%dm ago" % (age // 60))
    text(stamp, W - 14, 11, 12, MUTED, True)

    screen.pen = PANEL
    screen.shape(shape.rounded_rectangle(10, 36, W - 20, 55, 7))
    screen.pen = accent
    screen.rectangle(18, 45, 3, 37)
    text(notice or headline, 30, 39, 23, accent)
    if notice:
        message = "Open Settings to configure Wi-Fi" if missing else "Connecting to githubstatus.com"
        if updated is not None:
            message = "Last known states below - retrying"
        elif started is None and not missing:
            message = "Retrying in %ds" % max(0, time.ticks_diff(due, now) // 1000)
    else:
        message = detail
    text(message, 30, 68, 14, WHITE, limit=W - 51)

    for i, (state, name) in enumerate(services[page * ROWS:(page + 1) * ROWS]):
        y = 93 + 20 * i
        ink = MUTED if notice else COLOURS[state]
        screen.pen = ink
        screen.circle(19, y + 9, 3)
        text(name, 31, y, 15, MUTED if notice else WHITE, limit=W - 145)
        text(LABELS[state], W - 15, y + 1, 14, ink, True)
    if not services:
        text("No live readings yet", None, 129, 15, WHITE)
        text("Check Wi-Fi in Settings" if missing or not wifi.is_connected() else "Waiting for the status feed",
             None, 152, 13, MUTED)
    screen.pen = RULE
    screen.rectangle(12, H - 28, W - 24, 1)
    text("<  %d/%d  >" % (page + 1, pages) if services else "GitHub.com", 14, H - 21, 13, MUTED)
    text("SELECT  Refresh", 102, H - 21, 13, WHITE)
    text("MENU  LEDs on" if lights else "MENU  LEDs off", W - 14, H - 21, 12, MUTED, True)


def update():
    global page, lights, due
    now = time.ticks_ms()
    if badge.pressed(BUTTON_SELECT) and started is None:
        due = now
    if badge.pressed(BUTTON_MENU):
        lights = not lights
    poll(now)
    pages = max(1, (len(services) + ROWS - 1) // ROWS)
    if badge.pressed(BUTTON_DOWN) or badge.pressed(BUTTON_RIGHT):
        page = (page + 1) % pages
    if badge.pressed(BUTTON_UP) or badge.pressed(BUTTON_LEFT):
        page = (page - 1) % pages
    badge.caselights(light_pattern(now))
    draw(now, pages)


def on_exit():
    badge.caselights(0)
    close_request()


run(update)
