"""Double-buffered TrueColor ANSI renderer for Geometry Dash Terminal."""

from __future__ import annotations

import math
from typing import Optional

from .particles import ParticleSystem
from .save import SaveData
from .types import (
    ICON_STYLES,
    PLAYER_PALETTES,
    RGB,
    Checkpoint,
    ColorTheme,
    GameMode,
    IconStyle,
    LevelData,
    ObstacleKind,
    PlayerPalette,
    PlayerState,
)

TILE_W = 4
TILE_H = 2


def lerp_rgb(a: RGB, b: RGB, t: float) -> RGB:
    t = max(0.0, min(1.0, t))
    return (
        int(a[0] + (b[0] - a[0]) * t),
        int(a[1] + (b[1] - a[1]) * t),
        int(a[2] + (b[2] - a[2]) * t),
    )


def scale_rgb(c: RGB, factor: float) -> RGB:
    return (
        max(0, min(255, int(c[0] * factor))),
        max(0, min(255, int(c[1] * factor))),
        max(0, min(255, int(c[2] * factor))),
    )


def blend_theme(a: ColorTheme, b: ColorTheme, t: float) -> ColorTheme:
    if t <= 0.001:
        return a
    if t >= 0.999:
        return b
    return ColorTheme(
        name=a.name,
        bg_top=lerp_rgb(a.bg_top, b.bg_top, t),
        bg_bottom=lerp_rgb(a.bg_bottom, b.bg_bottom, t),
        grid=lerp_rgb(a.grid, b.grid, t),
        ground_top=lerp_rgb(a.ground_top, b.ground_top, t),
        ground_fill=lerp_rgb(a.ground_fill, b.ground_fill, t),
        ground_line=lerp_rgb(a.ground_line, b.ground_line, t),
        block_border=lerp_rgb(a.block_border, b.block_border, t),
        block_fill=lerp_rgb(a.block_fill, b.block_fill, t),
        spike_outer=lerp_rgb(a.spike_outer, b.spike_outer, t),
        spike_inner=lerp_rgb(a.spike_inner, b.spike_inner, t),
        accent=lerp_rgb(a.accent, b.accent, t),
    )


