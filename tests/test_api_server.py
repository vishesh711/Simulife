"""The API reports the real engine, and never invents data."""

import time

import pytest
from fastapi.testclient import TestClient

import api_server


@pytest.fixture
def serve(monkeypatch):
    """Start the server around a given engine factory and wait until loading has finished."""
    clients = []

    def start(factory):
        runner = api_server.SimulationRunner(factory)
        monkeypatch.setattr(api_server, "runner", runner)
        client = TestClient(api_server.app)
        client.__enter__()
        clients.append(client)
        wait_for(lambda: runner.snapshot or "failed" in runner.problem)
        return client, runner

    yield start
    for client in clients:
        client.__exit__(None, None, None)


def wait_for(condition, timeout=10):
    deadline = time.time() + timeout
    while not condition():
        assert time.time() < deadline, "timed out"
        time.sleep(0.02)


def test_default_engine_loads_every_configured_agent():
    engine = api_server.create_engine()
    assert {a.name for a in engine.agents} == {"Aedan", "Kara", "Lara", "Nyla", "Theron"}


def test_starts_at_day_zero_and_step_advances_one_day(serve):
    client, runner = serve(api_server.create_engine)
    state = client.get("/api/simulation").json()
    assert (state["day"], state["population"], state["isRunning"]) == (0, 5, False)

    assert client.post("/api/control/step").json()["day"] == 1
    assert client.get("/api/simulation").json()["day"] == 1
    assert runner.engine.world.current_day == 1


def test_agents_and_events_come_from_the_engine(serve):
    client, runner = serve(api_server.create_engine)
    for _ in range(10):
        client.post("/api/control/step")

    agents = {a["name"]: a for a in client.get("/api/agents").json()["agents"]}
    for agent in runner.engine.agents:
        assert agents[agent.name]["health"] == round(agent.health * 100)
        assert agents[agent.name]["memoriesCount"] == len(agent.memory.memories)

    events = client.get("/api/events?limit=3").json()["events"]
    world = runner.engine.world
    past = [e.event_id for e in world.events if e.day < world.current_day]  # not yet the coming morning's
    assert [e["id"] for e in events] == past[:-4:-1]

    phases = client.get("/api/milestones").json()["phases"]
    reached = {step["title"]: step["day"] for phase in phases for step in phase["steps"] if step["day"] is not None}
    assert reached == {title: day + 1 for title, (day, _) in runner.engine.phases.reached.items()}
    assert phases[0]["day"] == 1
    assert client.get("/api/wellbeing").json()["averageHealth"] == round(
        100 * sum(agent.health for agent in runner.engine.agents) / len(runner.engine.agents)
    )


def test_start_runs_days_until_paused(serve):
    client, runner = serve(api_server.create_engine)
    runner.day_seconds = 0.2
    client.post("/api/control/start")
    wait_for(lambda: runner.snapshot["simulation"]["day"] >= 3)

    client.post("/api/control/pause")
    time.sleep(0.3)  # let a day already in progress finish
    before = client.get("/api/simulation").json()
    time.sleep(0.4)
    assert client.get("/api/simulation").json() == before


def test_clock_plays_the_day_before_the_next_one(serve):
    client, runner = serve(api_server.create_engine)
    assert client.post("/api/control/day-length/1").json()["daySeconds"] == api_server.MIN_DAY_SECONDS
    client.post("/api/control/start")
    wait_for(lambda: runner.day_progress > 0.01)
    state = client.get("/api/simulation").json()
    assert state["day"] == 1 and 0 < state["dayProgress"] < 1

    client.post("/api/control/step")
    state = client.get("/api/simulation").json()
    assert state["day"] == 2 and state["dayProgress"] < 0.01


def test_next_day_is_computed_while_today_plays(serve):
    client, runner = serve(api_server.create_engine)
    client.post("/api/control/step")
    client.post("/api/control/start")
    wait_for(lambda: runner._next_day and runner._next_day.done())
    today = client.get("/api/day").json()
    assert (today["day"], runner.engine.world.current_day) == (1, 2)
    client.post("/api/control/step")
    assert client.get("/api/day").json()["day"] == 2


