"""Battery drain log and remaining-time estimate (plain Python, no badge globals)."""

SAMPLE_SECONDS = 60
KEEP_SECONDS = 600
MAX_SAMPLES = 48
MIN_SPAN = 900
MIN_DROP = 2
MIN_VALID_TIME = 1700000000
RISE_RESET = 3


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
            if now < last_time or percent - last_percent >= RISE_RESET:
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
        return int(max(0, percent) / rate * 60)


def format_duration(minutes):
    return "%dh %02dm" % (minutes // 60, minutes % 60)


def status_text(log, percent, charging):
    if charging:
        return "Charging"
    minutes = log.minutes_left(percent)
    if minutes is None:
        return "Learning..."
    return "~" + format_duration(minutes) + " left"
