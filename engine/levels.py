"""Handcrafted Geometry Dash levels and procedural Endless Dash generator."""

from __future__ import annotations

import random
from typing import Callable

from .types import ColorTheme, LevelData, Obstacle, ObstacleKind

# ── Color Themes ────────────────────────────────────────────────────────────

THEME_STEREO_A = ColorTheme(
    name="Cyber Blue",
    bg_top=(10, 18, 48),
    bg_bottom=(18, 40, 96),
    grid=(30, 62, 138),
    ground_top=(80, 220, 255),
    ground_fill=(10, 26, 72),
    ground_line=(26, 65, 145),
    block_border=(95, 225, 255),
    block_fill=(14, 42, 96),
    spike_outer=(255, 245, 255),
    spike_inner=(55, 115, 220),
    accent=(0, 235, 255),
)

THEME_STEREO_B = ColorTheme(
    name="Electric Teal",
    bg_top=(8, 36, 52),
    bg_bottom=(14, 72, 92),
    grid=(26, 108, 132),
    ground_top=(80, 255, 215),
    ground_fill=(8, 42, 58),
    ground_line=(22, 95, 118),
    block_border=(95, 255, 210),
    block_fill=(12, 62, 78),
    spike_outer=(240, 255, 255),
    spike_inner=(40, 175, 170),
    accent=(70, 255, 215),
)

THEME_NEON_A = ColorTheme(
    name="Synthwave Magenta",
    bg_top=(32, 10, 48),
    bg_bottom=(76, 16, 98),
    grid=(118, 34, 152),
    ground_top=(255, 95, 225),
    ground_fill=(44, 10, 64),
    ground_line=(112, 26, 138),
    block_border=(255, 110, 230),
    block_fill=(64, 16, 88),
    spike_outer=(255, 235, 255),
    spike_inner=(215, 45, 165),
    accent=(255, 85, 215),
)

THEME_NEON_B = ColorTheme(
    name="Violet Overdrive",
    bg_top=(18, 12, 56),
    bg_bottom=(50, 24, 120),
    grid=(86, 48, 178),
    ground_top=(155, 130, 255),
    ground_fill=(26, 14, 78),
    ground_line=(74, 42, 160),
    block_border=(165, 145, 255),
    block_fill=(40, 22, 104),
    spike_outer=(240, 235, 255),
    spike_inner=(130, 75, 235),
    accent=(155, 130, 255),
)

THEME_MATRIX_A = ColorTheme(
    name="Emerald Core",
    bg_top=(8, 30, 22),
    bg_bottom=(16, 68, 44),
    grid=(28, 108, 68),
    ground_top=(85, 255, 150),
    ground_fill=(10, 40, 28),
    ground_line=(24, 96, 62),
    block_border=(95, 255, 160),
    block_fill=(14, 58, 38),
    spike_outer=(235, 255, 240),
    spike_inner=(40, 190, 100),
    accent=(75, 255, 145),
)

THEME_MATRIX_B = ColorTheme(
    name="Solar Amber",
    bg_top=(38, 24, 8),
    bg_bottom=(82, 50, 14),
    grid=(126, 82, 22),
    ground_top=(255, 215, 70),
    ground_fill=(52, 32, 10),
    ground_line=(120, 78, 22),
    block_border=(255, 220, 80),
    block_fill=(72, 46, 14),
    spike_outer=(255, 250, 225),
    spike_inner=(225, 155, 35),
    accent=(255, 210, 65),
)

THEME_INFERNO_A = ColorTheme(
    name="Crimson Core",
    bg_top=(42, 8, 14),
    bg_bottom=(94, 16, 26),
    grid=(142, 30, 44),
    ground_top=(255, 90, 90),
    ground_fill=(56, 10, 16),
    ground_line=(136, 28, 40),
    block_border=(255, 105, 95),
    block_fill=(78, 14, 22),
    spike_outer=(255, 235, 225),
    spike_inner=(225, 45, 55),
    accent=(255, 85, 75),
)

