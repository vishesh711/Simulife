"""Weather and trouble change what people do, and what they do about it decides how it ends."""

import random
from collections import Counter

import pytest

from api_server import describe_day, describe_villages
from simulife.engine import hardships as module
from simulife.engine.daily_life import UNDER_AN_AWNING
from simulife.engine.ordeals import KINDS, RITE, SENDINGS, way_of
from simulife.engine.skies import DAWN, NIGHT, OUTSIDE, SKIES, WAITING, hours_of
from tests.test_character import days, person

SEASON_OF = {"snowy": "winter", "icy": "winter", "cold": "winter", "hot": "summer"}
# Everything the page has a movement for. See ACTIONS in poses.ts.
MOVEMENTS = set(
    "brace brew call campfire cower craft dam dig douse explore fish forage haul hop huddle hunt look plead rebuild stand tell tend throw wade water wood".split()
)


@pytest.fixture
def engine(make_engine):
    engine = make_engine()
    days(engine, 1)
    return engine


@pytest.fixture
def hard(engine):
    return engine.hardships


def weather(engine, name, all_day=True):
    """The next day has this weather."""
    hard = engine.hardships
    hard._make_weather = lambda world, wanted: (
        setattr(world, "weather", name),
        setattr(hard, "weather", name),
        setattr(
            hard, "sky", [{"from": DAWN, "to": NIGHT, "weather": name}] if all_day else hours_of(name, world.season)
        ),
    )


def live_through(engine, name, count=12):
    """What people do on days with this weather."""
    seen = []
    engine.world.season = SEASON_OF.get(name, "autumn")
    weather(engine, name)
    for _ in range(count):
        days(engine, 1)
        seen += engine.daily_life.activities
    return seen


def test_every_trouble_is_complete():
    for name, kind in KINDS.items():
        assert len(kind.ways) >= 3 and len({way.id for way in kind.ways}) == len(kind.ways), name
        for way in kind.ways:
            assert way.act in MOVEMENTS and way_of(name, way.id) is way
        assert {act for _, act in kind.alarm} <= MOVEMENTS
    for name in SKIES:
        assert {act for _, _, act in WAITING[name]} <= MOVEMENTS
        assert any(who == "child" for who, _, _ in WAITING[name]), f"children have nothing to do when it is {name}"


@pytest.mark.parametrize("name", sorted(SKIES))
def test_a_day_has_weather_from_dawn_to_dawn(name):
    for _ in range(200):
        hours = hours_of(name, SEASON_OF.get(name, "autumn"))
        assert hours[0]["from"] == DAWN and hours[-1]["to"] == NIGHT
        assert all(a["to"] == b["from"] and a["to"] > a["from"] for a, b in zip(hours, hours[1:]))
        assert any(spell["weather"] == name for spell in hours)


@pytest.mark.parametrize("name", ["rainy", "stormy", "snowy", "hot", "foggy", "icy"])
def test_nobody_ignores_the_weather(engine, name):
    seen = live_through(engine, name)
    outside = [one for one in seen if one.kind in OUTSIDE]
    waiting = [one for one in seen if one.kind == "wait"]
    assert waiting, "nobody waited for it to pass"
    looks = SKIES[name].going_on
    affected = [one for one in outside if SKIES[name].only is None or one.kind in SKIES[name].only]
    assert all(any(how in one.description for how in looks) for one in affected)
    if name in ("rainy", "stormy", "snowy"):
        assert all(one.cover == "hide" for one in outside if person(engine, one.agent).age >= 16)


def test_a_storm_keeps_more_people_in_than_cold_does(engine):
    share = {}
    for name in ("cold", "stormy"):
        kinds = Counter(
            one.kind == "wait" for one in live_through(engine, name) if one.kind == "wait" or one.kind in OUTSIDE
        )
        share[name] = kinds[True] / sum(kinds.values())
    assert share["stormy"] > 1.5 * share["cold"]


def test_nobody_eats_in_the_rain(engine, hard):
    weather(engine, "rainy")
    days(engine, 1)
    evening = [talk for talk in engine.daily_life.conversations if talk.start > 19]
    assert evening and {talk.location for talk in evening} == {"awning"}
    assert all(len(talk.participants) <= UNDER_AN_AWNING for talk in evening)
    hard.roofs[0] = {"by": "Kara", "day": 1}
    days(engine, 1)
    assert {talk.location for talk in engine.daily_life.conversations if talk.start > 19} == {"roof"}


def test_a_village_builds_a_roof_after_enough_wet_evenings(engine, hard):
    weather(engine, "rainy")
    days(engine, 40)
    assert hard.roofs[0]["by"] in [agent.name for agent in engine.agents]
    assert describe_villages(engine)[0]["roof"]["by"] == hard.roofs[0]["by"]


