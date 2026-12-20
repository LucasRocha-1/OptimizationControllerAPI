"""OptimizationControllerAPI — cooperative tiered scheduling."""

from .tiers import WorkTier, SubsystemId, SubsystemState
from .scheduler import CooperativeScheduler
from .queue import SafeBackgroundQueue, WorkItem
from .controller import OptimizationController, PerformanceGuards
from .brains import IOptimizationBrain, ColdSystemDetectorBrain

__all__ = [
    "WorkTier",
    "SubsystemId",
    "SubsystemState",
    "CooperativeScheduler",
    "SafeBackgroundQueue",
    "WorkItem",
    "OptimizationController",
    "PerformanceGuards",
    "IOptimizationBrain",
    "ColdSystemDetectorBrain",
]

__version__ = "1.0.0"