THEME_INFERNO_B = ColorTheme(
    name="Volcanic Gold",
    bg_top=(44, 14, 8),
    bg_bottom=(98, 36, 14),
    grid=(146, 60, 22),
    ground_top=(255, 160, 65),
    ground_fill=(58, 20, 10),
    ground_line=(138, 56, 22),
    block_border=(255, 175, 75),
    block_fill=(82, 30, 14),
    spike_outer=(255, 245, 220),
    spike_inner=(235, 105, 30),
    accent=(255, 150, 55),
)


class _Builder:
    """Convenient fluent builder for constructing level layouts."""

    def __init__(self) -> None:
        self.items: list[Obstacle] = []

    def block(self, x: float, y: float = 0.0, w: float = 1.0, h: float = 1.0) -> None:
        for dx in range(int(w)):
            for dy in range(int(h)):
                self.items.append(Obstacle(x + dx, y + dy, ObstacleKind.BLOCK))

    def pillar(self, x: float, h: int, base_y: float = 0.0) -> None:
        self.block(x, base_y, 1, h)

    def platform(self, x: float, y: float, length: int) -> None:
        for i in range(length):
            self.items.append(Obstacle(x + i, y, ObstacleKind.BLOCK))

    def slab_row(self, x: float, y: float, length: int) -> None:
        for i in range(length):
            self.items.append(Obstacle(x + i, y, ObstacleKind.SLAB))

    def spike(self, x: float, y: float = 0.0, count: int = 1) -> None:
        for i in range(count):
            self.items.append(Obstacle(x + i, y, ObstacleKind.SPIKE))

    def spike_down(self, x: float, y: float = 8.0, count: int = 1) -> None:
        for i in range(count):
            self.items.append(Obstacle(x + i, y, ObstacleKind.SPIKE_DOWN))

    def pad(self, x: float, y: float = 0.0, pink: bool = False) -> None:
        kind = ObstacleKind.PAD_PINK if pink else ObstacleKind.PAD_YELLOW
        self.items.append(Obstacle(x, y, kind, 1.0, 0.5))

    def orb(self, x: float, y: float, kind: ObstacleKind = ObstacleKind.ORB_YELLOW) -> None:
        self.items.append(Obstacle(x, y, kind, 1.0, 1.0))

    def portal(self, x: float, kind: ObstacleKind, y: float = 1.0, h: float = 3.5) -> None:
        self.items.append(Obstacle(x, y, kind, 1.0, h))

    def finish(self) -> list[Obstacle]:
        self.items.sort(key=lambda o: o.x)
        return self.items


# ── Level 1: Stereo Terminal (Easy ★☆☆☆☆) ───────────────────────────────────

def build_stereo_terminal() -> LevelData:
    b = _Builder()

    # Warm-up single & double spikes
    b.spike(16, 0, 1)
    b.spike(26, 0, 1)
    b.spike(35, 0, 2)

    # Classic GD stepping blocks (1 -> 2 -> platform)
    b.block(46, 0, 2, 1)
    b.spike(48, 0, 2)
    b.block(50, 0, 2, 2)
    b.spike(52, 0, 2)
    b.platform(54, 2, 4)
    b.spike(58, 0, 2)

    # Rhythm jumps + yellow jump pad showcase
    b.spike(68, 0, 2)
    b.pad(76, 0)
    b.spike(77, 0, 3)
    b.platform(80, 2, 5)
    b.spike(85, 0, 2)

    # Mini block hops
    b.block(94, 0, 2, 1)
    b.spike(96, 0, 2)
    b.block(98, 0, 2, 2)
    b.spike(100, 0, 2)
    b.platform(102, 1, 4)
    b.spike(106, 0, 1)

    # Ship portal section! (x = 116 .. 176)
    b.portal(116, ObstacleKind.PORTAL_SHIP, 0.0, 5.5)

    # Gentle wave pillars with wide 4.5-tile gaps
    b.block(126, 0, 2, 2)
    b.spike(126, 2, 2)

    b.block(136, 6, 2, 3)
    b.spike_down(136, 5, 2)

    b.block(146, 0, 3, 3)
    b.spike(146, 3, 3)

    b.block(157, 6, 3, 3)
    b.spike_down(157, 5, 3)

    # Center island — fly above or below!
    b.block(167, 3, 3, 2)

    # Back to Cube!
    b.portal(176, ObstacleKind.PORTAL_CUBE, 0.0, 8.5)

    # Final cube run with pads & stairs
    b.spike(186, 0, 1)
    b.spike(194, 0, 2)
    b.pad(202, 0)
    b.spike(203, 0, 3)
    b.platform(206, 2, 4)
    b.spike(210, 0, 2)
    b.platform(212, 1, 4)
    b.spike(222, 0, 2)
    b.block(230, 0, 2, 1)
    b.spike(232, 0, 2)
    b.block(234, 0, 3, 1)
    b.spike(243, 0, 1)

    return LevelData(
        id="stereo_terminal",
        name="Stereo Terminal",
        difficulty="EASY",
        stars=1,
        bpm=130,
        length=256.0,
        theme=THEME_STEREO_A,
        secondary_theme=THEME_STEREO_B,
        obstacles=b.finish(),
        description="Classic spikes, stair blocks, jump pads, and your first Ship flight.",
    )


