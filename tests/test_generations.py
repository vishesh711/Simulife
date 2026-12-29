"""People grow up, have children of their own, grow old and die, and the village goes on."""

import random
from statistics import median

import pytest

from simulife.agents.lifespan import DAYS_PER_YEAR, GROWN_UP, NINE_MONTHS, names_for, risk_of_dying
from simulife.engine import newcomers, savegame
from tests.test_winter_and_families import marry, person


@pytest.fixture
def engine(make_engine):
    engine = make_engine()
    for agent in engine.agents:
        engine.resource_system.initialize_agent_resources(agent)
    return engine


def give_birth(engine, mother, father):
    expecting = engine.family_manager.pregnancy_manager.start_pregnancy(mother, father, engine.world.current_day)
    expecting["baby_count"] = 1  # no twins
    engine.world.current_day += NINE_MONTHS
    return person(engine, engine._process_births()[0]["child_name"])


def years_later(engine, years):
    engine.world.current_day += years * DAYS_PER_YEAR
    for agent in engine.agents:
        agent.age = (engine.world.current_day - agent.birth_day) // DAYS_PER_YEAR


def length_of_a_life():
    age = 0
    while random.random() >= risk_of_dying(age):
        age += 1
    return age


def test_everybody_dies_and_most_of_them_old():
    lives = [length_of_a_life() for _ in range(2000)]
    assert max(lives) < 115
    assert 65 < median(lives) < 85
    assert sum(age < 45 for age in lives) < 0.25 * len(lives)  # most live to see their children grow up


def test_a_child_grows_up_and_the_village_hears_of_it(engine, monkeypatch):
    monkeypatch.setattr("simulife.engine.mortality_system.risk_of_dying", lambda age: 0.0)
    child = give_birth(engine, person(engine, "Kara"), person(engine, "Theron"))
    born = engine.world.current_day
    for engine.world.current_day in range(born, born + GROWN_UP * DAYS_PER_YEAR + 1):
        engine.mortality_system.process_daily_aging([child], engine.world.current_day)
        engine._grow_up()
    assert child.age == GROWN_UP
    grown = [event.description for event in engine.world.events if event.event_type == "grown_up"]
    assert grown == [f"{child.name}, the child of Kara and Theron, is grown up now"]


def test_children_who_were_born_here_have_children_too(engine):
    lara, kara, theron, aedan = (person(engine, name) for name in ("Lara", "Kara", "Theron", "Aedan"))
    one, other = give_birth(engine, kara, theron), give_birth(engine, lara, aedan)
    one.gender, other.gender = "female", "male"
    years_later(engine, 22)
    for agent in (one, other):
        for _ in range(100):
            agent.update_fertility_with_age()
        assert agent.fertility == 1.0
    marry(engine, one, other)
    engine.households.nature.update({one.name: 0.3, other.name: 0.3})
    for _ in range(2000):
        engine._process_reproduction_attempts()
    assert one.name in engine.family_manager.get_all_pregnancies()


def test_couples_want_about_two(engine):
    kara, theron = person(engine, "Kara"), person(engine, "Theron")
    marry(engine, kara, theron)
    engine.households.nature = {"Kara": 0.0, "Theron": 0.0}
    wants = []
    for _ in range(4):
        wants.append(engine.households.wish(theron, engine) >= 0.5)
        give_birth(engine, kara, theron)
    assert wants[:2] == [True, True] and wants[3] is False


def test_close_relatives_do_not_fall_in_love(engine):
    kara, theron, lara = person(engine, "Kara"), person(engine, "Theron"), person(engine, "Lara")
    first, second = give_birth(engine, kara, theron), give_birth(engine, kara, theron)
    niece = give_birth(engine, lara, first)
    for related in (engine.love_romance_system._are_closely_related, engine.family_manager._are_related):
        assert related(first, second) and related(second, first)
        assert related(niece, second) and related(second, niece)
        assert not related(lara, theron)


def test_no_two_people_ever_share_a_name(engine):
    kara, theron = person(engine, "Kara"), person(engine, "Theron")
    for _ in range(120):
        give_birth(engine, kara, theron)
    names = [agent.name for agent in engine.agents]
    assert len(names) == len(set(names))
    assert not any(character.isdigit() for name in names for character in name)
    assert len(set(names_for("female"))) > 300 and len(set(names_for("male"))) > 300


def test_somebody_who_finds_nobody_here_may_find_a_newcomer(engine, monkeypatch):
    monkeypatch.setattr(newcomers, "DAYS_BETWEEN", {"small": 1, "alone": 1, "growing": 10**9})
    engine.world.season = "spring"
    theron = person(engine, "Theron")
    theron.romantic_life["attraction_preferences"]["genders"] = ["female"]
    alone = engine.love_romance_system.alone([theron], 0)
    assert alone == [(theron.age, ["female"])]
    came = [newcomers.traveller(engine.world, [theron], engine.agents, alone) for _ in range(40)]
    fitting = [one for one in came if one["gender"] == "female" and abs(one["age"] - theron.age) <= 15]
    assert len(fitting) > 25


def test_a_world_from_before_keeps_everyone_as_old_as_they_were(make_engine):
    engine = make_engine()
    for _ in range(5):
        engine.run_day(verbose=False)
    kara, theron = person(engine, "Kara"), person(engine, "Theron")
    day = engine.world.current_day
    ages = {agent.name: agent.age for agent in engine.agents}
    for agent in engine.agents:
        agent.birth_day = day - agent.age * 365 - 364
    engine.family_manager.pregnancy_manager.start_pregnancy(kara, theron, day - 135)
    engine.family_manager.get_all_pregnancies()["Kara"].update(due_date=day + 135, gestation_days=270)
    engine.love_romance_system.days_until_engagement = 90
    del engine.days_per_year

    other = make_engine()
    savegame.restore(other, savegame.capture(engine))
    other.run_day(verbose=False)
    assert all(ages[agent.name] <= agent.age <= ages[agent.name] + 1 for agent in other.agents if agent.name in ages)
    due = other.family_manager.get_all_pregnancies()["Kara"]["due_date"] - day
    assert 0 < due <= NINE_MONTHS / 2 + 1
    assert other.love_romance_system.days_until_engagement == DAYS_PER_YEAR
    assert other.system_errors == {}
