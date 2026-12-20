"""Optional optimization 'brains' that observe and advise the scheduler."""

from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TYPE_CHECKING, List

if TYPE_CHECKING:
    from .controller import OptimizationController


class IOptimizationBrain(ABC):
    @property
    @abstractmethod
    def id(self) -> str: ...

    @abstractmethod
    def observe_and_advise(self, controller: "OptimizationController") -> None:
        """Called periodically; must stay cheap."""


class ColdSystemDetectorBrain(IOptimizationBrain):
    """Forces idle decay so unused systems hibernate."""

    @property
    def id(self) -> str:
        return "opt_cold_detector"

    def observe_and_advise(self, controller: "OptimizationController") -> None:
        if controller.scheduler.should_run("cleanup"):
            controller.scheduler.decay_idle_systems()


class ActivityPulseBrain(IOptimizationBrain):
    """
    Example brain: if a watched subsystem has high heat, promote related ones.
    Host can subclass for domain-specific coupling (combat → pathfinding, etc.).
    """

    def __init__(self, source: str, targets: List[str], heat_threshold: float = 0.7) -> None:
        self._source = source
        self._targets = targets
        self._threshold = heat_threshold

    @property
    def id(self) -> str:
        return f"opt_pulse_{self._source}"

    def observe_and_advise(self, controller: "OptimizationController") -> None:
        src = controller.scheduler.get(self._source)
        if src.heat >= self._threshold:
            for t in self._targets:
                controller.report_activity(t)
