"""Life leaves marks: people learn, quarrel, grieve, make things, and change."""

import json

import pytest

from simulife.engine import community
from simulife.engine.character import TRAITS, CharacterSystem
from simulife.engine.conflict_system import DAYS_UNTIL_GRUDGE, Quarrel, pair
from simulife.engine.cultural_artifacts import Artifact
from simulife.engine.daily_life import WORK, Activity, Conversation
from tests.test_dialogue import live


@pytest.fixture
def engine(make_engine):
    return make_engine()


def person(engine, name):
    return next(agent for agent in engine.agents if agent.name == name)


def days(engine, count):
    for _ in range(count):
        engine.run_day(verbose=False)
    assert engine.system_errors == {}
    return engine


def talk(*names, bond="same"):
    return Conversation("x", list(names), "river", 12, 13, "", "neutral", [], bond=bond)


def news(engine, kind):
    return [event.description for event in engine.world.events if event.event_type == kind]


# Learning


def test_people_get_better_at_what_they_do_and_children_learn_from_adults(engine):
    child, teacher = person(engine, "Lara"), person(engine, "Aedan")
    child.skills, teacher.skills = {}, {"crafting": 0.9}
    alone = person(engine, "Theron")
    alone.skills = {}
    shifts = [Activity(name, "craft", "", 7, 11, "") for name in ("Lara", "Aedan")]
    shifts.append(Activity("Theron", "craft", "", 14, 16, ""))
    for _ in range(100):
        engine.skill_system.learn_from_work(engine.agents, shifts, WORK)
    assert child.skills["crafting"] > 1.5 * alone.skills["crafting"] > 0.1


def test_whoever_keeps_doing_something_is_known_for_it(engine):
    days(engine, 150)
    callings = engine.specialization_system.callings
    assert callings and news(engine, "calling")
    assert all(isinstance(person(engine, name).specialization, str) for name in callings)


# Quarrels


def test_a_quarrel_makes_talks_hostile_until_there_is_peace(engine, monkeypatch):
    kara, lara = person(engine, "Kara"), person(engine, "Lara")
    conflicts = engine.conflict_system
    monkeypatch.setattr(conflicts, "_tension", lambda *_: 1.0)
    (event,) = conflicts.process_daily_conflicts(engine.agents, 1, [talk("Kara", "Lara")], set())
    assert event["type"] == "quarrel" and kara.emotion == "angry"
    circumstances = community.morning(engine)[0]
    assert circumstances.quarrel_of("Lara", "Kara").reason == event["reason"]

    monkeypatch.setattr("simulife.engine.conflict_system.random.random", lambda: 0.0)
    (event,) = conflicts.process_daily_conflicts(engine.agents, 2, [talk("Kara", "Lara", bond="closer")], set())
    assert event["type"] == "peace" and conflicts.active_conflicts == {}
    assert lara.emotion == "relieved"


def test_a_quarrel_nobody_ends_becomes_a_grudge_but_family_stays_family(engine, monkeypatch):
    monkeypatch.setattr("simulife.engine.conflict_system.random.random", lambda: 1.0)
    for a, b, word in (("Lara", "Aedan", "brother"), ("Theron", "Nyla", "rival")):
        engine.conflict_system.active_conflicts = {pair(a, b): Quarrel((a, b), "a knife", 0)}
        (event,) = engine.conflict_system.process_daily_conflicts(engine.agents, DAYS_UNTIL_GRUDGE, [], set())
        assert event["type"] == "grudge"
        assert person(engine, a).relationships[b] == word


# Loss


def test_a_death_is_mourned(engine):
    engine.run_day(verbose=False)
    lara, kara = person(engine, "Lara"), person(engine, "Kara")
    person(engine, "Aedan").is_alive = False
    engine._mourn({"agent": "Aedan", "age": 32})
    assert news(engine, "death") == ["Aedan died at the age of 32"]
    assert lara.emotion == "grieving" and kara.emotion != "grieving"
    assert "Lara" in engine.character_system.at_turning_point(engine.agents, 1)


# Change


def test_the_same_loss_changes_people_differently(engine):
    became = {"Kara": set(), "Nyla": set()}
    for name, words in became.items():
        agent = person(engine, name)
        traits, scores = list(agent.traits), dict(agent.personality_scores)
        for _ in range(60):
            agent.traits, agent.personality_scores = list(traits), dict(scores)
            system = CharacterSystem()
            system.happened(agent, "loss", "the death of Aedan")
            (change,) = system.live_on([agent], 5, {}, can_ask=False)
            assert change["because"] == "the death of Aedan" and change["became"] in agent.traits
            words.add(change["became"])
    assert "bitter" in became["Kara"] and "withdrawn" in became["Nyla"]