class Canvas:
    """2D TrueColor character buffer with fast run-length ANSI serialization."""

    def __init__(self, width: int, height: int) -> None:
        self.width = max(1, width)
        self.height = max(1, height)
        size = self.width * self.height
        self.chars: list[str] = [" "] * size
        self.fgs: list[RGB] = [(255, 255, 255)] * size
        self.bgs: list[RGB] = [(0, 0, 0)] * size
        self.bolds: list[bool] = [False] * size

    def resize(self, width: int, height: int) -> None:
        if width == self.width and height == self.height:
            return
        self.width = max(1, width)
        self.height = max(1, height)
        size = self.width * self.height
        self.chars = [" "] * size
        self.fgs = [(255, 255, 255)] * size
        self.bgs = [(0, 0, 0)] * size
        self.bolds = [False] * size

    def clear(self, bg: RGB = (10, 14, 28), fg: RGB = (230, 235, 250)) -> None:
        size = self.width * self.height
        self.chars = [" "] * size
        self.fgs = [fg] * size
        self.bgs = [bg] * size
        self.bolds = [False] * size

    def put(
        self,
        x: int,
        y: int,
        ch: str,
        fg: Optional[RGB] = None,
        bg: Optional[RGB] = None,
        bold: bool = False,
    ) -> None:
        if 0 <= x < self.width and 0 <= y < self.height:
            idx = y * self.width + x
            self.chars[idx] = ch
            if fg is not None:
                self.fgs[idx] = fg
            if bg is not None:
                self.bgs[idx] = bg
            self.bolds[idx] = bold

    def text(
        self,
        x: int,
        y: int,
        s: str,
        fg: Optional[RGB] = None,
        bg: Optional[RGB] = None,
        bold: bool = False,
    ) -> None:
        if y < 0 or y >= self.height:
            return
        w = self.width
        row_off = y * w
        for i, ch in enumerate(s):
            cx = x + i
            if 0 <= cx < w:
                idx = row_off + cx
                self.chars[idx] = ch
                if fg is not None:
                    self.fgs[idx] = fg
                if bg is not None:
                    self.bgs[idx] = bg
                self.bolds[idx] = bold

    def text_centered(
        self,
        y: int,
        s: str,
        fg: Optional[RGB] = None,
        bg: Optional[RGB] = None,
        bold: bool = False,
    ) -> None:
        x = (self.width - len(s)) // 2
        self.text(x, y, s, fg=fg, bg=bg, bold=bold)

    def fill_rect(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        ch: str = " ",
        fg: Optional[RGB] = None,
        bg: Optional[RGB] = None,
        bold: bool = False,
    ) -> None:
        x0 = max(0, x)
        y0 = max(0, y)
        x1 = min(self.width, x + w)
        y1 = min(self.height, y + h)
        for ry in range(y0, y1):
            row_off = ry * self.width
            for rx in range(x0, x1):
                idx = row_off + rx
                self.chars[idx] = ch
                if fg is not None:
                    self.fgs[idx] = fg
                if bg is not None:
                    self.bgs[idx] = bg
                self.bolds[idx] = bold

    def draw_box(
        self,
        x: int,
        y: int,
        w: int,
        h: int,
        border_fg: RGB,
        fill_bg: RGB,
        title: str = "",
        ascii_only: bool = False,
    ) -> None:
        self.fill_rect(x, y, w, h, " ", border_fg, fill_bg)
        tl, tr, bl, br, hz, vt = ("+", "+", "+", "+", "-", "|") if ascii_only else ("╔", "╗", "╚", "╝", "═", "║")
        self.put(x, y, tl, border_fg, fill_bg, True)
        self.put(x + w - 1, y, tr, border_fg, fill_bg, True)
        self.put(x, y + h - 1, bl, border_fg, fill_bg, True)
        self.put(x + w - 1, y + h - 1, br, border_fg, fill_bg, True)
        for rx in range(x + 1, x + w - 1):
            self.put(rx, y, hz, border_fg, fill_bg, True)
            self.put(rx, y + h - 1, hz, border_fg, fill_bg, True)
        for ry in range(y + 1, y + h - 1):
            self.put(x, ry, vt, border_fg, fill_bg, True)
            self.put(x + w - 1, ry, vt, border_fg, fill_bg, True)
        if title:
            label = f" {title} "
            tx = x + max(2, (w - len(label)) // 2)
            self.text(tx, y, label, (255, 255, 255), fill_bg, True)

    def to_ansi(self, no_bg: bool = False) -> str:
        """Serialize the entire canvas into a single flicker-free ANSI frame string."""
        out: list[str] = ["\x1b[H"]
        w = self.width
        h = self.height
        chars = self.chars
        fgs = self.fgs
        bgs = self.bgs
        bolds = self.bolds

        cur_fg: Optional[RGB] = None
        cur_bg: Optional[RGB] = None
        cur_bold: Optional[bool] = None

        if no_bg:
            out.append("\x1b[49m")

        for ry in range(h):
            if ry > 0:
                out.append(f"\x1b[{ry + 1};1H")
            row_off = ry * w
            for rx in range(w):
                idx = row_off + rx
                fg = fgs[idx]
                bg = bgs[idx]
                bld = bolds[idx]
                if bld != cur_bold:
                    if bld:
                        out.append("\x1b[1m")
                    else:
                        out.append("\x1b[22m")
                    cur_bold = bld
                if fg != cur_fg:
                    out.append(f"\x1b[38;2;{fg[0]};{fg[1]};{fg[2]}m")
                    cur_fg = fg
                if not no_bg and bg != cur_bg:
                    out.append(f"\x1b[48;2;{bg[0]};{bg[1]};{bg[2]}m")
                    cur_bg = bg
                out.append(chars[idx])
        out.append("\x1b[0m")
        return "".join(out)


def get_icon_style(icon_id: str) -> IconStyle:
    for st in ICON_STYLES:
        if st.id == icon_id:
            return st
    return ICON_STYLES[0]


def get_palette(palette_id: str) -> PlayerPalette:
    for pal in PLAYER_PALETTES:
        if pal.id == palette_id:
            return pal
    return PLAYER_PALETTES[0]


class Renderer:
    """Renders gameplay, parallax worlds, particles, HUD, and menus."""

    def __init__(
        self,
        width: int,
        height: int,
        ascii_only: bool = False,
        no_bg: bool = False,
    ) -> None:
        self.canvas = Canvas(width, height)
        self.ascii_only = ascii_only
        self.no_bg = no_bg

    def resize(self, width: int, height: int) -> None:
        self.canvas.resize(width, height)

    def render_too_small(self, width: int, height: int) -> str:
        self.canvas.resize(width, height)
        self.canvas.clear((16, 12, 28))
        mid = height // 2
        self.canvas.text_centered(mid - 2, "TERMINAL TOO SMALL", (255, 95, 95), bold=True)
        self.canvas.text_centered(mid - 1, f"Current: {width}x{height} | Min: 44x18", (220, 225, 240))
        self.canvas.text_centered(mid + 1, "Rotate phone or pinch-zoom out", (150, 210, 255))
        self.canvas.text_centered(mid + 2, "Press Q to quit", (150, 165, 195))
        return self.canvas.to_ansi(no_bg=self.no_bg)

    # ── Gameplay Frame ──────────────────────────────────────────────────────

    def render_game(
        self,
        level: LevelData,
        player: PlayerState,
        particles: ParticleSystem,
        elapsed: float,
        attempt: int,
        best_pct: int,
        practice_mode: bool,
        checkpoints: list[Checkpoint],
        autoplay: bool,
        icon: IconStyle,
        palette: PlayerPalette,
        toast_text: str = "",
        toast_color: RGB = (255, 255, 255),
        shake_x: int = 0,
        shake_y: int = 0,
        paused: bool = False,
        pause_index: int = 0,
        won_overlay: bool = False,
        new_best: bool = False,
    ) -> str:
        c = self.canvas
        w, h = c.width, c.height

        # Rhythm pulse synchronized to level BPM
        beats_per_sec = level.bpm / 60.0
        beat_phase = (elapsed * beats_per_sec) % 1.0
        beat_pulse = max(0.0, 1.0 - beat_phase * 3.8) ** 2

        # Smooth theme shift mid-level (or every 80 tiles in endless)
        if level.endless:
            mix = 0.5 - 0.5 * math.cos(player.x * 0.03)
        else:
            progress_f = max(0.0, min(1.0, player.x / max(1.0, level.length)))
            mix = max(0.0, min(1.0, (progress_f - 0.38) * 3.0))
        theme = blend_theme(level.theme, level.secondary_theme, mix)

        # Portal flash tint
        flash_t = min(0.35, player.portal_flash * 1.1)

        hud_rows = 2
        ground_rows = 3
        play_top = hud_rows
        ground_y_row = h - ground_rows  # Top row of ground
        play_h = max(6, ground_y_row - play_top)

        # Camera coordinates (world tiles)
        lead_tiles = min(5.5, max(2.0, (w / TILE_W) * 0.20))
        cam_x = player.x - lead_tiles
        visible_tiles_h = play_h / TILE_H
        if visible_tiles_h >= level.ceiling_y:
            cam_y = 0.0
        else:
            desired_cam_y = player.y - visible_tiles_h * 0.42
            cam_y = max(0.0, min(level.ceiling_y - visible_tiles_h, desired_cam_y))

        def world_to_screen(wx: float, wy: float) -> tuple[int, int]:
            sx = int(round((wx - cam_x) * TILE_W)) + shake_x
            # wy = 0 means bottom of tile sits on ground_y_row - 1
            sy = ground_y_row - int(round((wy - cam_y) * TILE_H)) + shake_y
            return sx, sy

        # 1. Sky Gradient + Parallax Background Grid
        bg_scroll = int(cam_x * TILE_W * 0.28)
        bg_row_cache: list[RGB] = []
        for ry in range(play_top, ground_y_row):
            frac = (ry - play_top) / max(1, play_h - 1)
            base_bg = lerp_rgb(theme.bg_top, theme.bg_bottom, frac)
            if beat_pulse > 0.01:
                base_bg = lerp_rgb(base_bg, theme.grid, beat_pulse * 0.16)
            if flash_t > 0.01:
                base_bg = lerp_rgb(base_bg, player.portal_flash_color, flash_t * 0.5)
            bg_row_cache.append(base_bg)
            grid_col = lerp_rgb(base_bg, theme.grid, 0.55 + beat_pulse * 0.25)

            row_off = ry * w
            world_bg_y = ry - play_top
            is_h_line = (world_bg_y % 4 == 0)
            for rx in range(w):
                idx = row_off + rx
                gx = rx + bg_scroll
                is_v_line = (gx % 12 == 0)
                if is_h_line and is_v_line:
                    c.chars[idx] = "+" if self.ascii_only else "┼"
                    c.fgs[idx] = grid_col
                elif is_v_line:
                    c.chars[idx] = "|" if self.ascii_only else "│"
                    c.fgs[idx] = grid_col
                elif is_h_line:
                    c.chars[idx] = "-" if self.ascii_only else "─"
                    c.fgs[idx] = grid_col
                else:
                    # Subtle background geometric accents
                    bx = (gx // 12) * 31 + (world_bg_y // 4) * 17
                    if (bx % 7 == 0) and (gx % 12 in (5, 6)) and (world_bg_y % 4 == 2):
                        c.chars[idx] = "." if self.ascii_only else "▪"
                        c.fgs[idx] = lerp_rgb(base_bg, theme.accent, 0.22 + beat_pulse * 0.15)
                    else:
                        c.chars[idx] = " "
                        c.fgs[idx] = theme.accent
                c.bgs[idx] = base_bg
                c.bolds[idx] = False

        # 2. Ceiling Line (highlighted in Ship mode or inverted gravity)
        _, ceil_row = world_to_screen(0.0, level.ceiling_y)
        if play_top <= ceil_row < ground_y_row:
            ceil_col = (255, 215, 70) if player.gravity_dir == -1 else lerp_rgb(theme.ground_top, (255, 255, 255), 0.2)
            ch = "=" if self.ascii_only else "▄"
            for rx in range(w):
                c.put(rx, ceil_row, ch, ceil_col, bg_row_cache[ceil_row - play_top], bold=True)

        # 3. Scrolling Neon Ground
        g_scroll = int(cam_x * TILE_W)
        neon_top = lerp_rgb(theme.ground_top, (255, 255, 255), beat_pulse * 0.35)
        for rx in range(w):
            # Row 0 of ground: glowing neon horizon line
            c.put(rx, ground_y_row, "=" if self.ascii_only else "▀", neon_top, theme.ground_fill, True)
            # Row 1 of ground: scrolling grid blocks
            if ground_y_row + 1 < h - 1:
                gx = (rx + g_scroll) % 8
                gch = ("|" if gx == 0 else ("_" if gx in (3, 4) else " ")) if self.ascii_only else (
                    "│" if gx == 0 else ("▫" if gx == 4 else " ")
                )
                c.put(rx, ground_y_row + 1, gch, theme.ground_line, theme.ground_fill, False)

        # 4. Finish Line Gate (non-endless levels)
        if not level.endless:
            fx, _ = world_to_screen(level.length, 0.0)
            if -4 <= fx < w + 4:
                rainbow = [
                    (255, 90, 120),
                    (255, 210, 60),
                    (90, 255, 140),
                    (70, 225, 255),
                    (195, 120, 255),
                ]
                for ry in range(play_top, ground_y_row):
                    col = rainbow[(ry + int(elapsed * 12)) % len(rainbow)]
                    ch = "#" if self.ascii_only else ("▓" if (ry + int(elapsed * 8)) % 2 == 0 else "░")
                    c.put(fx, ry, ch, col, bg_row_cache[ry - play_top], True)
                    c.put(fx + 1, ry, ch, col, bg_row_cache[ry - play_top], True)

        # 5. Practice Mode Checkpoints
        if practice_mode:
            for cp in checkpoints:
                cx, cy_bot = world_to_screen(cp.x + 0.3, cp.y)
                cy = cy_bot - 1
                if play_top <= cy < ground_y_row and 0 <= cx < w:
                    c.put(cx, cy, "*" if self.ascii_only else "◆", (75, 255, 140), None, True)

        # 6. Obstacles
        vis_min_x = cam_x - 3.0
        vis_max_x = cam_x + (w / TILE_W) + 3.0
        for obs in level.obstacles:
            if obs.x + obs.w < vis_min_x or obs.x > vis_max_x:
                continue
            sx, sy_bot = world_to_screen(obs.x, obs.y)
            self._draw_obstacle(c, obs, sx, sy_bot, play_top, ground_y_row, theme, elapsed, beat_pulse)

        # 7. Particles
        for p in particles.particles:
            px, py = world_to_screen(p.x, p.y)
            py -= 1
            if 0 <= px < w and play_top <= py < ground_y_row:
                fade = max(0.25, p.life / max(0.01, p.max_life))
                col = scale_rgb(p.color, fade)
                ch = "*" if self.ascii_only else p.char
                c.put(px, py, ch, col, None, fade > 0.6)

        # 8. Player (Cube or Ship)
        if player.alive:
            px, py_bot = world_to_screen(player.x, player.y)
            self._draw_player(c, player, px, py_bot, play_top, ground_y_row, icon, palette, elapsed)

        # 9. Floating Event Toast (e.g. SHIP MODE / GRAVITY FLIP / CHECKPOINT)
        if toast_text:
            ty = play_top + 1
            badge = f"  {toast_text}  "
            tx = (w - len(badge)) // 2
            c.text(tx, ty, badge, toast_color, (14, 18, 34), True)

        # 10. Top HUD (rows 0..1)
        self._draw_hud(c, level, player, attempt, best_pct, practice_mode, autoplay, theme, elapsed)

        # 11. Bottom Controls Bar (last row)
        self._draw_bottom_bar(c, player, practice_mode, autoplay)

        # 12. Pause or Victory Overlays
        if paused:
            self._draw_pause_overlay(c, practice_mode, pause_index, theme)
        elif won_overlay:
            self._draw_victory_overlay(c, level, attempt, player.jumps, practice_mode, new_best, theme)

        return c.to_ansi(no_bg=self.no_bg)

    def _draw_obstacle(
        self,
        c: Canvas,
        obs,
        sx: int,
        sy_bot: int,
        play_top: int,
        ground_y_row: int,
        theme: ColorTheme,
        elapsed: float,
        beat_pulse: float,
    ) -> None:
        k = obs.kind

        def put_clipped(x: int, y: int, ch: str, fg: RGB, bg: Optional[RGB] = None, bold: bool = False) -> None:
            if play_top <= y < ground_y_row and 0 <= x < c.width:
                c.put(x, y, ch, fg, bg, bold)

        if k == ObstacleKind.BLOCK:
            border = lerp_rgb(theme.block_border, (255, 255, 255), beat_pulse * 0.25)
            fill = theme.block_fill
            top_row = "╔══╗" if not self.ascii_only else "+--+"
            bot_row = "╚══╝" if not self.ascii_only else "+--+"
            for i, ch in enumerate(top_row):
                put_clipped(sx + i, sy_bot - 2, ch, border, fill, True)
            for i, ch in enumerate(bot_row):
                put_clipped(sx + i, sy_bot - 1, ch, border, fill, True)

        elif k == ObstacleKind.SLAB:
            border = lerp_rgb(theme.block_border, (255, 255, 255), beat_pulse * 0.25)
            fill = theme.block_fill
            row_s = "▛▀▀▜" if not self.ascii_only else "[==]"
            for i, ch in enumerate(row_s):
                put_clipped(sx + i, sy_bot - 2, ch, border, fill, True)

        elif k == ObstacleKind.SPIKE:
            outer = theme.spike_outer
            inner = lerp_rgb(theme.spike_inner, (255, 110, 130), 0.25)
            if self.ascii_only:
                put_clipped(sx + 1, sy_bot - 2, "/", outer, None, True)
                put_clipped(sx + 2, sy_bot - 2, "\\", outer, None, True)
                for i, ch in enumerate("/##\\"):
                    put_clipped(sx + i, sy_bot - 1, ch, outer if i in (0, 3) else inner, None, True)
            else:
                put_clipped(sx + 1, sy_bot - 2, "◢", outer, None, True)
                put_clipped(sx + 2, sy_bot - 2, "◣", outer, None, True)
                put_clipped(sx + 0, sy_bot - 1, "◢", outer, None, True)
                put_clipped(sx + 1, sy_bot - 1, "█", inner, None, True)
                put_clipped(sx + 2, sy_bot - 1, "█", inner, None, True)
                put_clipped(sx + 3, sy_bot - 1, "◣", outer, None, True)

        elif k == ObstacleKind.SPIKE_DOWN:
            outer = theme.spike_outer
            inner = lerp_rgb(theme.spike_inner, (255, 110, 130), 0.25)
            if self.ascii_only:
                for i, ch in enumerate("\\##/"):
                    put_clipped(sx + i, sy_bot - 2, ch, outer if i in (0, 3) else inner, None, True)
                put_clipped(sx + 1, sy_bot - 1, "\\", outer, None, True)
                put_clipped(sx + 2, sy_bot - 1, "/", outer, None, True)
            else:
                put_clipped(sx + 0, sy_bot - 2, "◥", outer, None, True)
                put_clipped(sx + 1, sy_bot - 2, "█", inner, None, True)
                put_clipped(sx + 2, sy_bot - 2, "█", inner, None, True)
                put_clipped(sx + 3, sy_bot - 2, "◤", outer, None, True)
                put_clipped(sx + 1, sy_bot - 1, "◥", outer, None, True)
                put_clipped(sx + 2, sy_bot - 1, "◤", outer, None, True)

        elif k in (ObstacleKind.PAD_YELLOW, ObstacleKind.PAD_PINK):
            col = (255, 225, 45) if k == ObstacleKind.PAD_YELLOW else (255, 105, 225)
            glow = lerp_rgb(col, (255, 255, 255), 0.35 + beat_pulse * 0.45)
            pad_s = "▟██▙" if not self.ascii_only else "/==\\"
            for i, ch in enumerate(pad_s):
                put_clipped(sx + i, sy_bot - 1, ch, glow if i in (1, 2) else col, None, True)
            # Animated rising chevron hint
            pulse_ch = "^" if self.ascii_only else ("▲" if int(elapsed * 8) % 2 == 0 else "▴")
            put_clipped(sx + 1, sy_bot - 2, pulse_ch, glow, None, True)
            put_clipped(sx + 2, sy_bot - 2, pulse_ch, glow, None, True)

        elif k in (ObstacleKind.ORB_YELLOW, ObstacleKind.ORB_PINK, ObstacleKind.ORB_BLUE):
            if k == ObstacleKind.ORB_YELLOW:
                col = (255, 228, 50)
            elif k == ObstacleKind.ORB_PINK:
                col = (255, 100, 225)
            else:
                col = (65, 225, 255)
            if obs.triggered:
                col = scale_rgb(col, 0.35)
            ring = lerp_rgb(col, (255, 255, 255), beat_pulse * 0.45)
            pulse_frame = int(elapsed * 7) % 2
            if self.ascii_only:
                top_s = "(O)" if pulse_frame == 0 else "(o)"
                bot_s = " - "
                for i, ch in enumerate(top_s):
                    put_clipped(sx + i, sy_bot - 2, ch, ring, None, True)
                for i, ch in enumerate(bot_s):
                    put_clipped(sx + i, sy_bot - 1, ch, col, None, False)
            else:
                center = "◉" if pulse_frame == 0 else "◎"
                put_clipped(sx + 0, sy_bot - 2, "╭", ring, None, True)
                put_clipped(sx + 1, sy_bot - 2, center, (255, 255, 255) if not obs.triggered else col, None, True)
                put_clipped(sx + 2, sy_bot - 2, center, ring, None, True)
                put_clipped(sx + 3, sy_bot - 2, "╮", ring, None, True)
                put_clipped(sx + 0, sy_bot - 1, "╰", col, None, False)
                put_clipped(sx + 1, sy_bot - 1, "─", col, None, False)
                put_clipped(sx + 2, sy_bot - 1, "─", col, None, False)
                put_clipped(sx + 3, sy_bot - 1, "╯", col, None, False)

        elif k in (
            ObstacleKind.PORTAL_SHIP,
            ObstacleKind.PORTAL_CUBE,
            ObstacleKind.PORTAL_GRAV_UP,
            ObstacleKind.PORTAL_GRAV_DOWN,
            ObstacleKind.PORTAL_SPEED_1,
            ObstacleKind.PORTAL_SPEED_2,
            ObstacleKind.PORTAL_SPEED_3,
        ):
            portal_meta = {
                ObstacleKind.PORTAL_SHIP: ((255, 85, 200), "S"),
                ObstacleKind.PORTAL_CUBE: ((80, 255, 130), "C"),
                ObstacleKind.PORTAL_GRAV_UP: ((255, 215, 50), "^"),
                ObstacleKind.PORTAL_GRAV_DOWN: ((70, 220, 255), "v"),
                ObstacleKind.PORTAL_SPEED_1: ((90, 225, 255), ">"),
                ObstacleKind.PORTAL_SPEED_2: ((120, 255, 90), "»"),
                ObstacleKind.PORTAL_SPEED_3: ((255, 135, 55), "»"),
            }
            col, badge = portal_meta[k]
            glow = lerp_rgb(col, (255, 255, 255), 0.3 + beat_pulse * 0.4)
            rows_h = max(4, int(round(obs.h * TILE_H)))
            shimmer = ["░", "▒", "▓", "▒"] if not self.ascii_only else [":", "|", "#", "|"]
            phase = int(elapsed * 10)
            for dy in range(rows_h):
                ry = sy_bot - 1 - dy
                ch_mid = shimmer[(dy + phase) % 4]
                if dy == rows_h - 1:
                    s_row = "╔═╗" if not self.ascii_only else "+-+"
                elif dy == 0:
                    s_row = "╚═╝" if not self.ascii_only else "+-+"
                elif dy == rows_h // 2:
                    s_row = f"║{badge}║" if not self.ascii_only else f"|{badge}|"
                else:
                    s_row = f"║{ch_mid}║" if not self.ascii_only else f"|{ch_mid}|"
                for i, ch in enumerate(s_row):
                    fg = (255, 255, 255) if (dy == rows_h // 2 and i == 1) else (glow if i == 1 else col)
                    put_clipped(sx + i, ry, ch, fg, None, True)

    def _draw_player(
        self,
        c: Canvas,
        player: PlayerState,
        px: int,
        py_bot: int,
        play_top: int,
        ground_y_row: int,
        icon: IconStyle,
        palette: PlayerPalette,
        elapsed: float,
    ) -> None:
        def put_clipped(x: int, y: int, ch: str, fg: RGB, bg: Optional[RGB] = None, bold: bool = True) -> None:
            if play_top <= y < ground_y_row and 0 <= x < c.width:
                c.put(x, y, ch, fg, bg, bold)

        pri = palette.primary
        sec = palette.secondary
        bg_inner = scale_rgb(sec, 0.35)

        if player.mode == GameMode.SHIP:
            flame_col = (255, 210, 55) if int(elapsed * 18) % 2 == 0 else (255, 95, 50)
            if self.ascii_only:
                top_s = " [o]>"
                bot_s = "<===/"
            else:
                if player.vy > 2.2:
                    top_s = "▗▛▀▜▲"
                    bot_s = "▀▙▄▟▀"
                elif player.vy < -2.2:
                    top_s = "▄▛▀▜▄"
                    bot_s = "▝▙▄▟▼"
                else:
                    top_s = "▗▛▀▜◣"
                    bot_s = "▀▙▄▟◤"
            # Thruster flame behind ship
            put_clipped(px - 1, py_bot - 1, "~" if self.ascii_only else "◂", flame_col, None, True)
            for i, ch in enumerate(top_s):
                col = sec if i in (2, 3) else pri
                put_clipped(px + i, py_bot - 2, ch, col, bg_inner if i in (1, 2, 3) else None, True)
            for i, ch in enumerate(bot_s):
                col = palette.glow if i == 4 else pri
                put_clipped(px + i, py_bot - 1, ch, col, bg_inner if i in (1, 2, 3) else None, True)
            return

        # Cube mode — animated spinning frames while airborne
        rot_mod = player.rotation % 90.0
        tilted = (not player.on_ground) and (22.0 <= rot_mod <= 68.0)

        if self.ascii_only:
            top_s = "/oo\\" if tilted else "[oo]"
            bot_s = "\\__/" if tilted else "[__]"
        elif tilted:
            top_s = "◢▛▜◣"
            bot_s = "◥▙▟◤"
        elif player.gravity_dir == -1:
            # Upside-down cube
            top_s = icon.bottom_chars
            bot_s = icon.top_chars
        else:
            top_s = icon.top_chars
            bot_s = icon.bottom_chars

        for i, ch in enumerate(top_s):
            fg = sec if i in (1, 2) else pri
            put_clipped(px + i, py_bot - 2, ch, fg, bg_inner, True)
        for i, ch in enumerate(bot_s):
            fg = sec if i in (1, 2) else pri
            put_clipped(px + i, py_bot - 1, ch, fg, bg_inner, True)

    def _draw_hud(
        self,
        c: Canvas,
        level: LevelData,
        player: PlayerState,
        attempt: int,
        best_pct: int,
        practice_mode: bool,
        autoplay: bool,
        theme: ColorTheme,
        elapsed: float,
    ) -> None:
        w = c.width
        hud_bg: RGB = (12, 16, 30)
        c.fill_rect(0, 0, w, 2, " ", (220, 230, 245), hud_bg)

        # Left: Level name & mode badge
        compact = w < 68
        raw_name = level.name.upper()
        title = f" {raw_name[:12]} " if compact else f" {raw_name} "
        c.text(0 if compact else 1, 0, title, theme.accent, hud_bg, True)

        badge_x = (1 if compact else 2) + len(title)
        mode_txt = "SHIP" if player.mode == GameMode.SHIP else "CUBE"
        mode_col = (255, 105, 220) if player.mode == GameMode.SHIP else (100, 255, 145)
        c.text(badge_x, 0, f"[{mode_txt}]", mode_col, hud_bg, True)
        badge_x += len(mode_txt) + 3

        if player.gravity_dir == -1:
            c.text(badge_x, 0, "[INV]", (255, 215, 60), hud_bg, True)
            badge_x += 6
        if practice_mode and not compact:
            c.text(badge_x, 0, "[PRACTICE]", (75, 255, 145), hud_bg, True)
            badge_x += 11
        elif practice_mode:
            c.text(badge_x, 0, "[PR]", (75, 255, 145), hud_bg, True)
            badge_x += 5
        if autoplay:
            c.text(badge_x, 0, "[AI]" if compact else "[DEMO]", (80, 225, 255), hud_bg, True)
            badge_x += 5 if compact else 7

        # Right: Attempt & Best
        if level.endless:
            score = int(player.x)
            right_txt = (
                f"SC:{score} B:{max(best_pct, score)} "
                if compact
                else f"SCORE {score:4d}  BEST {max(best_pct, score):4d}  ATT {attempt} "
            )
        else:
            pct = max(0, min(100, int((player.x / max(1.0, level.length)) * 100.0)))
            right_txt = (
                f"{pct:3d}% A:{attempt} "
                if compact
                else f"BEST {best_pct:3d}%  ATTEMPT {attempt} "
            )
        right_x = max(badge_x + 1, w - len(right_txt))
        c.text(right_x, 0, right_txt, (205, 215, 235), hud_bg, compact)

        # Center: Progress Bar (non-endless) or Speed meter (endless)
        if not level.endless:
            pct = max(0, min(100, int((player.x / max(1.0, level.length)) * 100.0)))
            bar_space = right_x - badge_x - (2 if compact else 8)
            if bar_space >= 6:
                bar_w = min(32, bar_space)
                bx = badge_x + (right_x - badge_x - bar_w - (0 if compact else 6)) // 2
                filled = int(round((pct / 100.0) * bar_w))
                fill_ch = "#" if self.ascii_only else "━"
                empty_ch = "-" if self.ascii_only else "─"
                bar_col = (75, 255, 145) if practice_mode else theme.accent
                c.text(bx, 0, fill_ch * filled, bar_col, hud_bg, True)
                c.text(bx + filled, 0, empty_ch * (bar_w - filled), (65, 78, 108), hud_bg, False)
                if not compact:
                    c.text(bx + bar_w + 1, 0, f"{pct:3d}%", (255, 255, 255), hud_bg, True)
        else:
            spd_txt = f"{player.speed_mult:.1f}x" if compact else f"SPEED {player.speed_mult:.1f}x"
            if right_x - badge_x > len(spd_txt) + 1:
                sx = badge_x + (right_x - badge_x - len(spd_txt)) // 2
                c.text(sx, 0, spd_txt, (255, 200, 70), hud_bg, True)

        # Row 1: thin accent rule
        line_ch = "-" if self.ascii_only else "─"
        c.text(0, 1, line_ch * w, lerp_rgb(hud_bg, theme.accent, 0.55), hud_bg, False)

    def _draw_bottom_bar(
        self,
        c: Canvas,
        player: PlayerState,
        practice_mode: bool,
        autoplay: bool,
    ) -> None:
        y = c.height - 1
        bg: RGB = (10, 14, 24)
        c.fill_rect(0, y, c.width, 1, " ", (165, 180, 205), bg)
        compact = c.width < 68
        if autoplay:
            hint = " AI DEMO | ESC/Q: Menu | R: Retry " if compact else " AUTOPLAY DEMO  |  ESC / Q: Back to Menu  |  R: Restart "
        elif player.mode == GameMode.SHIP:
            if compact:
                hint = " TAP/SPACE: Fly | S: Dive | P: Pause "
            elif practice_mode:
                hint = " TAP/SPACE/UP: Fly  |  S/DOWN: Dive  |  Z: Checkpoint  X: Undo  |  P/ESC: Pause "
            else:
                hint = " TAP/SPACE/UP: Fly Up  |  S/DOWN: Dive  |  R: Restart  |  P/ESC: Pause "
        else:
            if compact:
                hint = " TAP/SPACE: Jump | R: Retry | P: Pause "
            elif practice_mode:
                hint = " TAP/SPACE/UP: Jump / Orb  |  Z: Checkpoint  X: Remove  |  R: Retry  P: Pause "
            else:
                hint = " TAP/SPACE/UP: Jump / Activate Orb  |  R: Quick Restart  |  P/ESC: Pause "
        c.text(max(0, (c.width - len(hint)) // 2), y, hint[: c.width], (175, 192, 220), bg, False)

    def _draw_pause_overlay(
        self,
        c: Canvas,
        practice_mode: bool,
        pause_index: int,
        theme: ColorTheme,
    ) -> None:
        bw, bh = min(c.width - 4, 36), 11
        bx = (c.width - bw) // 2
        by = (c.height - bh) // 2
        bg: RGB = (14, 18, 36)
        c.draw_box(bx, by, bw, bh, theme.accent, bg, "PAUSED", self.ascii_only)
        items = [
            "Resume",
            f"Practice Mode: {'ON' if practice_mode else 'OFF'}",
            "Restart Level",
            "Back to Menu",
        ]
        for idx, label in enumerate(items):
            sel = idx == pause_index
            prefix = "▸ " if not self.ascii_only else "> "
            txt = f"{prefix}{label}" if sel else f"  {label}"
            fg = (255, 255, 255) if sel else (165, 180, 210)
            row_bg = lerp_rgb(bg, theme.accent, 0.35) if sel else bg
            c.fill_rect(bx + 2, by + 3 + idx, bw - 4, 1, " ", fg, row_bg)
            c.text(bx + 4, by + 3 + idx, txt[: bw - 6], fg, row_bg, sel)
        c.text_centered(by + bh - 2, "UP/DOWN + ENTER | ESC: Resume"[: bw - 4], (130, 148, 180), bg, False)

    def _draw_victory_overlay(
        self,
        c: Canvas,
        level: LevelData,
        attempt: int,
        jumps: int,
        practice_mode: bool,
        new_best: bool,
        theme: ColorTheme,
    ) -> None:
        bw, bh = min(c.width - 4, 46), 12
        bx = (c.width - bw) // 2
        by = (c.height - bh) // 2
        bg: RGB = (12, 26, 30)
        border = (90, 255, 155)
        title = "PRACTICE COMPLETE!" if practice_mode else "LEVEL COMPLETE!"
        c.draw_box(bx, by, bw, bh, border, bg, title, self.ascii_only)
        c.text_centered(by + 2, f"★  {level.name.upper()} — 100%  ★", (255, 230, 75), bg, True)
        if new_best and not practice_mode:
            c.text_centered(by + 4, "NEW RECORD!", (90, 255, 155), bg, True)
        c.text_centered(by + 6, f"Attempts: {attempt}    |    Jumps: {jumps}", (220, 235, 245), bg, False)
        c.text_centered(by + 8, "ENTER: Next Level    R: Replay    ESC: Menu", (155, 215, 195), bg, True)

    # ── Menu & Customization Screens ────────────────────────────────────────

    def render_main_menu(
        self,
        selected: int,
        elapsed: float,
        save: SaveData,
        demo_level: LevelData,
        demo_player: PlayerState,
        demo_particles: ParticleSystem,
    ) -> str:
        # Render live animated demo world behind the title screen!
        icon = get_icon_style(save.icon_id)
        palette = get_palette(save.palette_id)
        self.render_game(
            level=demo_level,
            player=demo_player,
            particles=demo_particles,
            elapsed=elapsed,
            attempt=1,
            best_pct=0,
            practice_mode=False,
            checkpoints=[],
            autoplay=True,
            icon=icon,
            palette=palette,
        )
        c = self.canvas
        w, h = c.width, c.height
        panel_bg: RGB = (10, 15, 32)
        accent: RGB = (0, 235, 255)

        # Title Banner
        banner = [
            " ██████╗ ███████╗ ██████╗ ███╗   ███╗███████╗████████╗██████╗ ██╗   ██╗",
            "██╔════╝ ██╔════╝██╔═══██╗████╗ ████║██╔════╝╚══██╔══╝██╔══██╗╚██╗ ██╔╝",
            "██║  ███╗█████╗  ██║   ██║██╔████╔██║█████╗     ██║   ██████╔╝ ╚████╔╝ ",
            "██║   ██║██╔══╝  ██║   ██║██║╚██╔╝██║██╔══╝     ██║   ██╔══██╗  ╚██╔╝  ",
            "╚██████╔╝███████╗╚██████╔╝██║ ╚═╝ ██║███████╗   ██║   ██║  ██║   ██║   ",
            " ╚═════╝ ╚══════╝ ╚═════╝ ╚═╝     ╚═╝╚══════╝   ╚═╝   ╚═╝  ╚═╝   ╚═╝   ",
        ]
        top_y = max(1, (h - 19) // 2)
        if not self.ascii_only and w >= 76 and h >= 24:
            box_w = 75
            bx = (w - box_w) // 2
            c.draw_box(bx, top_y, box_w, 9, accent, panel_bg, "TERMINAL EDITION", False)
            grad = [(75, 245, 255), (105, 220, 255), (150, 185, 255), (210, 140, 255), (255, 110, 225), (255, 165, 110)]
            for idx, line in enumerate(banner):
                c.text(bx + 2, top_y + 1 + idx, line, grad[idx], panel_bg, True)
            c.text_centered(top_y + 7, "━━━  D A S H   //   60 FPS TERMINAL ARCADE  ━━━", (255, 230, 85), panel_bg, True)
            menu_y = top_y + 10
        else:
            bw = min(w - 4, 52)
            bx = (w - bw) // 2
            c.draw_box(bx, top_y, bw, 4, accent, panel_bg, "", self.ascii_only)
            c.text_centered(top_y + 1, "GEOMETRY DASH // TERMINAL", (80, 245, 255), panel_bg, True)
            c.text_centered(top_y + 2, "Jump, Fly, Flip Gravity at 60 FPS", (255, 225, 85), panel_bg, False)
            menu_y = top_y + 5

        # Menu Card
        options = [
            ("PLAY LEVELS", "4 handcrafted levels (Easy -> Insane)"),
            ("ENDLESS DASH", f"Infinite runner  |  Best: {save.endless_best}"),
            ("CUSTOMIZE ICON", f"Icon: {icon.name}  |  Color: {palette.name}"),
            ("WATCH DEMO (AI)", "Watch the autopilot clear any level"),
            ("HOW TO PLAY", "Controls, orbs, pads, portals & practice"),
            ("QUIT", "Exit to terminal"),
        ]
        mw = min(w - 4, 56)
        mh = len(options) + 4
        mx = (w - mw) // 2
        my = min(h - mh - 2, menu_y)
        c.draw_box(mx, my, mw, mh, (120, 175, 255), panel_bg, "MAIN MENU", self.ascii_only)

        for idx, (label, desc) in enumerate(options):
            sel = idx == selected
            ry = my + 2 + idx
            row_bg = (28, 56, 108) if sel else panel_bg
            c.fill_rect(mx + 2, ry, mw - 4, 1, " ", (255, 255, 255), row_bg)
            arrow = ("▸ " if not self.ascii_only else "> ") if sel else "  "
            c.text(mx + 3, ry, f"{arrow}{label}", (255, 240, 110) if sel else (220, 232, 250), row_bg, sel)
            if mw >= 48:
                c.text(mx + 22, ry, desc[: mw - 24], (145, 225, 255) if sel else (120, 138, 172), row_bg, False)

        # Footer
        c.fill_rect(0, h - 1, w, 1, " ", (180, 200, 230), (10, 14, 24))
        c.text_centered(h - 1, "UP/DOWN: Navigate   ENTER/SPACE: Select   Q: Quit", (180, 200, 230), (10, 14, 24))
        return c.to_ansi(no_bg=self.no_bg)

    def render_level_select(
        self,
        levels: list[LevelData],
        selected: int,
        practice_mode: bool,
        autoplay_mode: bool,
        save: SaveData,
        elapsed: float,
    ) -> str:
        c = self.canvas
        w, h = c.width, c.height
        lvl = levels[selected]
        theme = lvl.theme

        # Gradient background matching selected level theme
        for ry in range(h):
            frac = ry / max(1, h - 1)
            bg = lerp_rgb(theme.bg_top, theme.bg_bottom, frac)
            c.fill_rect(0, ry, w, 1, " ", theme.accent, bg)

        mode_title = "SELECT DEMO LEVEL (AI AUTOPLAY)" if autoplay_mode else "SELECT LEVEL"
        c.text_centered(1, f"═══  {mode_title}  ═══", (255, 255, 255), None, True)

        # Level carousel card
        cw = min(w - 6, 66)
        ch = min(h - 7, 15)
        cx = (w - cw) // 2
        cy = max(3, (h - ch) // 2 - 1)
        card_bg: RGB = (12, 16, 32)
        c.draw_box(cx, cy, cw, ch, theme.accent, card_bg, f"LEVEL {selected + 1} / {len(levels)}", self.ascii_only)

        # Arrows
        if cx >= 4:
            c.text(cx - 3, cy + ch // 2, "<" if self.ascii_only else "◀", (255, 255, 255), None, True)
            c.text(cx + cw + 2, cy + ch // 2, ">" if self.ascii_only else "▶", (255, 255, 255), None, True)

        stars = ("★" * lvl.stars + "☆" * (5 - lvl.stars)) if not self.ascii_only else ("*" * lvl.stars + "." * (5 - lvl.stars))
        c.text_centered(cy + 2, f"{lvl.name.upper()}", theme.accent, card_bg, True)
        c.text_centered(cy + 3, f"{lvl.difficulty}   {stars}   |   {lvl.bpm} BPM", (255, 225, 85), card_bg, True)
        c.text_centered(cy + 5, lvl.description[: cw - 6], (200, 215, 238), card_bg, False)

        # Progress Bars
        lp = save.get_level(lvl.id)
        bar_w = min(34, cw - 24)
        fill_ch = "#" if self.ascii_only else "█"
        empty_ch = "-" if self.ascii_only else "░"

        def draw_prog_row(ry: int, label: str, pct: int, col: RGB) -> None:
            filled = int(round((pct / 100.0) * bar_w))
            row_start = cx + (cw - (len(label) + bar_w + 7)) // 2
            c.text(row_start, ry, label, (190, 205, 230), card_bg, False)
            bx = row_start + len(label) + 1
            c.text(bx, ry, fill_ch * filled, col, card_bg, True)
            c.text(bx + filled, ry, empty_ch * (bar_w - filled), (55, 68, 96), card_bg, False)
            c.text(bx + bar_w + 1, ry, f"{pct:3d}%", (255, 255, 255), card_bg, True)

        draw_prog_row(cy + 7, "NORMAL  ", lp.best_normal, theme.accent)
        draw_prog_row(cy + 8, "PRACTICE", lp.best_practice, (80, 255, 145))

        status = "COMPLETED ✓" if lp.completed else f"Attempts: {lp.attempts}"
        c.text_centered(cy + 10, status, (90, 255, 155) if lp.completed else (155, 172, 205), card_bg, lp.completed)

        if not autoplay_mode:
            ptxt = "PRACTICE MODE: ON  (Press P to toggle)" if practice_mode else "NORMAL MODE  (Press P for Practice Mode)"
            pcol = (85, 255, 150) if practice_mode else (175, 195, 225)
            c.text_centered(cy + ch - 2, ptxt, pcol, card_bg, practice_mode)
        else:
            c.text_centered(cy + ch - 2, "Press ENTER to watch AI Autopilot play this level!", (90, 235, 255), card_bg, True)

        # Level dots indicator
        dots = "  ".join(("●" if i == selected else "○") if not self.ascii_only else ("O" if i == selected else ".") for i in range(len(levels)))
        c.text_centered(cy + ch + 1, dots, (255, 255, 255), None, True)

        c.fill_rect(0, h - 1, w, 1, " ", (180, 200, 230), (10, 14, 24))
        c.text_centered(h - 1, "LEFT/RIGHT: Switch Level   ENTER/SPACE: Play   P: Practice   ESC: Back", (180, 200, 230), (10, 14, 24))
        return c.to_ansi(no_bg=self.no_bg)

    def render_customize(
        self,
        icon_idx: int,
        palette_idx: int,
        row_focus: int,
        elapsed: float,
    ) -> str:
        c = self.canvas
        w, h = c.width, c.height
        bg: RGB = (12, 16, 34)
        c.clear(bg)

        icon = ICON_STYLES[icon_idx]
        pal = PLAYER_PALETTES[palette_idx]

        cw = min(w - 4, 64)
        ch = min(h - 4, 18)
        cx = (w - cw) // 2
        cy = max(1, (h - ch) // 2)
        c.draw_box(cx, cy, cw, ch, pal.primary, (16, 22, 46), "CUSTOMIZE YOUR ICON", self.ascii_only)

        # Live Cube + Ship preview
        preview_y = cy + 4
        mid_x = cx + cw // 2
        c.text(mid_x - 14, preview_y - 2, "CUBE", (175, 195, 225), (16, 22, 46), True)
        c.text(mid_x + 8, preview_y - 2, "SHIP", (175, 195, 225), (16, 22, 46), True)

        dummy_cube = PlayerState(mode=GameMode.CUBE, on_ground=True)
        dummy_ship = PlayerState(mode=GameMode.SHIP, vy=math.sin(elapsed * 4.0) * 3.0)
        self._draw_player(c, dummy_cube, mid_x - 14, preview_y + 2, 0, h, icon, pal, elapsed)
        self._draw_player(c, dummy_ship, mid_x + 7, preview_y + 2, 0, h, icon, pal, elapsed)

        # Selectors
        y_icon = cy + 9
        y_pal = cy + 12

        sel0 = row_focus == 0
        sel1 = row_focus == 1
        c.text_centered(y_icon - 1, "ICON STYLE", (255, 230, 85) if sel0 else (150, 168, 200), (16, 22, 46), sel0)
        c.text_centered(
            y_icon,
            f"◀   {icon.name} ({icon_idx + 1}/{len(ICON_STYLES)})   ▶",
            (255, 255, 255) if sel0 else (175, 190, 215),
            (32, 54, 102) if sel0 else (16, 22, 46),
            sel0,
        )

        c.text_centered(y_pal - 1, "COLOR PALETTE", (255, 230, 85) if sel1 else (150, 168, 200), (16, 22, 46), sel1)
        c.text_centered(
            y_pal,
            f"◀   {pal.name} ({palette_idx + 1}/{len(PLAYER_PALETTES)})   ▶",
            pal.primary if sel1 else (175, 190, 215),
            (32, 54, 102) if sel1 else (16, 22, 46),
            sel1,
        )

        # Color swatches
        swatch_x = cx + (cw - len(PLAYER_PALETTES) * 4) // 2
        for i, p in enumerate(PLAYER_PALETTES):
            ch_sw = "██" if not self.ascii_only else "##"
            c.text(swatch_x + i * 4, y_pal + 2, ch_sw, p.primary, (16, 22, 46), True)
            if i == palette_idx:
                c.text(swatch_x + i * 4, y_pal + 3, "^^", (255, 255, 255), (16, 22, 46), True)

        c.fill_rect(0, h - 1, w, 1, " ", (180, 200, 230), (10, 14, 24))
        c.text_centered(h - 1, "UP/DOWN: Row   LEFT/RIGHT: Change   ENTER/ESC: Save & Back", (180, 200, 230), (10, 14, 24))
        return c.to_ansi(no_bg=self.no_bg)

    def render_help(self) -> str:
        c = self.canvas
        w, h = c.width, c.height
        bg: RGB = (12, 16, 32)
        c.clear(bg)
        cw = min(w - 4, 72)
        ch = min(h - 3, 21)
        cx = (w - cw) // 2
        cy = max(1, (h - ch) // 2)
        c.draw_box(cx, cy, cw, ch, (0, 235, 255), (16, 22, 44), "HOW TO PLAY — GEOMETRY DASH TERMINAL", self.ascii_only)

        lines: list[tuple[str, RGB, bool]] = [
            ("CONTROLS", (255, 225, 75), True),
            ("  SPACE / UP / W   : Jump (Cube) | Activate Jump Orb | Fly Up (Ship)", (225, 235, 250), False),
            ("  DOWN / S         : Quick Dive in Ship mode for precision corridors", (225, 235, 250), False),
            ("  R                : Instant restart", (225, 235, 250), False),
            ("  P / ESC          : Pause menu & Practice Mode toggle", (225, 235, 250), False),
            ("  Z / X            : Place / Remove Checkpoint (in Practice Mode)", (90, 255, 150), False),
            ("", (200, 200, 200), False),
            ("OBJECTS & PORTALS", (255, 225, 75), True),
            ("  ◢██◣  Spikes     : Fatal! Jump over them (ceiling spikes in inv. grav)", (255, 120, 130), False),
            ("  ╔══╗  Blocks     : Land safely on top; crashing into sides is fatal!", (105, 225, 255), False),
            ("  ▟██▙  Jump Pads  : Automatic high bounce (Yellow = High, Pink = Med)", (255, 225, 60), False),
            ("  ╭◉╮   Jump Orbs  : Press SPACE while overlapping to jump in mid-air!", (255, 225, 60), False),
            ("  ║S║   Ship Portal: Switch between Cube and Ship flying mode", (255, 100, 215), False),
            ("  ║^║   Grav Portal: Flip gravity upside-down onto the ceiling!", (255, 215, 70), False),
            ("  ║»║   Speed Gate : Boost speed to 1.3x or 1.5x!", (120, 255, 110), False),
        ]
        for idx, (txt, col, bold) in enumerate(lines):
            ry = cy + 2 + idx
            if ry < cy + ch - 2:
                c.text(cx + 2, ry, txt[: cw - 4], col, (16, 22, 44), bold)

        c.text_centered(cy + ch - 2, "Press ENTER, SPACE, or TAP to return", (145, 225, 255), (16, 22, 44), True)
        return c.to_ansi(no_bg=self.no_bg)
