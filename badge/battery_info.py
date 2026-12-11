"""Battery drain log and remaining-time estimate (plain Python, no badge globals)."""

SAMPLE_SECONDS = 60
KEEP_SECONDS = 600
MAX_SAMPLES = 48
MIN_SPAN = 900
MIN_DROP = 2
MIN_VALID_TIME = 1700000000
RISE_RESET = 3
LOG_MAX_GAP = 1800
MAX_HOURS = 99


class BatteryLog:
    """Timestamped (seconds, percent) samples from one discharge cycle."""

    def __init__(self, samples=None):
        self.samples = [(int(t), int(p)) for t, p in (samples or [])][-MAX_SAMPLES:]

    def to_state(self):
        return {"samples": [list(s) for s in self.samples]}

    @classmethod
    def from_state(cls, state):
        try:
            return cls(state.get("samples"))
        except (TypeError, ValueError, AttributeError):
            return cls()

    def reset(self):
        self.samples = []

    def add(self, now, percent, charging):
        """Record a reading. Returns True when the stored log changed."""
        if now < MIN_VALID_TIME:
            return False
        if charging:
            changed = bool(self.samples)
            self.reset()
            return changed
        percent = max(0, min(100, int(percent)))
        if self.samples:
            last_time, last_percent = self.samples[-1]
            if now < last_time or now - last_time > LOG_MAX_GAP or percent - last_percent >= RISE_RESET:
                self.reset()
            elif now - last_time < SAMPLE_SECONDS:
                return False
            elif percent == last_percent and now - last_time < KEEP_SECONDS:
                return False
        self.samples.append((int(now), percent))
        if len(self.samples) > MAX_SAMPLES:
            self.samples = self.samples[-MAX_SAMPLES:]
        return True

    def rate(self):
        """Percent lost per hour by least squares, or None while learning."""
        n = len(self.samples)
        if n < 2:
            return None
        span = self.samples[-1][0] - self.samples[0][0]
        drop = self.samples[0][1] - self.samples[-1][1]
        if span < MIN_SPAN or drop < MIN_DROP:
            return None
        t0 = self.samples[0][0]
        mean_t = sum(t - t0 for t, _ in self.samples) / n
        mean_p = sum(p for _, p in self.samples) / n
        num = sum((t - t0 - mean_t) * (p - mean_p) for t, p in self.samples)
        den = sum((t - t0 - mean_t) ** 2 for t, _ in self.samples)
        if den == 0 or num >= 0:
            return None
        return -num / den * 3600

    def minutes_left(self, percent):
        rate = self.rate()
        if rate is None:
            return None
        minutes = int(max(0, percent) / rate * 60)
        if minutes > MAX_HOURS * 60:
            return None
        return minutes


