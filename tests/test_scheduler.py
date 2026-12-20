"""Tests for OptimizationControllerAPI."""

from opt_controller import CooperativeScheduler, OptimizationController, PerformanceGuards, WorkTier


def test_heat_promotes_and_decay_hibernates():
    sch = CooperativeScheduler()
    sch.register("wildlife", WorkTier.BACKGROUND, check_interval=5)
    sch.set_tick(0)

    for t in range(1, 20):
        sch.set_tick(t)
        sch.report_activity("wildlife")

    s = sch.get("wildlife")
    assert s.heat > 0.5
    assert s.tier.value <= WorkTier.SECONDARY.value

    # Cool down
    for t in range(20, 200):
        sch.set_tick(t)
        if sch.should_run("wildlife"):
            sch.decay_idle_systems()

    s = sch.get("wildlife")
    assert s.tier in (WorkTier.BACKGROUND, WorkTier.HIBERNATING)


def test_allow_heavy_gate():
    ctrl = OptimizationController()
    ctrl.register_subsystem("ai", WorkTier.BACKGROUND, check_interval=10)
    runs = 0
    for t in range(50):
        ctrl.tick(t)
        if ctrl.allow_heavy("ai"):
            runs += 1
    assert 0 < runs < 50  # not every tick


def test_queue_budget():
    sch = CooperativeScheduler()
    counter = {"n": 0}

    def job():
        counter["n"] += 1

    for _ in range(20):
        sch.enqueue("x", job)
    ran = sch.drain_queue(budget_ms=50)
    assert ran >= 1
    assert counter["n"] == ran


def test_performance_guards_bind():
    ctrl = OptimizationController()
    ctrl.register_subsystem("io", WorkTier.FOREGROUND, check_interval=1)
    PerformanceGuards.bind(ctrl)
    ctrl.tick(1)
    assert PerformanceGuards.allow_heavy("io") in (True, False)