def test_failed_day_pauses_and_can_be_tried_again(serve):
    client, runner = serve(api_server.create_engine)
    run_day, runner.engine.run_day = runner.engine.run_day, lambda verbose: 1 / 0
    client.post("/api/control/start")
    wait_for(lambda: not runner.is_running)
    runner.engine.run_day = run_day
    assert client.post("/api/control/step").json()["day"] == 1


def test_day_shows_what_the_engine_played_out(serve):
    client, runner = serve(api_server.create_engine)
    before = client.get("/api/day").json()
    assert before["day"] == 0
    assert not any(before[what] for what in ("activities", "conversations", "encounters", "sky", "wrecks"))
    client.post("/api/control/step")
    day = client.get("/api/day").json()
    assert day["day"] == 1
    assert day["activities"] == runner.engine.daily_life.to_dict()["activities"]
    assert {line["speaker"] for talk in day["conversations"] for line in talk["lines"]} <= {
        agent.name for agent in runner.engine.agents
    }


def test_what_somebody_sends_comes_tomorrow(serve):
    client, runner = serve(api_server.create_engine)
    client.post("/api/control/step")
    offered = {one["id"]: one["title"] for one in client.get("/api/simulation").json()["canSend"]}
    assert client.post("/api/send/plague").status_code == 404
    assert client.post("/api/send/snow").status_code == 409, "it does not snow in spring"
    today = client.get("/api/day").json()
    assert client.post("/api/send/flood").json() == {"sent": [offered["flood"]]}
    assert client.post("/api/send/flood").status_code == 409, "it is already on its way"
    assert client.get("/api/day").json() == today, "the day people live now stays as it is"
    client.post("/api/control/step")
    state = client.get("/api/simulation").json()
    assert state["day"] == 2 and state["sent"] == []
    assert [one["kind"] for one in state["villages"][0]["ordeals"]] == ["flood"]
    assert client.get("/api/day").json()["river"] > 0.4


def test_websocket_announces_new_days(serve):
    client, _ = serve(api_server.create_engine)
    with client.websocket_connect("/ws") as socket:
        socket.send_json({"type": "ping"})
        assert socket.receive_json() == {"type": "pong"}
        client.post("/api/control/step")
        assert socket.receive_json() == {"type": "simulation_update"}


def test_extinct_world_reports_zero_and_cannot_continue(serve):
    client, runner = serve(api_server.create_engine)
    for agent in runner.engine.agents:
        agent.is_alive = False
    runner.moment = api_server.capture_moment(runner.engine)
    state = client.get("/api/simulation").json()
    assert (state["population"], state["deaths"]) == (0, 5)
    assert client.get("/api/wellbeing").json()["averageHealth"] is None
    assert client.post("/api/control/step").status_code == 409


def test_failed_start_is_an_error_not_sample_data(serve):
    def fail():
        raise RuntimeError("model missing")

    client, _ = serve(fail)
    for path in ("simulation", "agents", "events", "wellbeing", "milestones"):
        response = client.get(f"/api/{path}")
        assert response.status_code == 503
        assert "model missing" in response.json()["detail"]
    assert client.post("/api/control/step").status_code == 503


def test_unknown_action_is_rejected(serve):
    client, _ = serve(api_server.create_engine)
    assert client.post("/api/control/explode").status_code == 404


def test_a_discovery_is_shown_on_the_day_it_is_made(make_engine):
    engine = make_engine()
    while not engine.civilisation.known:
        engine.run_day(verbose=False)
    snapshot = api_server.build_snapshot(engine)
    found = snapshot["simulation"]["civilisation"]["discoveries"][-1]
    assert found["day"] == snapshot["day"]["day"] == snapshot["simulation"]["day"]
    assert found["by"] in found["news"] and found["history"] and found["title"]
    assert any(event["day"] == found["day"] and event["description"] == found["news"] for event in snapshot["events"])
    assert all(event["day"] <= found["day"] for event in snapshot["events"])
