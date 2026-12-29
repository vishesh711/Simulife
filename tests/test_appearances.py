"""Everybody looks like somebody: like their parents, and like the life they have led."""

import json
import random

import pytest

from simulife.engine import appearances
from simulife.engine.appearances import FEATURES, FOUNDERS, describe, in_words, inherit, unlike_anyone
from simulife.engine.wild_animals import Wound
from tests.test_character import person


@pytest.fixture
def engine(make_engine):
    return make_engine()


def test_nobody_looks_like_another(engine):
    looks = [describe(engine, agent) for agent in engine.agents]
    assert len({json.dumps(look["features"]) for look in looks}) == len(looks)
    for look in looks:
        assert set(look["features"]) == set(FEATURES)
        assert all(-1 <= value <= 1 for value in look["features"].values())


def test_the_first_five_keep_the_faces_people_know(engine):
    for name, traits in FOUNDERS.items():
        born = engine.appearances.of(person(engine, name), engine.agents)
        assert {trait: born[trait] for trait in traits} == traits


def test_looking_at_somebody_changes_nothing(engine):
    random.seed(4)
    expected = random.random()
    random.seed(4)
    first = describe(engine, person(engine, "Lara"))
    assert describe(engine, person(engine, "Lara")) == first
    assert random.random() == expected


def test_children_lie_between_their_parents():
    chance = random.Random(3)
    for _ in range(50):
        mother, father = (unlike_anyone(name, chance) for name in ("Ona", "Per"))
        child = inherit([mother, father], chance)
        for feature in ("shade", "south", "east"):
            low, high = sorted((mother[feature], father[feature]))
            assert low - 1e-9 <= child[feature] <= high + 1e-9
        # Features may be a little more than those of the parents, but they come from them.
        assert all(min(mother[f], father[f]) - 0.6 <= child[f] <= max(mother[f], father[f]) + 0.6 for f in FEATURES)


def test_age_hunger_and_wounds_show(engine):
    lara = person(engine, "Lara")
    lara.age = 30
    young = describe(engine, lara)
    lara.age = 72
    old = describe(engine, lara)
    assert young["old"] == 0 and old["old"] > 0.8 and old["hair"] != young["hair"]
    assert "hair with grey in it" in old["words"] or "white hair" in old["words"]
    lara.personal_resources = {"food": 1.0}
    fed = describe(engine, lara)["build"]
    lara.personal_resources, lara.health = {"food": 0.0}, 0.3
    assert describe(engine, lara)["build"] < fed

    engine.wild_animals.wounds["Lara"] = [Wound("bite", "left arm", "a wolf", 0, 2, 0.0, healed=True)]
    assert describe(engine, lara)["words"].endswith("a scar on the left arm from a wolf")


def test_only_grown_men_have_beards(engine):
    aedan, kara = person(engine, "Aedan"), person(engine, "Kara")
    assert describe(engine, aedan)["beard"] > 0.5
    assert describe(engine, kara)["beard"] == 0
    aedan.age = 12
    assert describe(engine, aedan)["beard"] == 0


def test_words_fit_after_a_name():
    chance = random.Random(1)
    for age in (1, 8, 30, 80):
        for gender in ("male", "female"):
            someone = type("Someone", (), {"age": age, "gender": gender, "health": 1.0})()
            words = in_words(someone, unlike_anyone("Ona", chance), max(0, (age - 38) / 28), [])
            assert "hair" in words and "  " not in words and not words.endswith((" ", ","))


def test_nobody_is_said_to_have_two_noses():
    chance = random.Random(1)
    someone = type("Someone", (), {"age": 30, "gender": "female", "health": 1.0})()
    told = [in_words(someone, unlike_anyone("Ona", chance), 0, []) for _ in range(300)]
    assert any("nose" in words for words in told) and all(words.count("nose") < 2 for words in told)


def test_colours_are_colours():
    chance = random.Random(2)
    for _ in range(100):
        look = unlike_anyone("Ona", chance)
        for color in (appearances.shade_of(look["shade"]), appearances.hair_of(look, chance.random())):
            assert len(color) == 7 and int(color[1:], 16) >= 0
