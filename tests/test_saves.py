"""A saved world comes back whole, and goes on as if nobody had ever left."""

import gzip
import json
import os
import random
import re

import pytest

import api_server
from simulife.agents import memory_manager
from simulife.engine import savegame
from simulife.engine.love_romance_system import RelationshipStatus
from tests.test_api_server import serve, wait_for  # noqa: F401  (serve is a fixture)


def everything(engine):
    """The complete state as text, except the clock time at which things were noted."""
    return re.sub(r'"\d{4}-\d\d-\d\dT[^"]*"', '"time"', json.dumps(savegame.pack(engine)))


def live(engine, days):
    for _ in range(days):
        engine.run_day(verbose=False)
    return engine


def test_going_on_after_loading_equals_never_stopping(make_engine):
    engine = live(make_engine(), 30)
    engine.save_simulation("camp")
    live(engine, 25)

    other = make_engine()
    assert other.load_simulation("camp")
    assert other.world.current_day == 30
    assert everything(live(other, 25)) == everything(engine)


def test_what_used_to_be_lost_comes_back(make_engine):
    engine = live(make_engine(), 12)
    kara, theron = engine.agents[1], engine.agents[4]
    engine.love_romance_system._set_status(kara, theron, RelationshipStatus.MARRIED, "spouse")
    engine.family_manager.pregnancy_manager.pregnancies = {kara.name: {"due": 200}}
    engine.save_simulation("camp")
    other = make_engine()
    assert other.load_simulation("camp")

    assert engine.group_dynamics_system.groups.keys() == other.group_dynamics_system.groups.keys()
    assert other.phase_detector.current_phase == engine.phase_detector.current_phase
    assert other.family_manager.pregnancy_manager.pregnancies == {kara.name: {"due": 200}}
    assert len(other.love_romance_system.married_couples(other.agents)) == 1
    assert [m.content for m in other.agents[0].memory.memories] == [m.content for m in engine.agents[0].memory.memories]
    assert other.daily_life.civilisation is other.civilisation
    other.agents[0].memory.store_memory("a bright star", day=12)
    assert other.agents[0].memory.recall_memories("a bright star", 1)[0].content == "a bright star"


def test_a_new_world_does_not_remember_the_last_one(make_engine):
    live(make_engine(), 3).save_simulation("camp")
    assert all(not agent.memory.memories for agent in make_engine().agents)


def test_people_are_not_slowed_down_by_search(make_engine, monkeypatch):
    engine = make_engine()
    monkeypatch.setattr(memory_manager, "encoder", lambda name: pytest.fail("nobody searched"))
    live(engine, 1)


def test_a_save_holds_no_api_key(make_engine):
    engine = make_engine()
    engine.agents[0].brain.provider.api_key = "very-secret"
    assert b"very-secret" not in gzip.decompress(savegame.capture(engine))


@pytest.mark.parametrize(
    "entry", [["object", "os:_Environ", {}], ["object", "simulife.engine.savegame:os.system", {}], ["enum", "x:Y", "Z"]]
)
def test_a_save_can_only_hold_classes_of_this_project(entry):
    with pytest.raises(savegame.SaveError):
        savegame.unpack([entry])


@pytest.mark.parametrize("damage", [lambda saved: saved[: len(saved) // 2], lambda saved: b"nonsense"])
def test_a_damaged_save_leaves_the_world_as_it_was(make_engine, damage):
    engine = live(make_engine(), 2)
    engine.save_simulation("camp")
    path = os.path.join(engine.save_dir, "camp", savegame.WORLD_FILE)
    with open(path, "rb") as f:
        saved = f.read()
    with open(path, "wb") as f:
        f.write(damage(saved))
    before, luck = everything(engine), random.getstate()
    assert not engine.load_simulation("camp")
    assert everything(engine) == before and random.getstate() == luck


@pytest.mark.parametrize("name", ["../outside", "a/b", "", ".", "..", "/etc", "a\\b", " x", "x" * 61])
def test_a_save_cannot_be_placed_somewhere_else(tmp_path, name):
    with pytest.raises(savegame.SaveError):
        savegame.write(str(tmp_path / "saves"), name, b"", {})


def test_saving_keeps_the_day_people_watch(serve):  # noqa: F811
    client, runner = serve(api_server.create_engine)
    client.post("/api/control/step")
    client.post("/api/control/start")
    wait_for(lambda: runner._next_day and runner._next_day.done())
    client.post("/api/control/pause")
    today = client.get("/api/day").json()
    assert (today["day"], runner.engine.world.current_day) == (1, 2)
    runner.day_progress = 0.5

    assert client.post("/api/saves", json={"name": " First day "}).json()["name"] == "First day"
    client.post("/api/control/step")
    tomorrow = client.get("/api/day").json()
    client.post("/api/control/step")

    assert client.post("/api/worlds/open", json={"name": "First day"}).json()["day"] == 1
    state = client.get("/api/simulation").json()
    assert (state["day"], state["dayProgress"], state["isRunning"]) == (1, 0.5, False)
    assert client.get("/api/day").json() == today
    client.post("/api/control/step")
    assert client.get("/api/day").json() == tomorrow

    saves = {save["name"]: save for save in client.get("/api/saves").json()["saves"]}
    assert saves["Previous world"]["day"] == 3
    assert client.post("/api/worlds/open", json={"name": "Previous world"}).json()["day"] == 3


def test_the_server_continues_the_last_world(serve):  # noqa: F811
    client, runner = serve(api_server.create_engine)
    client.post("/api/control/step")
    client.post("/api/control/step")
    day = client.get("/api/day").json()
    client, runner = serve(api_server.create_engine)
    assert client.get("/api/day").json() == day and day["day"] == 2

    assert client.post("/api/worlds/new").json()["day"] == 0
    assert client.get("/api/simulation").json()["civilisation"]["discoveries"] == []
    client, runner = serve(api_server.create_engine)
    assert client.get("/api/simulation").json()["day"] == 0


def test_an_unreadable_last_world_is_kept(serve):  # noqa: F811
    client, runner = serve(api_server.create_engine)
    client.post("/api/control/step")
    path = os.path.join(runner.engine.save_dir, api_server.AUTOSAVE, savegame.WORLD_FILE)
    with open(path, "wb") as f:
        f.write(b"nonsense")
    client, runner = serve(api_server.create_engine)
    assert client.get("/api/simulation").json()["day"] == 0
    assert any("unreadable" in name for name in os.listdir(runner.engine.save_dir))


def test_refused_saves_say_why(serve):  # noqa: F811
    client, runner = serve(api_server.create_engine)
    assert "no save called" in client.post("/api/worlds/open", json={"name": "Atlantis"}).json()["detail"]
    for name in ("../x", "", "autosave"):
        assert client.post("/api/saves", json={"name": name}).status_code == 400
    old = os.path.join(runner.engine.save_dir, "old")
    os.makedirs(old)
    with open(os.path.join(old, "agents.json"), "w") as f:
        f.write("[]")
    assert "older version" in client.post("/api/worlds/open", json={"name": "old"}).json()["detail"]
    assert client.get("/api/saves").json()["saves"] == []