# ── Level 2: Neon Pulse (Normal ★★☆☆☆) ──────────────────────────────────────

def build_neon_pulse() -> LevelData:
    b = _Builder()

    # Opening double spikes & platforms
    b.spike(15, 0, 2)
    b.block(23, 0, 2, 1)
    b.spike(25, 0, 2)
    b.block(27, 0, 2, 2)
    b.spike(29, 0, 2)
    b.platform(31, 1, 4)

    # First Jump Orb sequence!
    b.spike(40, 0, 5)
    b.orb(41.5, 1.8, ObstacleKind.ORB_YELLOW)
    b.platform(45, 2, 4)

    # Elevated jump + pink pad
    b.spike(49, 0, 3)
    b.platform(52, 1, 4)
    b.pad(55, 2, pink=True)
    b.spike(56, 0, 3)
    b.platform(59, 2, 4)
    b.spike(63, 0, 2)

    # Speed 1.3x + Orb Hop!
    b.portal(72, ObstacleKind.PORTAL_SPEED_2, 0.0, 5.5)
    b.spike(80, 0, 2)
    b.spike(89, 0, 2)
    b.block(97, 0, 2, 1)
    b.spike(99, 0, 5)
    b.orb(101.2, 2.2, ObstacleKind.ORB_YELLOW)
    b.platform(104, 2, 4)
    b.spike(108, 0, 2)

    # Ship section (x = 118 .. 182)
    b.portal(118, ObstacleKind.PORTAL_SHIP, 0.0, 8.5)
    b.portal(120, ObstacleKind.PORTAL_SPEED_1, 0.0, 8.5)

    b.block(128, 0, 2, 3)
    b.block(128, 7, 2, 2)

    b.block(138, 0, 2, 1)
    b.block(138, 5, 2, 4)

    b.block(148, 0, 2, 4)
    b.block(148, 8, 2, 1)

    b.block(158, 0, 2, 2)
    b.block(158, 6, 2, 3)

    b.block(168, 3, 3, 2)
    b.spike(168, 5, 3)

    # Back to Cube with fast finale!
    b.portal(180, ObstacleKind.PORTAL_CUBE, 0.0, 8.5)
    b.portal(186, ObstacleKind.PORTAL_SPEED_2, 0.0, 5.5)

    b.spike(196, 0, 2)
    b.pad(205, 0)
    b.spike(206, 0, 4)
    b.platform(210, 2, 4)
    b.spike(214, 0, 5)
    b.orb(216.2, 2.8, ObstacleKind.ORB_YELLOW)
    b.platform(219, 3, 4)
    b.spike(223, 0, 2)
    b.spike(233, 0, 2)
    b.spike(243, 0, 2)
    b.block(252, 0, 3, 1)
    b.spike(260, 0, 2)

    return LevelData(
        id="neon_pulse",
        name="Neon Pulse",
        difficulty="NORMAL",
        stars=2,
        bpm=142,
        length=274.0,
        theme=THEME_NEON_A,
        secondary_theme=THEME_NEON_B,
        obstacles=b.finish(),
        description="Introduces Jump Orbs, Speed Portals, and tighter synthwave Ship gates.",
    )