def test_opposites_do_not_live_in_one_person_and_change_takes_time(engine):
    lara, system = person(engine, "Lara"), CharacterSystem()
    before = lara.personality_scores["agreeableness"]
    system.happened(lara, "loss", "the death of Aedan")
    system.live_on([lara], 5, {"Lara": "bitter"}, can_ask=True)
    assert "bitter" in lara.traits and "kind" not in lara.traits
    assert lara.personality_scores["agreeableness"] < before
    system.happened(lara, "loss", "the death of Nyla")
    assert system.live_on([lara], 6, {"Lara": "gentle"}, can_ask=True) == []


def test_the_model_decides_who_someone_becomes(engine):
    engine.run_day(verbose=False)
    engine._leave_mark("Kara", "loss", "the death of an old friend")

    def decide(prompt):
        assert "IS AT A TURNING POINT after the death of an old friend" in prompt
        plan = {"name": "Kara", "morning": "guard", "becomes": "gentle"}
        return json.dumps({"people": [plan]})

    live(engine, decisions=decide)
    assert "gentle" in person(engine, "Kara").traits
    assert news(engine, "character") == ["Kara has become gentle since the death of an old friend"]


def test_life_goes_on_when_the_model_gives_no_answer(engine):
    engine.run_day(verbose=False)
    engine._leave_mark("Kara", "loss", "the death of an old friend")
    for _ in range(4):
        live(engine, decisions='{"people": [{"name": "Kara", "morning": "guard", "becomes": "a dragon"}]}')
    (change,) = engine.character_system.changes_of("Kara")
    assert change["became"] in TRAITS


# What people make


def test_a_song_dies_with_the_last_one_who_knows_it(engine):
    works = engine.cultural_artifact_system
    works.artifacts["1"] = Artifact("song", "the first snow", "Nyla", 0, ["Nyla"])
    works.artifacts["2"] = Artifact("painting", "the hunt", "Nyla", 0, ["Nyla"])
    assert works.told() == ["song of the first snow"]
    person(engine, "Nyla").is_alive = False
    (lost,) = works.process_daily_artifacts(engine.agents, 1, [], [], {}, {})
    assert lost["news"] == "Nobody knows the song of the first snow any more"
    assert works.told() == [] and not works.artifacts["2"].lost


def test_people_make_things_about_what_happened(engine):
    engine._announce(["Elan"], "birth", "Elan was born")
    maker, works = person(engine, "Nyla"), engine.cultural_artifact_system
    made = [works._make(maker, "study", 1, engine.world.events, [], []) for _ in range(30)]
    assert any(text and "the birth of Elan" in text for text in made)


# Memory and illness


def test_the_same_thing_is_not_remembered_every_day(engine):
    memory = person(engine, "Kara").memory
    for day in range(40):
        memory.today = day
        memory.store_memory("I carried water")
    assert [m.day for m in memory.memories if m.content == "I carried water"] == [0, 30]


def test_an_inherited_illness_shows_only_from_its_age_on(engine):
    system, kara = engine.genetic_disease_system, person(engine, "Kara")
    system.process_daily_disease_effects(engine.agents, 1)
    assert set(system.agent_genetics) == {agent.id for agent in engine.agents}
    disease = system.diseases["hereditary_heart"]
    disease.prevalence, disease.penetrance = 1.0, 1.0
    carrier = None
    while not carrier:
        carrier = system._determine_genetic_status(disease, kara)
    system.agent_genetics[kara.id] = {disease.id: carrier}
    kara.age, kara.health = carrier.age_of_onset - 1, 0.9
    system.process_daily_disease_effects([kara], 2)
    assert carrier.severity is None and kara.health == 0.9
    kara.age += 1
    system.process_daily_disease_effects([kara], 3)
    assert carrier.severity is not None and kara.health < 0.9


def test_children_do_not_inherit_what_life_did_to_their_parents(engine):
    lara, theron = person(engine, "Lara"), person(engine, "Theron")
    lara.traits = theron.traits = ["bitter", "withdrawn", "suspicious"]
    for _ in range(20):
        child = engine.family_manager.create_offspring(lara, theron, 1, engine)
        assert not {"bitter", "withdrawn", "suspicious"} & set(child["traits"])


def test_mastering_something_is_news_only_once(engine):
    nyla, aedan = person(engine, "Nyla"), person(engine, "Aedan")
    nyla.skills, aedan.skills = {"crafting": 0.899}, {"crafting": 0.87}
    shifts = [Activity(name, "craft", "", 7, 11, "") for name in ("Nyla", "Aedan")]
    learn = engine.skill_system.learn_from_work
    events = [event for _ in range(400) for event in learn(engine.agents, shifts, WORK)]
    aedan.skills["crafting"] = 0.8999  # age took a little
    events += learn(engine.agents, shifts, WORK) + learn(engine.agents, shifts, WORK)
    assert aedan.skills["crafting"] > 0.9
    assert [event["agent"] for event in events] == ["Aedan"]
