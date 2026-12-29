"""A language model decides what people do, within what is possible and survivable."""

import json
import re

import pytest

from simulife.engine.daily_life import FIRST_WORK, MIDDAY_TALK, SECOND_WORK, WORK
from tests.test_dialogue import for_every_talk, live


@pytest.fixture
def engine(make_engine):
    return make_engine()


def plans(**people):
    return json.dumps({"people": [{"name": name, **plan} for name, plan in people.items()]})


def same_for_all(engine, **plan):
    return plans(**{agent.name: plan for agent in engine.agents})


def done(engine, hours):
    return {a.agent: a.kind for a in engine.daily_life.activities if (a.start, a.end) == hours}


def fill_stores(engine, amount=0.8):
    for agent in engine.agents:
        engine.resource_system.initialize_agent_resources(agent)
        agent.personal_resources.update(dict.fromkeys(("food", "water", "materials", "shelter", "tools"), amount))


def test_people_do_what_they_decided(engine):
    fill_stores(engine)
    live(
        engine,
        decisions=plans(
            Kara={"morning": "Explore", "afternoon": "craft", "thought": "They will see who is best."},
            Lara={"morning": "herbs", "afternoon": "rest"},
        ),
    )
    morning, afternoon = done(engine, FIRST_WORK), done(engine, SECOND_WORK)
    assert (morning["Kara"], afternoon["Kara"]) == ("explore", "craft")
    assert (morning["Lara"], afternoon["Lara"]) == ("herbs", "rest")
    assert len(morning) == 5  # the others follow habit


def test_thoughts_are_remembered_and_reach_the_talks(engine):
    model = live(engine, decisions=plans(Kara={"morning": "guard", "thought": "Theron lies to me."}))
    kara = next(agent for agent in engine.agents if agent.name == "Kara")
    assert any(memory.content == "I thought: Theron lies to me." for memory in kara.memory.memories)
    line = next(line for line in model.prompts[0].splitlines() if line.startswith("- Kara,"))
    assert "Theron lies to me." in line


def test_people_meet_whom_they_look_for(engine):
    fill_stores(engine)
    live(
        engine,
        decisions=plans(
            Kara={"morning": "guard", "meet": "lara"},
            Lara={"morning": "study", "meet": "Kara"},
            Theron={"morning": "guard", "meet": "Lara"},
            Nyla={"morning": "guard", "meet": "nobody"},
        ),
    )
    noon = [set(c.participants) for c in engine.daily_life.conversations if (c.start, c.end) == MIDDAY_TALK]
    assert {"Kara", "Lara"} in noon
    assert done(engine, MIDDAY_TALK)["Nyla"] == "rest"


def test_a_new_aim_changes_a_life_but_not_every_day(engine):
    kara = next(agent for agent in engine.agents if agent.name == "Kara")
    live(engine, decisions=plans(Kara={"morning": "guard", "aim": "To leave the fire behind me."}))
    assert kara.current_goal == "leave the fire behind me" == kara.goals[0]
    live(engine, decisions=plans(Kara={"morning": "guard", "aim": "eat everything"}))
    assert kara.current_goal == "leave the fire behind me"


def test_the_model_is_told_only_about_possible_work(engine):
    prompt = live(engine).morning_prompts[0]
    offered = set(re.findall(r"^- (\w+): ", prompt, re.M))
    assert "hunt" in offered and not offered & {"farm", "well"}
    assert offered <= set(WORK)
    for agent in engine.agents:
        assert f"- {agent.name}, {agent.gender}, {agent.age}" in prompt


@pytest.mark.parametrize(
    "answer",
    [
        "no",
        "{broken",
        '{"people": 7}',
        '{"people": [null, {"name": 5}, {"name": "Bob", "morning": "hunt"}]}',
        '{"people": [{"name": "Kara", "morning": "farm", "afternoon": ["fly"]}]}',
    ],
)
def test_unusable_decisions_leave_people_to_their_habits(engine, answer):
    live(engine, for_every_talk(engine), decisions=answer)
    assert engine.daily_life.plan_problem == "The model's answer could not be used."
    assert engine.daily_life.model_problem is None and engine.daily_life.conversations[0].by_model
    assert len(done(engine, FIRST_WORK)) == 5 and engine.daily_life.plans == {}


def test_the_ill_rest_whatever_was_decided(engine):
    fill_stores(engine)
    engine.agents[0].health = 0.2
    live(engine, decisions=same_for_all(engine, morning="explore"))
    assert done(engine, FIRST_WORK)[engine.agents[0].name] == "rest"


@pytest.mark.parametrize("folly", ["rest", "guard", "study"])
def test_a_foolish_model_cannot_starve_the_village(engine, folly):
    been_ill = set()
    for _ in range(100):
        live(engine, decisions=same_for_all(engine, morning=folly, afternoon=folly))
        been_ill |= set(engine.hardships.ills)
        been_ill |= {agent.name for agent in engine.agents if engine.wild_animals.wounds_of(agent.name)}
        # Anyone can die of an accident, fall ill or be hurt by an animal, but hunger would make people weak for days before
        assert min(agent.health for agent in engine.agents if agent.name not in been_ill) > 0.5
        assert min(agent.personal_resources["food"] for agent in engine.agents if agent.is_alive) > 0.1


def test_decisions_are_saved(engine, make_engine):
    live(engine, decisions=plans(Kara={"morning": "guard", "thought": "I wait."}))
    engine.save_simulation("camp")
    other = make_engine()
    assert other.load_simulation("camp")
    assert other.daily_life.plans["Kara"].thought == "I wait."