@pytest.mark.parametrize("wish", sorted(SENDINGS))
def test_whatever_is_sent_comes_the_next_day(engine, hard, wish):
    season = next(s for s in ("autumn", "summer", "winter") if wish in {one["id"] for one in hard.can_come(s)})
    engine.world.season = season
    engine.world.advance_day = lambda: setattr(engine.world, "current_day", engine.world.current_day + 1)
    hard.sent.append(wish)
    days(engine, 1)
    assert hard.sent == []
    kind = {"storm": None}.get(wish, wish)
    if kind in KINDS:
        assert hard.has(0, kind)
    else:
        assert {"rain": "rainy", "storm": "stormy", "snow": "snowy", "fog": "foggy", "heat": "hot"}[
            wish
        ] == hard.weather


@pytest.mark.parametrize("kind", ["flood", "drought", "frost", "sickness", "hunger"])
def test_people_argue_try_and_learn(engine, hard, kind, monkeypatch):
    engine.world.season = "winter" if kind == "frost" else "summer"
    one = hard.begin(engine, kind, 0, engine.world.current_day)
    talked = False
    for _ in range(30):
        days(engine, 1)
        talked |= any(talk.occasion == "crisis" for talk in engine.daily_life.conversations)
        if one.over is not None:
            break
    assert talked and one.attempts and one.over is not None
    # Each of them had something to do with somebody who wanted it.
    assert all(attempt.by for attempt in one.attempts)
    if one.handled:
        known = hard.knows(0, kind)
        assert (known["way"], known["by"]) in [(attempt.way, attempt.by) for attempt in one.attempts if attempt.worked]
        assert known["way"] in hard.truth[kind]
        # The next time they know what to do before anybody has to argue, most of the time.
        monkeypatch.setattr(module.random, "random", lambda: 0.9)
        again = hard.begin(engine, kind, 0, engine.world.current_day + 1)
        assert again.prepared and again.way == known["way"]


def test_what_helps_is_different_in_every_world(make_engine):
    truths = {kind: Counter() for kind in KINDS}
    for _ in range(12):
        engine = make_engine()
        days(engine, 1)
        for kind in KINDS:
            engine.hardships.begin(engine, kind, 0, 1)
            ways = engine.hardships.truth[kind]
            truths[kind][tuple(sorted(ways))] += 1
            assert RITE not in ways
    assert all(len(found) > 1 for found in truths.values())


def test_a_burning_home_brings_everybody_running(engine, hard):
    one = hard.begin(engine, "fire", 0, engine.world.current_day)
    for _ in range(3):
        if one.host:
            break
        days(engine, 1)
    running = [act for act in engine.daily_life.activities if act.kind == "crisis"]
    assert one.home is not None and one.who and one.host not in one.who
    assert running and all(act.start >= one.at for act in running)
    wreck = describe_day(engine, engine.agents)["wrecks"][0]
    assert wreck["home"] == one.home and wreck["at"] == one.at and wreck["host"] == one.host
    days(engine, 25)
    assert one.built >= 1 and one.over is not None and describe_day(engine, engine.agents)["wrecks"] == []


def test_whoever_lies_in_bed_is_looked_after_and_does_not_work(engine, hard):
    hard._fall_ill("Kara", "fever", 2, engine.world.current_day)
    days(engine, 1)
    hers = [one for one in engine.daily_life.activities if one.agent == "Kara" and one.start < 17]
    assert not [one for one in hers if one.kind in OUTSIDE]
    if hard.in_bed("Kara"):
        assert any(one.whom == "Kara" for one in engine.daily_life.activities if one.kind == "care")
    days(engine, 20)
    assert "Kara" not in hard.ills


def test_a_drought_empties_the_river_and_a_flood_fills_it(engine, hard):
    engine.world.season = "summer"
    levels = {}
    for kind in ("drought", "flood"):
        one = hard.begin(engine, kind, 0, engine.world.current_day)
        days(engine, 4)
        levels[kind] = hard.river
        one.over = engine.world.current_day
    assert levels["drought"] < -0.4 and levels["flood"] > 0.3


def test_people_are_worse_off_when_nothing_helps(make_engine, monkeypatch):
    health = {}
    for helps in (True, False):
        random.seed(5)
        engine = make_engine()
        days(engine, 1)
        monkeypatch.setattr(
            module.Hardships,
            "_judge",
            lambda self, engine, one, living, day, helps=helps: setattr(one, "handled", helps) or helps,
        )
        engine.world.season = "winter"
        engine.hardships.begin(engine, "frost", 0, engine.world.current_day)
        days(engine, 6)
        health[helps] = sum(a.health for a in engine.agents) / len(engine.agents)
    assert health[True] > health[False]
