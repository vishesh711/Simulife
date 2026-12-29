"""People question things, try, fail, think again, and go on or give up."""

import json

import pytest

from simulife.engine import struggles as module
from simulife.engine.civilisation import DISCOVERIES
from simulife.engine.daily_life import WORK, Dialogue
from simulife.engine.decision_maker import Plan, read_belief, read_try
from simulife.engine.struggles import IDEA_QUESTIONS, grit
from simulife.engine.troubles import DAILY, HEART, IDEAS, RIDDLES, SELF
from tests.test_character import days, news, person
from tests.test_decisions import fill_stores
from tests.test_dialogue import live
from tests.test_society import leave


@pytest.fixture
def engine(make_engine):
    return make_engine()


@pytest.fixture
def quiet(engine, monkeypatch):
    """Nobody comes across anything new by themselves."""
    monkeypatch.setattr(engine.struggles.__class__, "_wonder", lambda *_: None)
    return engine


def worry(engine, name="Kara", kind="daily", about="meat"):
    question = DAILY[about].question if kind == "daily" else IDEA_QUESTIONS.get(about) or RIDDLES[about].question
    one = engine.struggles.begin(kind, about, person(engine, name), question, "it matters", engine.world.current_day)
    one.ready = engine.world.current_day
    return one


def luck(monkeypatch, good):
    monkeypatch.setattr(module.Struggles, "_outcome", lambda *_: (good, good, "it worked" if good else ""))


def try_again(engine, one):
    """One more try, however long they would have thought about it."""
    before = len(one.attempts)
    for _ in range(12):
        if one.ended is not None or len(one.attempts) > before:
            return
        one.ready = engine.world.current_day
        fill_stores(engine)
        days(engine, 1)
    raise AssertionError("they never tried")


def test_every_trouble_can_be_worked_on():
    ways = [way for trouble in [*DAILY.values(), *HEART.values(), *SELF.values()] for way in trouble.ways]
    ways += [way for ideas in IDEAS.values() for way in ideas] + [
        way for riddle in RIDDLES.values() for way in riddle.looks
    ]
    assert all(way.work in WORK and way.text and way.failed for way in ways)
    assert set(IDEAS) == set(IDEA_QUESTIONS)


def test_a_try_is_seen_and_a_failure_is_remembered(quiet, monkeypatch):
    luck(monkeypatch, False)
    one = worry(quiet)
    will = one.will
    try_again(quiet, one)
    attempt = one.attempts[0]
    assert any(a.agent == "Kara" and attempt.way in a.description for a in quiet.daily_life.activities)
    assert any(attempt.way in m.content and attempt.came in m.content for m in person(quiet, "Kara").memory.memories)
    assert one.will < will and one.ready > attempt.day


def test_they_do_not_try_the_same_thing_twice_while_they_have_other_ideas(quiet, monkeypatch):
    luck(monkeypatch, False)
    monkeypatch.setattr(module, "grit", lambda _: 0.95)
    one = worry(quiet)
    for _ in DAILY["meat"].ways:
        try_again(quiet, one)
    ways = [attempt.way for attempt in one.attempts]
    assert len(set(ways)) == len(ways)


def test_a_solution_changes_daily_life_for_everyone(quiet, monkeypatch):
    luck(monkeypatch, True)
    one = worry(quiet, about="draught")
    warmth = quiet.civilisation.warmth
    try_again(quiet, one)
    assert one.solved and quiet.civilisation.warmth > warmth
    assert quiet.civilisation.tricks[0]["by"] == "Kara"
    assert any("Kara found out" in text for text in news(quiet, "solution"))


def test_some_give_up_and_somebody_else_goes_on_from_there(quiet, monkeypatch):
    luck(monkeypatch, False)
    monkeypatch.setattr(module, "grit", lambda _: 0.05)
    one = worry(quiet)
    while one.ended is None:
        try_again(quiet, one)
    assert one.gave_up and len(one.attempts) <= 4 and news(quiet, "gave_up")
    assert [other.by for other in quiet.struggles.unsolved(quiet)] == ["Kara"]

    monkeypatch.setattr(module.random, "random", lambda: 0.0)
    monkeypatch.setattr(
        module.random, "choice", lambda options: ("daily", "meat") if ("daily", "meat") in options else options[0]
    )
    quiet.daily_life.activities = [a for a in quiet.daily_life.activities if a.agent != "Theron"]
    hunt = next(a for a in quiet.daily_life.activities)
    hunt.agent, hunt.kind = "Theron", "hunt"
    assert quiet.struggles._notice(person(quiet, "Theron"), quiet, quiet.world.current_day)
    heir = quiet.struggles.of("Theron")[0]
    assert heir.after == "Kara" and heir.known == [attempt.way for attempt in one.attempts]


