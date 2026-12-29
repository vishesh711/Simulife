"""What people start by themselves: villages, institutions, bonds between villages, a purpose in life."""

import json

import pytest

import api_server
from simulife.agents.base_agent import BaseAgent
from simulife.engine import community, savegame, simulation_loop
from simulife.engine.conflict_system import Quarrel, pair
from simulife.engine.daily_life import FIRST_WORK, average
from simulife.engine.institutions import FEAST_DAY, Need, reasons
from simulife.engine.neighbours import DAYS_UNTIL_A_TALK
from simulife.engine.purposes import Purpose, Purposes
from simulife.engine.undertakings import REST, VILLAGE, Undertaking, Wish
from tests.test_character import days, news, person
from tests.test_decisions import fill_stores, plans
from tests.test_dialogue import live

GROUP = ("Theron", "Hale", "Bram", "Sela")


@pytest.fixture
def engine(make_engine, monkeypatch):
    """The first five and four others, in a world where only what a test starts happens."""
    monkeypatch.setattr(simulation_loop, "traveller", lambda *_: None)
    engine = make_engine()
    template = person(engine, "Theron")
    for name in GROUP[1:] + ("Zora",):
        engine.agents.append(
            BaseAgent(
                {
                    "id": name.lower(),
                    "name": name,
                    "age": 30,
                    "gender": "female",
                    "traits": [],
                    "personality_scores": dict(template.personality_scores),
                    "family": {"parents": [], "siblings": [], "children": []},
                }
            )
        )
    fill_stores(engine)
    monkeypatch.setattr(type(engine.undertakings), "_long_for", lambda *_: None)
    monkeypatch.setattr(type(engine.neighbours), "_wish_to_go", lambda *_: (0.0, "to look around"))
    return engine


def leave(engine, *names):
    founder, *followers = (person(engine, name) for name in names)
    community._leave(engine, founder, followers, "the river called them", engine.world.current_day)
    return engine.settlements.villages[-1]


# Wishes


def test_nobody_plans_a_second_village(engine):
    days(engine, 3)
    assert len(engine.settlements.villages) == 1 and engine.undertakings.open == []


def test_a_founder_asks_face_to_face_and_only_the_willing_leave(engine, monkeypatch):
    undertakings = engine.undertakings
    monkeypatch.setattr(undertakings, "_inclined", lambda one, founder, who, *_: 1.0 if who.name in GROUP else 0.0)
    undertakings.wishes["Theron"] = Wish(VILLAGE, "the river called them", 0)
    monkeypatch.setattr("simulife.engine.undertakings.random.random", lambda: 0.5)
    days(engine, 1)
    assert undertakings.of("Theron")
    asked = set()
    for _ in range(80):
        days(engine, 1)
        asked |= {
            name
            for talk in engine.daily_life.conversations
            if talk.occasion == "asking"
            for name in talk.participants
            if name != "Theron"
        }
        if len(engine.settlements.villages) == 2:
            break
    village = engine.settlements.villages[1]
    assert village.founder == "Theron" and village.why == "the river called them"
    assert {agent.name for agent in engine.agents if agent.village == 1} == set(GROUP)
    assert set(GROUP) - {"Theron"} <= asked
    assert len(news(engine, "founding")) == 1


def test_a_wish_nobody_shares_ends_in_disappointment(engine, monkeypatch):
    undertakings = engine.undertakings
    monkeypatch.setattr(undertakings, "_inclined", lambda *_: 0.0)
    undertakings.open.append(Undertaking(VILLAGE, "Theron", 0, "the river called them", 0))
    days(engine, 80)
    assert len(engine.settlements.villages) == 1
    (given_up,) = news(engine, "given_up")
    assert given_up.startswith("Theron wanted to start a village of their own, but ")
    assert undertakings.rest_until[f"Theron {VILLAGE}"] > REST


def test_nobody_leaves_in_winter_or_without_the_partner(engine):
    one = Undertaking(VILLAGE, "Theron", 0, "the river called them", 0, said={name: True for name in GROUP[1:]})
    one.asked = dict.fromkeys(one.said, 0)
    one.ready_since = 0
    engine.undertakings.open.append(one)
    engine.world.current_day = 280
    engine.world.season = "winter"
    days(engine, 5)
    assert engine.undertakings.open == [one] and len(engine.settlements.villages) == 1

    person(engine, "Hale").romantic_partner, person(engine, "Zora").romantic_partner = "Zora", "Hale"
    living = engine._living()
    group = engine.undertakings.leaving(one, living["Theron"], living)
    assert {agent.name for agent in group} == {"Theron", "Bram", "Sela"}


