"""Comprehensive automated tests for Geometry Dash Terminal."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path

from engine.autoplay import AutoplayBot
from engine.levels import (
    EndlessGenerator,
    THEME_STEREO_A,
    THEME_STEREO_B,
    get_all_levels,
)
from engine.particles import ParticleSystem
from engine.physics import apply_dive_input, apply_jump_input, step_physics
from engine.renderer import Renderer, get_icon_style, get_palette
from engine.save import SaveData
from engine.types import (
    GameMode,
    LevelData,
    Obstacle,
    ObstacleKind,
    PlayerState,
)
from game import GeometryDashGame


def _make_test_level(obstacles: list[Obstacle], length: float = 100.0) -> LevelData:
    return LevelData(
        id="test",
        name="Test",
        difficulty="TEST",
        stars=1,
        bpm=120,
        length=length,
        theme=THEME_STEREO_A,
        secondary_theme=THEME_STEREO_B,
        obstacles=obstacles,
    )


class TestPhysics(unittest.TestCase):
    def test_cube_jump_and_land(self) -> None:
        lvl = _make_test_level([])
        p = PlayerState()
        apply_jump_input(p)
        step_physics(p, lvl, 1 / 60)
        self.assertFalse(p.on_ground)
        self.assertGreater(p.vy, 15.0)
        self.assertEqual(p.jumps, 1)

        peak_y = p.y
        for _ in range(40):
            step_physics(p, lvl, 1 / 60)
            peak_y = max(peak_y, p.y)

        self.assertGreater(peak_y, 2.0)
        self.assertTrue(p.on_ground)
        self.assertAlmostEqual(p.y, 0.0, places=3)

    def test_spike_collision_kills(self) -> None:
        lvl = _make_test_level([Obstacle(5.0, 0.0, ObstacleKind.SPIKE)])
        p = PlayerState()
        for _ in range(60):
            step_physics(p, lvl, 1 / 60)
            if not p.alive:
                break
        self.assertFalse(p.alive)

    def test_block_side_crash_vs_top_land(self) -> None:
        # Side crash
        lvl_wall = _make_test_level([Obstacle(5.0, 0.0, ObstacleKind.BLOCK)])
        p1 = PlayerState()
        for _ in range(60):
            step_physics(p1, lvl_wall, 1 / 60)
            if not p1.alive:
                break
        self.assertFalse(p1.alive)

        # Safe landing on top of elevated platform
        lvl_plat = _make_test_level([Obstacle(x, 0.0, ObstacleKind.BLOCK) for x in range(3, 12)])
        p2 = PlayerState(x=2.0, y=1.5, vy=0.0, on_ground=False)
        for _ in range(35):
            step_physics(p2, lvl_plat, 1 / 60)
        self.assertTrue(p2.alive)
        self.assertTrue(p2.on_ground)
        self.assertAlmostEqual(p2.y, 1.0, places=3)

    def test_pad_on_top_of_block_launches_cleanly(self) -> None:
        obs = [
            Obstacle(4.0, 1.0, ObstacleKind.BLOCK),
            Obstacle(5.0, 1.0, ObstacleKind.BLOCK),
            Obstacle(6.0, 1.0, ObstacleKind.BLOCK),
            Obstacle(6.0, 2.0, ObstacleKind.PAD_PINK, 1.0, 0.5),
        ]
        lvl = _make_test_level(obs)
        p = PlayerState(x=4.2, y=2.0, vy=0.0, on_ground=True)
        pad_seen = False
        peak_y = p.y
        for _ in range(45):
            evs = step_physics(p, lvl, 1 / 60)
            peak_y = max(peak_y, p.y)
            if any(e.kind == "pad" for e in evs):
                pad_seen = True
        self.assertTrue(pad_seen)
        self.assertTrue(p.alive)
        self.assertGreater(peak_y, 4.0)

    def test_jump_orb_midair_activation(self) -> None:
        lvl = _make_test_level([Obstacle(3.0, 2.0, ObstacleKind.ORB_YELLOW)])
        p = PlayerState(x=2.8, y=2.0, vy=-5.0, on_ground=False)
        apply_jump_input(p)
        evs = step_physics(p, lvl, 1 / 60)
        self.assertTrue(any(e.kind == "orb" for e in evs))
        self.assertGreater(p.vy, 15.0)
        self.assertTrue(lvl.obstacles[0].triggered)

    def test_portals_switch_mode_gravity_and_speed(self) -> None:
        obs = [
            Obstacle(3.0, 0.0, ObstacleKind.PORTAL_SHIP, 1.0, 5.0),
            Obstacle(6.0, 0.0, ObstacleKind.PORTAL_GRAV_UP, 1.0, 9.0),
            Obstacle(9.0, 0.0, ObstacleKind.PORTAL_SPEED_2, 1.0, 9.0),
            Obstacle(12.0, 0.0, ObstacleKind.PORTAL_CUBE, 1.0, 9.0),
            Obstacle(15.0, 0.0, ObstacleKind.PORTAL_GRAV_DOWN, 1.0, 9.0),
        ]
        lvl = _make_test_level(obs)
        p = PlayerState()
        modes_seen: set[GameMode] = set()
        gravs_seen: set[int] = set()
        for _ in range(130):
            if p.mode == GameMode.SHIP:
                apply_dive_input(p)
            step_physics(p, lvl, 1 / 60)
            modes_seen.add(p.mode)
            gravs_seen.add(p.gravity_dir)
        self.assertTrue(p.alive)
        self.assertEqual(modes_seen, {GameMode.CUBE, GameMode.SHIP})
        self.assertEqual(gravs_seen, {1, -1})
        self.assertGreater(p.speed_mult, 1.2)


class TestLevelsAndEndless(unittest.TestCase):
    def test_all_handcrafted_levels_are_100_percent_completable(self) -> None:
        for lvl in get_all_levels():
            with self.subTest(level=lvl.name):
                p = PlayerState()
                bot = AutoplayBot()
                for _ in range(3600):
                    if not p.alive or p.won:
                        break
                    j, d = bot.decide(p, lvl)
                    if j:
                        apply_jump_input(p)
                    elif d:
                        apply_dive_input(p)
                    step_physics(p, lvl, 1 / 60)
                self.assertTrue(p.won, f"{lvl.name} failed at x={p.x:.1f}/{lvl.length:.1f}")
                self.assertTrue(p.alive)

    def test_endless_generator_streams_and_prunes(self) -> None:
        gen = EndlessGenerator(seed=42)
        lvl = gen.create_level()
        self.assertTrue(lvl.endless)
        self.assertGreater(len(lvl.obstacles), 0)

        gen.ensure_ahead(lvl, 250.0)
        self.assertGreater(gen.cursor_x, 300.0)
        # Old obstacles before x=226 should be pruned
        self.assertTrue(all(o.x + o.w >= 226.0 for o in lvl.obstacles))


class TestRendererAndSave(unittest.TestCase):
    def test_renderer_all_screens_and_sizes(self) -> None:
        levels = get_all_levels()
        save = SaveData()
        particles = ParticleSystem()
        icon = get_icon_style(save.icon_id)
        palette = get_palette(save.palette_id)

        for ascii_only in (False, True):
            for w, h in ((56, 55), (80, 24), (120, 36)):
                r = Renderer(w, h, ascii_only=ascii_only, no_bg=(w == 56))
                p = PlayerState(x=25.0, y=1.2)
                particles.emit_burst(25.0, 1.2, (255, 220, 60), count=8)

                frames = [
                    r.render_main_menu(0, 1.5, save, levels[0], p, particles),
                    r.render_level_select(levels, 1, True, False, save, 2.0),
                    r.render_customize(2, 3, 1, 2.5),
                    r.render_help(),
                    r.render_game(
                        levels[0], p, particles, 3.0, 2, 42, True, [], False,
                        icon, palette, toast_text="SHIP MODE", paused=False,
                    ),
                    r.render_game(
                        levels[0], PlayerState(x=130.0, y=4.0, mode=GameMode.SHIP),
                        particles, 4.0, 3, 55, False, [], False, icon, palette, paused=True,
                    ),
                    r.render_game(
                        levels[0], PlayerState(x=256.0, y=0.0, won=True),
                        particles, 5.0, 4, 100, False, [], False, icon, palette,
                        won_overlay=True, new_best=True,
                    ),
                    r.render_too_small(50, 14),
                ]
                for frame in frames:
                    self.assertIn("\x1b[H", frame)
                    self.assertTrue(frame.endswith("\x1b[0m"))

    def test_save_data_roundtrip(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "save.json"
            s = SaveData(icon_id="diamond", palette_id="magenta")
            s.levels["stereo_terminal"] = s.get_level("stereo_terminal")
            s.levels["stereo_terminal"].best_normal = 77
            s.levels["stereo_terminal"].completed = False
            s.endless_best = 420
            s.save(path)

            loaded = SaveData.load(path)
            self.assertEqual(loaded.icon_id, "diamond")
            self.assertEqual(loaded.palette_id, "magenta")
            self.assertEqual(loaded.endless_best, 420)
            self.assertEqual(loaded.get_level("stereo_terminal").best_normal, 77)

    def test_practice_checkpoint_save_and_restore(self) -> None:
        g = GeometryDashGame(start_level="1", start_practice=True)
        g.player.x = 55.0
        g.player.y = 2.5
        g.player.mode = GameMode.SHIP
        g._place_checkpoint()
        self.assertEqual(len(g.checkpoints), 1)

        g.player.x = 90.0
        g.player.alive = False
        g._respawn(from_checkpoint=True)
        self.assertTrue(g.player.alive)
        self.assertAlmostEqual(g.player.x, 55.0)
        self.assertAlmostEqual(g.player.y, 2.5)
        self.assertEqual(g.player.mode, GameMode.SHIP)

        g._remove_checkpoint()
        self.assertEqual(len(g.checkpoints), 0)

    def test_sgr_touch_decode(self) -> None:
        from engine.terminal import Terminal

        # Left tap press (M) emits TAP, release (m) is ignored, arrows still work
        keys = Terminal.decode_input(b"\x1b[<0;25;12M\x1b[<0;25;12m\x1b[A ")
        self.assertEqual(keys, ["TAP", "UP", "SPACE"])


if __name__ == "__main__":
    unittest.main()