def test_a_few_never_give_up(quiet, monkeypatch):
    luck(monkeypatch, False)
    monkeypatch.setattr(module, "grit", lambda _: 1.0)
    one = worry(quiet)
    for _ in range(12):
        try_again(quiet, one)
    assert one.sworn and one.ended is None and len(news(quiet, "sworn")) == 1
    luck(monkeypatch, True)
    try_again(quiet, one)
    assert one.solved


def test_what_occupies_them_comes_along_to_a_new_village(quiet, monkeypatch):
    luck(monkeypatch, False)
    one = worry(quiet)
    try_again(quiet, one)
    leave(quiet, "Kara", "Theron", "Lara")
    quiet.struggles.evening(quiet)
    assert one.ended is None and one.village == person(quiet, "Kara").village == 1


def test_character_decides_how_well_they_bear_failing(engine):
    kara = person(engine, "Kara")
    kara.traits = ["stubborn", "patient"]
    steady = grit(kara)
    kara.traits = ["restless", "bitter"]
    assert grit(kara) < steady


def test_after_failing_they_ask_someone_for_help(quiet, monkeypatch):
    luck(monkeypatch, False)
    monkeypatch.setattr(module, "grit", lambda _: 0.95)
    monkeypatch.setattr(module.random, "random", lambda: 0.1)
    one = worry(quiet)
    for _ in range(25):
        one.ready = min(one.ready, quiet.world.current_day)
        fill_stores(quiet)
        days(quiet, 1)
        if one.helper:
            break
    assert one.helper and one.asked == [one.helper]
    talks = [talk for talk in quiet.daily_life.conversations if talk.occasion == "help"]
    assert talks and set(talks[0].participants) == {"Kara", one.helper}
    helped = False
    for _ in range(8):  # on a rainy day they only talk about it
        try_again(quiet, one)
        helped = helped or any(
            a.agent == one.helper and "helps Kara" in a.description for a in quiet.daily_life.activities
        )
    assert helped


def test_nobody_tinkers_while_people_go_hungry(quiet):
    days(quiet, 1)
    life = quiet.daily_life
    life.circumstances.tries = {"Kara": module.Try("salting the meat", "craft")}
    stock = {"food": 0.1, "water": 0.9, "materials": 0.9, "tools": 0.9}
    assert life._start_to_try(quiet.agents, stock) == {}
    assert list(life._start_to_try(quiet.agents, {**stock, "food": 0.9})) == ["Kara"]


def test_questions_without_answer_become_beliefs_that_spread(quiet, monkeypatch):
    luck(monkeypatch, True)
    one = worry(quiet, kind="riddle", about="stars")
    try_again(quiet, one)
    belief = quiet.struggles.beliefs[0]
    for agent in quiet.agents:
        agent.traits = [*agent.traits, RIDDLES["stars"].answers[belief.answer][0]]
    assert belief.answer in RIDDLES["stars"].answers and belief.held_by[0] == "Kara"
    for _ in range(150):
        fill_stores(quiet)
        days(quiet, 1)
    assert len(belief.held_by) > 1


def test_a_discovery_goes_to_whoever_tried_for_it(quiet):
    kara, village = person(quiet, "Kara"), quiet.civilisation
    name = village.within_reach()[0]
    village.effort[name] = DISCOVERIES[name].effort
    work = DISCOVERIES[name].work[0]
    found = village.learn_from_work(quiet.agents, {a.name: [work] for a in quiet.agents}, 3, {"Kara": name})
    assert found["by"] == kara.name


def test_the_loser_in_love_has_a_broken_heart(quiet):
    kara, theron, lara = (person(quiet, name) for name in ("Kara", "Theron", "Lara"))
    one = quiet.struggles.begin("love", "Theron", kara, "how to win Theron", "Theron is on their mind", 0)
    theron.romantic_partner, lara.romantic_partner = "Lara", "Theron"
    quiet.struggles.evening(quiet)
    assert one.ended is not None and not one.solved
    assert kara.emotion == "heartbroken"


def test_only_couples_who_both_want_a_child_try_for_one(quiet):
    a, b = person(quiet, "Kara"), person(quiet, "Theron")
    days(quiet, 1)
    homes = quiet.households
    homes.nature.update({"Kara": 1.0, "Theron": 1.0})
    both = homes.readiness(a, b, quiet)
    homes.nature["Theron"] = -1.0
    one = homes.readiness(a, b, quiet)
    homes.nature["Kara"] = -1.0
    assert both == 1.0 > one > homes.readiness(a, b, quiet) > 0