# ── Level 3: Polargeist Core (Hard ★★★☆☆) ───────────────────────────────────

def build_polargeist_core() -> LevelData:
    b = _Builder()

    # Fast start with pad + orb chain
    b.spike(14, 0, 2)
    b.pad(21, 0)
    b.spike(22, 0, 3)
    b.platform(25, 2, 4)
    b.spike(29, 0, 4)
    b.orb(30.3, 2.4, ObstacleKind.ORB_YELLOW)
    b.platform(33, 3, 4)
    b.spike(37, 0, 4)
    b.orb(38.5, 2.4, ObstacleKind.ORB_PINK)
    b.platform(41, 1, 4)

    # Gravity Flip section! (x = 52 .. 108)
    b.portal(52, ObstacleKind.PORTAL_GRAV_UP, 0.0, 6.5)
    # Player flips up to ceiling (y = 8.0), jumps downward over ceiling spikes!
    b.spike_down(65, 8, 1)
    b.spike_down(74, 8, 2)
    b.block(83, 7, 2, 2)   # Hanging block -> jump down to land on y=6 underside
    b.spike_down(85, 8, 2)
    b.block(87, 6, 3, 3)   # Hanging lower block -> jump to y=5 underside
    b.spike_down(96, 8, 2)

    # Return to normal gravity!
    b.portal(105, ObstacleKind.PORTAL_GRAV_DOWN, 2.0, 7.0)

    # Speed 1.3x cube gauntlet
    b.portal(115, ObstacleKind.PORTAL_SPEED_2, 0.0, 5.5)
    b.spike(124, 0, 2)
    b.block(132, 0, 2, 1)
    b.spike(134, 0, 2)
    b.block(136, 0, 2, 2)
    b.spike(138, 0, 4)
    b.orb(140.2, 2.8, ObstacleKind.ORB_YELLOW)
    b.platform(143, 3, 4)
    b.spike(147, 0, 3)
    b.pad(154, 0)
    b.spike(155, 0, 4)
    b.platform(159, 2, 4)

    # Ship corridor with alternating pillars (x = 170 .. 230)
    b.portal(170, ObstacleKind.PORTAL_SHIP, 0.0, 8.5)
    b.portal(172, ObstacleKind.PORTAL_SPEED_1, 0.0, 8.5)

    for idx, (bot_h, top_y) in enumerate([
        (2, 6),
        (4, 8),
        (1, 5),
        (3, 7),
        (2, 6),
        (4, 8),
    ]):
        cx = 181 + idx * 8
        b.block(cx, 0, 2, bot_h)
        b.block(cx, top_y, 2, 9 - top_y)

    # Final sprint as Cube!
    b.portal(232, ObstacleKind.PORTAL_CUBE, 0.0, 8.5)
    b.portal(236, ObstacleKind.PORTAL_SPEED_2, 0.0, 5.5)

    b.spike(245, 0, 2)
    b.spike(254, 0, 3)
    b.pad(263, 0)
    b.spike(264, 0, 4)
    b.platform(268, 2, 4)
    b.spike(272, 0, 4)
    b.orb(273.5, 2.3, ObstacleKind.ORB_YELLOW)
    b.platform(277, 2, 4)
    b.spike(287, 0, 2)

    return LevelData(
        id="polargeist_core",
        name="Polargeist Core",
        difficulty="HARD",
        stars=3,
        bpm=150,
        length=302.0,
        theme=THEME_MATRIX_A,
        secondary_theme=THEME_MATRIX_B,
        obstacles=b.finish(),
        description="Gravity flips, orb chains, and precision Ship corridors.",
    )


