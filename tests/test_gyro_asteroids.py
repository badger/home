"""Host-side regression tests for motion flight and asteroid collisions."""

import importlib.util
import math
from pathlib import Path
import sys
from types import SimpleNamespace
import unittest
from unittest.mock import Mock, patch

SOURCE = Path(__file__).resolve().parents[1] / "badge/apps/gyro_asteroids/flight.py"
spec = importlib.util.spec_from_file_location("asteroids_flight", SOURCE)
flight = importlib.util.module_from_spec(spec)
spec.loader.exec_module(flight)


def imu(tilt=0, rotation=0, scale=16384, roll=0):
    return (math.sin(roll) * math.cos(tilt) * scale,
            -math.cos(roll) * math.cos(tilt) * scale,
            math.sin(tilt) * scale, 0, 0, rotation)


class MotionTests(unittest.TestCase):
    def calibrated(self, unit=1000, tilt=0.45, neutral=0):
        motion = flight.Motion()
        for _ in range(160):
            motion.calibrate(imu(rotation=3), 0.01)
        self.assertEqual(motion.stage, "turn")
        for _ in range(99):
            motion.calibrate(imu(rotation=unit + 3), 0.01)
        motion.calibrate(imu(rotation=unit + 3), 0.01, True)
        motion.calibrate(imu(tilt=neutral), 0.01, True)
        motion.calibrate(imu(tilt=neutral + tilt), 0.01, True)
        motion.calibrate(imu(tilt=neutral), 0.01, True)
        self.assertEqual(motion.stage, "done")
        return motion

    def test_quarter_turn_and_bias_work_with_either_sign_and_unknown_units(self):
        for scale in (0.5, 1000, -250):
            with self.subTest(scale=scale):
                motion = self.calibrated(unit=scale)
                for _ in range(100):
                    motion.read(imu(rotation=scale + 3), 0.01)
                self.assertAlmostEqual(motion.steering_angle, math.pi / 2, places=7)
                self.assertGreater(motion.read(imu(rotation=3), 0.1)[0], 0)
                for _ in range(100):
                    motion.read(imu(rotation=3 - scale), 0.01)
                self.assertAlmostEqual(motion.steering_angle, 0, places=7)
                self.assertEqual(motion.read(imu(rotation=3), 0.1)[0], 0)

    def test_held_deflection_sets_turn_speed_and_neutral_stops_at_any_frame_rate(self):
        for hz in (30, 60, 120):
            for direction in (-1, 1):
                with self.subTest(hz=hz, direction=direction):
                    motion = self.calibrated()
                    dt = 1 / hz
                    for _ in range(hz // 2):
                        motion.read(imu(rotation=3 + direction * 1000 / 3), dt)
                    slow = [motion.read(imu(rotation=3), dt)[0] for _ in range(hz)]
                    self.assertTrue(all(turn * direction > 0 for turn in slow))
                    self.assertAlmostEqual(min(slow), max(slow), places=7)
                    for _ in range(hz // 2):
                        motion.read(imu(rotation=3 + direction * 1000 / 3), dt)
                    fast, _ = motion.read(imu(rotation=3), dt)
                    self.assertGreater(abs(fast), abs(slow[0]) * 2)
                    for _ in range(hz // 2):
                        motion.read(imu(rotation=3 - direction * 2000 / 3), dt)
                    self.assertEqual(motion.read(imu(rotation=3), dt)[0], 0)

    def test_small_neutral_jitter_does_not_turn_and_large_deflection_is_capped(self):
        motion = self.calibrated()
        motion.read(imu(rotation=3 + 1000 / 45), 1)
        self.assertEqual(motion.read(imu(rotation=3), 0.1)[0], 0)
        motion.read(imu(rotation=1003), 0.5)
        first, _ = motion.read(imu(rotation=3), 0.1)
        motion.read(imu(rotation=1003), 0.3)
        second, _ = motion.read(imu(rotation=3), 0.1)
        self.assertGreater(first, 0)
        self.assertAlmostEqual(first, second)

    def test_sensor_time_integrates_gyro_while_control_time_caps_game_turn(self):
        motion = self.calibrated()
        motion.gain = 0.001
        turn, _ = motion.read(imu(rotation=1003), 0.1, 0.05)
        self.assertAlmostEqual(motion.steering_angle, 0.1)
        self.assertGreater(turn, 0)
        self.assertLess(turn, flight.MAX_TURN_RATE * 0.05)

    def test_thrust_is_proportional_and_neutral_stops_acceleration(self):
        for polarity in (1, -1):
            motion = self.calibrated(tilt=polarity * 0.45, neutral=0.2)
            outputs = []
            for tilt in (0.2, 0.2 + polarity * 0.225, 0.2 + polarity * 0.50,
                         0.2, 0.2 - polarity * 0.3):
                for _ in range(120):
                    _, throttle = motion.read(imu(tilt), 0.01)
                outputs.append(throttle)
            self.assertEqual(outputs[0], 0)
            self.assertAlmostEqual(outputs[1], (0.5 - 0.06) / 0.94, places=4)
            self.assertEqual(outputs[2], 1)
            self.assertEqual(outputs[3:], [0, 0])

    def test_screen_plane_rotation_does_not_add_thrust(self):
        motion = self.calibrated(neutral=0.2)
        for roll in (0, math.pi / 2, math.pi, -math.pi / 2):
            self.assertEqual(motion.read(imu(tilt=0.2, roll=roll), 0.05)[1], 0)

    def test_calibration_rejects_missing_sensor_no_turn_and_small_tilt(self):
        motion = flight.Motion()
        motion.calibrate((0,) * 6, 1.3)
        self.assertEqual(motion.stage, "still")
        self.assertIn("No IMU", motion.error)
        motion.calibrate(imu(), 1.6)
        motion.calibrate(imu(), 0.1, True)
        self.assertEqual(motion.stage, "turn_retry")
        self.assertIn("Quarter turn", motion.error)
        motion.calibrate(imu(), 0.1)
        self.assertIn("Quarter turn", motion.error)
        motion.calibrate(imu(), 0.1, True)
        self.assertEqual(motion.stage, "turn")
        motion.calibrate(imu(rotation=100), 1, True)
        motion.calibrate(imu(), 0.1, True)
        motion.calibrate(imu(0.01), 0.1, True)
        self.assertEqual(motion.stage, "tilt")
        self.assertIn("Tilt farther", motion.error)
        motion.calibrate(imu(), 0.1)
        self.assertIn("Tilt farther", motion.error)

    def test_rejected_turn_does_not_contaminate_retry(self):
        motion = flight.Motion()
        for _ in range(160):
            motion.calibrate(imu(rotation=30), 0.01)
        for rate in (1030, -570):
            for _ in range(100):
                motion.calibrate(imu(rotation=rate), 0.01)
        motion.calibrate(imu(rotation=30), 0.01, True)
        self.assertEqual(motion.stage, "turn_retry")

        for _ in range(100):
            motion.calibrate(imu(rotation=-370), 0.01)
        motion.calibrate(imu(rotation=30), 0.01, True)
        self.assertEqual(motion.stage, "turn")
        for _ in range(100):
            motion.calibrate(imu(rotation=1030), 0.01)
        motion.calibrate(imu(rotation=30), 0.01, True)
        self.assertEqual(motion.stage, "neutral")
        self.assertAlmostEqual(motion.gain, math.pi / 2000)

    def test_waiting_and_button_press_spikes_do_not_block_quarter_turn(self):
        motion = flight.Motion()
        offsets = (-5, 5, 0, 5, -5)
        for i in range(160):
            rate = 3000 if i < 15 or i == 80 else 30 + offsets[i % 5]
            motion.calibrate(imu(rotation=rate), 0.01)
        self.assertEqual(motion.stage, "turn")
        for i in range(3000):
            motion.calibrate(imu(rotation=30 + offsets[i % 5]), 0.01)
        self.assertEqual(motion.turn_active, 0)
        for _ in range(100):
            motion.calibrate(imu(rotation=1030), 0.01)
        motion.calibrate(imu(rotation=30), 0.01, True)
        self.assertEqual(motion.stage, "neutral")
        self.assertEqual(motion.error, "")
        self.assertAlmostEqual(motion.gain * motion.turn, math.pi / 2)

    def test_gyro_noise_deadzone_cannot_swallow_slow_steering(self):
        motion = self.calibrated()
        motion.noise = 100
        for _ in range(30):
            turn, _ = motion.read(imu(rotation=33), 0.1)
        self.assertGreater(turn, 0)


class PhysicalButtonTests(unittest.TestCase):
    def setUp(self):
        self.pressed = set()
        badge = Mock(ticks=1000, ticks_delta=16)
        badge.pressed.side_effect = lambda button: button in self.pressed
        badge.held.return_value = False
        badge.imu.return_value = imu()
        screen = Mock(width=320, height=240)
        screen.measure_text.return_value = (80, 8)
        self.app = {"badge": badge, "screen": screen, "HIRES": 1, "VSYNC": 2,
                    "font": SimpleNamespace(nope=None),
                    "color": SimpleNamespace(rgb=lambda *args: args),
                    "run": lambda callback: None}
        for button in ("UP", "DOWN", "LEFT", "RIGHT", "SELECT"):
            self.app["BUTTON_" + button] = button
        modules = {"flight": flight, "os": SimpleNamespace(chdir=lambda path: None),
                   "sys": SimpleNamespace(path=[])}
        source = SOURCE.with_name("__init__.py")
        with patch.dict(sys.modules, modules):
            exec(compile(source.read_text(), str(source), "exec"), self.app)
        self.app["motion"].span = 0.45

    def press(self, button):
        self.pressed = {button}
        self.app["update"]()
        self.pressed.clear()

    def test_setup_retry_and_title_need_only_physical_buttons(self):
        self.press("SELECT")
        self.assertEqual(self.app["state"], "calibrate")
        self.app["motion"].stage = "turn"
        self.press("DOWN")
        self.assertEqual(self.app["motion"].stage, "still")
        self.press("LEFT")
        self.assertEqual(self.app["state"], "title")

    def test_pause_resume_recalibrate_and_game_over_title(self):
        self.app["start_game"]()
        self.press("DOWN")
        self.assertTrue(self.app["paused"])
        self.press("SELECT")
        self.assertFalse(self.app["paused"])
        self.press("DOWN")
        self.press("RIGHT")
        self.assertEqual(self.app["state"], "calibrate")
        self.assertFalse(self.app["practice"])
        self.app["state"] = "over"
        self.app["motion"].span = 0.45
        self.press("LEFT")
        self.assertEqual(self.app["state"], "title")

    def test_missing_motion_freezes_flight_and_auto_pauses_only_if_persistent(self):
        self.app["start_game"]()
        badge = self.app["badge"]
        world = self.app["world"]
        motion = self.app["motion"]
        world.vx = 100
        motion.gain = 0.001
        x = world.x
        badge.imu.return_value = (0, 0, 0, 0, 0, 1000)
        self.app["update"]()
        self.assertFalse(self.app["paused"])
        self.assertEqual(world.x, x)
        self.assertEqual(motion.steering_angle, 0)

        badge.imu.return_value = imu()
        self.app["update"]()
        self.assertGreater(world.x, x)
        badge.imu.return_value = (0,) * 6
        badge.ticks_delta = 400
        self.app["update"]()
        self.assertFalse(self.app["paused"])
        badge.ticks_delta = 100
        self.app["update"]()
        self.assertTrue(self.app["paused"])
        self.press("SELECT")
        self.assertTrue(self.app["paused"])
        badge.imu.return_value = imu()
        self.press("SELECT")
        self.assertFalse(self.app["paused"])

    def test_stalled_frame_uses_elapsed_sensor_time_and_capped_control_time(self):
        self.app["start_game"]()
        badge = self.app["badge"]
        motion = self.app["motion"]
        motion.gain = 0.001
        motion.span = 0.45
        badge.ticks_delta = 100
        badge.imu.return_value = imu(rotation=1000)
        self.app["update"]()
        self.assertAlmostEqual(motion.steering_angle, 0.1)
        self.assertGreater(self.app["world"].angle, 0)
        self.assertLess(self.app["world"].angle, flight.MAX_TURN_RATE * 0.05)

    def test_missing_motion_in_preview_blocks_launch_until_recovery(self):
        self.press("SELECT")
        motion = self.app["motion"]
        badge = self.app["badge"]
        motion.stage = "tilt"
        badge.imu.return_value = imu(tilt=0.45)
        self.press("SELECT")
        self.assertEqual(motion.stage, "ready")
        badge.imu.return_value = (0,) * 6
        self.press("SELECT")
        self.assertEqual(self.app["state"], "calibrate")
        self.assertEqual(motion.stage, "ready")
        self.assertIn("No IMU", motion.error)
        badge.imu.return_value = imu()
        self.app["update"]()
        self.assertEqual(motion.error, "")
        self.press("SELECT")
        self.assertEqual(self.app["state"], "play")

    def test_practice_does_not_require_motion_sensor(self):
        self.app["badge"].imu.side_effect = OSError("IMU unavailable")
        self.press("RIGHT")
        self.assertTrue(self.app["practice"])
        self.app["update"]()
        self.press("DOWN")
        self.assertTrue(self.app["paused"])

    def test_returning_to_neutral_while_paused_or_at_game_over_is_tracked(self):
        for state in ("play", "over"):
            with self.subTest(state=state):
                self.app["start_game"]()
                self.app["state"] = state
                self.app["paused"] = state == "play"
                motion = self.app["motion"]
                motion.gain = 0.001
                motion.steering_angle = 0.3
                badge = self.app["badge"]
                badge.imu.return_value = imu(rotation=-1875)
                for _ in range(10):
                    self.app["update"]()
                self.assertAlmostEqual(motion.steering_angle, 0)
                badge.imu.return_value = imu()
                self.press("SELECT")
                angle = self.app["world"].angle
                self.app["update"]()
                self.assertEqual(self.app["world"].angle, angle)


class WorldTests(unittest.TestCase):
    def world(self):
        world = flight.World(320, 240)
        world.rocks = [world.rock(20, 20, 0)]
        world.rocks[0].update(vx=0, vy=0)
        return world

    def test_flight_and_firing_are_frame_rate_independent(self):
        worlds = []
        for hz in (30, 60, 120):
            world = self.world()
            world.shield = 10
            for _ in range(hz):
                world.advance(1 / hz, 1, True)
            worlds.append(world)
        for world in worlds[1:]:
            self.assertAlmostEqual(world.vy, worlds[0].vy, delta=0.05)
            self.assertAlmostEqual(world.y, worlds[0].y, delta=0.2)
            self.assertEqual(len(world.shots), len(worlds[0].shots))
        world = worlds[0]
        speed = abs(world.vy)
        world.advance(0.05, 0)
        self.assertEqual(world.throttle, 0)
        self.assertGreater(abs(world.vy), speed * 0.95)
        self.assertLess(abs(world.vy), speed)

    def test_fast_shot_hits_small_rock_across_wrap(self):
        world = self.world()
        world.rocks[0].update(x=2, y=100, radius=7)
        world.shots = [{"x": 305, "y": 100, "vx": 380, "vy": 0, "life": 1}]
        world.advance(0.05, 0)
        self.assertEqual(world.score, 100)
        self.assertFalse(world.rocks)
        self.assertFalse(world.shots)

    def test_splitting_scoring_and_next_wave(self):
        world = self.world()
        world.rocks = [world.rock(40, 40, 2)]
        world.destroy(world.rocks[0])
        self.assertEqual(world.score, 20)
        self.assertEqual([r["size"] for r in world.rocks], [1, 1])
        for rock in world.rocks[:]:
            world.destroy(rock)
        self.assertEqual(len(world.rocks), 4)
        self.assertEqual(world.score, 120)
        for rock in world.rocks[:]:
            world.destroy(rock)
        world.advance(1.7, 0)
        self.assertEqual(world.wave, 2)
        self.assertTrue(world.rocks)
        self.assertEqual({r["size"] for r in world.rocks}, {0, 1, 2})

    def test_collision_removes_one_life_and_respawn_shield_prevents_repeat(self):
        world = self.world()
        world.rocks[0].update(x=world.x, y=world.y)
        world.shield = 0
        world.advance(0.05, 0)
        self.assertEqual(world.lives, 2)
        world.advance(0.05, 0)
        self.assertEqual(world.lives, 2)
        self.assertGreater(world.shield, 2)


if __name__ == "__main__":
    unittest.main()
