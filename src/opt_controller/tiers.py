"""Work tiers and subsystem state."""

from __future__ import annotations

from dataclasses import dataclass, field
from enum import IntEnum
from typing import Optional, Union


class WorkTier(IntEnum):
    """Cooperative priority tiers (not OS thread priorities)."""

    FOREGROUND = 0  # critical: every relevant tick
    SECONDARY = 1  # important, short interval
    BACKGROUND = 2  # cold systems, long interval
    HIBERNATING = 3  # almost idle, rare wake-ups


# Flexible id: use string or the helper enum below
SubsystemId = Union[str, "BuiltinSubsystem"]


class BuiltinSubsystem(str):
    """Optional well-known names (host may use any string)."""

    STORYTELLER = "storyteller"
    INCIDENTS = "incidents"
    COMBAT = "combat"
    PATHFINDING = "pathfinding"
    AI = "ai"
    ANALYTICS = "analytics"
    NETWORK = "network"
    UI = "ui"
    IO = "io"
    CLEANUP = "cleanup"
    CUSTOM = "custom"


@dataclass
class SubsystemState:
    id: str
    tier: WorkTier = WorkTier.SECONDARY
    last_activity_tick: int = 0
    last_checked_tick: int = 0
    check_interval_ticks: int = 60
    heat: float = 0.0  # 0 = cold, 1 = very active
    consecutive_idle_cycles: int = 0
    label: str = ""

    def should_check_now(self, now: int) -> bool:
        return (now - self.last_checked_tick) >= self.check_interval_ticks

    def mark_checked(self, now: int) -> None:
        self.last_checked_tick = now

    def mark_activity(self, now: int) -> None:
        self.last_activity_tick = now
        self.heat = min(1.0, self.heat + 0.25)
        self.consecutive_idle_cycles = 0
        if self.tier == WorkTier.HIBERNATING:
            self.tier = WorkTier.BACKGROUND
        elif self.tier == WorkTier.BACKGROUND and self.heat > 0.6:
            self.tier = WorkTier.SECONDARY
        elif self.tier == WorkTier.SECONDARY and self.heat > 0.85:
            self.tier = WorkTier.FOREGROUND

    def decay(self) -> None:
        """Called when a check happens with no activity — cool down."""
        self.consecutive_idle_cycles += 1
        self.heat = max(0.0, self.heat - 0.08)

        if self.consecutive_idle_cycles >= 8 and self.heat < 0.15:
            self.tier = WorkTier.HIBERNATING
            self.check_interval_ticks = max(self.check_interval_ticks, 500)
        elif self.consecutive_idle_cycles >= 4 and self.heat < 0.35:
            self.tier = WorkTier.BACKGROUND
            self.check_interval_ticks = max(self.check_interval_ticks, 120)
        elif self.heat < 0.55:
            self.tier = WorkTier.SECONDARY
        else:
            self.tier = WorkTier.FOREGROUND
