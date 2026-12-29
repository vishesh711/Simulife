"""Animals live around the village. People meet them, get hurt, learn, and protect each other."""

import json
import random
from collections import Counter
from types import SimpleNamespace

import pytest

from api_server import describe_day, describe_villages
from simulife.engine import wild_animals as module
from simulife.engine.beasts import CALLS, CARE, DID, DID_MYSELF, SPECIES
from simulife.engine.wild_animals import BACK, CLIMB, COME, FREEZE, RUN, SHIELD, SHOUT, STAND, THROW, Beast, Wound
from tests.test_character import days, news, person
from tests.test_decisions import fill_stores

WAYS = (STAND, SHOUT, THROW, BACK, RUN, FREEZE, CLIMB, SHIELD, COME)


@pytest.fixture
def engine(make_engine):
    engine = make_engine()
    days(engine, 1)
    return engine


@pytest.fixture
def wild(engine):
    return engine.wild_animals


def beast(wild, species="wolf", count=3, place="forest"):
    one = next(b for b in wild.beasts if (b.village, b.species) == (0, species))
    one.count, one.back_on, one.hunger, one.fear, one.place = count, None, 0.5, 0.2, place
    return one


def meet(engine, one, *names, hunted=False):
    """These people, and only these, stand in front of an animal."""
    out = [person(engine, name) for name in names]
    known = engine.settlements.villages[0].civilisation
    return engine.wild_animals._face(engine.world, 0, one, out, out, (6.0, 12.0), known, hunted)


def react(monkeypatch, **ways):
    monkeypatch.setattr(module.WildAnimals, "_react", lambda self, agent, *_: ways[agent.name])


def wound(engine, name, depth=2, kind="bite", left=1.0):
    one = Wound(kind, "left arm", "a wolf", engine.world.current_day, depth, left)
    engine.wild_animals.wounds.setdefault(name, []).append(one)
    return one


def test_every_animal_is_complete():
    for kind in SPECIES.values():
        assert not set(kind.wise) & set(kind.foolish)
        assert set(kind.wise) | set(kind.foolish) <= set(WAYS)
        for text in kind.comes:
            assert "{who}" in text and text.format(who="Lara", place="in the forest")
        for name, places in kind.wounds:
            assert name in CARE
            # The page has no bandage for a left leg or a right arm.
            assert not {"left leg", "left thigh", "left foot", "right arm", "right hand", "right shoulder"} & set(
                places
            )
    for way in WAYS:
        assert DID[way].format(other="Lara") and DID_MYSELF[way].format(other="Lara")
        assert way == FREEZE or CALLS[way]


def test_animals_live_around_every_village(engine, wild):
    assert {b.species for b in wild.living_near(0)} == set(SPECIES)
    assert describe_villages(engine)[0]["animals"]


def test_only_people_who_are_out_there_meet_an_animal(engine, wild, monkeypatch):
    monkeypatch.setattr(module, "OFTEN", 50)
    for one in wild.beasts:
        one.back_on = 9999
    one = beast(wild)
    people = engine.agents
    doing = [SimpleNamespace(agent=a.name, location="village_center", kind="work", description="") for a in people]
    known = engine.settlements.villages[0].civilisation
    wild.today = []
    engine.world.season = "winter"
    assert wild.meet(engine.world, 0, people, doing, (6.0, 12.0), known) == []
    doing[2].location = one.place
    met = wild.meet(engine.world, 0, people, doing, (6.0, 12.0), known)
    assert [encounter.people[0]["name"] for encounter in met] == [people[2].name]


def test_running_from_wolves_is_worse_than_standing(engine, wild, monkeypatch):
    hurt = Counter()
    for way in (RUN, STAND):
        react(monkeypatch, Kara=way)
        for _ in range(400):
            person(engine, "Kara").health = 1.0
            hurt[way] += meet(engine, beast(wild), "Kara").people[0]["hurt"]
    assert hurt[RUN] > 1.6 * hurt[STAND]


def test_character_decides_what_somebody_does(engine, wild):
    kara, one = person(engine, "Kara"), beast(wild)
    did = {}
    for traits in (["brave", "protective"], ["cautious"]):
        kara.traits = traits
        did[traits[0]] = Counter(wild._react(kara, kara, one, [kara], 0, False) for _ in range(600))
    assert did["brave"][STAND] > 2 * did["cautious"][STAND]
    assert did["cautious"][RUN] + did["cautious"][BACK] > did["brave"][RUN] + did["brave"][BACK]


def test_what_a_village_has_learned_changes_what_people_do(engine, wild):
    theron, one = person(engine, "Theron"), beast(wild)
    before = Counter(wild._react(theron, theron, one, [theron], 0, False) for _ in range(600))
    wild.lore[0] = {"wolf": 1.0}
    after = Counter(wild._react(theron, theron, one, [theron], 0, False) for _ in range(600))
    assert after[RUN] < 0.6 * before[RUN]
    assert after[STAND] + after[SHOUT] + after[THROW] > before[STAND] + before[SHOUT] + before[THROW]


def test_people_learn_from_meeting_animals(engine, wild, monkeypatch):
    react(monkeypatch, Kara=SHOUT)
    for _ in range(6):
        person(engine, "Kara").health = 1.0
        meet(engine, beast(wild), "Kara")
    assert SPECIES["wolf"].lesson in describe_villages(engine)[0]["lessons"]
    assert sum(item.get("type") == "lesson" for item in wild.news) == 1
    assert wild.dread["Kara"]["wolf"] > 0.3


