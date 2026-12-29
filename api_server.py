"""
SimuLife API Server
Runs the simulation and serves its real state to the dashboard.

There is no sample data here on purpose: while no simulation is loaded, every
data endpoint answers 503 and says why.
"""

import asyncio
import glob
import json
import math
import os
from contextlib import asynccontextmanager
from typing import Any, Callable, Dict, List, Optional

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware

from simulife.engine.simulation_loop import SimulationEngine

AGENT_CONFIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "agent_configs")
MIN_SPEED, MAX_SPEED = 0.1, 10.0

# Where each location sits on the dashboard's 0-100 map.
LOCATION_POSITIONS = {
    "village_center": (50, 50),
    "forest": (25, 30),
    "river": (75, 35),
    "mountains": (30, 78),
    "fields": (75, 75),
}


def create_engine() -> SimulationEngine:
    """Build an engine with every configured agent, or fail with a clear reason."""
    configs = sorted(glob.glob(os.path.join(AGENT_CONFIG_DIR, "*.json")))
    if not configs:
        raise RuntimeError(f"No agent configurations found in {AGENT_CONFIG_DIR}")

    engine = SimulationEngine(configs)
    if engine.load_errors:
        raise RuntimeError(f"Could not load agents. First error: {engine.load_errors[0]}")
    return engine


class SimulationRunner:
    """
    Owns the engine and advances it one day at a time.

    Days run in a worker thread so the server stays responsive. Requests read
    `snapshot`, which is replaced after each finished day, so they never see a
    half-processed one.
    """

    def __init__(self, engine_factory: Callable[[], SimulationEngine] = create_engine):
        self.engine_factory = engine_factory
        self.engine: Optional[SimulationEngine] = None
        self.snapshot: Optional[Dict[str, Any]] = None
        self.problem = "The simulation is still loading"
        self.is_running = False
        self.speed = 1.0  # days per second
        self.clients: List[WebSocket] = []
        self._day_lock = asyncio.Lock()

    async def load(self) -> None:
        try:
            self.engine = await asyncio.to_thread(self.engine_factory)
            self.snapshot = build_snapshot(self.engine)
            print("✅ Simulation loaded")
        except Exception as e:
            self.problem = f"The simulation failed to start. {e}"
            print(f"❌ {self.problem}")

    def require_snapshot(self) -> Dict[str, Any]:
        if self.snapshot is None:
            raise HTTPException(status_code=503, detail=self.problem)
        return self.snapshot

    async def advance_day(self) -> None:
        async with self._day_lock:
            await asyncio.to_thread(self.engine.run_day, False)
            self.snapshot = build_snapshot(self.engine)
        if self.snapshot["simulation"]["population"] == 0:
            self.is_running = False
        await self.notify()

    async def run_forever(self) -> None:
        while True:
            if not self.is_running:
                await asyncio.sleep(0.1)
                continue
            try:
                await self.advance_day()
            except Exception as e:
                self.is_running = False
                print(f"❌ Simulation paused after an error: {e}")
                await self.notify()
            await asyncio.sleep(1.0 / self.speed)

    async def notify(self) -> None:
        """Tell every connected dashboard that there is new data to fetch."""
        for client in list(self.clients):
            try:
                await client.send_json({"type": "simulation_update"})
            except Exception:
                if client in self.clients:
                    self.clients.remove(client)


def build_snapshot(engine: SimulationEngine) -> Dict[str, Any]:
    """Collect everything the dashboard shows, straight from the engine."""
    living = [agent for agent in engine.agents if agent.is_alive]
    return {
        "simulation": describe_simulation(engine, living),
        "agents": [describe_agent(engine, agent, place) for agent, place in place_agents(living)],
        "events": [describe_event(event) for event in reversed(engine.world.events)],
        "wellbeing": describe_wellbeing(engine, living),
        "milestones": describe_milestones(engine),
    }


