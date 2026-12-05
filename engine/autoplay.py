"""Lookahead AI autopilot for Demo Mode and automated level solvability checks."""

from __future__ import annotations

from dataclasses import replace

from .physics import apply_dive_input, apply_jump_input, step_physics
from .types import GameMode, LevelData, Obstacle, ObstacleKind, PlayerState


def _clone_slice(level: LevelData, min_x: float, max_x: float) -> LevelData:
    obs = [
        Obstacle(o.x, o.y, o.kind, o.w, o.h, o.triggered)
        for o in level.obstacles
        if o.x + o.w >= min_x and o.x <= max_x
    ]
    return LevelData(
        id=level.id,
        name=level.name,
        difficulty=level.difficulty,
        stars=level.stars,
        bpm=level.bpm,
        length=level.length,
        theme=level.theme,
        secondary_theme=level.secondary_theme,
        obstacles=obs,
        ceiling_y=level.ceiling_y,
        endless=level.endless,
    )


def _simulate_survival(
    player: PlayerState,
    slice_level: LevelData,
    press_jump_first: bool,
    horizon: float = 0.55,
    dt: float = 1.0 / 60.0,
    allow_future_orbs: bool = True,
) -> tuple[bool, float]:
    """Return (survived_full_horizon, final_x) for a quick rollout."""
    sim_p = replace(player)
    sim_lvl = LevelData(
        id=slice_level.id,
        name=slice_level.name,
        difficulty=slice_level.difficulty,
        stars=slice_level.stars,
        bpm=slice_level.bpm,
        length=slice_level.length,
        theme=slice_level.theme,
        secondary_theme=slice_level.secondary_theme,
        obstacles=[
            Obstacle(o.x, o.y, o.kind, o.w, o.h, o.triggered)
            for o in slice_level.obstacles
        ],
        ceiling_y=slice_level.ceiling_y,
        endless=slice_level.endless,
    )
    if press_jump_first:
        apply_jump_input(sim_p)

    t = 0.0
    while t < horizon and sim_p.alive and not sim_p.won:
        if allow_future_orbs and sim_p.mode == GameMode.CUBE and not sim_p.on_ground:
            for obs in sim_lvl.obstacles:
                if obs.triggered:
                    continue
                if obs.kind in (ObstacleKind.ORB_YELLOW, ObstacleKind.ORB_PINK, ObstacleKind.ORB_BLUE):
                    if (
                        abs((sim_p.x + 0.5) - (obs.x + 0.5)) <= 0.55
                        and abs((sim_p.y + 0.5) - (obs.y + 0.5)) <= 0.75
                    ):
                        apply_jump_input(sim_p)
                        break
        step_physics(sim_p, sim_lvl, dt)
        t += dt
    return sim_p.alive or sim_p.won, sim_p.x


def _ship_target_y(player: PlayerState, level: LevelData) -> float:
    """Compute ideal vertical target center for Ship mode based on upcoming gaps."""
    look_start = player.x - 0.5
    look_end = player.x + 12.0 * player.speed_mult

    nearest_x: float | None = None
    for obs in level.obstacles:
        if obs.kind not in (
            ObstacleKind.BLOCK,
            ObstacleKind.SLAB,
            ObstacleKind.SPIKE,
            ObstacleKind.SPIKE_DOWN,
        ):
            continue
        if obs.x + obs.w < look_start or obs.x > look_end:
            continue
        if nearest_x is None or obs.x < nearest_x:
            nearest_x = obs.x

    if nearest_x is None:
        return (level.ceiling_y - 1.0) * 0.5

    blocked = [False] * int(level.ceiling_y)
    for obs in level.obstacles:
        if obs.kind not in (
            ObstacleKind.BLOCK,
            ObstacleKind.SLAB,
            ObstacleKind.SPIKE,
            ObstacleKind.SPIKE_DOWN,
        ):
            continue
        if obs.x + obs.w < nearest_x - 0.3 or obs.x > nearest_x + 3.2:
            continue
        y0 = max(0, int(obs.y))
        y1 = min(int(level.ceiling_y), int(obs.y + obs.h + 0.99))
        for yi in range(y0, y1):
            blocked[yi] = True

    best_lo, best_hi = 0, 0
    cur_lo = -1
    for yi, is_blk in enumerate(blocked):
        if not is_blk:
            if cur_lo == -1:
                cur_lo = yi
        else:
            if cur_lo != -1:
                if yi - cur_lo > best_hi - best_lo:
                    best_lo, best_hi = cur_lo, yi
                cur_lo = -1
    if cur_lo != -1 and len(blocked) - cur_lo > best_hi - best_lo:
        best_lo, best_hi = cur_lo, len(blocked)

    if best_hi <= best_lo:
        return (level.ceiling_y - 1.0) * 0.5

    return 0.5 * (best_lo + best_hi) - 0.5


