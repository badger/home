"""Host-side checks for the Settings battery-life estimator."""

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "badge/apps/settings"))

import battery_estimate as be  # noqa: E402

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


if __name__ == "__main__":
    unittest.main()
