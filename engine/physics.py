"""Deterministic, substepped Geometry Dash physics and collision engine."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Iterable

from .types import (
    BASE_SPEED,
    COYOTE_TIME,
    CUBE_GRAVITY,
    CUBE_JUMP_VEL,
    CUBE_MAX_FALL,
    JUMP_BUFFER_TIME,
    ORB_BLUE_VEL,
    ORB_PINK_VEL,
    ORB_YELLOW_VEL,
    PAD_PINK_VEL,
    PAD_YELLOW_VEL,
    RGB,
    SHIP_DIVE_ACCEL,
    SHIP_DIVE_HOLD,
    SHIP_GRAVITY,
    SHIP_MAX_VY,
    SHIP_THRUST_ACCEL,
    SHIP_THRUST_HOLD,
    GameMode,
    LevelData,
    Obstacle,
    ObstacleKind,
    PlayerState,
)

MAX_SUBSTEP = 1.0 / 180.0


@dataclass(slots=True)
class PhysicsEvent:
    kind: str  # "jump", "pad", "orb", "portal", "death", "win"
    x: float
    y: float
    color: RGB = (255, 255, 255)
    label: str = ""


def _aabb_overlap(
    ax1: float, ay1: float, ax2: float, ay2: float,
    bx1: float, by1: float, bx2: float, by2: float,
) -> bool:
    return ax1 < bx2 and ax2 > bx1 and ay1 < by2 and ay2 > by1


def _snap_angle(deg: float) -> float:
    return round(deg / 90.0) * 90.0


def apply_jump_input(player: PlayerState) -> None:
    """Register a jump / thrust / orb input press."""
    player.jump_buffer = JUMP_BUFFER_TIME
    if player.mode == GameMode.SHIP:
        player.ship_thrust_timer = SHIP_THRUST_HOLD
        player.ship_dive_timer = 0.0
        # Give a subtle responsive velocity catch when tapping while falling fast
        if player.gravity_dir == 1 and player.vy < -2.5:
            player.vy = max(player.vy + 2.4, -2.5)
        elif player.gravity_dir == -1 and player.vy > 2.5:
            player.vy = min(player.vy - 2.4, 2.5)


def apply_dive_input(player: PlayerState) -> None:
    """Register a downward dive nudge in Ship mode."""
    if player.mode == GameMode.SHIP:
        player.ship_thrust_timer = 0.0
        player.ship_dive_timer = SHIP_DIVE_HOLD


def _nearby_obstacles(level: LevelData, px: float) -> Iterable[Obstacle]:
    """Yield obstacles horizontally close to the player."""
    min_x = px - 2.5
    max_x = px + 3.0
    for obs in level.obstacles:
        if obs.x + obs.w >= min_x and obs.x <= max_x:
            yield obs


def _try_trigger_orb(
    player: PlayerState,
    nearby: list[Obstacle],
    events: list[PhysicsEvent],
) -> bool:
    """If player overlaps an unconsumed Jump Orb, activate it and return True."""
    px1, py1 = player.x + 0.05, player.y + 0.05
    px2, py2 = player.x + 0.95, player.y + 0.95
    for obs in nearby:
        if obs.triggered:
            continue
        if obs.kind not in (ObstacleKind.ORB_YELLOW, ObstacleKind.ORB_PINK, ObstacleKind.ORB_BLUE):
            continue
        if _aabb_overlap(
            px1, py1, px2, py2,
            obs.x - 0.35, obs.y - 0.35, obs.x + obs.w + 0.35, obs.y + obs.h + 0.35,
        ):
            obs.triggered = True
            player.on_ground = False
            player.coyote_timer = 0.0
            player.jump_buffer = 0.0
            player.jumps += 1
            if obs.kind == ObstacleKind.ORB_YELLOW:
                player.vy = ORB_YELLOW_VEL * player.gravity_dir
                events.append(PhysicsEvent("orb", obs.x, obs.y, (255, 230, 50)))
            elif obs.kind == ObstacleKind.ORB_PINK:
                player.vy = ORB_PINK_VEL * player.gravity_dir
                events.append(PhysicsEvent("orb", obs.x, obs.y, (255, 110, 220)))
            elif obs.kind == ObstacleKind.ORB_BLUE:
                player.gravity_dir *= -1
                player.vy = ORB_BLUE_VEL * player.gravity_dir
                events.append(PhysicsEvent("orb", obs.x, obs.y, (70, 220, 255), "GRAV FLIP"))
            return True
    return False


def step_physics(
    player: PlayerState,
    level: LevelData,
    dt: float,
) -> list[PhysicsEvent]:
    """Advance player physics by dt seconds using fixed micro-substeps."""
    if not player.alive or player.won:
        return []

    dt = min(dt, 0.05)
    events: list[PhysicsEvent] = []
    remaining = dt

    while remaining > 1e-6 and player.alive and not player.won:
        step = min(remaining, MAX_SUBSTEP)
        remaining -= step
        _substep(player, level, step, events)

    return events


def _substep(
    player: PlayerState,
    level: LevelData,
    dt: float,
    events: list[PhysicsEvent],
) -> None:
    # Decay timers
    if player.jump_buffer > 0.0:
        player.jump_buffer = max(0.0, player.jump_buffer - dt)
    if player.coyote_timer > 0.0:
        player.coyote_timer = max(0.0, player.coyote_timer - dt)
    if player.ship_thrust_timer > 0.0:
        player.ship_thrust_timer = max(0.0, player.ship_thrust_timer - dt)
    if player.ship_dive_timer > 0.0:
        player.ship_dive_timer = max(0.0, player.ship_dive_timer - dt)
    if player.portal_flash > 0.0:
        player.portal_flash = max(0.0, player.portal_flash - dt)

    nearby = list(_nearby_obstacles(level, player.x))

    # Handle buffered jump or orb activation
    if player.jump_buffer > 0.0:
        if not _try_trigger_orb(player, nearby, events):
            if player.mode == GameMode.CUBE and (player.on_ground or player.coyote_timer > 0.0):
                player.vy = CUBE_JUMP_VEL * player.gravity_dir
                player.on_ground = False
                player.coyote_timer = 0.0
                player.jump_buffer = 0.0
                player.jumps += 1
                events.append(PhysicsEvent("jump", player.x, player.y))

    prev_y = player.y
    vx = BASE_SPEED * player.speed_mult

    # Vertical acceleration
    if player.mode == GameMode.CUBE:
        player.vy -= CUBE_GRAVITY * player.gravity_dir * dt
        if player.gravity_dir == 1:
            player.vy = max(-CUBE_MAX_FALL, player.vy)
        else:
            player.vy = min(CUBE_MAX_FALL, player.vy)
    else:
        # Ship mode
        if player.ship_thrust_timer > 0.0:
            accel = (SHIP_THRUST_ACCEL - SHIP_GRAVITY) * player.gravity_dir
        elif player.ship_dive_timer > 0.0:
            accel = -(SHIP_GRAVITY + SHIP_DIVE_ACCEL) * player.gravity_dir
        else:
            accel = -SHIP_GRAVITY * player.gravity_dir
        player.vy += accel * dt
        player.vy = max(-SHIP_MAX_VY, min(SHIP_MAX_VY, player.vy))

    # Integrate position
    player.x += vx * dt
    player.y += player.vy * dt

    was_on_ground = player.on_ground
    player.on_ground = False

    # Floor boundary (y = 0)
    if player.y <= 0.0:
        player.y = 0.0
        if player.gravity_dir == 1:
            player.vy = max(0.0, player.vy)
            player.on_ground = True
        else:
            player.vy = max(0.0, player.vy)

    # Ceiling boundary (y = ceiling_y)
    max_y = level.ceiling_y - 1.0
    if player.y >= max_y:
        player.y = max_y
        if player.gravity_dir == -1:
            player.vy = min(0.0, player.vy)
            player.on_ground = True
        else:
            player.vy = min(0.0, player.vy)

    # Refresh nearby after movement
    nearby = list(_nearby_obstacles(level, player.x))

    # 1. Solid Blocks & Half-Slabs (resolve ground/ledge support before pads/portals)
    for obs in nearby:
        if obs.kind not in (ObstacleKind.BLOCK, ObstacleKind.SLAB):
            continue
        bx1 = obs.x
        bx2 = obs.x + obs.w
        if obs.kind == ObstacleKind.SLAB:
            by1 = obs.y + 0.5
            by2 = obs.y + 1.0
        else:
            by1 = obs.y
            by2 = obs.y + obs.h

        if not _aabb_overlap(player.x + 0.10, player.y, player.x + 0.90, player.y + 1.0, bx1, by1, bx2, by2):
            continue

        # Check safe landing / sliding on top
        ledge_tol = 0.30
        if prev_y >= by2 - ledge_tol and player.vy <= 2.0:
            if player.gravity_dir == 1 or player.mode == GameMode.SHIP:
                player.y = by2
                player.vy = max(0.0, player.vy)
                if player.gravity_dir == 1:
                    player.on_ground = True
                continue

        # Check safe landing / sliding on bottom
        if prev_y + 1.0 <= by1 + ledge_tol and player.vy >= -2.0:
            if player.gravity_dir == -1 or player.mode == GameMode.SHIP:
                player.y = by1 - 1.0
                player.vy = min(0.0, player.vy)
                if player.gravity_dir == -1:
                    player.on_ground = True
                continue

        # Side or lethal ceiling collision
        player.alive = False
        events.append(PhysicsEvent("death", player.x, player.y, (255, 80, 80), "CRASH"))
        return

    # 2. Portals & Jump Pads (non-lethal triggers)
    px1, py1 = player.x + 0.08, player.y + 0.05
    px2, py2 = player.x + 0.92, player.y + 0.95

    for obs in nearby:
        k = obs.kind
        if k in (ObstacleKind.PAD_YELLOW, ObstacleKind.PAD_PINK):
            if not obs.triggered and _aabb_overlap(
                px1, py1, px2, py2,
                obs.x + 0.04, obs.y, obs.x + obs.w - 0.04, obs.y + 0.55,
            ):
                obs.triggered = True
                boost = PAD_YELLOW_VEL if k == ObstacleKind.PAD_YELLOW else PAD_PINK_VEL
                player.vy = boost * player.gravity_dir
                player.on_ground = False
                player.coyote_timer = 0.0
                col = (255, 225, 40) if k == ObstacleKind.PAD_YELLOW else (255, 110, 220)
                events.append(PhysicsEvent("pad", obs.x, obs.y, col))
        elif k in (
            ObstacleKind.PORTAL_SHIP,
            ObstacleKind.PORTAL_CUBE,
            ObstacleKind.PORTAL_GRAV_UP,
            ObstacleKind.PORTAL_GRAV_DOWN,
            ObstacleKind.PORTAL_SPEED_1,
            ObstacleKind.PORTAL_SPEED_2,
            ObstacleKind.PORTAL_SPEED_3,
        ):
            if not obs.triggered and _aabb_overlap(
                px1, py1, px2, py2,
                obs.x, obs.y, obs.x + obs.w, obs.y + obs.h,
            ):
                obs.triggered = True
                _apply_portal(player, obs, events)

    # 3. Spikes (forgiving inner hitbox matching GD feel)
    for obs in nearby:
        if obs.kind == ObstacleKind.SPIKE:
            sx1, sx2 = obs.x + 0.30, obs.x + obs.w - 0.30
            sy1, sy2 = obs.y + 0.04, obs.y + obs.h * 0.60
            if _aabb_overlap(player.x + 0.12, player.y + 0.06, player.x + 0.88, player.y + 0.94, sx1, sy1, sx2, sy2):
                player.alive = False
                events.append(PhysicsEvent("death", player.x, player.y, (255, 70, 90), "SPIKE"))
                return
        elif obs.kind == ObstacleKind.SPIKE_DOWN:
            sx1, sx2 = obs.x + 0.30, obs.x + obs.w - 0.30
            sy1, sy2 = obs.y + obs.h * 0.40, obs.y + obs.h - 0.04
            if _aabb_overlap(player.x + 0.12, player.y + 0.06, player.x + 0.88, player.y + 0.94, sx1, sy1, sx2, sy2):
                player.alive = False
                events.append(PhysicsEvent("death", player.x, player.y, (255, 70, 90), "SPIKE"))
                return

    # Coyote time update
    if was_on_ground and not player.on_ground and player.mode == GameMode.CUBE:
        # Only grant coyote time when walking off an edge (not after jumping)
        if (player.gravity_dir == 1 and player.vy <= 0.5) or (player.gravity_dir == -1 and player.vy >= -0.5):
            player.coyote_timer = COYOTE_TIME

    # Rotation animation
    if player.mode == GameMode.CUBE:
        if player.on_ground:
            target = _snap_angle(player.rotation)
            diff = target - player.rotation
            player.rotation += diff * min(1.0, dt * 28.0)
            if abs(diff) < 0.5:
                player.rotation = target % 360.0
        else:
            player.rotation = (player.rotation + 390.0 * player.gravity_dir * dt) % 360.0
    else:
        # Ship nose tilt tracks vertical velocity
        target_tilt = max(-28.0, min(28.0, -player.vy * 2.4))
        player.rotation += (target_tilt - player.rotation) * min(1.0, dt * 16.0)

    # Check level completion
    if not level.endless and player.x >= level.length:
        player.won = True
        events.append(PhysicsEvent("win", player.x, player.y, (100, 255, 160), "COMPLETE!"))


def _apply_portal(player: PlayerState, obs: Obstacle, events: list[PhysicsEvent]) -> None:
    k = obs.kind
    if k == ObstacleKind.PORTAL_SHIP:
        player.mode = GameMode.SHIP
        player.vy = max(-4.0, min(4.0, player.vy * 0.4))
        player.portal_flash = 0.28
        player.portal_flash_color = (255, 95, 200)
        events.append(PhysicsEvent("portal", obs.x, obs.y + obs.h * 0.5, (255, 95, 200), "SHIP MODE"))
    elif k == ObstacleKind.PORTAL_CUBE:
        player.mode = GameMode.CUBE
        player.ship_thrust_timer = 0.0
        player.ship_dive_timer = 0.0
        player.portal_flash = 0.28
        player.portal_flash_color = (80, 255, 120)
        events.append(PhysicsEvent("portal", obs.x, obs.y + obs.h * 0.5, (80, 255, 120), "CUBE MODE"))
    elif k == ObstacleKind.PORTAL_GRAV_UP:
        if player.gravity_dir != -1:
            player.gravity_dir = -1
            player.vy = max(player.vy, 6.0)
        player.portal_flash = 0.28
        player.portal_flash_color = (255, 210, 50)
        events.append(PhysicsEvent("portal", obs.x, obs.y + obs.h * 0.5, (255, 210, 50), "GRAVITY FLIP"))
    elif k == ObstacleKind.PORTAL_GRAV_DOWN:
        if player.gravity_dir != 1:
            player.gravity_dir = 1
            player.vy = min(player.vy, -6.0)
        player.portal_flash = 0.28
        player.portal_flash_color = (70, 210, 255)
        events.append(PhysicsEvent("portal", obs.x, obs.y + obs.h * 0.5, (70, 210, 255), "NORMAL GRAV"))
    elif k == ObstacleKind.PORTAL_SPEED_1:
        player.speed_mult = 1.0
        player.portal_flash = 0.22
        player.portal_flash_color = (90, 220, 255)
        events.append(PhysicsEvent("portal", obs.x, obs.y + obs.h * 0.5, (90, 220, 255), "SPEED 1x"))
    elif k == ObstacleKind.PORTAL_SPEED_2:
        player.speed_mult = 1.26
        player.portal_flash = 0.22
        player.portal_flash_color = (120, 255, 90)
        events.append(PhysicsEvent("portal", obs.x, obs.y + obs.h * 0.5, (120, 255, 90), "SPEED 1.3x"))
    elif k == ObstacleKind.PORTAL_SPEED_3:
        player.speed_mult = 1.48
        player.portal_flash = 0.22
        player.portal_flash_color = (255, 130, 60)
        events.append(PhysicsEvent("portal", obs.x, obs.y + obs.h * 0.5, (255, 130, 60), "SPEED 1.5x"))