# ── Level 4: Cataclysmic Bit (Insane ★★★★☆) ─────────────────────────────────

def build_cataclysmic_bit() -> LevelData:
    b = _Builder()

    # Immediate speed boost!
    b.portal(8, ObstacleKind.PORTAL_SPEED_2, 0.0, 5.5)
    b.spike(18, 0, 2)
    b.spike(27, 0, 3)
    b.block(36, 0, 2, 1)
    b.spike(38, 0, 4)
    b.orb(40.2, 2.2, ObstacleKind.ORB_YELLOW)
    b.platform(43, 2, 4)
    b.spike(47, 0, 4)
    b.orb(49.2, 2.8, ObstacleKind.ORB_YELLOW)
    b.platform(52, 3, 4)

    # Hyper speed drop + pad chain!
    b.portal(62, ObstacleKind.PORTAL_SPEED_3, 0.0, 6.0)
    b.spike(72, 0, 3)
    b.pad(82, 0)
    b.spike(83, 0, 4)
    b.platform(87, 3, 4)
    b.spike(91, 0, 5)
    b.orb(93.6, 2.8, ObstacleKind.ORB_YELLOW)
    b.platform(97, 3, 4)
    b.spike(109, 0, 3)

    # Upside-down speed run!
    b.portal(118, ObstacleKind.PORTAL_SPEED_2, 0.0, 8.5)
    b.portal(120, ObstacleKind.PORTAL_GRAV_UP, 0.0, 6.5)
    b.spike_down(134, 8, 2)
    b.spike_down(144, 8, 2)
    b.block(153, 7, 2, 2)
    b.spike_down(155, 8, 2)
    b.block(158, 6, 3, 3)
    b.spike_down(168, 8, 2)
    b.portal(176, ObstacleKind.PORTAL_GRAV_DOWN, 2.0, 7.0)

    # Fast Ship Tunnel! (x = 186 .. 250)
    b.portal(186, ObstacleKind.PORTAL_SHIP, 0.0, 8.5)
    b.portal(188, ObstacleKind.PORTAL_SPEED_2, 0.0, 8.5)

    for idx, (bot_h, top_y) in enumerate([
        (2, 6),
        (3, 7),
        (4, 8),
        (2, 6),
        (1, 5),
        (3, 7),
        (2, 6),
    ]):
        cx = 198 + idx * 8
        b.block(cx, 0, 2, bot_h)
        b.block(cx, top_y, 2, 9 - top_y)

    # Final Hyper Cube Dash!
    b.portal(256, ObstacleKind.PORTAL_CUBE, 0.0, 8.5)
    b.portal(260, ObstacleKind.PORTAL_SPEED_3, 0.0, 5.5)
    b.spike(272, 0, 3)
    b.spike(283, 0, 3)
    b.pad(293, 0)
    b.spike(294, 0, 4)
    b.platform(298, 3, 4)
    b.spike(302, 0, 5)
    b.orb(304.2, 2.5, ObstacleKind.ORB_YELLOW)
    b.platform(308, 3, 4)
    b.spike(322, 0, 3)

    return LevelData(
        id="cataclysmic_bit",
        name="Cataclysmic Bit",
        difficulty="INSANE",
        stars=4,
        bpm=164,
        length=336.0,
        theme=THEME_INFERNO_A,
        secondary_theme=THEME_INFERNO_B,
        obstacles=b.finish(),
        description="1.5x hyper speed, inverted gravity runs, and intense Ship tunnels.",
    )


LEVEL_BUILDERS: list[Callable[[], LevelData]] = [
    build_stereo_terminal,
    build_neon_pulse,
    build_polargeist_core,
    build_cataclysmic_bit,
]


def get_all_levels() -> list[LevelData]:
    return [fn() for fn in LEVEL_BUILDERS]


def get_level_by_id(level_id: str) -> LevelData:
    for fn in LEVEL_BUILDERS:
        lvl = fn()
        if lvl.id == level_id:
            return lvl
    return build_stereo_terminal()


