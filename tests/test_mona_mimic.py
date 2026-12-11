"""Host-side sequence, timing and screen-to-case-light regression checks."""

import importlib.util
from pathlib import Path
import unittest

APP = Path(__file__).resolve().parents[1] / "badge/apps/mona_mimic"
SPEC = importlib.util.spec_from_file_location("mimic_game", APP / "game.py")
game_module = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(game_module)
Game = game_module.Game
UP, DOWN, LEFT, RIGHT = range(4)


class MimicTests(unittest.TestCase):
    def setUp(self):
        choices = iter((UP, UP, LEFT, RIGHT, DOWN, RIGHT))
        self.game = Game(lambda: next(choices))
        self.game.select()

    def playback(self):
        game = self.game
        game.tick(game.LEAD_MS)
        seen = []
        while game.phase != "input":
            self.assertEqual(game.phase, "cue")
            seen.append(game.cue())
            game.tick(game.CUE_MS)
            self.assertEqual(game.phase, "gap")
            self.assertIsNone(game.cue())
            game.tick(game.GAP_MS)
        return seen

    def test_prefix_grows_by_exactly_one_after_full_correct_round(self):
        original = self.playback()
        self.assertEqual(original, [UP, UP, LEFT, RIGHT])
        for direction in original:
            self.game.press(direction)
        self.assertEqual(self.game.phase, "success")
        self.assertEqual(self.game.completed, 4)
        self.game.tick(self.game.SUCCESS_MS)
        self.assertEqual(self.playback(), original + [DOWN])

    def test_repeated_cues_have_full_dark_gap_even_after_slow_frame(self):
        game = self.game
        game.tick(game.LEAD_MS)
        self.assertEqual(game.cue(), UP)
        game.tick(10000)
        self.assertEqual(game.phase, "gap")
        game.tick(game.GAP_MS - 1)
        self.assertIsNone(game.cue())
        game.tick(1)
        self.assertEqual(game.cue(), UP)
        self.assertEqual(game.cursor, 1)

    def test_wrong_input_freezes_progress_and_retry_preserves_sequence(self):
        original = self.playback()
        self.game.press(UP)
        self.game.press(DOWN)
        self.assertEqual(self.game.phase, "fail")
        self.assertEqual(self.game.entered, 1)
        self.game.press(UP)
        self.game.tick(30000)
        self.assertEqual(self.game.phase, "fail")
        self.game.select()
        self.assertEqual(self.playback(), original)
        self.assertEqual(self.game.entered, 0)
        self.assertEqual(self.game.completed, 0)

    def test_playback_ignores_input_and_input_has_no_timeout(self):
        self.game.press(DOWN)
        self.assertEqual(self.game.entered, 0)
        self.playback()
        self.game.tick(90000)
        self.assertEqual(self.game.phase, "input")
        self.game.press(UP)
        self.assertEqual(self.game.last_input, UP)
        self.assertEqual(self.game.entered, 1)
        self.game.tick(self.game.NOD_MS)
        self.assertEqual(self.game.nod_ms, 0)

    def test_restart_starts_a_fresh_four_direction_game(self):
        self.playback()
        self.game.reset()
        self.assertEqual(self.game.phase, "ready")
        self.assertEqual(self.game.sequence, [])
        self.game.choose = lambda: RIGHT
        self.game.select()
        self.assertEqual(self.game.sequence, [RIGHT] * 4)

    def test_logical_pairs_and_rotation(self):
        expected = (
            [0.7, 0.7, 0, 0], [0, 0, 0.7, 0.7],
            [0, 0.7, 0.7, 0], [0.7, 0, 0, 0.7],
        )
        # Upside down, each direction uses the opposite physical pair.
        opposite = (DOWN, UP, RIGHT, LEFT)
        for direction, levels in enumerate(expected):
            self.assertEqual(game_module.light_levels(direction), levels)
            self.assertEqual(game_module.light_levels(direction, True),
                             expected[opposite[direction]])
        self.assertEqual(game_module.light_levels(None), [0, 0, 0, 0])

    def test_two_player_cues_match_rear_observer_in_both_orientations(self):
        # Physical corners measured from the front: TR=0, TL=1, BL=2, BR=3.
        # Upright P2 sees 0+3 on their LEFT and 1+2 on their RIGHT.
        upright = (
            [0.7, 0.7, 0, 0], [0, 0, 0.7, 0.7],
            [0.7, 0, 0, 0.7], [0, 0.7, 0.7, 0],
        )
        inverted = (
            [0, 0, 0.7, 0.7], [0.7, 0.7, 0, 0],
            [0, 0.7, 0.7, 0], [0.7, 0, 0, 0.7],
        )
        for rotated, expected in ((False, upright), (True, inverted)):
            for direction, levels in enumerate(expected):
                with self.subTest(rotated=rotated, direction=direction):
                    self.assertEqual(
                        game_module.light_levels(direction, rotated, True), levels
                    )
            self.assertEqual(
                game_module.light_levels(None, rotated, True), [0, 0, 0, 0]
            )


if __name__ == "__main__":
    unittest.main()
