"""People get through the winter, find each other, and have children."""

import random

import pytest

from simulife.agents.base_agent import BaseAgent
from simulife.agents.lifespan import DAYS_PER_YEAR, NINE_MONTHS
from simulife.engine import newcomers
from simulife.engine.conflict_system import Quarrel
from simulife.engine.love_romance_system import RelationshipStatus


@pytest.fixture
def engine(make_engine):
    engine = make_engine()
    for agent in engine.agents:
        engine.resource_system.initialize_agent_resources(agent)
    return engine


def person(engine, name):
    return next(agent for agent in engine.agents if agent.name == name)


def marry(engine, a, b):
    romance = engine.love_romance_system
    romance._set_status(a, b, RelationshipStatus.MARRIED, "spouse")


def health_after_a_cold_month(engine, shelter, materials):
    engine.world.season, engine.world.weather = "winter", "cold"
    lara = person(engine, "Lara")
    lara.health = 1.0
    for _ in range(30):
        lara.personal_resources.update(shelter=shelter, materials=materials)
        lara.location = "village_center"
        engine.environmental_system.process_environmental_effects([lara], engine.world, 300)
        lara.health = min(1.0, lara.health + 0.03)  # a night's sleep
    return lara.health


def test_a_good_hut_and_firewood_keep_people_healthy_in_the_cold(engine):
    prepared = health_after_a_cold_month(engine, shelter=1.0, materials=1.0)
    exposed = health_after_a_cold_month(engine, shelter=0.0, materials=0.0)
    assert 0.65 < prepared < 0.95
    assert exposed < 0.35


def test_keeping_warm_uses_up_firewood(engine):
    engine.world.season = "winter"
    before = [agent.personal_resources["materials"] for agent in engine.agents]
    engine.environmental_system.process_environmental_effects(engine.agents, engine.world, 300)
    assert all(agent.personal_resources["materials"] < wood for agent, wood in zip(engine.agents, before))


def test_the_village_gets_through_its_first_winter(engine):
    worst = 1.0
    for _ in range(360):
        engine.run_day(verbose=False)
        living = [agent for agent in engine.agents if agent.is_alive]
        worst = min(worst, sum(agent.health for agent in living) / len(living))
    assert worst > 0.55
    assert engine.system_errors == {}


def test_a_couple_marries_once_and_only_within_their_love(engine):
    romance = engine.love_romance_system
    for day in range(1, 720):
        romance.process_daily_romantic_development(engine.agents, day)
    assert romance.marriage_history
    couples = [frozenset(marriage.couple) for marriage in romance.marriage_history]
    assert len(couples) == len(set(couples))
    assert frozenset({"Aedan", "Lara"}) not in couples  # brother and sister
    for one, other in romance.married_couples(engine.agents):
        assert one.gender in romance._drawn_to(other) and other.gender in romance._drawn_to(one)
        assert (one.romantic_partner, other.romantic_partner) == (other.name, one.name)
        assert one.relationships[other.name] == other.relationships[one.name] == "spouse"


def test_married_couples_have_children_who_are_ready_for_their_first_day(engine):
    kara, theron = person(engine, "Kara"), person(engine, "Theron")
    marry(engine, kara, theron)
    for _ in range(3000):
        engine._process_reproduction_attempts()
    assert set(engine.family_manager.get_all_pregnancies()) == {"Kara"}

    engine.world.current_day += NINE_MONTHS
    (birth,) = engine._process_births()[:1]
    child = person(engine, birth["child_name"])
    assert child.personal_resources["food"] > 0
    assert child.name in kara.family["children"]
    assert "was born to" in engine.world.events[-1].description
    assert not engine.family_manager.can_reproduce(kara, theron, engine.world.current_day + DAYS_PER_YEAR)[0]
    assert engine.family_manager.can_reproduce(kara, theron, engine.world.current_day + 3 * DAYS_PER_YEAR)[0]