# ── Endless Procedural Generator ────────────────────────────────────────────

class EndlessGenerator:
    """Streams guaranteed-solvable obstacle chunks infinitely ahead of the player."""

    def __init__(self, seed: int | None = None) -> None:
        self.rng = random.Random(seed)
        self.cursor_x: float = 18.0
        self.in_ship: bool = False
        self.chunks_since_mode_switch: int = 0
        self.chunk_count: int = 0

    def create_level(self) -> LevelData:
        lvl = LevelData(
            id="endless_dash",
            name="Endless Dash",
            difficulty="ENDLESS",
            stars=5,
            bpm=140,
            length=999999.0,
            theme=THEME_STEREO_A,
            secondary_theme=THEME_NEON_A,
            obstacles=[],
            description="Infinite procedural Geometry Dash — how far can you survive?",
            endless=True,
        )
        self.ensure_ahead(lvl, 0.0)
        return lvl

    def ensure_ahead(self, level: LevelData, player_x: float) -> None:
        while self.cursor_x < player_x + 70.0:
            self._append_chunk(level)

        # Prune far behind obstacles
        cutoff = player_x - 24.0
        if level.obstacles and level.obstacles[0].x < cutoff:
            level.obstacles = [o for o in level.obstacles if o.x + o.w >= cutoff]

    def _append_chunk(self, level: LevelData) -> None:
        b = _Builder()
        x = self.cursor_x
        self.chunk_count += 1
        self.chunks_since_mode_switch += 1

        # Gradually escalate speed
        if self.chunk_count == 10:
            b.portal(x, ObstacleKind.PORTAL_SPEED_2, 0.0, 8.5)
            x += 8.0
        elif self.chunk_count == 24:
            b.portal(x, ObstacleKind.PORTAL_SPEED_3, 0.0, 8.5)
            x += 9.0

        # Toggle between Cube and Ship every 6-8 chunks
        if self.chunks_since_mode_switch >= 7 and self.rng.random() < 0.45:
            self.chunks_since_mode_switch = 0
            self.in_ship = not self.in_ship
            kind = ObstacleKind.PORTAL_SHIP if self.in_ship else ObstacleKind.PORTAL_CUBE
            b.portal(x, kind, 0.0, 8.5)
            x += 10.0

        if self.in_ship:
            gap_bot = self.rng.randint(1, 4)
            gap_size = 4 if self.chunk_count < 16 else 3
            top_y = min(8, gap_bot + gap_size)
            b.block(x, 0, 2, gap_bot)
            if top_y < 9:
                b.block(x, top_y, 2, 9 - top_y)
            x += self.rng.uniform(9.0, 11.5)
        else:
            pattern = self.rng.choice(["spike_single", "spike_double", "stair", "pad_gap", "orb_gap", "block_hop"])
            if pattern == "spike_single":
                b.spike(x, 0, 1)
                x += self.rng.uniform(8.0, 10.0)
            elif pattern == "spike_double":
                b.spike(x, 0, 2)
                x += self.rng.uniform(9.5, 11.5)
            elif pattern == "stair":
                b.block(x, 0, 2, 1)
                b.spike(x + 2, 0, 2)
                b.block(x + 4, 0, 2, 2)
                b.spike(x + 6, 0, 2)
                b.platform(x + 8, 1, 3)
                x += 16.0
            elif pattern == "pad_gap":
                b.pad(x, 0)
                b.spike(x + 1, 0, 4)
                b.platform(x + 6, 2, 4)
                x += 15.0
            elif pattern == "orb_gap":
                b.spike(x, 0, 5)
                b.orb(x + 2.2, 2.3, ObstacleKind.ORB_YELLOW)
                b.platform(x + 5, 2, 3)
                x += 14.0
            else:
                b.block(x, 0, 2, 1)
                b.spike(x + 2, 0, 2)
                b.block(x + 4, 0, 3, 1)
                x += 13.0

        level.obstacles.extend(b.items)
        self.cursor_x = x
