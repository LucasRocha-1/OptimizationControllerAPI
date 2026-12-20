"""CooperativeScheduler: decides what runs when."""

from __future__ import annotations

import time
from collections import deque
from dataclasses import dataclass, field
from typing import Callable, Deque, Dict, Iterable, List, Optional

from .tiers import SubsystemState, WorkTier


@dataclass
class QueuedWork:
    subsystem_id: str
    fn: Callable[[], None]
    label: str = ""
    enqueued_at: float = field(default_factory=time.monotonic)


class CooperativeScheduler:
    """
    Single-threaded cooperative scheduler.

    - Tracks heat / tier per subsystem
    - should_run / allow_heavy gates
    - Deferred work queue drained under a time budget
    """

    DEFAULT_INTERVALS = {
        WorkTier.FOREGROUND: 1,
        WorkTier.SECONDARY: 30,
        WorkTier.BACKGROUND: 120,
        WorkTier.HIBERNATING: 500,
    }

    def __init__(self) -> None:
        self._systems: Dict[str, SubsystemState] = {}
        self._queue: Deque[QueuedWork] = deque()
        self._tick = 0
        self.max_queue_size = 256

    # --- registration ---

    def register(
        self,
        subsystem_id: str,
        tier: WorkTier = WorkTier.SECONDARY,
        check_interval: Optional[int] = None,
        label: str = "",
    ) -> SubsystemState:
        interval = check_interval if check_interval is not None else self.DEFAULT_INTERVALS[tier]
        state = SubsystemState(
            id=str(subsystem_id),
            tier=tier,
            check_interval_ticks=interval,
            label=label or str(subsystem_id),
        )
        self._systems[state.id] = state
        return state

    def get(self, subsystem_id: str) -> SubsystemState:
        sid = str(subsystem_id)
        if sid not in self._systems:
            return self.register(sid)
        return self._systems[sid]

    @property
    def systems(self) -> Iterable[SubsystemState]:
        return self._systems.values()

    # --- tick / gates ---

    def set_tick(self, tick: int) -> None:
        self._tick = tick

    @property
    def tick(self) -> int:
        return self._tick

    def report_activity(self, subsystem_id: str) -> None:
        self.get(subsystem_id).mark_activity(self._tick)

    def should_run(self, subsystem_id: str) -> bool:
        """True if enough ticks passed since last check for this subsystem."""
        s = self.get(subsystem_id)
        if not s.should_check_now(self._tick):
            return False
        s.mark_checked(self._tick)
        return True

    def allow_heavy(self, subsystem_id: str) -> bool:
        """
        Gate for expensive logic.
        Foreground always allowed when due; hibernating rarely.
        """
        s = self.get(subsystem_id)
        if s.tier == WorkTier.HIBERNATING:
            # only on its long interval
            return self.should_run(subsystem_id)
        if s.tier == WorkTier.BACKGROUND:
            return self.should_run(subsystem_id)
        # secondary / foreground: still respect interval but default intervals are short
        return self.should_run(subsystem_id)

    def decay_idle_systems(self) -> None:
        """Cool down systems that were checked but had no fresh activity."""
        for s in self._systems.values():
            # If never active this window, decay
            if s.last_activity_tick < s.last_checked_tick - s.check_interval_ticks:
                s.decay()
                # align interval to tier defaults softly
                base = self.DEFAULT_INTERVALS[s.tier]
                s.check_interval_ticks = max(s.check_interval_ticks, base)

    # --- deferred work ---

    def enqueue(self, subsystem_id: str, fn: Callable[[], None], label: str = "") -> bool:
        if len(self._queue) >= self.max_queue_size:
            return False
        self._queue.append(QueuedWork(str(subsystem_id), fn, label=label))
        return True

    def drain_queue(self, budget_ms: float = 2.0) -> int:
        """Execute queued work until budget exhausted. Returns number of jobs run."""
        deadline = time.monotonic() + budget_ms / 1000.0
        ran = 0
        while self._queue and time.monotonic() < deadline:
            item = self._queue.popleft()
            try:
                item.fn()
            except Exception:
                pass
            ran += 1
        return ran

    @property
    def queue_size(self) -> int:
        return len(self._queue)

    def snapshot(self) -> Dict[str, dict]:
        return {
            sid: {
                "tier": s.tier.name,
                "heat": round(s.heat, 3),
                "interval": s.check_interval_ticks,
                "idle_cycles": s.consecutive_idle_cycles,
            }
            for sid, s in self._systems.items()
        }