def test_the_model_decides_who_comes_along(engine):
    one = Undertaking(VILLAGE, "Theron", 0, "the river called them", 0, asked={"Kara": -1, "Hale": -1})
    engine.undertakings.open.append(one)
    model = live(engine, decisions=plans(Kara={"decides": "no"}, Hale={"decides": "yes"}))
    assert one.said["Kara"] is False and one.said["Hale"] is True
    assert "the river called them" in model.morning_prompts[0]


# Two villages


def test_two_villages_live_apart(engine):
    village = leave(engine, *GROUP)
    days(engine, 1)
    walks = [activity for activity in engine.daily_life.activities if activity.kind == "visit"]
    assert {walk.agent for walk in walks} == set(GROUP) and all((w.start, w.end) == FIRST_WORK for w in walks)
    assert all("sets out for" in walk.description and walk.village == 1 and walk.came_from == 0 for walk in walks)
    days(engine, 10)
    for talk in engine.daily_life.conversations:
        assert len({person(engine, name).village for name in talk.participants}) == 1
    assert {talk.village for talk in engine.daily_life.conversations if talk.location == "campfire"} == {0, 1}
    # What they know they take along, what they built stays behind.
    assert village.civilisation is not engine.civilisation and village.civilisation.homes == 0
    engine.civilisation.known.append({"id": "laws", "by": "Kara", "day": 1})
    assert not village.civilisation.knows("laws")


def test_a_small_village_gives_up_and_brings_its_people_back(engine):
    leave(engine, *GROUP)
    days(engine, 2)
    for name in GROUP[1:]:
        person(engine, name).is_alive = False
    days(engine, 2)
    theron = person(engine, "Theron")
    assert theron.village == theron.whereabouts == 0
    assert engine.settlements.villages[1].left is not None and len(engine.settlements.lived_in) == 1
    assert len(news(engine, "village_ended")) == 1
    days(engine, 2)


def test_visits_bring_trade_teaching_and_a_promise(engine, monkeypatch):
    village = leave(engine, *GROUP)
    days(engine, 1)
    monkeypatch.setattr(type(engine.neighbours), "_settle", lambda *_: [])
    theron = person(engine, "Theron")
    engine.civilisation.known.append({"id": "bow", "by": "Kara", "day": 1})
    engine.neighbours.set_out(engine.agents, engine.settlements.lived_in, {"Theron": True}, "spring", 30)
    assert theron.guest_of == 0
    bond = engine.neighbours.bond(0, 1)
    there = [person(engine, name) for name in GROUP]
    for _ in range(12):
        fill_stores(engine)
        for agent in there:
            agent.personal_resources.update(food=0.2, materials=0.9, tools=0.9)
        before = average(there, "food")
        events = engine.neighbours.live_on(engine.agents, engine.settlements, 30)
        assert average(there, "food") > before
        assert "trade" in {event["type"] for event in events}
        theron.guest_of = 0
    assert bond.agreed is not None and bond.trades == 12
    found = next(entry for entry in village.civilisation.known if entry["id"] == "bow")
    assert found["from"] == "the old village"


def test_a_dispute_keeps_villages_apart_until_someone_talks(engine, monkeypatch):
    leave(engine, *GROUP)
    days(engine, 1)
    neighbours = engine.neighbours
    monkeypatch.setattr("simulife.engine.neighbours.random.random", lambda: 0.0)
    neighbours.set_out(engine.agents, engine.settlements.lived_in, {"Theron": True}, "spring", 30)
    neighbours.today = [journey for journey in neighbours.today if journey.name == "Theron"]
    bond = neighbours.bond(0, 1)
    before = bond.trust
    events = neighbours.live_on(engine.agents, engine.settlements, 30)
    assert [event["type"] for event in events] == ["first_visit", "dispute"]
    assert bond.dispute and bond.trust < before
    assert [event["type"] for event in neighbours.live_on(engine.agents, engine.settlements, 32)] == ["visit"]
    assert bond.dispute
    later = neighbours.live_on(engine.agents, engine.settlements, 30 + DAYS_UNTIL_A_TALK)
    assert "settled" in [event["type"] for event in later] and bond.dispute is None


def test_newlyweds_from_two_villages_share_one(engine):
    leave(engine, *GROUP)
    days(engine, 1)
    kara, theron = person(engine, "Kara"), person(engine, "Theron")
    kara.romantic_partner, theron.romantic_partner = "Theron", "Kara"
    community.move_together(engine, ["Kara", "Theron"])
    assert kara.village == theron.village
    days(engine, 2)
    assert kara.whereabouts == theron.whereabouts == kara.village


# Institutions


def test_what_is_missed_depends_on_what_happened(engine):
    people = engine.agents
    assert reasons(Need(people[:5], 0, 0, [], []), people[0]) == {}
    missed = reasons(Need(people[:5], 3, 3, [people[1]], ["Ada"], {people[0].name: "Ada"}), people[0])
    assert set(missed) == {"council", "lessons", "care", "stones"}
    assert "Ada" in missed["stones"][1]