def describe_simulation(engine: SimulationEngine, living: List[Any]) -> Dict[str, Any]:
    world = engine.world
    progress = engine.phase_detector.get_milestone_progress()
    groups = engine.group_dynamics_system.groups.values()
    return {
        "day": world.current_day,
        "season": world.season,
        "weather": world.weather,
        "population": len(living),
        "births": engine.stats["agent_births"],
        "deaths": len(engine.agents) - len(living),
        "phase": engine.phase_detector.current_phase,
        "nextPhase": progress.get("target_phase"),
        "phaseProgress": round(progress.get("progress_percentage", 100)),
        "nextMilestones": sorted(readable(name) for name in progress.get("remaining_milestones", [])),
        "totalEvents": len(world.events),
        "worldStats": {
            "groups": len([g for g in groups if g.get("status") != "disbanded"]),
            "activeConflicts": len(engine.conflict_system.active_conflicts),
            "technologies": engine.technology_system.get_technology_summary()["discovered_technologies"],
            "culturalArtifacts": len(engine.cultural_artifact_system.artifacts),
        },
        "locations": [
            {"id": name, "name": readable(name), "x": x, "y": y} for name, (x, y) in LOCATION_POSITIONS.items()
        ],
        "systemErrors": dict(engine.system_errors),
    }


def place_agents(agents: List[Any]) -> List[Any]:
    """Pair each agent with a map position, spreading out those who share a location."""
    placed = []
    by_location: Dict[str, List[Any]] = {}
    for agent in agents:
        by_location.setdefault(agent.location, []).append(agent)
    for location, group in by_location.items():
        center_x, center_y = LOCATION_POSITIONS.get(location, (50, 50))
        for i, agent in enumerate(group):
            angle = 2 * math.pi * i / len(group)
            radius = 5 if len(group) > 1 else 0
            position = {"x": center_x + radius * math.cos(angle), "y": center_y + radius * math.sin(angle)}
            placed.append((agent, position))
    return placed


def describe_agent(engine: SimulationEngine, agent: Any, position: Dict[str, float]) -> Dict[str, Any]:
    purpose = engine.life_purpose_system.agent_purposes.get(agent.name)
    return {
        "id": agent.id,
        "name": agent.name,
        "age": agent.age,
        "gender": agent.gender,
        "location": agent.location,
        "position": position,
        "groups": sorted(set(getattr(agent, "group_memberships", []))),
        "health": round(agent.health * 100),
        "energy": round(agent.energy * 100),
        "lifeSatisfaction": round(agent.life_satisfaction * 100),
        "emotion": agent.emotion,
        "emotionIntensity": round(agent.emotion_intensity * 100),
        "currentGoal": agent.current_goal or None,
        "goals": agent.goals,
        "traits": agent.traits,
        "personality": {name: round(score * 100) for name, score in agent.personality_scores.items()},
        "relationships": {name: relationship_label(value) for name, value in agent.relationships.items()},
        "partner": agent.romantic_partner,
        "skills": {name: round(level * 100) for name, level in agent.skills.items() if isinstance(level, (int, float))},
        "lifePurpose": purpose.description if purpose else None,
        "memoriesCount": len(agent.memory.memories),
        "recentMemories": [memory.content for memory in reversed(agent.memory.memories[-10:])],
    }


def relationship_label(value: Any) -> str:
    """Relationships are plain strings, except after a conflict, when they become dicts."""
    return str(value.get("type", "unknown")) if isinstance(value, dict) else str(value)


def describe_event(event: Any) -> Dict[str, Any]:
    return {
        "id": event.event_id,
        "day": event.day,
        "type": event.event_type,
        "description": event.description,
        "agents": event.participants,
        "location": event.location,
    }


def describe_wellbeing(engine: SimulationEngine, living: List[Any]) -> Dict[str, Any]:
    purposes = engine.life_purpose_system.agent_purposes
    return {
        "couples": len(engine.love_romance_system.active_relationships),
        "pregnancies": len(engine.family_manager.get_all_pregnancies()),
        "averageHealth": round(100 * sum(a.health for a in living) / len(living)) if living else None,
        "agentsWithPurpose": len([a for a in living if a.name in purposes]),
    }


