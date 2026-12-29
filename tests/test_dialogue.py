"""A language model writes the talks, and whatever it answers, the day goes on."""

import json
import threading
from http.server import BaseHTTPRequestHandler, HTTPServer

import pytest

from simulife.agents.llm_integration import (
    PROVIDERS,
    LLMProvider,
    ModelError,
    create_llm_provider,
    default_llm_config,
)
from simulife.engine.daily_life import Conversation, DailyLife
from simulife.engine.dialogue_writer import SPARKS, recent_events, spark


@pytest.fixture
def engine(make_engine):
    return make_engine()


class ScriptedModel(LLMProvider):
    """Answers the morning's request for decisions with `decisions`, and the request for talks with `answer`."""

    model = "scripted"

    def __init__(self, answer, decisions="{}"):
        self.answer, self.decisions = answer, decisions
        self.prompts, self.morning_prompts = [], []

    def generate_response(self, prompt, max_tokens=150, temperature=None):
        morning = prompt.startswith("You decide")
        (self.morning_prompts if morning else self.prompts).append(prompt)
        answer = self.decisions if morning else self.answer
        return answer(prompt) if callable(answer) else answer


def live(engine, answer="{}", decisions="{}") -> ScriptedModel:
    model = ScriptedModel(answer, decisions)
    for agent in engine.agents:
        agent.brain.provider = model
    engine.run_day(verbose=False)
    assert engine.system_errors == {}
    return model


def talk(number=1, speakers=("Lara", "Nyla"), **changes):
    lines = [{"speaker": name, "text": f"{name} says something."} for name in speakers]
    return {"id": number, "topic": "the stars", "lines": lines, "remember": {}, "bond": "same", **changes}


def for_every_talk(engine, **changes):
    """Answers every requested talk correctly."""

    def answer(_):
        talks = engine.daily_life.conversations
        return json.dumps({"talks": [talk(i, t.participants, **changes) for i, t in enumerate(talks, 1)]})

    return answer


def test_one_request_writes_the_whole_day(engine):
    model = live(engine, for_every_talk(engine))
    assert len(model.prompts) == 1
    assert engine.daily_life.model == "scripted" and engine.daily_life.model_problem is None
    for conversation in engine.daily_life.conversations:
        assert conversation.by_model and conversation.topic == "the stars"
    talking = [a for a in engine.daily_life.activities if a.kind == "talk" and a.location != "campfire"]
    assert talking and all(a.description.endswith("about the stars") for a in talking)


def test_what_people_take_away_is_remembered_and_used_in_later_talks(engine):
    live(engine, for_every_talk(engine, remember={a.name: "I owe them a knife." for a in engine.agents}))
    for agent in engine.agents:
        assert any("I owe them a knife." in memory.content for memory in agent.memory.memories)
    later = [live(engine, for_every_talk(engine)).prompts[0] for _ in range(3)]
    assert any("remembers: I talked with" in prompt and "I owe them a knife." in prompt for prompt in later)


def test_prompt_tells_who_everyone_is(engine):
    prompt = live(engine, "{}").prompts[0]
    for agent in engine.agents:
        assert f"- {agent.name}, {agent.gender}, {agent.age}" in prompt
    assert "by the fire" in prompt


@pytest.mark.parametrize(
    "answer",
    [
        "I cannot help with that.",
        "{broken",
        "[]",
        '{"talks": "none"}',
        '{"talks": [null, 5, {"id": 99}, {"id": "x"}]}',
        json.dumps({"talks": [talk(speakers=("Bob", "Eve"))]}),
        json.dumps({"talks": [talk(lines=[{"speaker": "Lara", "text": None}, "hm"], topic=None)]}),
    ],
)
def test_unusable_answers_leave_the_composed_lines(engine, answer):
    live(engine, answer)
    assert engine.daily_life.model_problem == "The model's answer could not be used."
    assert all(len(c.lines) >= 4 and not c.by_model for c in engine.daily_life.conversations)


def test_good_talks_are_kept_when_others_are_unusable(engine):
    def only_first(_):
        people = engine.daily_life.conversations[0].participants
        return "Sure!\n```json\n" + json.dumps({"talks": [talk(1, people), talk(2, ("Bob", "Eve"))]}) + "\n```"

    live(engine, only_first)
    assert [c.by_model for c in engine.daily_life.conversations][:2] == [True, False]
    assert engine.daily_life.model_problem is None


def test_long_or_messy_lines_are_tidied(engine):
    def messy(_):
        a, b = engine.daily_life.conversations[0].participants[:2]
        lines = [{"speaker": a.upper(), "text": '"Hello\n there."'}, {"speaker": b, "text": "word " * 100}] * 9
        return json.dumps({"talks": [talk(lines=lines)]})

    live(engine, messy)
    lines = engine.daily_life.conversations[0].lines
    assert lines[0]["text"] == "Hello there." and len(lines) == 10
    assert len(lines[1]["text"]) <= 200


def test_a_service_that_is_down_is_asked_only_once(engine):
    def down(_):
        raise ModelError("NVIDIA could not be reached.")

    model = live(engine, for_every_talk(engine), decisions=down)
    assert len(model.morning_prompts) == 1 and model.prompts == []
    assert engine.daily_life.model_problem == engine.daily_life.plan_problem == "NVIDIA could not be reached."
    assert engine.daily_life.conversations[-1].lines


