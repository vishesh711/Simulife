"""People work, talk and stay fed, and what they say comes from who they are."""

import pytest

from simulife.agents.llm_integration import LLMProvider
from simulife.engine.daily_life import WORK, Conversation


@pytest.fixture
def engine(make_engine):
    return make_engine()


def test_everyone_has_a_full_day_without_overlaps(engine):
    engine.run_day(verbose=False)
    for agent in engine.agents:
        day = [a for a in engine.daily_life.activities if a.agent == agent.name]
        assert len(day) == 5
        assert all(first.end <= second.start for first, second in zip(day, day[1:]))
        assert day[-1].location == "campfire"


def test_talks_are_between_the_people_present(engine):
    for _ in range(10):
        engine.run_day(verbose=False)
        talks = {talk.id: talk for talk in engine.daily_life.conversations}
        for activity in engine.daily_life.activities:
            if activity.conversation:
                assert activity.agent in talks[activity.conversation].participants
        for talk in talks.values():
            assert len(talk.lines) >= 4
            assert {line["speaker"] for line in talk.lines} <= set(talk.participants)
            assert not any("{" in line["text"] for line in talk.lines)


def test_babies_do_not_talk(engine):
    baby = engine.agents[0]
    baby.age = 1
    engine.run_day(verbose=False)
    assert {a.kind for a in engine.daily_life.activities if a.agent == baby.name} == {"rest"}
    assert all(baby.name not in talk.participants for talk in engine.daily_life.conversations)


def test_village_feeds_itself_and_stays_healthy(engine):
    for _ in range(60):
        engine.run_day(verbose=False)
    living = [agent for agent in engine.agents if agent.is_alive]
    assert len(living) >= 4
    assert sum(agent.health for agent in living) / len(living) > 0.7
    assert min(agent.personal_resources["food"] for agent in living) > 0.3


def test_people_fetch_water_when_it_runs_out(engine):
    for agent in engine.agents:
        engine.resource_system.initialize_agent_resources(agent)
        agent.personal_resources["water"] = 0.0
    engine.daily_life.live_day(engine.world, engine.agents)
    assert "water" in {activity.kind for activity in engine.daily_life.activities}
    assert all(agent.personal_resources["water"] > 0.2 for agent in engine.agents)


def test_talks_are_remembered(engine):
    engine.run_day(verbose=False)
    for agent in engine.agents:
        assert any("conversation with" in memory.content for memory in agent.memory.memories)


def test_strangers_become_friends_over_time(engine):
    for _ in range(80):
        engine.run_day(verbose=False)
    lara = next(agent for agent in engine.agents if agent.name == "Lara")
    assert set(lara.relationships) == {"Aedan", "Kara", "Nyla", "Theron"}


def test_last_survivor_still_lives_the_day(engine):
    for agent in engine.agents[1:]:
        agent.is_alive = False
    engine.run_day(verbose=False)
    assert {activity.agent for activity in engine.daily_life.activities} == {engine.agents[0].name}
    assert engine.system_errors == {}


class ScriptedModel(LLMProvider):
    def __init__(self, reply):
        self.reply = reply

    def generate_response(self, prompt, max_tokens=150, temperature=0.7):
        assert "Villagers" in prompt
        return self.reply


def campfire(engine, reply) -> Conversation:
    for agent in engine.agents:
        agent.brain.provider = ScriptedModel(reply)
    engine.run_day(verbose=False)
    return engine.daily_life.conversations[-1]


def test_language_model_writes_the_talk_when_configured(engine):
    talk = campfire(
        engine, 'Here you go:\n**Lara:** "The stars are bright."\n- Nyla: They always were.\nBob: I am not here.'
    )
    assert talk.lines == [
        {"speaker": "Lara", "text": "The stars are bright."},
        {"speaker": "Nyla", "text": "They always were."},
    ]


def test_unusable_model_answer_falls_back_to_composed_lines(engine):
    talk = campfire(engine, "shares an interesting observation about recent events")
    assert len(talk.lines) >= 4


def test_every_work_effect_is_positive_overall():
    assert all(sum(work.effects.values()) >= 0 for work in WORK.values())
