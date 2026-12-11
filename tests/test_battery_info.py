"""Host-side checks for the Settings battery-life estimator."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "badge"))

import battery_info as be  # noqa: E402

T0 = 1800000000


def drained(minutes_per_percent, start=100, count=30):
    log = be.BatteryLog()
    for i in range(count):
        log.add(T0 + i * minutes_per_percent * 60, start - i, False)
    return log


class BatteryEstimateTests(unittest.TestCase):
    def test_learning_until_enough_data(self):
        log = be.BatteryLog()
        log.add(T0, 80, False)
        log.add(T0 + 120, 80, False)
        self.assertIsNone(log.minutes_left(80))
        self.assertEqual(be.status_text(log, 80, False), "Learning...")

    def test_estimate_matches_constant_drain(self):
        log = drained(6)  # 10 %/hour, now at 71 %
        self.assertAlmostEqual(log.rate(), 10, delta=1)
        self.assertAlmostEqual(log.minutes_left(71), 71 * 6, delta=30)
        self.assertEqual(be.format_duration(426), "7h 06m")

    def test_charging_resets_and_reports(self):
        log = drained(6)
        self.assertTrue(log.add(T0 + 99999, 90, True))
        self.assertEqual(log.samples, [])
        self.assertEqual(be.status_text(log, 90, True), "Charging")

    def test_level_jump_resets(self):
        log = drained(6)
        log.add(T0 + 40000, 95, False)
        self.assertEqual(log.samples, [(T0 + 40000, 95)])

    def test_downsample_and_cap(self):
        log = be.BatteryLog()
        log.add(T0, 50, False)
        self.assertFalse(log.add(T0 + 30, 50, False))
        self.assertFalse(log.add(T0 + 120, 50, False))
        for i in range(200):
            log.add(T0 + 1000 + i * 700, 50, False)
        self.assertLessEqual(len(log.samples), be.MAX_SAMPLES)

    def test_ignores_unset_clock_and_roundtrips(self):
        log = be.BatteryLog()
        self.assertFalse(log.add(1000, 50, False))
        log = drained(6, count=5)
        self.assertEqual(be.BatteryLog.from_state(log.to_state()).samples, log.samples)
        self.assertEqual(be.BatteryLog.from_state({"samples": "bad"}).samples, [])


class FakeBadge:
    def __init__(self):
        self.polls = 0
        self.level = 80
        self.charging = False

    def poll(self):
        self.polls += 1
        return "polled"

    def battery_level(self):
        return self.level

    def is_charging(self):
        return self.charging


class FakeState:
    store = {}

    @classmethod
    def load(cls, key, defaults):
        defaults.update(cls.store.get(key, {}))

    @classmethod
    def save(cls, key, data):
        cls.store[key] = data


class SharedRuntimeTests(unittest.TestCase):
    def setUp(self):
        FakeState.store = {}
        be.State = FakeState
        be._log = None
        be._prefs = None
        be._next_sample = 0

    def test_hook_samples_every_poll_and_persists(self):
        badge = FakeBadge()
        now = [T0]
        be.install(badge, lambda: now[0])
        be.install(badge, lambda: now[0])  # idempotent
        self.assertEqual(badge.poll(), "polled")
        self.assertEqual(badge.polls, 1)
        self.assertEqual(be.get_log().samples, [(T0, 80)])
        now[0] += 30
        badge.poll()
        self.assertEqual(len(be.get_log().samples), 1)
        now[0] += 1200
        badge.level = 79
        badge.poll()
        self.assertEqual(FakeState.store[be.LOG_KEY]["samples"][-1], [T0 + 1230, 79])

    def test_unset_clock_uses_uptime_and_persists_it(self):
        badge = FakeBadge()
        badge.ticks = 0
        be.install(badge, lambda: 1609459294)
        badge.poll()
        badge.ticks = 1200 * 1000
        badge.level = 79
        badge.poll()
        saved = FakeState.store[be.LOG_KEY]
        self.assertEqual(len(saved["samples"]), 2)
        self.assertEqual(saved["vt"], 1200)
        be._log = None
        be._next_sample = 0
        badge.ticks = 0
        badge.poll()
        self.assertEqual(be._vbase, 1200)

    def test_hook_never_breaks_poll(self):
        badge = FakeBadge()
        badge.battery_level = lambda: 1 / 0
        be.install(badge, lambda: T0)
        self.assertEqual(badge.poll(), "polled")

    def test_percent_preference_defaults_on_and_persists(self):
        self.assertTrue(be.show_percent())
        be.set_show_percent(False)
        self.assertEqual(FakeState.store[be.PREFS_KEY], {"show_percent": False})
        be._prefs = None
        self.assertFalse(be.show_percent())

    def test_usage_attributes_drain_and_skips_charging_and_gaps(self):
        be._usage = {"apps": {}, "bl": {}, "case": {}}
        be._last = None
        self.assertFalse(be.record_usage(0, 80, False, "menu", 100, False))
        self.assertTrue(be.record_usage(60, 79, False, "menu", 100, False))
        self.assertTrue(be.record_usage(120, 79, False, "flappy", 40, True))
        self.assertFalse(be.record_usage(1000, 70, False, "menu", 40, False))
        self.assertFalse(be.record_usage(1060, 90, True, "menu", 40, False))
        self.assertFalse(be.record_usage(1120, 89, False, "menu", 40, False))
        self.assertEqual(be._usage["apps"]["menu"], [60, 1])
        self.assertEqual(be._usage["bl"]["100"], [60, 1])
        self.assertEqual(be._usage["case"]["on"], [60, 0])

    def test_usage_rows_and_tip(self):
        be._usage = {"apps": {"a": [3600, 10], "b": [3600, 4], "c": [60, 9]},
                     "bl": {"100": [3600, 12], "25": [3600, 4]}, "case": {}}
        rows = be.usage_rows("apps")
        self.assertEqual([r[0] for r in rows], ["a", "b"])
        self.assertAlmostEqual(rows[0][2], 10)
        self.assertIn("Backlight 100%+", be.usage_tip())

    def test_clock_jump_resets_log_and_tiny_rate_is_not_shown(self):
        log = be.BatteryLog()
        log.add(T0, 80, False)
        log.add(T0 + 120, 79, False)
        log.add(T0 + 120 + be.LOG_MAX_GAP + 1, 78, False)
        self.assertEqual(len(log.samples), 1)
        slow = be.BatteryLog([(T0, 90), (T0 + 3600 * 24 * 30, 88)])
        self.assertIsNone(slow.minutes_left(88))
        self.assertEqual(be.status_text(slow, 88, False), "Learning...")


if __name__ == "__main__":
    unittest.main()
