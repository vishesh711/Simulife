"""The engine runs, and no system fails quietly."""


def test_thirty_days_without_system_errors(make_engine):
    engine = make_engine()
    for _ in range(30):
        engine.run_day(verbose=False)
    assert engine.world.current_day == 30
    assert engine.system_errors == {}


def test_a_failing_system_is_recorded_and_does_not_stop_the_day(make_engine, monkeypatch):
    engine = make_engine()

    def fail(*args):
        raise ValueError("broken")

    monkeypatch.setattr(engine.skill_system, "process_daily_skill_activities", fail)
    engine.run_day(verbose=False)
    assert engine.system_errors == {"skill system": 1}
    assert engine.world.current_day == 1


def test_unloadable_agent_is_reported(tmp_path):
    from simulife.engine.simulation_loop import SimulationEngine

    bad = tmp_path / "bad.json"
    bad.write_text("{}")
    engine = SimulationEngine([str(bad)])
    assert engine.agents == []
    assert len(engine.load_errors) == 1
