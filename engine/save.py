"""Persistent save data for progress, stats, and player customization."""

from __future__ import annotations

import json
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

SAVE_PATH = Path.home() / ".geometry_dash_terminal.json"


@dataclass
class LevelProgress:
    best_normal: int = 0
    best_practice: int = 0
    attempts: int = 0
    completed: bool = False


@dataclass
class SaveData:
    icon_id: str = "classic"
    palette_id: str = "lime"
    endless_best: int = 0
    total_jumps: int = 0
    total_attempts: int = 0
    levels: dict[str, LevelProgress] = field(default_factory=dict)

    def get_level(self, level_id: str) -> LevelProgress:
        if level_id not in self.levels:
            self.levels[level_id] = LevelProgress()
        return self.levels[level_id]

    def record_attempt(self, level_id: str, pct: int, practice: bool, won: bool, jumps: int) -> bool:
        """Record attempt outcome. Returns True if a new best percentage was reached."""
        self.total_attempts += 1
        self.total_jumps += jumps
        lp = self.get_level(level_id)
        lp.attempts += 1
        new_best = False
        clamped = max(0, min(100, pct))
        if practice:
            if clamped > lp.best_practice:
                lp.best_practice = clamped
                new_best = True
        else:
            if clamped > lp.best_normal:
                lp.best_normal = clamped
                new_best = True
            if won:
                lp.best_normal = 100
                lp.completed = True
        self.save()
        return new_best

    def record_endless(self, score: int, jumps: int) -> bool:
        self.total_attempts += 1
        self.total_jumps += jumps
        new_best = score > self.endless_best
        if new_best:
            self.endless_best = score
        self.save()
        return new_best

    def save(self, path: Path = SAVE_PATH) -> None:
        payload: dict[str, Any] = {
            "icon_id": self.icon_id,
            "palette_id": self.palette_id,
            "endless_best": self.endless_best,
            "total_jumps": self.total_jumps,
            "total_attempts": self.total_attempts,
            "levels": {
                lid: {
                    "best_normal": lp.best_normal,
                    "best_practice": lp.best_practice,
                    "attempts": lp.attempts,
                    "completed": lp.completed,
                }
                for lid, lp in self.levels.items()
            },
        }
        try:
            path.write_text(json.dumps(payload, indent=2), encoding="utf-8")
        except OSError:
            pass

    @classmethod
    def load(cls, path: Path = SAVE_PATH) -> "SaveData":
        if not path.exists():
            return cls()
        try:
            raw = json.loads(path.read_text(encoding="utf-8"))
            levels: dict[str, LevelProgress] = {}
            for lid, item in raw.get("levels", {}).items():
                levels[lid] = LevelProgress(
                    best_normal=int(item.get("best_normal", 0)),
                    best_practice=int(item.get("best_practice", 0)),
                    attempts=int(item.get("attempts", 0)),
                    completed=bool(item.get("completed", False)),
                )
            return cls(
                icon_id=str(raw.get("icon_id", "classic")),
                palette_id=str(raw.get("palette_id", "lime")),
                endless_best=int(raw.get("endless_best", 0)),
                total_jumps=int(raw.get("total_jumps", 0)),
                total_attempts=int(raw.get("total_attempts", 0)),
                levels=levels,
            )
        except (OSError, ValueError, TypeError):
            return cls()