def describe_milestones(engine: SimulationEngine) -> List[Dict[str, Any]]:
    """Every milestone the engine can detect, with the day it was reached if it was."""
    tracker = engine.phase_detector.milestone_tracker
    reached = {milestone.name: milestone for milestone in tracker.completed_milestones}
    return [
        {
            "id": name,
            "title": readable(name),
            "phase": tracker._get_milestone_phase(name),
            "description": reached[name].description if name in reached else None,
            "achievedDay": reached[name].achieved_at if name in reached else None,
        }
        for name in tracker.milestone_detectors
    ]


def readable(name: str) -> str:
    return name.replace("_", " ").capitalize()


runner = SimulationRunner()


@asynccontextmanager
async def lifespan(_: FastAPI):
    tasks = [asyncio.create_task(runner.load()), asyncio.create_task(runner.run_forever())]
    yield
    for task in tasks:
        task.cancel()


app = FastAPI(
    title="SimuLife API", description="Live data from a running simulation", version="1.0.0", lifespan=lifespan
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=os.getenv("SIMULIFE_CORS_ORIGINS", "http://localhost:5173,http://127.0.0.1:5173").split(","),
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/")
async def root():
    return {
        "message": "SimuLife API Server",
        "loaded": runner.snapshot is not None,
        "problem": None if runner.snapshot else runner.problem,
        "docs": "/docs",
    }


@app.get("/api/simulation")
async def get_simulation_state():
    return {**runner.require_snapshot()["simulation"], "isRunning": runner.is_running, "speed": runner.speed}


@app.get("/api/agents")
async def get_agents():
    return {"agents": runner.require_snapshot()["agents"]}


@app.get("/api/events")
async def get_recent_events(limit: int = 20):
    """The most recent events, newest first."""
    return {"events": runner.require_snapshot()["events"][: max(0, limit)]}


@app.get("/api/wellbeing")
async def get_wellbeing():
    return runner.require_snapshot()["wellbeing"]


@app.get("/api/milestones")
async def get_milestones():
    return {"milestones": runner.require_snapshot()["milestones"]}


@app.post("/api/control/{action}")
async def control_simulation(action: str):
    """Start, pause, or step the simulation by one day."""
    if action not in ("start", "pause", "step"):
        raise HTTPException(status_code=404, detail=f"Unknown action: {action}")

    if runner.require_snapshot()["simulation"]["population"] == 0 and action != "pause":
        raise HTTPException(status_code=409, detail="Everyone has died, so the simulation cannot continue")

    if action == "step":
        if runner.is_running:
            raise HTTPException(status_code=409, detail="Pause the simulation before stepping")
        await runner.advance_day()
    else:
        runner.is_running = action == "start"
        await runner.notify()
    return {"isRunning": runner.is_running, "day": runner.snapshot["simulation"]["day"]}


@app.post("/api/control/speed/{speed}")
async def set_simulation_speed(speed: float):
    """Set how many days to simulate per second (the engine may be slower)."""
    if not math.isfinite(speed):
        raise HTTPException(status_code=422, detail="Speed must be a number")
    runner.speed = max(MIN_SPEED, min(MAX_SPEED, speed))
    await runner.notify()
    return {"speed": runner.speed}


@app.websocket("/ws")
async def websocket_endpoint(websocket: WebSocket):
    """Pushes a "simulation_update" message whenever there is new data to fetch."""
    await websocket.accept()
    runner.clients.append(websocket)
    try:
        while True:
            try:
                message = json.loads(await websocket.receive_text())
            except json.JSONDecodeError:
                await websocket.send_json({"type": "error", "message": "Invalid JSON"})
                continue
            if isinstance(message, dict) and message.get("type") == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        pass
    finally:
        if websocket in runner.clients:
            runner.clients.remove(websocket)


if __name__ == "__main__":
    # Anyone who can reach the server can control it, so stay on this machine by default.
    uvicorn.run(app, host=os.getenv("SIMULIFE_HOST", "127.0.0.1"), port=int(os.getenv("SIMULIFE_PORT", "8000")))