def test_friends_do_not_have_children(engine):
    kara, theron = person(engine, "Kara"), person(engine, "Theron")
    kara.relationships["Theron"] = theron.relationships["Kara"] = "friend"
    for _ in range(3000):
        engine._process_reproduction_attempts()
    assert not engine.family_manager.get_all_pregnancies()


def test_the_widowed_mourn_before_they_love_again(engine):
    romance = engine.love_romance_system
    kara, theron = person(engine, "Kara"), person(engine, "Theron")
    attraction = romance._create_romantic_attraction(kara, theron, 0.8, 0)
    relationship = romance._create_romantic_relationship(kara, theron, attraction, 0)
    romance.active_relationships[relationship.id] = relationship
    theron.is_alive = False
    romance.process_daily_romantic_development(engine.agents, 10)
    assert kara.romantic_partner is None
    assert kara.relationship_status == RelationshipStatus.WIDOWED
    assert not romance._is_free(kara, 10 + DAYS_PER_YEAR)
    assert romance._is_free(kara, 10 + 2 * DAYS_PER_YEAR)


def test_nobody_marries_in_the_middle_of_a_quarrel(engine):
    romance = engine.love_romance_system
    kara, theron = person(engine, "Kara"), person(engine, "Theron")
    attraction = romance._create_romantic_attraction(kara, theron, 0.8, 0)
    relationship = romance._create_romantic_relationship(kara, theron, attraction, 0)
    romance.active_relationships[relationship.id] = relationship
    relationship.status, relationship.wedding_planned, relationship.wedding_day = RelationshipStatus.ENGAGED, True, 10
    quarrel = Quarrel(("Kara", "Theron"), "a borrowed knife", 5)
    romance.process_daily_romantic_development(engine.agents, 10, [quarrel])
    assert relationship.status == RelationshipStatus.ENGAGED
    romance.process_daily_romantic_development(engine.agents, 11, [])
    assert relationship.status == RelationshipStatus.MARRIED


def test_newcomers_settle_while_the_village_is_small(engine, monkeypatch):
    monkeypatch.setattr(newcomers, "DAYS_BETWEEN", {"small": 1, "growing": 1})
    monkeypatch.setattr(engine.love_romance_system, "alone", lambda *_: [])
    engine.world.season = "winter"
    assert engine._welcome_newcomers() == []

    engine.world.season = "spring"
    for _ in range(30):
        engine._welcome_newcomers()
    assert len(engine.agents) == newcomers.FULL_VILLAGE
    assert len({agent.name for agent in engine.agents}) == newcomers.FULL_VILLAGE
    engine.run_day(verbose=False)
    assert engine.system_errors == {}


def test_nobody_settles_where_people_go_hungry(engine, monkeypatch):
    monkeypatch.setattr(newcomers, "DAYS_BETWEEN", {"small": 1, "growing": 1})
    for agent in engine.agents:
        agent.personal_resources["food"] = 0.1
    assert engine._welcome_newcomers() == []


def test_looking_back_gives_the_same_as_reading_every_memory(engine):
    memory = BaseAgent({"name": "Tester"}).memory
    for number in range(200):
        memory.store_memory(
            f"memory {number}",
            importance=random.random(),
            emotion=random.choice(["calm", "joy"]),
            day=random.randrange(20),
            memory_type=random.choice(["experience", "relationship"]),
        )
    everything = sorted(memory.memories, key=lambda m: (m.day, m.importance), reverse=True)
    assert memory.get_recent_memories(days=3, limit=10) == everything[:10]
    assert memory.get_memories_by_type("experience", 5) == [m for m in everything if m.memory_type == "experience"][:5]
    stats = memory.get_memory_stats()
    assert stats["total_memories"] == sum(stats["memory_types"].values()) == 200
    assert stats["avg_importance"] == pytest.approx(sum(m.importance for m in memory.memories) / 200)
