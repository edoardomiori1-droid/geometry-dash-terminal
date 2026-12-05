"""Core data types and constants for Geometry Dash Terminal."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import Enum, auto
from typing import Tuple

RGB = Tuple[int, int, int]


class GameMode(Enum):
    CUBE = auto()
    SHIP = auto()


class ObstacleKind(Enum):
    BLOCK = "block"
    SLAB = "slab"                  # Half-height platform (top half of tile)
    SPIKE = "spike"                # Ground/upward spike
    SPIKE_DOWN = "spike_down"      # Ceiling/downward spike
    PAD_YELLOW = "pad_yellow"      # High automatic bounce pad
    PAD_PINK = "pad_pink"          # Medium automatic bounce pad
    ORB_YELLOW = "orb_yellow"      # Mid-air jump orb
    ORB_PINK = "orb_pink"          # Gentle mid-air jump orb
    ORB_BLUE = "orb_blue"          # Mid-air gravity-flip orb
    PORTAL_SHIP = "portal_ship"    # Switch to Ship mode
    PORTAL_CUBE = "portal_cube"    # Switch to Cube mode
    PORTAL_GRAV_UP = "portal_grav_up"      # Flip gravity upward
    PORTAL_GRAV_DOWN = "portal_grav_down"  # Restore normal downward gravity
    PORTAL_SPEED_1 = "portal_speed_1"      # Normal speed (1.0x)
    PORTAL_SPEED_2 = "portal_speed_2"      # Fast speed (1.28x)
    PORTAL_SPEED_3 = "portal_speed_3"      # Hyper speed (1.52x)
    DECO_PILLAR = "deco_pillar"    # Non-lethal background visual pillar


@dataclass(slots=True)
class Obstacle:
    x: float
    y: float
    kind: ObstacleKind
    w: float = 1.0
    h: float = 1.0
    triggered: bool = False  # Tracks consumed orbs/pads/portals for current attempt


@dataclass(frozen=True)
class ColorTheme:
    name: str
    bg_top: RGB
    bg_bottom: RGB
    grid: RGB
    ground_top: RGB
    ground_fill: RGB
    ground_line: RGB
    block_border: RGB
    block_fill: RGB
    spike_outer: RGB
    spike_inner: RGB
    accent: RGB


@dataclass(slots=True)
class LevelData:
    id: str
    name: str
    difficulty: str
    stars: int
    bpm: int
    length: float
    theme: ColorTheme
    secondary_theme: ColorTheme
    obstacles: list[Obstacle] = field(default_factory=list)
    ceiling_y: float = 9.0
    description: str = ""
    endless: bool = False


@dataclass(slots=True)
class Checkpoint:
    x: float
    y: float
    vy: float
    mode: GameMode
    gravity_dir: int
    speed_mult: float
    rotation: float


@dataclass(slots=True)
class PlayerState:
    x: float = 0.0
    y: float = 0.0
    vy: float = 0.0
    mode: GameMode = GameMode.CUBE
    gravity_dir: int = 1          # +1 = normal (falls down), -1 = inverted (falls up)
    speed_mult: float = 1.0
    on_ground: bool = True
    rotation: float = 0.0         # Degrees clockwise
    alive: bool = True
    won: bool = False
    coyote_timer: float = 0.0
    jump_buffer: float = 0.0
    ship_thrust_timer: float = 0.0
    ship_dive_timer: float = 0.0
    jumps: int = 0
    invuln_flash: float = 0.0
    portal_flash: float = 0.0
    portal_flash_color: RGB = (255, 255, 255)


@dataclass(frozen=True)
class IconStyle:
    id: str
    name: str
    top_chars: str      # 4 chars
    bottom_chars: str   # 4 chars
    eye_positions: Tuple[int, ...] = (1, 2)


@dataclass(frozen=True)
class PlayerPalette:
    id: str
    name: str
    primary: RGB
    secondary: RGB
    glow: RGB


ICON_STYLES: list[IconStyle] = [
    IconStyle("classic", "Classic", "▛▀▀▜", "▙▄▄▟"),
    IconStyle("visor", "Cyber Visor", "▛══▜", "▙▄▄▟"),
    IconStyle("twin", "Twin Eyes", "▛▪▪▜", "▙▀▀▟"),
    IconStyle("diamond", "Prism", "▛◢◣▜", "▙◥◤▟"),
    IconStyle("cyclops", "Cyclops", "▛╺◉▜", "▙▄▄▟"),
    IconStyle("knight", "Mecha", "▛▛▜▜", "▙▙▟▟"),
]

PLAYER_PALETTES: list[PlayerPalette] = [
    PlayerPalette("lime", "Electric Lime", (120, 255, 70), (0, 225, 255), (180, 255, 130)),
    PlayerPalette("cyan", "Neon Cyan", (0, 240, 255), (255, 230, 60), (140, 255, 255)),
    PlayerPalette("gold", "Solar Gold", (255, 210, 40), (255, 80, 120), (255, 240, 140)),
    PlayerPalette("magenta", "Hyper Pink", (255, 70, 210), (70, 245, 255), (255, 160, 240)),
    PlayerPalette("crimson", "Inferno", (255, 65, 65), (255, 215, 50), (255, 145, 95)),
    PlayerPalette("violet", "Ultraviolet", (175, 100, 255), (90, 255, 200), (215, 175, 255)),
    PlayerPalette("frost", "Glacier", (220, 245, 255), (75, 155, 255), (255, 255, 255)),
    PlayerPalette("emerald", "Matrix", (40, 255, 140), (15, 90, 45), (130, 255, 190)),
]

# Physics constants (world units = tiles)
BASE_SPEED = 10.5
CUBE_GRAVITY = 96.0
CUBE_JUMP_VEL = 20.6
CUBE_MAX_FALL = 28.0
PAD_YELLOW_VEL = 27.6
PAD_PINK_VEL = 23.2
ORB_YELLOW_VEL = 21.2
ORB_PINK_VEL = 17.6
ORB_BLUE_VEL = 13.0

SHIP_GRAVITY = 30.0
SHIP_THRUST_ACCEL = 68.0
SHIP_DIVE_ACCEL = 42.0
SHIP_MAX_VY = 11.5

COYOTE_TIME = 0.065
JUMP_BUFFER_TIME = 0.125
SHIP_THRUST_HOLD = 0.165
SHIP_DIVE_HOLD = 0.11