class AutoplayBot:
    """Decides inputs each frame to play through levels automatically."""

    def decide(self, player: PlayerState, level: LevelData) -> tuple[bool, bool]:
        """Return (want_jump, want_dive) for the current frame."""
        if not player.alive or player.won:
            return False, False

        if player.mode == GameMode.SHIP:
            target_y = _ship_target_y(player, level)
            err = target_y - player.y
            desired_vy = max(-8.0, min(8.0, err * 4.0))
            if player.gravity_dir == 1:
                if player.vy < desired_vy - 0.30:
                    return True, False
                if player.vy > desired_vy + 1.20:
                    return False, True
            else:
                if player.vy > desired_vy + 0.30:
                    return True, False
                if player.vy < desired_vy - 1.20:
                    return False, True
            return False, False

        # Cube mode
        slice_lvl = _clone_slice(level, player.x - 1.5, player.x + 14.0 * player.speed_mult)

        # 1. Jump Orbs: trigger near center when doing nothing leads to death
        for obs in slice_lvl.obstacles:
            if obs.triggered:
                continue
            if obs.kind in (ObstacleKind.ORB_YELLOW, ObstacleKind.ORB_PINK, ObstacleKind.ORB_BLUE):
                if (
                    abs((player.x + 0.5) - (obs.x + 0.5)) <= 0.72
                    and abs((player.y + 0.5) - (obs.y + 0.5)) <= 0.85
                ):
                    surv_wait, x_wait = _simulate_survival(
                        player, slice_lvl, False, horizon=0.52, allow_future_orbs=False
                    )
                    surv_orb, x_orb = _simulate_survival(
                        player, slice_lvl, True, horizon=0.52, allow_future_orbs=True
                    )
                    if (not surv_wait and surv_orb) or (not surv_wait and x_orb > x_wait + 0.5):
                        return True, False

        if not player.on_ground and player.coyote_timer <= 0.0:
            return False, False

        # 2. Check if doing nothing is completely safe for 0.36s
        surv_coast, x_coast = _simulate_survival(player, slice_lvl, False, horizon=0.36)
        if surv_coast:
            return False, False

        # 3. Danger is within 0.36s! Check if jumping right now survives
        surv_now, x_now = _simulate_survival(player, slice_lvl, True, horizon=0.52)

        # Check what happens if we wait 0.05s and then jump
        sim_wait = replace(player)
        sim_lvl = _clone_slice(level, player.x - 1.5, player.x + 14.0 * player.speed_mult)
        step_physics(sim_wait, sim_lvl, 0.05)

        if not sim_wait.alive:
            # Waiting 50ms kills us — must jump now!
            return True, False

        surv_later, x_later = _simulate_survival(sim_wait, sim_lvl, True, horizon=0.52)

        # If jumping now survives AND waiting makes it fail, jump right now!
        if surv_now and not surv_later:
            return True, False

        # If coasting dies very soon (< 0.12s) and jumping now is better than coasting, jump!
        surv_imminent, _ = _simulate_survival(player, slice_lvl, False, horizon=0.12)
        if not surv_imminent and (surv_now or x_now > x_coast + 0.3):
            return True, False

        # If we're about to walk off a platform edge (coyote/drop) and jumping now survives better
        if not sim_wait.on_ground and surv_now and not surv_later:
            return True, False

        return False, False
