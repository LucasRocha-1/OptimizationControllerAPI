"""High-level OptimizationController + PerformanceGuards facade."""

from __future__ import annotations

from typing import Callable, List, Optional

from .brains import ColdSystemDetectorBrain, IOptimizationBrain
from .queue import SafeBackgroundQueue
from .scheduler import CooperativeScheduler
from .tiers import WorkTier


class OptimizationController:
    """
    Always-on optimisation layer (storyteller-independent in the original mod).

    Host loop:
      ctrl.tick(tick)
      if ctrl.allow_heavy("wildlife"):
          ...
          ctrl.report_activity("wildlife")
      ctrl.drain_queue(budget_ms=2)
    """

    def __init__(self, enabled: bool = True) -> None:
        self.enabled = enabled
        self.scheduler = CooperativeScheduler()
        self.background = SafeBackgroundQueue(workers=1)
        self._brains: List[IOptimizationBrain] = []
        self._initialized = False
        self._last_brain_pulse = 0
        self.brain_pulse_interval = 30

    def ensure_initialized(self) -> None:
        if self._initialized:
            return
        # Default subsystems
        self.register_subsystem("cleanup", WorkTier.HIBERNATING, check_interval=500)
        self.add_brain(ColdSystemDetectorBrain())
        self._initialized = True

    def register_subsystem(
        self,
        subsystem_id: str,
        tier: WorkTier = WorkTier.SECONDARY,
        check_interval: Optional[int] = None,
        label: str = "",
    ) -> None:
        self.scheduler.register(subsystem_id, tier, check_interval, label)

    def add_brain(self, brain: IOptimizationBrain) -> None:
        if brain not in self._brains:
            self._brains.append(brain)

    def tick(self, tick: int) -> None:
        if not self.enabled:
            return
        self.ensure_initialized()
        self.scheduler.set_tick(tick)

        if tick - self._last_brain_pulse >= self.brain_pulse_interval:
            self._last_brain_pulse = tick
            for b in self._brains:
                try:
                    b.observe_and_advise(self)
                except Exception:
                    pass

    def allow_heavy(self, subsystem_id: str) -> bool:
        if not self.enabled:
            return True  # no controller ⇒ behave as unrestricted
        self.ensure_initialized()
        return self.scheduler.allow_heavy(subsystem_id)

    def should_run(self, subsystem_id: str) -> bool:
        return self.allow_heavy(subsystem_id)

    def report_activity(self, subsystem_id: str) -> None:
        if not self.enabled:
            return
        self.scheduler.report_activity(subsystem_id)

    def enqueue(self, subsystem_id: str, fn: Callable[[], None], label: str = "") -> bool:
        return self.scheduler.enqueue(subsystem_id, fn, label)

    def drain_queue(self, budget_ms: float = 2.0) -> int:
        return self.scheduler.drain_queue(budget_ms)

    def submit_background(self, fn: Callable[[], None], label: str = "") -> bool:
        """Pure compute only — do not touch host state from this callback."""
        return self.background.submit(fn, label)

    def snapshot(self) -> dict:
        return {
            "enabled": self.enabled,
            "tick": self.scheduler.tick,
            "queue": self.scheduler.queue_size,
            "systems": self.scheduler.snapshot(),
        }


class PerformanceGuards:
    """
    Static-style helpers mirroring the original PerformanceGuards API.
    Bind to a controller instance (or use module-level default).
    """

    _controller: Optional[OptimizationController] = None

    @classmethod
    def bind(cls, controller: OptimizationController) -> None:
        cls._controller = controller

    @classmethod
    def allow_heavy(cls, subsystem_id: str) -> bool:
        if cls._controller is None:
            return True
        return cls._controller.allow_heavy(subsystem_id)

    @classmethod
    def report_activity(cls, subsystem_id: str) -> None:
        if cls._controller is not None:
            cls._controller.report_activity(subsystem_id)

    @staticmethod
    def bound_list(lst: list, max_size: int) -> None:
        """In-place trim from the left (FIFO) — useful for long histories."""
        if max_size < 0:
            return
        overflow = len(lst) - max_size
        if overflow > 0:
            del lst[0:overflow]