def test_the_council_sits_down_with_those_who_quarrel(engine):
    engine.institutions.found(
        "council", person(engine, "Aedan"), [person(engine, "Zora"), person(engine, "Sela")], "", 0
    )
    engine.world.current_day = 10
    quarrel = Quarrel(["Kara", "Lara"], "the last of the honey", 1)
    engine.conflict_system.active_conflicts[pair("Kara", "Lara")] = quarrel
    days(engine, 1)
    (council,) = [talk for talk in engine.daily_life.conversations if talk.occasion == "council"]
    assert {"Kara", "Lara", "Aedan"} <= set(council.participants) and quarrel.heard == 10


def test_everyone_comes_to_the_feast(engine):
    engine.institutions.found("feast", person(engine, "Kara"), [person(engine, "Zora")], "", 0)
    engine.world.current_day = FEAST_DAY
    days(engine, 1)
    (feast,) = [talk for talk in engine.daily_life.conversations if talk.occasion == "feast"]
    assert feast.location == "campfire" and len(feast.participants) == len(engine.agents)


def test_an_institution_ends_when_nobody_carries_it_on(engine):
    begun = engine.institutions.found("stones", person(engine, "Hale"), [person(engine, "Bram")], "", 0)
    leave(engine, *GROUP)
    days(engine, 1)
    assert begun.ended is not None and news(engine, "institution_ended")


# Purpose


def test_a_purpose_grows_out_of_what_people_do_and_live_through(engine):
    purposes, kara = Purposes(), person(engine, "Kara")
    kara.traits = []
    for day in range(60):
        assert purposes.live_on([kara], {"Kara": ["herbs"]}, day) == [] or day > 40
    purposes.happened(kara, "loss", "the death of Elan", 1.0)
    for day in range(60, 120):
        purposes.live_on([kara], {"Kara": ["herbs"]}, day)
    assert purposes.of("Kara") == "heal"


def test_a_purpose_draws_people_to_their_work(engine):
    engine.purposes.found["Kara"] = Purpose("understand", 0, "a clear night")
    circumstances = community.morning(engine)[0]
    assert "study" in circumstances.drawn_to["Kara"]
    model = live(engine)
    assert "understand how the world works" in model.morning_prompts[0]


# Saving


def test_two_villages_come_back_from_a_save(engine, make_engine):
    leave(engine, *GROUP)
    engine.institutions.found("council", person(engine, "Aedan"), [person(engine, "Zora")], "", 0)
    days(engine, 5)
    engine.save_simulation("two")
    days(engine, 15)
    other = make_engine()
    assert other.load_simulation("two")
    assert other.daily_life.settlements is other.settlements and other.daily_life.neighbours is other.neighbours
    assert other.settlements.villages[0].civilisation is other.civilisation
    days(other, 15)
    fields = ("village", "guest_of", "relationships", "personal_resources", "life_satisfaction")
    for a, b in zip(engine.agents, other.agents):
        assert [getattr(a, field) for field in fields] == [getattr(b, field) for field in fields]


def test_a_world_saved_before_there_were_villages_opens(engine, make_engine):
    days(engine, 3)
    table = savegame.pack(engine)
    state = table[0][2]
    for name in ("settlements", "neighbours", "undertakings", "institutions", "purposes", "memorable_days"):
        del state[name]
    where = len(table)
    old = "simulife.engine.social_institutions_system:SocialInstitutionsSystem"
    table.append(["object", old, {"institutions": [where + 1]}])
    table.append(["dict", []])
    state["social_institutions_system"] = [where]

    other = savegame.unpack(json.loads(json.dumps(table)), make_engine())
    assert not hasattr(other, "social_institutions_system")
    assert other.settlements.villages[0].civilisation is other.civilisation
    assert other.daily_life.settlements is other.settlements
    days(other, 3)


# What the 3D view gets


def test_the_server_tells_about_villages_and_what_people_live_for(engine):
    leave(engine, *GROUP)
    engine.institutions.found("council", person(engine, "Aedan"), [person(engine, "Zora")], "", 0)
    engine.purposes.found["Theron"] = Purpose("roam", 0, "a long walk")
    days(engine, 2)
    old, new = api_server.describe_villages(engine)
    assert (old["population"], new["population"]) == (5, 4) and not new["abandoned"]
    assert new["founder"] == "Theron" and new["why"] == "the river called them" and new["founded"] == 1
    assert old["institutions"][0]["members"] == ["Aedan", "Zora"]
    assert old["neighbours"][0]["name"] == new["name"]
    theron = api_server.describe_agent(engine, person(engine, "Theron"))
    assert theron["village"] == 1 and theron["lifePurpose"]["because"] == "a long walk"
    json.dumps([old, new, theron])
