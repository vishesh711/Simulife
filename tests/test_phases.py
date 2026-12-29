"""The village moves on when something has really happened, and only then."""

import pytest

from simulife.engine import savegame
from simulife.engine.cultural_movements_system import CulturalMovementsSystem
from simulife.engine.phases import PHASES, Phases


@pytest.fixture
def engine(make_engine):
    return make_engine()


def tell(engine, day, event_type, *names):
    engine.world.current_day = day
    engine._announce(list(names), event_type, f"{event_type} of {' and '.join(names)}")


def discover(engine, day, name):
    engine.civilisation.known.append({"id": name, "by": "Lara", "day": day})


def look_back(engine, day):
    engine.world.current_day = day
    return [phase.title for phase in engine.phases.look_back(engine.world, engine.agents, engine.civilisation)]


def test_phases_begin_in_order_on_the_day_their_last_step_happens(engine):
    tell(engine, 3, "marriage_ceremony", "Kara", "Theron")
    tell(engine, 4, "peace", "Lara", "Nyla")
    assert look_back(engine, 4) == []  # couples, but not makers yet
    discover(engine, 5, "bow")
    assert look_back(engine, 5) == []
    tell(engine, 9, "calling", "Aedan")
    assert look_back(engine, 9) == ["Makers", "Couples"]
    assert engine.phases.began == [0, 9, 9]
    assert look_back(engine, 10) == []


def test_a_people_needs_fields_laws_a_dozen_and_a_child_who_lives(engine):
    for name in ("huts", "farming", "laws"):
        discover(engine, 20, name)
    for event_type in ("calling", "peace", "marriage_ceremony"):
        tell(engine, 20, event_type, "Lara", "Nyla")
    child = engine.agents[-1]
    child.birth_day = 30
    tell(engine, 30, "birth", child.name, "Lara", "Theron")
    assert look_back(engine, 30) == ["Families"]
    assert engine.phases.began == [0, 20, 20, 30]

    people = engine.agents
    for day in range(40, 40 + 12 - len(people)):
        tell(engine, day, "arrival", f"Stranger {day}")
    engine.agents = [*people, *people[:1] * (12 - len(people))]
    assert look_back(engine, 389) == []
    assert "Be a dozen people" in engine.phases.reached
    assert look_back(engine, 390) == ["One people"]
    assert engine.phases.next.title == "Neighbours"
    assert look_back(engine, 9000) == []


def test_what_was_reached_stays_reached(engine):
    discover(engine, 1, "bow")
    look_back(engine, 1)
    engine.civilisation.known.clear()
    look_back(engine, 2)
    assert engine.phases.reached["Find out something new"][0] == 1


def test_an_older_world_finds_its_past_again_without_announcing_it(engine):
    discover(engine, 5, "bow")
    tell(engine, 9, "calling", "Aedan")
    assert look_back(engine, 400) == []
    assert engine.phases.current is PHASES[1] and engine.phases.began == [0, 9]


def test_a_world_saved_with_the_old_phases_opens(make_engine):
    engine = make_engine()
    table = savegame.pack(engine)
    state = table[0][2]
    where = len(table)
    table.append(["object", "simulife.engine.phase_detector:PhaseDetector", {"check": [where + 1]}])
    table.append(["method", [where], "_detect_first_tool"])
    del state["phases"]
    state["phase_detector"] = [where]

    other = savegame.unpack(table, make_engine())
    assert isinstance(other.phases, Phases) and not hasattr(other, "phase_detector")
    other.run_day(verbose=False)
    assert other.system_errors == {}


def test_a_crisis_is_reported_when_it_starts_and_not_every_day(engine):
    institutions = engine.social_institutions_system
    for agent in engine.agents:
        agent.relationships = {other.name: "rival" for other in engine.agents if other is not agent}
    events = []
    for day in range(100):
        events += institutions.process_daily_institutional_emergence(engine.agents, {}, engine.world, day)
    disorder = [event["type"] for event in events if event.get("crisis_type") == "social_disorder"]
    assert disorder == ["institutional_crisis_detected", "crisis_escalation"]

    for agent in engine.agents:
        agent.relationships = {other.name: "spouse" for other in engine.agents if other is not agent}
    events = institutions.process_daily_institutional_emergence(engine.agents, {}, engine.world, 100)
    assert "institutional_crisis_passed" in [event["type"] for event in events]


def test_a_village_has_one_movement_of_each_kind(engine):
    movements = CulturalMovementsSystem()
    trigger = movements.movement_formation_triggers["visionary_leadership"]
    for agent in engine.agents:
        agent.reputation = 1.0
    for day in range(30):
        movements._create_cultural_movement("visionary_leadership", trigger, engine.agents, day)
    kinds = [movement.movement_type for movement in movements.movements.values()]
    assert kinds and len(kinds) == len(set(kinds))