def test_nobody_runs_out_of_things_to_ask_themselves(quiet, monkeypatch):
    """Even when every problem of the village is solved, people have themselves."""
    monkeypatch.undo()
    monkeypatch.setattr(module.random, "random", lambda: 0.0)
    kara = person(quiet, "Kara")
    kara.age = 70
    assert quiet.struggles._look_inside(kara, quiet, quiet._living(), 5)
    one = quiet.struggles.of("Kara")[0]
    assert one.kind == "self" and one.question == SELF[one.about].question
    quiet.struggles._solve(one, kara, "asking the river", quiet, 6, [])
    assert one.solved and quiet.struggles.rest_until[f"Kara self {one.about}"] > 6


def test_huts_belong_to_somebody(quiet):
    village = quiet.civilisation
    village.known.append({"id": "huts", "by": "Kara", "day": 0})
    village.homes = 1.0
    quiet.households.evening(quiet)
    owner = quiet.households.owners[0][0]
    assert owner and quiet.households.hut_of(person(quiet, owner), quiet._living()) == 0
    builder = next(agent for agent in quiet.agents if quiet.households.hut_of(agent, quiet._living()) is None)
    assert quiet.households.build_own(builder, quiet, 5)["type"] == "home"
    assert village.homes == 2 and quiet.households.hut_of(builder, quiet._living()) == 1


def test_everyone_has_thoughts_of_their_own(engine):
    for _ in range(30):
        fill_stores(engine)
        days(engine, 1)
    assert len(engine.struggles.thoughts) >= 2
    assert all(text[-1] in ".?!" for text in engine.struggles.thoughts.values())


def test_what_occupies_them_comes_up_in_talks(quiet):
    kara, theron = person(quiet, "Kara"), person(quiet, "Theron")
    one = worry(quiet)
    one.attempts.append(module.Attempt(0, "salting the meat", "it rotted", False))
    quiet.daily_life.circumstances.struggles = {"Kara": [one]}
    talk = Dialogue(
        quiet.world, [kara, theron], {}, "warm", quiet.civilisation, circumstances=quiet.daily_life.circumstances
    )
    assert talk._struggle(kara, theron) == one.question
    assert "I tried salting the meat, but it rotted." in [line["text"] for line in talk.lines]


def test_the_model_may_have_ideas_but_does_not_decide_what_comes_of_them():
    assert read_try("Hanging the meat in smoke.") == "hanging the meat in smoke"
    assert read_try("hang the meat in smoke") == "to hang the meat in smoke"
    assert read_try("I give up") == read_try(None) == read_try("no") == ""
    assert read_belief("That the stars are holes in a tent.") == "the stars are holes in a tent"
    assert read_belief("yes") == ""


def test_the_model_can_try_give_up_and_believe(quiet, monkeypatch):
    luck(monkeypatch, False)
    monkeypatch.setattr(module, "PATIENCE", 0)
    one = worry(quiet)
    way = one.idea = module.Way("salting the meat", "craft", "it rotted")
    quiet.daily_life.tried = {"Kara": module.Try("smoking the meat", "craft", first=way.text)}
    quiet.struggles.evening(quiet)
    assert one.attempts[0].way == "smoking the meat"
    quiet.daily_life.tried, quiet.daily_life.plans = {}, {"Kara": Plan(thought="", gives_up=True)}
    quiet.struggles.evening(quiet)
    assert one.gave_up
    riddle = worry(quiet, kind="riddle", about="stars")
    quiet.daily_life.plans = {"Kara": Plan(thought="", believes="the stars are fish")}
    quiet.struggles.evening(quiet)
    assert riddle.solved and quiet.struggles.beliefs[0].answer == "the stars are fish"


def test_the_morning_request_tells_what_they_struggle_with(quiet):
    def decide(_):
        row = {"name": "Kara", "morning": "rest", "afternoon": "rest", "meet": "anyone", "thought": "Smoke, maybe."}
        return json.dumps({"people": [{**row, "tries": "hanging the meat above the fire"}]})

    one = worry(quiet)
    one.attempts.append(module.Attempt(0, "salting the meat", "it rotted", False))
    days(quiet, 1)
    one.ready = quiet.world.current_day
    fill_stores(quiet)
    before = len(one.attempts)
    model = live(quiet, decisions=decide)
    prompt = model.morning_prompts[0]
    assert len(model.morning_prompts) == 1 and one.question in prompt and "it rotted" in prompt
    assert "READY TO TRY SOMETHING" in prompt
    assert one.attempts[before].way == "hanging the meat above the fire"
