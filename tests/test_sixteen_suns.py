"""Regression checks for Sixteen Suns using lightweight badge runtime stubs."""

import builtins
from pathlib import Path
import random
from types import SimpleNamespace
import unittest
from unittest.mock import Mock


APP = Path(__file__).resolve().parents[1] / "badge/apps/sixteen_suns"
DT = 0.05


class SixteenSunsTests(unittest.TestCase):
    def setUp(self):
        def surface(width, height):
            target = Mock(width=width, height=height, raw=bytearray(width * height), pixels={})
            target.put.side_effect = lambda x, y: target.pixels.__setitem__((x, y), target.pen)
            return target

        modules = {
            "badgeware": SimpleNamespace(State=Mock()),
            "os": SimpleNamespace(chdir=Mock()),
            "sys": SimpleNamespace(path=[]),
            "random": random.Random(42),
        }

        def app_import(name, globals=None, locals=None, fromlist=(), level=0):
            if name in modules:
                return modules[name]
            return builtins.__import__(name, globals, locals, fromlist, level)

        self.runtime = {
            "__builtins__": dict(vars(builtins), __import__=app_import),
            "badge": Mock(pad=Mock(held=Mock(return_value=False), pressed=Mock(return_value=False))),
            "screen": surface(320, 240), "image": Mock(side_effect=surface),
            "color": Mock(rgb=lambda *rgb: rgb), "font": Mock(), "vec2": lambda *coords: coords,
            "HIRES": 1, "VSYNC": 2, "run": Mock(),
        }
        self.runtime.update({"BUTTON_" + key: Mock(value=Mock(return_value=1))
                             for key in ("BACK", "LEFT", "RIGHT", "UP", "DOWN", "SELECT", "MENU")})
        for name in ("sprites", "foes", "terrain", "__init__"):
            path = APP / (name + ".py")
            namespace = dict(self.runtime)
            exec(compile(path.read_text(), str(path), "exec"), namespace)
            modules[name] = SimpleNamespace(**namespace)
        self.app = modules["__init__"]
        self.foes = modules["foes"]
        self.terrain = modules["terrain"]
        self.game = self.app.game
        self.game.phase = self.app.PLAY
        self.game.spawn_wait = 100

    def offer_tunnels(self):
        self.game.fuel = 0.29
        self.game.play(DT)
        return self.game.land.tunnels

    def fly_to(self, world_x, through=None):
        game = self.game
        for _ in range(2000):
            centre = game.land.camera + game.ship.x + (game.ship.w + 2) / 2
            if centre >= world_x:
                return
            if not game.refuelling:
                if through is None or centre < through.start - 80:
                    game.ship.y = 103  # The old entry check could refuel from above the roof.
                else:
                    along = max(0, min(through.length, centre - through.start))
                    game.ship.y = self.terrain.TOP + through.centre(along) - game.ship.h / 2
            game.play(DT)
            game.drift(DT)
            self.assertEqual(game.phase, self.app.PLAY)
        self.fail("Ship did not reach the target distance")

    def test_refuelling_at_first_tunnel_disables_backup_and_resumes_waves(self):
        first, backup = self.offer_tunnels()
        self.fly_to(first.end + 16, through=first)
        self.assertTrue(first.fuelled)
        self.assertEqual(self.game.score, 1000)
        self.assertFalse(backup.available)
        self.assertLess(backup.start - self.game.land.camera, 320)
        self.game.wave = self.foes.SWOOPER
        self.game.tint = 0
        self.game.to_spawn = 1
        self.game.spawn_wait = 0
        self.game.play(DT)
        self.assertEqual(len(self.game.foes), 1)
        self.game.foes.clear()
        self.game.spawn_wait = 100
        self.fly_to(backup.end + 16, through=backup)
        self.assertFalse(backup.fuelled)
        self.assertEqual(self.game.score, 1000)
        self.fly_to(backup.end + 110)
        later_first, later_backup = self.offer_tunnels()
        self.assertEqual((later_first.kind, later_backup.kind), (1, 1))

    def test_enemies_and_rocks_stay_above_closed_tunnels(self):
        game, foes = self.game, self.foes
        first, backup = self.offer_tunnels()
        self.fly_to(first.end + 16, through=first)
        self.assertFalse(backup.available)
        roof = self.terrain.TOP + self.terrain.SLAB
        game.tint = 0
        game.ship.y = 150
        sprite = self.app.rock_sprites[0][0]
        while backup.end > game.land.camera + 10:  # Stop before the last scroll clears it.
            game.foes.clear()
            for kind in range(foes.SATELLITE + 1):
                game.spawn(kind)
                game.foes[-1].x = 160.0
                game.foes[-1].y = 150.0
            game.rocks = [[160.0, 150.0, -70, 12, sprite, None]]
            game.drift(DT)
            for foe in game.foes:
                self.assertLessEqual(foe.y + foe.h, roof)
            self.assertLessEqual(game.rocks[0][1] + sprite.height, roof)

    def test_overflying_first_tunnel_leaves_backup_usable(self):
        first, backup = self.offer_tunnels()
        self.fly_to(first.end + 16)
        self.assertFalse(first.fuelled)
        self.assertEqual(self.game.score, 0)
        self.assertLess(self.game.fuel, 0.29)
        self.fly_to(backup.end + 16, through=backup)
        self.assertTrue(backup.fuelled)
        self.assertEqual(self.game.score, 1000)

    def test_missing_both_tunnels_does_not_offer_a_third(self):
        _, backup = self.offer_tunnels()
        self.fly_to(backup.end + 300)
        self.assertFalse(self.game.land.tunnels)
        self.assertLess(self.game.fuel, 0.29)
        self.assertEqual(self.game.score, 0)
        self.game.fuel = DT / 270
        self.game.play(DT)
        self.assertEqual(self.game.message, "OUT OF FUEL")

    def test_missing_the_third_tier_tunnel_runs_out_of_fuel(self):
        game = self.game
        game.tunnels_done = 2
        (tunnel,) = self.offer_tunnels()
        self.assertEqual(game.message, "LOW FUEL: TUNNEL AHEAD")
        self.fly_to(tunnel.end + 300)
        for _ in range(int(game.fuel * self.app.FUEL_SECONDS / DT) + 2):
            game.play(DT)
            self.assertFalse(game.land.tunnels)
            if game.phase != self.app.PLAY:
                break
            game.drift(DT)
        self.assertEqual(game.phase, self.app.DYING)
        self.assertEqual(game.message, "OUT OF FUEL")
        self.assertEqual(game.score, 0)

    def test_refuelling_at_the_third_tier_offers_one_tunnel_again(self):
        game = self.game
        game.tunnels_done = 2
        (tunnel,) = self.offer_tunnels()
        self.fly_to(tunnel.end + 16, through=tunnel)
        self.assertTrue(tunnel.fuelled)
        self.assertEqual(game.score, 3000)
        self.fly_to(tunnel.end + 300)
        (next_tunnel,) = self.offer_tunnels()
        self.assertEqual(next_tunnel.kind, tunnel.kind)

    def test_tunnels_are_only_offered_below_thirty_percent(self):
        self.game.fuel = 0.31
        self.game.play(DT)
        self.assertFalse(self.game.land.tunnels)
        self.assertEqual(len(self.offer_tunnels()), 2)

    def test_structure_blocks_laser_without_damage_and_recolours_with_ground(self):
        game, terrain = self.game, self.terrain
        land, ship = game.land, game.ship
        number = next(i for i, parts in enumerate(land.structures) if parts)
        parts = land.structures[number]
        x, y, width, height = min(parts, key=lambda part: part[1])
        left = number * terrain.TILE_W + x
        ship.y = terrain.TOP + y + height // 2 - 6
        game.level = 2
        game.tint = 0
        game.spawn(self.foes.SWOOPER)
        foe = game.foes[0]
        foe.x, foe.y = left + width + 4, ship.y

        for _ in range(2):
            game.shoot()
            self.assertLessEqual(left, game.beam)
            self.assertLess(game.beam, left + width)
            self.assertEqual((foe.hits, game.score, game.sparks), (2, 0, []))
            self.assertEqual(land.structures[number], parts)

        self.assertTrue(land.hits(left, ship.y + 6, left + 1, ship.y + 7))
        self.assertFalse(land.hits(left, terrain.TOP + y - 2, left + 1, terrain.TOP + y - 1))

        tile = land.tiles[number]
        painted = {}
        tile.rectangle.side_effect = lambda *part: painted.__setitem__(part, tile.pen)
        pens = self.app.ground_pens(2)
        land.recolour(pens)
        self.assertTrue(all(painted[part] == pens[0] for part in parts))
        self.assertEqual(land.structures[number], parts)

    def test_scrolling_recycles_structures_and_keeps_tunnel_approaches_clear(self):
        terrain, land = self.terrain, self.game.land
        land.add_tunnels(0)
        tunnels = land.tunnels
        width = terrain.TILE_W
        seen = set()
        while land.camera < tunnels[-1].end + 32 * width:
            number = land.next_tile
            land.scroll(width)
            parts = land.structures[number % terrain.TILES]
            tile_x = number * width
            if any(tile_x + width > tunnel.start - 100 and tile_x < tunnel.end + 40
                   for tunnel in tunnels):
                self.assertFalse(parts)
            if parts:
                seen.add(tuple((x, w, h) for x, _, w, h in parts[1:]))
        self.assertEqual(len(seen), 4)

    def test_unarmed_enemies_ignore_the_player_and_keep_their_height_when_wrapping(self):
        game, foes = self.game, self.foes

        def flight(kind, ship_y):
            game.foes.clear()
            game.tint = 0
            foes.random.seed(7)
            game.spawn(kind)
            foe = game.foes[0]
            game.ship.y = ship_y
            path, wraps = [], 0
            for _ in range(400):
                before = foe.x, foe.y
                foe.update(DT, game.ship, foes.SKY_BOTTOM, game.shots)
                path.append((foe.x, foe.y))
                if foe.x == foes.RIGHT and before[0] < 0:
                    wraps += 1
                    self.assertLess(abs(foe.y - before[1]), 55 * DT + 0.01)
            self.assertGreater(wraps, 1)
            return path

        for kind in (foes.SWOOPER, foes.DART, foes.SAUCER, foes.SATELLITE):
            with self.subTest(kind=kind):
                self.assertEqual(flight(kind, 5.0), flight(kind, 145.0))
        self.assertEqual(len({y for _, y in flight(foes.DART, 5.0)}), 1)
        heights = [y for _, y in flight(foes.SWOOPER, 5.0)]
        self.assertGreater(max(heights) - min(heights), 30)

    def test_ram_costs_a_ship_without_destroying_the_enemy_for_points(self):
        game = self.game
        game.level = 2
        game.wave = self.foes.SWOOPER
        game.tint = 0
        game.shield = 0
        game.spawn(self.foes.SWOOPER)
        enemy = game.foes[0]
        enemy.x, enemy.y = game.ship.x, game.ship.y
        game.play(DT)
        self.assertEqual(game.phase, self.app.DYING)
        self.assertEqual(game.score, 0)
        game.after_crash()
        self.assertEqual(game.to_spawn, 1)
        self.assertEqual(game.reserve(), 3)
        game.direct(DT)
        self.assertEqual(game.wave, self.foes.SWOOPER)

    def test_shooting_last_enemy_on_fatal_frame_clears_wave_and_shows_beam(self):
        game = self.game
        game.wave = self.foes.DART
        game.tint = 0
        game.spawn(self.foes.DART)
        dart = game.foes[0]
        dart.x, dart.y = game.ship.x + 60, game.ship.y
        game.land.beam_end = Mock(return_value=250)
        game.land.hits = Mock(return_value=True)
        badge = self.runtime["badge"]
        badge.pad.held.side_effect = lambda button: button is self.app.FIRE
        game.play(DT)
        self.assertEqual((game.phase, game.score, game.foes), (self.app.DYING, 150, []))

        screen = self.runtime["screen"]
        screen.measure_text.return_value = (0, 0)
        screen.rectangle.reset_mock()
        game.draw()
        x = int(game.ship.x) + game.ship.w
        self.assertIn((x, int(game.ship.y) + 5, game.beam - x, 2),
                      [call.args for call in screen.rectangle.call_args_list])

        badge.pad.held.side_effect = None
        badge.ticks_delta = 50
        while game.phase == self.app.DYING:
            game.update()
        self.assertIsNone(game.beam)
        game.spawn_wait = 0
        game.direct(DT)
        self.assertEqual((game.wave, game.to_spawn), (self.foes.STRIKER, 4))

    def test_laser_hits_nearest_target_before_wall_or_other_objects(self):
        game = self.game
        game.level = 2
        game.tint = 0
        game.spawn(self.foes.SWOOPER)
        game.spawn(self.foes.SWOOPER)
        front, rear = game.foes
        front.x, rear.x = 100, 102
        front.y = rear.y = game.ship.y
        rock = [101, game.ship.y, 0, 0, self.app.rock_sprites[0][0], self.app.ROCK_PENS[0]]
        game.rocks.append(rock)
        game.land.beam_end = Mock(return_value=101)
        game.shoot()
        self.assertEqual((front.hits, rear.hits), (1, 2))
        self.assertIn(rock, game.rocks)
        self.assertEqual(game.beam, 101)

    def test_ship_outline_flashes_red_until_laser_cools(self):
        game = self.game
        game.shield = 0
        screen = self.runtime["screen"]
        screen.measure_text.return_value = (0, 0)

        def draw_at(clock):
            game.clock = clock
            screen.blit.reset_mock()
            game.draw()
            pos = (int(game.ship.x), int(game.ship.y))
            return next(sprite.pixels for sprite, xy in (call.args for call in screen.blit.call_args_list)
                        if xy == pos)

        game.heat = self.app.HOT - 1
        normal = draw_at(0.25)
        game.heat = self.app.HOT
        warning = draw_at(0.25)
        self.assertEqual(normal[(2, 0)], self.app.GREEN)
        self.assertEqual(warning[(2, 0)], self.app.RED)
        self.assertEqual(warning[(4, 6)], self.app.GREEN)
        self.assertEqual(warning[(20, 6)], self.app.WHITE)
        self.assertEqual(warning.keys(), normal.keys())
        self.assertEqual(draw_at(0.4), normal)

        game.play(DT)
        self.assertEqual(draw_at(0.58), normal)

    def test_hud_shows_actual_reserves_when_icons_would_overflow(self):
        self.game.add_score(5000)
        self.game.hud.draw(self.game)
        self.assertIn("x5", [call.args[0] for call in self.game.hud.panel.text.call_args_list])
