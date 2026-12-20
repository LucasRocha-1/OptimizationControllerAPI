#!/usr/bin/env python3
"""Demo: cooperative tiers + activity heat + deferred queue."""

import time
from opt_controller import OptimizationController, PerformanceGuards, WorkTier


def main() -> None:
    opt = OptimizationController()
    PerformanceGuards.bind(opt)

    opt.register_subsystem("combat", WorkTier.FOREGROUND, check_interval=1)
    opt.register_subsystem("wildlife", WorkTier.BACKGROUND, check_interval=20)
    opt.register_subsystem("analytics", WorkTier.HIBERNATING, check_interval=100)

    wildlife_runs = 0
    analytics_runs = 0

    for tick in range(250):
        opt.tick(tick)

        # Combat always "hot" in this demo for a while
        if tick < 80:
            if opt.allow_heavy("combat"):
                opt.report_activity("combat")

        if PerformanceGuards.allow_heavy("wildlife"):
            wildlife_runs += 1
            # Only report activity sometimes → system can cool down
            if tick % 50 < 10:
                opt.report_activity("wildlife")

        if opt.allow_heavy("analytics"):
            analytics_runs += 1
            opt.enqueue("analytics", lambda: None, label="rebuild")

        opt.drain_queue(budget_ms=1.0)

        if tick in (0, 50, 100, 150, 200, 249):
            snap = opt.snapshot()
            print(f"tick={tick:3d} systems={snap['systems']}")

    print(f"\nwildlife_runs={wildlife_runs} analytics_runs={analytics_runs}")
    print("Final:", opt.snapshot())


if __name__ == "__main__":
    main()
