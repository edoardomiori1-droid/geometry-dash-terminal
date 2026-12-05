"""Main game controller, state machine, and 60 FPS loop for Geometry Dash Terminal."""

from __future__ import annotations

import random
import time
from enum import Enum, auto
from typing import Optional

from engine.autoplay import AutoplayBot
from engine.levels import (
    EndlessGenerator,
    build_stereo_terminal,
    get_all_levels,
    get_level_by_id,
)
from engine.particles import ParticleSystem
from engine.physics import apply_dive_input, apply_jump_input, step_physics
from engine.renderer import Renderer, get_icon_style, get_palette
from engine.save import SaveData
from engine.terminal import Terminal
from engine.types import (
    ICON_STYLES,
    PLAYER_PALETTES,
    RGB,
    Checkpoint,
    GameMode,
    LevelData,
    PlayerState,
)


class Screen(Enum):
    MAIN_MENU = auto()
    LEVEL_SELECT = auto()
    CUSTOMIZE = auto()
    HELP = auto()
    PLAYING = auto()


class GeometryDashGame:
    """Top-level interactive terminal application."""

    def __init__(
        self,
        fps: int = 60,
        ascii_only: bool = False,
        no_bg: bool = False,
        start_level: Optional[str] = None,
        start_endless: bool = False,
        start_practice: bool = False,
        start_autoplay: bool = False,
    ) -> None:
        self.fps = max(20, min(120, fps))
        self.ascii_only = ascii_only
        self.no_bg = no_bg
        self.save = SaveData.load()
        self.levels = get_all_levels()

        self.screen = Screen.MAIN_MENU
        self.running = True
        self.elapsed = 0.0

        # Menu cursors
        self.menu_idx = 0
        self.level_idx = 0
        self.select_practice = start_practice
        self.select_autoplay = False
        self.pause_idx = 0

        # Customize state
        self.cust_row = 0
        self.cust_icon_idx = next(
            (i for i, s in enumerate(ICON_STYLES) if s.id == self.save.icon_id), 0
        )
        self.cust_pal_idx = next(
            (i for i, p in enumerate(PLAYER_PALETTES) if p.id == self.save.palette_id), 0
        )

        # Live background demo for Main Menu
        self.demo_level = build_stereo_terminal()
        self.demo_player = PlayerState()
        self.demo_particles = ParticleSystem(max_particles=90)
        self.demo_bot = AutoplayBot()

        # Active gameplay state
        self.level: LevelData = build_stereo_terminal()
        self.endless_gen: Optional[EndlessGenerator] = None
        self.player = PlayerState()
        self.particles = ParticleSystem(max_particles=180)
        self.bot = AutoplayBot()
        self.practice_mode = False
        self.autoplay_mode = False
        self.checkpoints: list[Checkpoint] = []
        self.attempt = 1
        self.paused = False
        self.won_overlay = False
        self.new_best = False
        self.death_timer = 0.0
        self.shake_timer = 0.0
        self.firework_timer = 0.0
        self.toast_text = ""
        self.toast_color: RGB = (255, 255, 255)
        self.toast_timer = 0.0

        # CLI direct-launch shortcuts
        if start_endless:
            self._start_endless(autoplay=start_autoplay)
        elif start_level is not None:
            idx = self._resolve_level_index(start_level)
            self.level_idx = idx
            self._start_level(self.levels[idx].id, practice=start_practice, autoplay=start_autoplay)

    def _resolve_level_index(self, query: str) -> int:
        q = query.strip().lower()
        if q.isdigit():
            num = int(q)
            if 1 <= num <= len(self.levels):
                return num - 1
        for i, lvl in enumerate(self.levels):
            if q == lvl.id.lower() or q in lvl.name.lower():
                return i
        return 0

    def _show_toast(self, text: str, color: RGB = (255, 255, 255), duration: float = 1.15) -> None:
        self.toast_text = text
        self.toast_color = color
        self.toast_timer = duration

    def _start_level(self, level_id: str, practice: bool = False, autoplay: bool = False) -> None:
        self.level = get_level_by_id(level_id)
        self.endless_gen = None
        self.practice_mode = practice and not autoplay
        self.autoplay_mode = autoplay
        self.checkpoints.clear()
        self.attempt = 1
        self.paused = False
        self.won_overlay = False
        self.new_best = False
        self.screen = Screen.PLAYING
        self._respawn(from_checkpoint=False)
        if autoplay:
            self._show_toast("AI AUTOPLAY DEMO", (80, 235, 255), 1.6)
        elif self.practice_mode:
            self._show_toast("PRACTICE MODE — Z: CHECKPOINT", (85, 255, 150), 1.8)

    def _start_endless(self, autoplay: bool = False) -> None:
        self.endless_gen = EndlessGenerator()
        self.level = self.endless_gen.create_level()
        self.practice_mode = False
        self.autoplay_mode = autoplay
        self.checkpoints.clear()
        self.attempt = 1
        self.paused = False
        self.won_overlay = False
        self.new_best = False
        self.screen = Screen.PLAYING
        self._respawn(from_checkpoint=False)
        self._show_toast("ENDLESS DASH — SURVIVE!", (255, 220, 75), 1.6)

    def _reset_obstacles(self, min_x: float = -10.0) -> None:
        for obs in self.level.obstacles:
            if obs.x + obs.w >= min_x:
                obs.triggered = False

    def _respawn(self, from_checkpoint: bool) -> None:
        self.particles.clear()
        self.death_timer = 0.0
        self.shake_timer = 0.0
        self.won_overlay = False

        if from_checkpoint and self.practice_mode and self.checkpoints:
            cp = self.checkpoints[-1]
            self.player = PlayerState(
                x=cp.x,
                y=cp.y,
                vy=cp.vy,
                mode=cp.mode,
                gravity_dir=cp.gravity_dir,
                speed_mult=cp.speed_mult,
                rotation=cp.rotation,
                on_ground=False,
            )
            self._reset_obstacles(min_x=cp.x - 1.5)
        else:
            if self.level.endless:
                self.endless_gen = EndlessGenerator()
                self.level = self.endless_gen.create_level()
            else:
                self._reset_obstacles()
            self.player = PlayerState()

    def _place_checkpoint(self) -> None:
        if not self.practice_mode or not self.player.alive:
            return
        cp = Checkpoint(
            x=self.player.x,
            y=self.player.y,
            vy=self.player.vy,
            mode=self.player.mode,
            gravity_dir=self.player.gravity_dir,
            speed_mult=self.player.speed_mult,
            rotation=self.player.rotation,
        )
        self.checkpoints.append(cp)
        self.particles.emit_burst(self.player.x, self.player.y, (80, 255, 150), count=10)
        self._show_toast(f"◆ CHECKPOINT #{len(self.checkpoints)} SET", (85, 255, 150), 0.9)

    def _remove_checkpoint(self) -> None:
        if not self.practice_mode or not self.checkpoints:
            return
        self.checkpoints.pop()
        self._show_toast("CHECKPOINT REMOVED", (255, 185, 90), 0.85)

    def run(self) -> None:
        """Run the interactive terminal game loop."""
        with Terminal() as term:
            renderer = Renderer(
                term.width,
                term.height,
                ascii_only=self.ascii_only,
                no_bg=self.no_bg,
            )
            frame_dt = 1.0 / self.fps
            last_time = time.perf_counter()

            while self.running:
                now = time.perf_counter()
                dt = min(0.05, max(0.001, now - last_time))
                last_time = now
                self.elapsed += dt

                if term.consume_resize():
                    renderer.resize(term.width, term.height)

                keys = term.poll_keys()
                if "CTRL_C" in keys:
                    break

                self._handle_input(keys)
                self._update(dt)

                if term.width < 44 or term.height < 18:
                    frame = renderer.render_too_small(term.width, term.height)
                else:
                    frame = self._render(renderer)
                term.write(frame)

                # Frame rate pacing
                work_time = time.perf_counter() - now
                sleep_time = frame_dt - work_time
                if sleep_time > 0.001:
                    time.sleep(sleep_time)

    # ── Input Dispatch ──────────────────────────────────────────────────────

    def _handle_input(self, keys: list[str]) -> None:
        if not keys:
            return

        if self.screen == Screen.MAIN_MENU:
            for k in keys:
                if k in ("q", "ESC"):
                    self.running = False
                elif k in ("UP", "w"):
                    self.menu_idx = (self.menu_idx - 1) % 6
                elif k in ("DOWN", "s"):
                    self.menu_idx = (self.menu_idx + 1) % 6
                elif k in ("ENTER", "SPACE", "TAP"):
                    if self.menu_idx == 0:
                        self.select_autoplay = False
                        self.screen = Screen.LEVEL_SELECT
                    elif self.menu_idx == 1:
                        self._start_endless(autoplay=False)
                    elif self.menu_idx == 2:
                        self.screen = Screen.CUSTOMIZE
                    elif self.menu_idx == 3:
                        self.select_autoplay = True
                        self.screen = Screen.LEVEL_SELECT
                    elif self.menu_idx == 4:
                        self.screen = Screen.HELP
                    elif self.menu_idx == 5:
                        self.running = False

        elif self.screen == Screen.LEVEL_SELECT:
            for k in keys:
                if k in ("ESC", "q", "BACKSPACE"):
                    self.screen = Screen.MAIN_MENU
                elif k in ("LEFT", "a"):
                    self.level_idx = (self.level_idx - 1) % len(self.levels)
                elif k in ("RIGHT", "d"):
                    self.level_idx = (self.level_idx + 1) % len(self.levels)
                elif k == "p" and not self.select_autoplay:
                    self.select_practice = not self.select_practice
                elif k in ("ENTER", "SPACE", "TAP"):
                    lvl = self.levels[self.level_idx]
                    self._start_level(
                        lvl.id,
                        practice=self.select_practice,
                        autoplay=self.select_autoplay,
                    )

        elif self.screen == Screen.CUSTOMIZE:
            for k in keys:
                if k in ("ESC", "ENTER", "q", "BACKSPACE"):
                    self.save.icon_id = ICON_STYLES[self.cust_icon_idx].id
                    self.save.palette_id = PLAYER_PALETTES[self.cust_pal_idx].id
                    self.save.save()
                    self.screen = Screen.MAIN_MENU
                elif k in ("UP", "DOWN", "w", "s", "TAB"):
                    self.cust_row = 1 - self.cust_row
                elif k in ("LEFT", "a"):
                    if self.cust_row == 0:
                        self.cust_icon_idx = (self.cust_icon_idx - 1) % len(ICON_STYLES)
                    else:
                        self.cust_pal_idx = (self.cust_pal_idx - 1) % len(PLAYER_PALETTES)
                elif k in ("RIGHT", "d"):
                    if self.cust_row == 0:
                        self.cust_icon_idx = (self.cust_icon_idx + 1) % len(ICON_STYLES)
                    else:
                        self.cust_pal_idx = (self.cust_pal_idx + 1) % len(PLAYER_PALETTES)

        elif self.screen == Screen.HELP:
            for k in keys:
                if k in ("ESC", "ENTER", "SPACE", "TAP", "q", "BACKSPACE"):
                    self.screen = Screen.MAIN_MENU

        elif self.screen == Screen.PLAYING:
            self._handle_playing_input(keys)

    def _handle_playing_input(self, keys: list[str]) -> None:
        if self.won_overlay:
            for k in keys:
                if k in ("ESC", "q"):
                    self.screen = Screen.LEVEL_SELECT if not self.level.endless else Screen.MAIN_MENU
                elif k == "r":
                    self._start_level(self.level.id, practice=self.practice_mode, autoplay=self.autoplay_mode)
                elif k in ("ENTER", "SPACE", "TAP"):
                    if self.level.endless:
                        self._start_endless(autoplay=self.autoplay_mode)
                    else:
                        self.level_idx = (self.level_idx + 1) % len(self.levels)
                        self._start_level(
                            self.levels[self.level_idx].id,
                            practice=self.practice_mode,
                            autoplay=self.autoplay_mode,
                        )
            return

        if self.paused:
            for k in keys:
                if k in ("ESC", "p"):
                    self.paused = False
                elif k in ("UP", "w"):
                    self.pause_idx = (self.pause_idx - 1) % 4
                elif k in ("DOWN", "s"):
                    self.pause_idx = (self.pause_idx + 1) % 4
                elif k in ("ENTER", "SPACE"):
                    if self.pause_idx == 0:
                        self.paused = False
                    elif self.pause_idx == 1:
                        if not self.level.endless and not self.autoplay_mode:
                            self.practice_mode = not self.practice_mode
                            self.checkpoints.clear()
                            self.paused = False
                            msg = "PRACTICE MODE ON" if self.practice_mode else "NORMAL MODE"
                            self._show_toast(msg, (85, 255, 150) if self.practice_mode else (100, 220, 255), 1.1)
                        else:
                            self.paused = False
                    elif self.pause_idx == 2:
                        self.paused = False
                        self.checkpoints.clear()
                        self.attempt += 1
                        self._respawn(from_checkpoint=False)
                    elif self.pause_idx == 3:
                        self.paused = False
                        self.screen = Screen.MAIN_MENU
            return

        # Active play controls
        for k in keys:
            if k in ("ESC", "p"):
                if self.autoplay_mode:
                    self.screen = Screen.MAIN_MENU
                else:
                    self.paused = True
                    self.pause_idx = 0
                return
            if k == "q" and self.autoplay_mode:
                self.screen = Screen.MAIN_MENU
                return
            if k == "r":
                self.attempt += 1
                self._respawn(from_checkpoint=self.practice_mode and bool(self.checkpoints))
                return
            if not self.autoplay_mode:
                if k in ("SPACE", "UP", "w", "TAP"):
                    apply_jump_input(self.player)
                elif k in ("DOWN", "s", "TAP_RIGHT"):
                    apply_dive_input(self.player)
                elif k in ("z", "c") and self.practice_mode:
                    self._place_checkpoint()
                elif k == "x" and self.practice_mode:
                    self._remove_checkpoint()

    # ── Simulation Update ───────────────────────────────────────────────────

    def _update(self, dt: float) -> None:
        if self.screen == Screen.MAIN_MENU:
            self._update_menu_demo(dt)
            return

        if self.screen != Screen.PLAYING or self.paused:
            return

        if self.toast_timer > 0.0:
            self.toast_timer = max(0.0, self.toast_timer - dt)
            if self.toast_timer <= 0.0:
                self.toast_text = ""

        if self.shake_timer > 0.0:
            self.shake_timer = max(0.0, self.shake_timer - dt)

        self.particles.update(dt)

        if self.won_overlay:
            self.firework_timer -= dt
            if self.firework_timer <= 0.0:
                self.firework_timer = 0.42
                fx = self.player.x + random.uniform(-3.0, 9.0)
                fy = random.uniform(2.5, 7.5)
                self.particles.emit_firework(fx, fy)
            return

        # Handle death animation -> auto-respawn
        if not self.player.alive:
            self.death_timer -= dt
            if self.death_timer <= 0.0:
                self.attempt += 1
                self._respawn(from_checkpoint=self.practice_mode and bool(self.checkpoints))
            return

        # Stream endless chunks ahead
        if self.level.endless and self.endless_gen is not None:
            self.endless_gen.ensure_ahead(self.level, self.player.x)

        # Autoplay AI input
        if self.autoplay_mode:
            want_jump, want_dive = self.bot.decide(self.player, self.level)
            if want_jump:
                apply_jump_input(self.player)
            elif want_dive:
                apply_dive_input(self.player)

        palette = get_palette(self.save.palette_id)
        events = step_physics(self.player, self.level, dt)

        # Process physics events into particles, toasts, and save updates
        for ev in events:
            if ev.kind == "jump":
                self.particles.emit_jump(ev.x, ev.y, palette.glow, self.player.gravity_dir)
            elif ev.kind in ("pad", "orb"):
                self.particles.emit_burst(ev.x, ev.y, ev.color, count=14)
                if ev.label:
                    self._show_toast(f"✦ {ev.label} ✦", ev.color, 0.9)
            elif ev.kind == "portal":
                self.particles.emit_burst(ev.x, ev.y, ev.color, count=18)
                if ev.label:
                    self._show_toast(f"✦ {ev.label} ✦", ev.color, 1.1)
            elif ev.kind == "death":
                self.particles.emit_death(ev.x, ev.y, palette.primary, palette.secondary)
                self.death_timer = 0.56
                self.shake_timer = 0.24
                if not self.autoplay_mode:
                    if self.level.endless:
                        self.save.record_endless(int(self.player.x), self.player.jumps)
                    else:
                        pct = int((self.player.x / max(1.0, self.level.length)) * 100.0)
                        self.save.record_attempt(
                            self.level.id, pct, self.practice_mode, False, self.player.jumps
                        )
            elif ev.kind == "win":
                self.won_overlay = True
                self.firework_timer = 0.05
                self.particles.emit_firework(self.player.x + 2.0, 5.0)
                if not self.autoplay_mode:
                    self.new_best = self.save.record_attempt(
                        self.level.id, 100, self.practice_mode, True, self.player.jumps
                    )
                else:
                    self._show_toast("AI DEMO COMPLETE!", (100, 255, 160), 2.5)

        if self.player.alive and not self.player.won:
            trail_col = (255, 195, 70) if self.player.mode == GameMode.SHIP else palette.glow
            self.particles.emit_trail(
                self.player.x,
                self.player.y,
                trail_col,
                dt,
                is_ship=self.player.mode == GameMode.SHIP,
                on_ground=self.player.on_ground,
                gravity_dir=self.player.gravity_dir,
            )

    def _update_menu_demo(self, dt: float) -> None:
        self.demo_particles.update(dt)
        if not self.demo_player.alive or self.demo_player.won:
            self.demo_level = build_stereo_terminal()
            self.demo_player = PlayerState()
            self.demo_particles.clear()
            return
        j, d = self.demo_bot.decide(self.demo_player, self.demo_level)
        if j:
            apply_jump_input(self.demo_player)
        elif d:
            apply_dive_input(self.demo_player)
        events = step_physics(self.demo_player, self.demo_level, dt)
        pal = get_palette(self.save.palette_id)
        for ev in events:
            if ev.kind == "jump":
                self.demo_particles.emit_jump(ev.x, ev.y, pal.glow, self.demo_player.gravity_dir)
            elif ev.kind in ("pad", "orb", "portal"):
                self.demo_particles.emit_burst(ev.x, ev.y, ev.color, count=10)
        self.demo_particles.emit_trail(
            self.demo_player.x,
            self.demo_player.y,
            pal.glow,
            dt,
            is_ship=self.demo_player.mode == GameMode.SHIP,
            on_ground=self.demo_player.on_ground,
            gravity_dir=self.demo_player.gravity_dir,
        )

    # ── Render Dispatch ─────────────────────────────────────────────────────

    def _render(self, renderer: Renderer) -> str:
        if self.screen == Screen.MAIN_MENU:
            return renderer.render_main_menu(
                self.menu_idx,
                self.elapsed,
                self.save,
                self.demo_level,
                self.demo_player,
                self.demo_particles,
            )
        if self.screen == Screen.LEVEL_SELECT:
            return renderer.render_level_select(
                self.levels,
                self.level_idx,
                self.select_practice,
                self.select_autoplay,
                self.save,
                self.elapsed,
            )
        if self.screen == Screen.CUSTOMIZE:
            return renderer.render_customize(
                self.cust_icon_idx,
                self.cust_pal_idx,
                self.cust_row,
                self.elapsed,
            )
        if self.screen == Screen.HELP:
            return renderer.render_help()

        # PLAYING
        icon = get_icon_style(self.save.icon_id)
        palette = get_palette(self.save.palette_id)
        if self.level.endless:
            best = self.save.endless_best
        else:
            lp = self.save.get_level(self.level.id)
            best = lp.best_practice if self.practice_mode else lp.best_normal

        sx = random.randint(-1, 1) if self.shake_timer > 0.0 else 0
        sy = random.randint(-1, 1) if self.shake_timer > 0.05 else 0

        return renderer.render_game(
            level=self.level,
            player=self.player,
            particles=self.particles,
            elapsed=self.elapsed,
            attempt=self.attempt,
            best_pct=best,
            practice_mode=self.practice_mode,
            checkpoints=self.checkpoints,
            autoplay=self.autoplay_mode,
            icon=icon,
            palette=palette,
            toast_text=self.toast_text,
            toast_color=self.toast_color,
            shake_x=sx,
            shake_y=sy,
            paused=self.paused,
            pause_index=self.pause_idx,
            won_overlay=self.won_overlay,
            new_best=self.new_best,
        )
