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
    assert [e["id"] for e in events] == [e.event_id for e in reversed(runner.engine.world.events[-3:])]

    milestones = client.get("/api/milestones").json()["milestones"]
    reached = {m.name for m in runner.engine.phase_detector.milestone_tracker.completed_milestones}
    assert reached and {m["id"] for m in milestones if m["achievedDay"] is not None} == reached
    assert client.get("/api/wellbeing").json()["averageHealth"] < 100


def test_start_runs_days_until_paused(serve):
    client, runner = serve(api_server.create_engine)
    assert client.post("/api/control/speed/10").json()["speed"] == 10
    client.post("/api/control/start")
    wait_for(lambda: runner.snapshot["simulation"]["day"] >= 3)
    assert client.post("/api/control/step").status_code == 409

    client.post("/api/control/pause")
    time.sleep(0.3)  # let a day already in progress finish
    day = client.get("/api/simulation").json()["day"]
    time.sleep(0.4)
    assert client.get("/api/simulation").json()["day"] == day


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
    runner.snapshot = api_server.build_snapshot(runner.engine)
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