def test_a_shield_is_never_forgotten(engine, wild, monkeypatch):
    react(monkeypatch, Kara=FREEZE, Aedan=SHIELD)
    monkeypatch.setattr(module.random, "choices", lambda options, *_, **__: [options[0]])
    encounter = meet(engine, beast(wild), "Kara", "Aedan")
    assert encounter.people[1]["for"] == "Kara"
    assert any("I will never forget that" in m.content for m in person(engine, "Kara").memory.memories[-5:])
    wild.today = [encounter]
    told = wild.evening(engine)
    assert person(engine, "Kara").relationships["Aedan"] in (
        "friend",
        "close_friend",
        "best_friend",
        "partner",
        "family",
        "mentor",
    )
    assert encounter.news in [item["news"] for item in told]


def test_deep_wounds_keep_people_in_bed_until_they_heal(engine, wild):
    wound(engine, "Kara")
    engine.run_day(verbose=False)
    today = [a for a in engine.daily_life.activities if a.agent == "Kara"]
    assert any(a.kind == "lie" for a in today)
    assert not any(a.location in ("forest", "mountains", "fields") for a in today)
    assert any(a.kind == "care" and a.whom == "Kara" for a in engine.daily_life.activities)
    for _ in range(120):
        fill_stores(engine)
        engine.run_day(verbose=False)
        if wild.wounds["Kara"][0].healed or "Kara" not in engine._living():
            break
    assert wild.wounds["Kara"][0].healed or "Kara" not in engine._living()
    assert engine.system_errors == {}


def test_nobody_dies_of_a_scratch(engine, wild):
    wound(engine, "Kara", depth=1)
    for day in range(40):
        assert wild._heal(engine, engine._living(), engine.world.current_day + day) == []
    assert wild.wounds["Kara"][0].healed


def test_a_terrible_wound_can_kill(engine, wild, monkeypatch):
    wound(engine, "Kara", depth=3)
    wild.dying["Kara"] = "Greyback"
    monkeypatch.setattr(module.random, "random", lambda: 0.999)
    assert wild._heal(engine, engine._living(), engine.world.current_day) == ["Kara"]
    monkeypatch.undo()
    wild.dying["Kara"] = "Greyback"
    monkeypatch.setattr(module.WildAnimals, "_heal", lambda *_: ["Kara"])
    engine.run_day(verbose=False)
    assert "Kara" not in engine._living()
    assert engine.system_errors == {}


def test_fear_keeps_people_away(engine, wild):
    assert wild.shies_from("Kara", "forest", "winter") == 0
    wild.dread["Kara"] = {"wolf": 0.8}
    assert wild.shies_from("Kara", "forest", "winter") > wild.shies_from("Kara", "forest", "summer") > 0


def test_villages_protect_themselves_only_after_enough_has_happened(engine, wild, monkeypatch):
    people, day = engine.agents, engine.world.current_day
    monkeypatch.setattr(module.random, "random", lambda: 0.01)
    wild.worry[0] = 0.5
    wild._take_care(engine, 0, people, day)
    assert not wild.has(0, "together")
    for _ in range(12):
        fill_stores(engine)
        wild.worry[0] = 6.0
        wild._take_care(engine, 0, people, day)
    assert {one["kind"] for one in wild.precautions[0]} == {"together", "fires", "fence"}
    assert len(describe_villages(engine)[0]["precautions"]) == 3


def test_fires_and_fences_keep_animals_away_at_night(engine, wild):
    def raids():
        count = 0
        for _ in range(4000):
            for one in wild.beasts:
                one.back_on, one.hunger, one.fear = None, 1.0, 0.1
            count += wild.night(engine, 0, []) is not None
        wild.today, wild.news = [], []
        return count

    engine.world.season = "autumn"
    engine.daily_life.activities = []
    before = raids()
    wild.precautions[0] = [{"kind": kind, "by": "Kara", "day": 1} for kind in ("fires", "fence")]
    assert raids() < 0.5 * before


def test_a_vow_ends_with_the_animal(engine, wild, monkeypatch):
    react(monkeypatch, Aedan=STAND)
    one = beast(wild, "lion", 1, "mountains")
    one.name = "the Shadow"
    wild.vows[0] = {
        "by": "Aedan",
        "beast": one.id,
        "name": one.name,
        "with": ["Aedan"],
        "day": engine.world.current_day,
    }
    wild._killed(one, person(engine, "Aedan"), 0, engine.world, [person(engine, "Aedan")])
    assert 0 not in wild.vows and wild.trophies["Aedan"] == 1
    assert one.back_on > engine.world.current_day and one not in wild.living_near(0)


def test_everything_the_page_gets_is_plain_data(engine, wild, monkeypatch):
    react(monkeypatch, Kara=RUN, Aedan=COME)
    wild.today = [meet(engine, beast(wild), "Kara", "Aedan")]
    wild.dogs[0] = [{"name": "Ash", "owner": "Kara", "day": 1}]
    day = json.loads(json.dumps(describe_day(engine, list(engine._living().values()))))
    assert day["encounters"][0]["animal"] == "wolf"
    assert {p["name"] for p in day["encounters"][0]["people"]} == {"Kara", "Aedan"}
    assert json.dumps(describe_villages(engine))


def test_a_world_with_animals_survives_a_year(make_engine):
    random.seed(8)
    engine = make_engine()
    days(engine, 200)
    kinds = {event.event_type for event in engine.world.events}
    assert "animal" in kinds
    assert news(engine, "animal")
    assert isinstance(engine.wild_animals.beasts[0], Beast)
