"""Lightweight particle effects system for Geometry Dash Terminal."""

from __future__ import annotations

import math
import random
from dataclasses import dataclass

from .types import RGB


@dataclass(slots=True)
class Particle:
    x: float
    y: float
    vx: float
    vy: float
    life: float
    max_life: float
    color: RGB
    char: str
    gravity: float = 0.0


class ParticleSystem:
    """Manages trails, jumps, portals, death shatters, and victory fireworks."""

    def __init__(self, max_particles: int = 160) -> None:
        self.particles: list[Particle] = []
        self.max_particles = max_particles
        self._trail_accum = 0.0

    def clear(self) -> None:
        self.particles.clear()
        self._trail_accum = 0.0

    def _add(self, p: Particle) -> None:
        if len(self.particles) >= self.max_particles:
            self.particles.pop(0)
        self.particles.append(p)

    def update(self, dt: float) -> None:
        alive: list[Particle] = []
        for p in self.particles:
            p.life -= dt
            if p.life <= 0.0:
                continue
            p.vy -= p.gravity * dt
            p.x += p.vx * dt
            p.y += p.vy * dt
            alive.append(p)
        self.particles = alive

    def emit_trail(
        self,
        x: float,
        y: float,
        color: RGB,
        dt: float,
        is_ship: bool = False,
        on_ground: bool = False,
        gravity_dir: int = 1,
    ) -> None:
        rate = 0.022 if is_ship else (0.032 if on_ground else 0.055)
        self._trail_accum += dt
        while self._trail_accum >= rate:
            self._trail_accum -= rate
            if is_ship:
                char = random.choice(["▪", "·", "✦", "•"])
                self._add(
                    Particle(
                        x=x - 0.15,
                        y=y + 0.35 + random.uniform(-0.2, 0.25),
                        vx=-random.uniform(3.5, 6.5),
                        vy=random.uniform(-1.8, 1.8),
                        life=random.uniform(0.18, 0.34),
                        max_life=0.34,
                        color=color,
                        char=char,
                    )
                )
            elif on_ground:
                foot_y = y + 0.08 if gravity_dir == 1 else y + 0.92
                self._add(
                    Particle(
                        x=x + 0.05,
                        y=foot_y,
                        vx=-random.uniform(1.5, 4.0),
                        vy=random.uniform(0.5, 2.2) * gravity_dir,
                        life=random.uniform(0.16, 0.28),
                        max_life=0.28,
                        color=color,
                        char=random.choice(["▪", "·", "."]),
                        gravity=6.0 * gravity_dir,
                    )
                )
            else:
                self._add(
                    Particle(
                        x=x + 0.2,
                        y=y + 0.45 + random.uniform(-0.15, 0.15),
                        vx=-random.uniform(0.8, 2.2),
                        vy=random.uniform(-0.8, 0.8),
                        life=random.uniform(0.14, 0.24),
                        max_life=0.24,
                        color=color,
                        char="·",
                    )
                )

    def emit_jump(self, x: float, y: float, color: RGB, gravity_dir: int = 1) -> None:
        base_y = y + (0.05 if gravity_dir == 1 else 0.95)
        for _ in range(7):
            self._add(
                Particle(
                    x=x + random.uniform(0.1, 0.8),
                    y=base_y,
                    vx=random.uniform(-4.5, 2.5),
                    vy=random.uniform(1.5, 5.0) * gravity_dir,
                    life=random.uniform(0.16, 0.30),
                    max_life=0.30,
                    color=color,
                    char=random.choice(["▪", "✦", "·"]),
                    gravity=14.0 * gravity_dir,
                )
            )

    def emit_burst(self, x: float, y: float, color: RGB, count: int = 14) -> None:
        for i in range(count):
            ang = (2.0 * math.pi * i) / count + random.uniform(-0.2, 0.2)
            spd = random.uniform(4.0, 11.0)
            self._add(
                Particle(
                    x=x + 0.5,
                    y=y + 0.5,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    life=random.uniform(0.22, 0.42),
                    max_life=0.42,
                    color=color,
                    char=random.choice(["✦", "✧", "▪", "•", "*"]),
                )
            )

    def emit_death(self, x: float, y: float, primary: RGB, secondary: RGB) -> None:
        chars = ["█", "▛", "▜", "▙", "▟", "▪", "✦", "◆", "*"]
        for i in range(34):
            ang = random.uniform(0.0, 2.0 * math.pi)
            spd = random.uniform(3.0, 18.0)
            col = primary if i % 2 == 0 else secondary
            self._add(
                Particle(
                    x=x + 0.5,
                    y=y + 0.5,
                    vx=math.cos(ang) * spd + 2.0,
                    vy=math.sin(ang) * spd,
                    life=random.uniform(0.32, 0.65),
                    max_life=0.65,
                    color=col,
                    char=random.choice(chars),
                    gravity=22.0,
                )
            )

    def emit_firework(self, x: float, y: float) -> None:
        palette = [
            (255, 90, 120),
            (80, 240, 255),
            (255, 225, 70),
            (130, 255, 110),
            (210, 120, 255),
        ]
        col = random.choice(palette)
        for i in range(20):
            ang = (2.0 * math.pi * i) / 20.0 + random.uniform(-0.1, 0.1)
            spd = random.uniform(4.5, 12.0)
            self._add(
                Particle(
                    x=x,
                    y=y,
                    vx=math.cos(ang) * spd,
                    vy=math.sin(ang) * spd,
                    life=random.uniform(0.45, 0.85),
                    max_life=0.85,
                    color=col,
                    char=random.choice(["✦", "★", "·", "•"]),
                    gravity=10.0,
                )
            )
