"""The people begin as gatherers and work out the rest themselves."""

import random

import pytest

from simulife.engine.civilisation import AGES, DISCOVERIES, Civilisation
from simulife.engine.daily_life import WORK, DailyLife


@pytest.fixture
def engine(make_engine):
    return make_engine()


def knowing(*names):
    civilisation = Civilisation()
    civilisation.known = [{"id": name, "by": "Lara", "day": 1} for name in names]
    return civilisation


def test_they_start_with_almost_nothing():
    civilisation = Civilisation()
    assert civilisation.age == "Age of gatherers"
    assert civilisation.known == [] and civilisation.homes == 0
    assert not civilisation.possible("farm") and not civilisation.possible("well")
    assert civilisation.possible("hunt") and civilisation.possible("water")


def test_every_discovery_can_be_reached_by_work_people_can_do():
    civilisation = Civilisation()
    while civilisation.within_reach():
        possible = [
            name
            for name in civilisation.within_reach()
            if any(kind in WORK and civilisation.possible(kind) for kind in DISCOVERIES[name].work)
        ]
        assert possible, f"nobody can ever find {civilisation.within_reach()}"
        civilisation.known.append({"id": possible[0], "by": "Lara", "day": 1})
    assert {found["id"] for found in civilisation.known} == set(DISCOVERIES)
    assert civilisation.age == AGES[-1][1]


def test_a_discovery_needs_what_came_before():
    assert "iron" not in Civilisation().within_reach()
    for name, discovery in DISCOVERIES.items():
        assert all(needed in DISCOVERIES for needed in discovery.after), name
        assert discovery.history and "{name}" in discovery.news


def test_the_person_doing_the_work_finds_it(engine):
    civilisation = Civilisation()
    aedan = next(agent for agent in engine.agents if agent.name == "Aedan")
    kind = DISCOVERIES["bow"].work[0]
    found = None
    for day in range(1, 400):
        found = civilisation.learn_from_work([aedan], {"Aedan": [kind]}, day)
        if found:
            break
    assert found and found["by"] == "Aedan" and "Aedan" in found["news"]
    assert civilisation.known[0]["day"] == day


def test_no_work_no_discovery(engine):
    civilisation = Civilisation()
    for day in range(200):
        assert civilisation.learn_from_work(engine.agents, {}, day) is None


def test_knowledge_changes_how_they_work_and_live():
    nobody, farmers = Civilisation(), knowing("huts", "farming", "well")
    assert farmers.possible("farm") and farmers.possible("well") and not farmers.possible("water")
    farmers.homes = 6
    assert farmers.housing > nobody.housing
    assert knowing("sewing").warmth > nobody.warmth


def test_the_writer_is_told_what_they_cannot_know():
    text = knowing("bow").describe()
    known, unknown = text.split("never heard of")
    assert DISCOVERIES["bow"].title.lower() in known
    assert DISCOVERIES["iron"].title.lower() in unknown


def test_nobody_does_work_they_have_not_invented(engine):
    random.seed(3)
    for _ in range(12):
        engine.run_day(verbose=False)
        kinds = {activity.kind for activity in engine.daily_life.activities}
        assert "well" not in kinds and "farm" not in kinds
    assert engine.civilisation.known, "twelve days of work should lead to a first idea"
    first = engine.civilisation.known[0]
    assert any(event.event_type == "discovery" and first["by"] in event.participants for event in engine.world.events)


def test_civilisation_survives_saving(engine, make_engine):
    engine.civilisation.known = knowing("bow", "huts").known
    engine.civilisation.homes = 3.2
    engine.save_simulation("later")
    other = make_engine()
    assert other.load_simulation("later")
    assert other.civilisation.to_dict() == engine.civilisation.to_dict()
    assert isinstance(other.daily_life, DailyLife) and other.daily_life.civilisation is other.civilisation