def test_failing_service_is_reported_and_the_day_goes_on(engine):
    def fail(_):
        raise ModelError("The usage limit is reached.")

    live(engine, fail)
    assert engine.daily_life.model_problem == "The usage limit is reached."
    assert engine.daily_life.conversations[-1].lines


def test_talks_change_bonds_but_never_family(engine):
    a, b = engine.agents[:2]
    for word, bond, expected in [
        ("stranger", "closer", "acquaintance"),
        ("rival", "closer", "acquaintance"),
        ("friend", "colder", "acquaintance"),
        ("sister", "colder", "sister"),
        ("friend", "same", "friend"),
    ]:
        a.relationships[b.name] = word
        for _ in range(100):
            if a.relationships[b.name] == word:
                DailyLife._change_bond(a, b, bond)
        assert a.relationships[b.name] == expected


@pytest.fixture
def service():
    """A local stand-in for a hosted model. Set `status` and `reply`; read `requests`."""

    class Handler(BaseHTTPRequestHandler):
        def do_POST(self):
            body = json.loads(self.rfile.read(int(self.headers["Content-Length"])))
            server.requests.append((self.path, self.headers["Authorization"], body))
            message = {"role": "assistant", "content": server.reply}
            data = json.dumps({"choices": [{"index": 0, "message": message}]}).encode()
            self.send_response(server.status)
            self.send_header("Content-Type", "application/json")
            self.end_headers()
            self.wfile.write(data)

        def log_message(self, *args):
            pass

    server = HTTPServer(("127.0.0.1", 0), Handler)
    server.status, server.reply, server.requests = 200, "Hello", []
    server.url = f"http://127.0.0.1:{server.server_port}/v1"
    threading.Thread(target=server.serve_forever, daemon=True).start()
    yield server
    server.shutdown()
    server.server_close()


def test_nvidia_request(service):
    provider = create_llm_provider("nvidia", api_key="secret", base_url=service.url)
    assert provider.generate_response("Hi", max_tokens=50) == "Hello"
    path, authorization, body = service.requests[0]
    assert (path, authorization) == ("/v1/chat/completions", "Bearer secret")
    assert body == {
        "model": "nvidia/nemotron-3.5-super-vl-120b-a12b",
        "messages": [{"role": "user", "content": "Hi"}],
        "max_tokens": 50,
        "chat_template_kwargs": {"enable_thinking": False},
    }


@pytest.mark.parametrize(
    "status, problem", [(401, "did not accept the API key"), (404, "does not offer"), (400, "error (400)")]
)
def test_service_errors_are_explained_without_the_key(service, status, problem):
    service.status = status
    with pytest.raises(ModelError, match=problem.replace("(", r"\(").replace(")", r"\)")) as error:
        create_llm_provider("groq", api_key="secret", base_url=service.url).generate_response("Hi")
    assert "secret" not in str(error.value)


def test_empty_answer_and_unreachable_service(service):
    service.reply = ""
    with pytest.raises(ModelError, match="empty"):
        create_llm_provider("openai", base_url=service.url).generate_response("Hi")
    with pytest.raises(ModelError, match="could not be reached"):
        create_llm_provider("openai", base_url="http://127.0.0.1:9/v1").generate_response("Hi")


def test_provider_is_chosen_by_the_key_that_is_set(monkeypatch):
    for provider in PROVIDERS.values():
        monkeypatch.delenv(provider.key_variable, raising=False)
    monkeypatch.setitem(__import__("sys").modules, "config", None)  # as if there were no config.py
    assert default_llm_config() == {"provider_type": "mock"}
    monkeypatch.setenv("OPENAI_API_KEY", "x")
    monkeypatch.setenv("NVIDIA_API_KEY", "x")
    assert default_llm_config() == {"provider_type": "nvidia"}


def test_missing_key_says_which_one(monkeypatch):
    monkeypatch.delenv("NVIDIA_API_KEY", raising=False)
    with pytest.raises(ValueError, match="NVIDIA_API_KEY"):
        create_llm_provider("nvidia")


def test_every_talk_gets_a_spark(engine):
    prompt = live(engine).prompts[0]
    sparks = [line for line in prompt.splitlines() if line.startswith("   Spark: ")]
    assert len(sparks) == len(engine.daily_life.conversations)
    morning = {a.agent: a.description for a in engine.daily_life.activities if a.start == 7}
    for conversation, line in zip(engine.daily_life.conversations, sparks):
        if conversation.start < 14:  # at noon, both come from their morning's work
            assert all(f"Before this: {morning[name]}." in line for name in conversation.participants)


def test_talks_of_one_day_start_differently():
    talks = [Conversation("x", ["Kara", "Lara"], "river", 12, 13, "", "warm", []) for _ in SPARKS["warm"]]
    used = []
    for talk in talks:
        spark(talk, [], None, used)
    assert sorted(used) == sorted(SPARKS["warm"])


def test_routine_notes_are_no_news(engine):
    for text in ("A wolf came close", "The community deals with the aftermath of Mentorship Forms"):
        engine.world.add_agent_event(["Kara"], "social", text, "forest")
    assert recent_events(engine.world, 1) == ["A wolf came close"]