def format_duration(minutes):
    return "%dh %02dm" % (minutes // 60, minutes % 60)


def status_text(log, percent, charging):
    if charging:
        return "Charging"
    minutes = log.minutes_left(percent)
    if minutes is None:
        return "Learning..."
    return "~" + format_duration(minutes) + " left"


# --- Shared runtime: lives in /system so every app and the launcher use it. ---

try:
    from badgeware import State
except ImportError:  # host-side tests
    State = None

LOG_KEY = "battery_log"
PREFS_KEY = "battery_prefs"

_log = None
_prefs = None
_next_sample = 0


def _load(key):
    state = {}
    try:
        State.load(key, state)
    except Exception:  # noqa: BLE001
        pass
    return state


_vbase = 0


def get_log():
    global _log, _vbase
    if _log is None:
        state = _load(LOG_KEY)
        _log = BatteryLog.from_state(state)
        try:
            _vbase = int(state.get("vt", 0))
        except (TypeError, ValueError):
            _vbase = 0
    return _log


def _virtual_now(badge):
    """Uptime-based clock for badges whose RTC was never set (reads 2021)."""
    get_log()
    return MIN_VALID_TIME + 100000000 + _vbase + int(badge.ticks / 1000), _vbase + int(badge.ticks / 1000)


def show_percent():
    """Whether battery percentages are drawn next to battery glyphs."""
    global _prefs
    if _prefs is None:
        _prefs = {"show_percent": True}
        _prefs.update(_load(PREFS_KEY))
    return bool(_prefs.get("show_percent", True))


def set_show_percent(value):
    show_percent()
    _prefs["show_percent"] = bool(value)
    try:
        State.save(PREFS_KEY, _prefs)
    except Exception:  # noqa: BLE001
        pass


def sample(badge, now):
    """Record a reading at most once per SAMPLE_SECONDS; persist when it changes."""
    global _next_sample
    vt = None
    if now < MIN_VALID_TIME:
        now, vt = _virtual_now(badge)
    if now < _next_sample:
        return
    _next_sample = now + SAMPLE_SECONDS
    log = get_log()
    level, charging = badge.battery_level(), badge.is_charging()
    try:
        if record_usage(now, level, charging, _app_name(), _backlight(), _case_on(badge)):
            global _usage_saves
            _usage_saves += 1
            if _usage_saves % 5 == 0:
                State.save(USAGE_KEY, get_usage())
    except Exception:  # noqa: BLE001
        pass
    if log.add(now, level, charging):
        try:
            data = log.to_state()
            if vt is not None:
                data["vt"] = vt
            State.save(LOG_KEY, data)
        except Exception:  # noqa: BLE001
            pass


USAGE_KEY = "battery_usage"
USAGE_MAX_GAP = 300
MIN_ROW_SECONDS = 600

_usage = None
_last = None
_usage_saves = 0


def get_usage():
    global _usage
    if _usage is None:
        _usage = {"apps": {}, "bl": {}, "case": {}}
        _usage.update(_load(USAGE_KEY))
    return _usage


def _add_usage(group, key, secs, drop):
    row = group.setdefault(key, [0, 0])
    row[0] += secs
    row[1] += drop


def record_usage(now, percent, charging, app, backlight, case_on):
    """Attribute elapsed time and percent lost to the running app and settings.

    Returns True when the usage totals changed.
    """
    global _last
    previous = _last
    _last = None if charging else (now, percent)
    if charging or previous is None:
        return False
    secs = now - previous[0]
    if secs <= 0 or secs > USAGE_MAX_GAP:
        return False
    drop = max(0, previous[1] - percent)
    usage = get_usage()
    _add_usage(usage["apps"], app, secs, drop)
    _add_usage(usage["bl"], str(backlight // 25 * 25), secs, drop)
    _add_usage(usage["case"], "on" if case_on else "off", secs, drop)
    return True


def usage_rows(group):
    """[(name, hours, percent_per_hour)] sorted by drain, once enough time is logged."""
    rows = []
    for name, (secs, drop) in get_usage().get(group, {}).items():
        if secs >= MIN_ROW_SECONDS:
            rows.append((name, secs / 3600, drop / (secs / 3600)))
    rows.sort(key=lambda r: -r[2])
    return rows


def usage_tip():
    bl = usage_rows("bl")
    if len(bl) >= 2 and bl[0][2] > bl[-1][2] * 1.2:
        return "Backlight %s%%+ drains %.0f%%/h vs %.0f%%/h at %s%%+" % (
            bl[0][0], bl[0][2], bl[-1][2], bl[-1][0])
    case = dict((r[0], r[2]) for r in usage_rows("case"))
    if "on" in case and "off" in case and case["on"] > case["off"] * 1.2:
        return "Case lights add ~%.0f%%/h" % (case["on"] - case["off"])
    apps = usage_rows("apps")
    if apps:
        return "Biggest drain: " + apps[0][0]
    return "Keep using the badge to learn"


def _app_name():
    try:
        import os

        return os.getcwd().rstrip("/").split("/")[-1] or "system"
    except Exception:  # noqa: BLE001
        return "system"


def _backlight():
    try:
        from badgeware import get_backlight

        return int(get_backlight())
    except Exception:  # noqa: BLE001
        return 0


def _case_on(badge):
    try:
        return any(badge._case_light_values)
    except Exception:  # noqa: BLE001
        return False


def install(badge, clock):
    """Sample the battery from every frame of every app via badge.poll()."""
    if getattr(badge, "_battery_hook", False):
        return
    original = badge.poll

    def poll(*args, **kwargs):
        result = original(*args, **kwargs)
        try:
            sample(badge, clock())
        except Exception:  # noqa: BLE001
            pass
        return result

    badge.poll = poll
    badge._battery_hook = True
