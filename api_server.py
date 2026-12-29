"""
SimuLife API Server
Runs the simulation and serves its real state to the page.

There is no sample data here on purpose: while no simulation is loaded, every
data endpoint answers 503 and says why.
"""

import asyncio
import glob
import json
import math
import os
import random
from contextlib import asynccontextmanager, contextmanager
from typing import Any, Callable, Dict, List, NamedTuple, Optional, Tuple

import uvicorn
from fastapi import FastAPI, HTTPException, WebSocket, WebSocketDisconnect
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from simulife.engine import appearances, savegame
from simulife.engine.civilisation import DISCOVERIES
from simulife.engine.daily_life import relationship_word
from simulife.engine.dialogue_writer import AFTERMATH
from simulife.engine.ordeals import SENDINGS
from simulife.engine.simulation_loop import SimulationEngine
from simulife.engine.troubles import DAILY

AGENT_CONFIG_DIR = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "agent_configs")
MIN_DAY_SECONDS, MAX_DAY_SECONDS = 20, 900
TICK_SECONDS = 0.1
# The world being watched is kept here every day, and opened again when the server starts.
AUTOSAVE = "Autosave"
# Opening another world first puts the current one here, so that a wrong click loses nothing.
PREVIOUS = "Previous world"


def create_engine() -> SimulationEngine:
    """Build an engine with every configured agent, or fail with a clear reason."""
    configs = sorted(glob.glob(os.path.join(AGENT_CONFIG_DIR, "*.json")))
    if not configs:
        raise RuntimeError(f"No agent configurations found in {AGENT_CONFIG_DIR}")

    engine = SimulationEngine(configs)
    if engine.load_errors:
        raise RuntimeError(f"Could not load agents. First error: {engine.load_errors[0]}")
    return engine


class Moment(NamedTuple):
    """A day as it is shown, and the complete world it came from, ready to be saved."""

    snapshot: Dict[str, Any]
    saved: bytes
    about: Dict[str, Any]


class SimulationRunner:
    """
    Owns the engine and the world clock.

    The engine works out a whole day at once; the clock then plays that day back
    over `day_seconds`, and everyone watching sees the same moment of it. Days
    are computed in a worker thread so the server stays responsive. While one
    day plays, the next is already computed, since a language model may need a
    while to write it. Requests read `snapshot`, which is only replaced when a
    new day begins. The engine is therefore often a day ahead, so `moment` keeps
    the world as it was on the day people are watching, and that is what is saved.
    """

    def __init__(self, engine_factory: Callable[[], SimulationEngine] = create_engine):
        self.engine_factory = engine_factory
        self.engine: Optional[SimulationEngine] = None
        self.moment: Optional[Moment] = None
        self.problem = "The simulation is still loading"
        self.is_running = False
        self.day_seconds = 300.0
        self.day_progress = 0.0  # 0 at dawn, 1 at the next dawn
        self.clients: List[WebSocket] = []
        self.save_problem: Optional[str] = None
        self._day_lock = asyncio.Lock()
        self._next_day: Optional[asyncio.Task] = None

    async def load(self) -> None:
        try:
            self.engine, self.moment, self.day_progress = await asyncio.to_thread(self._open_last_world)
            print("✅ Simulation loaded")
        except Exception as e:
            self.problem = f"The simulation failed to start. {e}"
            print(f"❌ {self.problem}")

    @property
    def snapshot(self) -> Optional[Dict[str, Any]]:
        return self.moment.snapshot if self.moment else None

    def _open_last_world(self) -> Tuple[SimulationEngine, Moment, float]:
        engine = self.engine_factory()
        if savegame.exists(engine.save_dir, AUTOSAVE):
            try:
                savegame.restore(engine, savegame.read(engine.save_dir, AUTOSAVE))
                return engine, capture_moment(engine), saved_progress(engine.save_dir, AUTOSAVE)
            except savegame.SaveError as e:
                kept = savegame.set_aside(engine.save_dir, AUTOSAVE)
                print(f"⚠️  Could not continue the last world, so a new one begins. {e}. It is kept as “{kept}”.")
        return engine, capture_moment(engine), 0.0

    def require_snapshot(self) -> Dict[str, Any]:
        if self.snapshot is None:
            raise HTTPException(status_code=503, detail=self.problem)
        return self.snapshot

    def prepare_next_day(self) -> asyncio.Task:
        if self._next_day is None:
            self._next_day = asyncio.create_task(asyncio.to_thread(self._compute_day))
        return self._next_day

    def _compute_day(self) -> Moment:
        self.engine.run_day(False)
        return capture_moment(self.engine)

    async def advance_day(self) -> None:
        async with self._day_lock:
            try:
                # Shielded, so that a visitor who leaves does not cancel the day for everyone.
                self.moment = await asyncio.shield(self.prepare_next_day())
            finally:
                if self._next_day.done():
                    self._next_day = None
            self.day_progress = 0.0
            try:
                await self._write(AUTOSAVE)
                self.save_problem = None
            except OSError as e:
                self.save_problem = f"The world could not be saved automatically: {e.strerror or e}."
                print(f"⚠️  {self.save_problem}")
        if self.snapshot["simulation"]["population"] == 0:
            self.is_running = False
        await self.notify()

    async def send(self, wish: str) -> None:
        """Somebody watching wants something to happen tomorrow. A tomorrow that is already worked out is lived anew."""
        async with self._day_lock:
            if self._next_day is not None:
                await asyncio.wait([self._next_day])
            allowed = {one["id"] for one in self.snapshot["simulation"]["canSend"]}
            if wish not in allowed or wish in self.engine.hardships.sent:
                raise HTTPException(status_code=409, detail="That cannot happen right now")

            def prepare() -> Moment:
                savegame.restore(self.engine, self.moment.saved)
                self.engine.hardships.sent.append(wish)
                return capture_moment(self.engine)

            self.moment = await asyncio.to_thread(prepare)
            self._next_day = None
            await self._write(AUTOSAVE)
        await self.notify()

    async def _write(self, name: str) -> Dict[str, Any]:
        about = {**self.moment.about, "dayProgress": self.day_progress}
        return await asyncio.to_thread(savegame.write, self.engine.save_dir, name, self.moment.saved, about)

    async def save(self, name: str) -> Dict[str, Any]:
        async with self._day_lock:
            return await self._write(name)

    async def open_world(self, name: Optional[str]) -> None:
        """Switch to a saved world, or to a new one if no name is given. Playing stops, so nobody misses anything."""
        async with self._day_lock:
            if self._next_day is not None:
                # The luck of a world is shared by everything in the program, so let tomorrow finish first.
                await asyncio.wait([self._next_day])

            def prepare() -> Tuple[SimulationEngine, Moment, float]:
                saved = savegame.read(self.engine.save_dir, name) if name else None
                engine = self.engine_factory()
                if saved:
                    savegame.restore(engine, saved)
                return engine, capture_moment(engine), saved_progress(engine.save_dir, name) if name else 0.0

            luck = random.getstate()
            try:
                opened = await asyncio.to_thread(prepare)
                if self.snapshot["simulation"]["day"] > 0:
                    await self._write(PREVIOUS)
            except BaseException:
                random.setstate(luck)
                raise
            self.engine, self.moment, self.day_progress = opened
            self.is_running = False
            self._next_day = None
            await self._write(AUTOSAVE)
        await self.notify()

    async def run_forever(self) -> None:
        while True:
            await asyncio.sleep(TICK_SECONDS)
            if not self.is_running:
                continue
            self.day_progress = min(1.0, self.day_progress + TICK_SECONDS / self.day_seconds)
            nothing_lived_yet = self.snapshot["simulation"]["day"] == 0
            if self.day_progress < 1.0 and not nothing_lived_yet:
                self.prepare_next_day()
                continue
            try:
                await self.advance_day()
            except Exception as e:
                self.is_running = False
                print(f"❌ Simulation paused after an error: {e}")
                await self.notify()

    async def notify(self) -> None:
        """Tell every open page that there is new data to fetch."""
        for client in list(self.clients):
            try:
                await client.send_json({"type": "simulation_update"})
            except Exception:
                if client in self.clients:
                    self.clients.remove(client)


def capture_moment(engine: SimulationEngine) -> Moment:
    return Moment(build_snapshot(engine), savegame.capture(engine), engine.describe_save())


def saved_progress(save_dir: str, name: str) -> float:
    """How much of the day had been watched when this was saved."""
    progress = (savegame.about(save_dir, name) or {}).get("dayProgress", 0.0)
    return min(1.0, max(0.0, progress)) if isinstance(progress, (int, float)) else 0.0


def build_snapshot(engine: SimulationEngine) -> Dict[str, Any]:
    """Collect everything the page shows, straight from the engine."""
    living = [agent for agent in engine.agents if agent.is_alive]
    return {
        "simulation": describe_simulation(engine, living),
        "agents": [describe_agent(engine, agent) for agent in living],
        "day": describe_day(engine, living),
        # The next morning's events are already decided, but nobody has seen them yet.
        "events": [
            describe_event(event)
            for event in reversed(engine.world.events)
            if event.day < engine.world.current_day and AFTERMATH not in event.description
        ],
        "wellbeing": describe_wellbeing(engine, living),
    }


def describe_simulation(engine: SimulationEngine, living: List[Any]) -> Dict[str, Any]:
    world = engine.world
    groups = engine.group_dynamics_system.groups.values()
    return {
        "day": world.current_day,
        "season": world.season,
        # The world has already moved on to the next morning. People still live the day before.
        "weather": engine.hardships.weather if engine.hardships.sky else world.weather,
        "canSend": engine.hardships.can_come(world.season),
        "sent": [SENDINGS[wish][0] for wish in engine.hardships.sent],
        "population": len(living),
        "births": engine.stats["agent_births"],
        "deaths": len(engine.agents) - len(living),
        "phase": engine.phases.current.title,
        "phases": describe_phases(engine),
        "totalEvents": len(world.events),
        "worldStats": {
            "groups": len([g for g in groups if g.get("status") != "disbanded"]),
            "activeConflicts": len(engine.conflict_system.active_conflicts),
            "technologies": len(engine.civilisation.known),
            "culturalArtifacts": len(engine.cultural_artifact_system.artifacts),
        },
        "systemErrors": dict(engine.system_errors),
        "civilisation": describe_civilisation(engine.civilisation),
        "villages": describe_villages(engine),
        "plans": [
            {
                "by": one.by,
                "wish": one.wish,
                "why": one.why,
                "along": one.along,
                "leaving": one.ready_since is not None,
            }
            for one in engine.undertakings.open
        ],
        "solutions": [
            {**trick, "day": shown_day(trick["day"]), "question": DAILY[trick["id"]].question, "village": village.id}
            for village in engine.settlements.villages
            for trick in village.civilisation.tricks
            if trick["day"] >= village.founded  # what they brought along is told where it was found out
        ],
        "unsolved": [describe_struggle(one) for one in engine.struggles.unsolved(engine)],
        "beliefs": [
            {"question": belief.question, "answer": belief.answer, "by": belief.by, "heldBy": belief.held_by}
            for belief in engine.struggles.beliefs
            if belief.held_by
        ],
        "memorableDays": [
            {"day": shown_day(entry.day), "village": entry.village, "news": entry.news}
            for entry in engine.memorable_days.days
        ],
        "dialogue": {
            "model": engine.daily_life.model,
            "problem": engine.daily_life.model_problem,
            "planProblem": engine.daily_life.plan_problem,
        },
        "works": [
            {
                "day": shown_day(work.day),
                "kind": work.kind,
                "subject": work.subject,
                "creator": work.creator,
                "lost": work.lost,
            }
            for work in engine.cultural_artifact_system.artifacts.values()
        ],
    }


def shown_day(day: int) -> int:
    """The engine counts from day 0, but people watch their first day as day 1."""
    return day + 1


def describe_villages(engine: SimulationEngine) -> List[Dict[str, Any]]:
    """Every place where people live or have lived, the first one first."""
    villages = []
    for village in engine.settlements.villages:
        people = engine.settlements.residents(engine.agents, village.id)
        others = [other for other in engine.settlements.lived_in if other is not village and village.left is None]
        villages.append(
            {
                "id": village.id,
                "name": village.name,
                "founder": village.founder,
                "why": village.why or None,
                "founded": shown_day(village.founded),
                "population": len(people),
                "abandoned": village.left is not None or not people,
                "civilisation": describe_civilisation(village.civilisation),
                "institutions": [
                    {"kind": one.kind, "title": one.title, "members": one.members, "since": shown_day(one.since)}
                    for one in engine.institutions.active(village.id)
                ],
                "stones": sum(
                    event.event_type == "death" and event.village in (village.id, None)
                    for event in engine.world.events
                    if event.day < engine.world.current_day
                ),
                "neighbours": [describe_bond(engine, village.id, other) for other in others],
                **engine.wild_animals.describe_village(village.id, shown_day),
                **engine.hardships.describe_village(village.id, shown_day),
            }
        )
    return villages


def describe_bond(engine: SimulationEngine, village: int, other: Any) -> Dict[str, Any]:
    bond = engine.neighbours.bond(village, other.id)
    return {
        "name": other.name,
        "visits": bond.visits,
        "trades": bond.trades,
        "promised": bond.agreed is not None,
        "dispute": bond.dispute,
    }


def describe_civilisation(civilisation: Any) -> Dict[str, Any]:
    """What people have found out so far, with when it happened in real history."""
    return {
        "age": civilisation.age,
        "homes": int(civilisation.homes),
        "discoveries": [
            {
                **found,
                "day": shown_day(found["day"]),
                "title": DISCOVERIES[found["id"]].title,
                "news": (
                    f"{found['by']} from {found['from']} showed them how it is done"
                    if found.get("from")
                    else DISCOVERIES[found["id"]].news.format(name=found["by"])
                ),
                "history": DISCOVERIES[found["id"]].history,
            }
            for found in civilisation.known
        ],
    }


def describe_day(engine: SimulationEngine, living: List[Any]) -> Dict[str, Any]:
    """The last computed day, without anyone who did not live to see the next."""
    names = {agent.name for agent in living}
    life = engine.daily_life.to_dict()
    return {
        "day": engine.world.current_day,
        "activities": [activity for activity in life["activities"] if activity["agent"] in names],
        "conversations": life["conversations"],
        "encounters": engine.wild_animals.to_dict(names),
        **engine.hardships.describe_day(engine.world.current_day - 1),
    }


def describe_agent(engine: SimulationEngine, agent: Any) -> Dict[str, Any]:
    purpose = engine.purposes.found.get(agent.name)
    plan = engine.daily_life.plans.get(agent.name)
    here = {other.name for other in engine.agents}  # everyone who ever lived in the valley
    return {
        "id": agent.id,
        "name": agent.name,
        "age": agent.age,
        "gender": agent.gender,
        "location": agent.location,
        "village": agent.village,
        "guestOf": agent.guest_of,
        "groups": sorted(set(getattr(agent, "group_memberships", []))),
        "look": appearances.describe(engine, agent),
        "health": round(agent.health * 100),
        "energy": round(agent.energy * 100),
        "lifeSatisfaction": round(agent.life_satisfaction * 100),
        "emotion": agent.emotion,
        "emotionIntensity": round(agent.emotion_intensity * 100),
        "currentGoal": agent.current_goal or None,
        "thought": (plan.thought if plan else "") or engine.struggles.thoughts.get(agent.name) or None,
        "struggles": [describe_struggle(one) for one in engine.struggles.of(agent.name)],
        "pastStruggles": [
            describe_struggle(one) for one in engine.struggles.past if one.by == agent.name and one.attempts
        ][-6:],
        "believes": [belief.answer for belief in engine.struggles.believed_by(agent.name)],
        "childWish": engine.households.describe_wish(agent, engine) or None,
        "hut": engine.households.hut_of(agent, engine._living()),
        "calling": engine.specialization_system.title(agent.name) or None,
        "illness": engine.hardships.describe_person(agent.name),
        "quarrels": [
            {"with": next(name for name in quarrel.people if name != agent.name), "over": quarrel.reason}
            for quarrel in engine.conflict_system.active_conflicts.values()
            if agent.name in quarrel.people
        ],
        "changes": [
            {"day": shown_day(change["day"]), "became": change["became"], "because": change["because"]}
            for change in engine.character_system.changes_of(agent.name)
        ],
        "goals": agent.goals,
        "traits": agent.traits,
        "personality": {name: round(score * 100) for name, score in agent.personality_scores.items()},
        "relationships": {name: relationship_word(value) for name, value in agent.relationships.items()},
        "partner": agent.romantic_partner,
        "parents": [name for name in agent.family.get("parents", []) if name in here],
        "children": [name for name in agent.family.get("children", []) if name in here],
        "skills": {name: round(level * 100) for name, level in agent.skills.items() if isinstance(level, (int, float))},
        "lifePurpose": (
            {"text": engine.purposes.text(agent.name), "since": shown_day(purpose.since), "because": purpose.because}
            if purpose
            else None
        ),
        "keepsUp": [one.title for one in engine.institutions.active() if agent.name in one.members],
        "memoriesCount": len(agent.memory.memories),
        "recentMemories": [memory.content for memory in reversed(agent.memory.memories[-10:])],
    }


def describe_struggle(one: Any) -> Dict[str, Any]:
    """What someone racks or racked their brains over, with everything they tried."""
    return {
        "kind": one.kind,
        "question": one.question,
        "because": one.because,
        "by": one.by,
        "village": one.village,
        "since": shown_day(one.since),
        "attempts": [
            {"day": shown_day(attempt.day), "way": attempt.way, "came": attempt.came, "well": attempt.well}
            for attempt in one.attempts
        ],
        "helper": one.helper,
        "after": one.after,
        "sworn": one.sworn,
        "ended": None if one.ended is None else shown_day(one.ended),
        "solved": one.solved,
        "gaveUp": one.gave_up,
        "answer": one.answer or None,
    }


def describe_event(event: Any) -> Dict[str, Any]:
    return {
        "id": event.event_id,
        "day": shown_day(event.day),
        "type": event.event_type,
        "description": event.description,
        "agents": event.participants,
        "location": event.location,
    }


def describe_wellbeing(engine: SimulationEngine, living: List[Any]) -> Dict[str, Any]:
    purposes = engine.purposes.found
    return {
        "couples": len(engine.love_romance_system.active_relationships),
        "pregnancies": len(engine.family_manager.get_all_pregnancies()),
        "averageHealth": round(100 * sum(a.health for a in living) / len(living)) if living else None,
        "agentsWithPurpose": len([a for a in living if a.name in purposes]),
    }


def describe_phases(engine: SimulationEngine) -> List[Dict[str, Any]]:
    """Every phase of a village with its steps, and the day each was reached if it was."""
    phases = engine.phases.describe()
    for entry in [*phases, *(step for phase in phases for step in phase["steps"])]:
        entry["day"] = None if entry["day"] is None else shown_day(entry["day"])
    return phases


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
    return {
        **runner.require_snapshot()["simulation"],
        "isRunning": runner.is_running,
        "daySeconds": runner.day_seconds,
        "dayProgress": runner.day_progress,
        "saveProblem": runner.save_problem,
    }


@app.get("/api/day")
async def get_day():
    """What everyone does and says during the current day, with hours from 6 (dawn) to 22 (night)."""
    return runner.require_snapshot()["day"]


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
    return {"phases": runner.require_snapshot()["simulation"]["phases"]}


@app.post("/api/control/{action}")
async def control_simulation(action: str):
    """Start or pause the clock, or skip ahead to the next day."""
    if action not in ("start", "pause", "step"):
        raise HTTPException(status_code=404, detail=f"Unknown action: {action}")

    if runner.require_snapshot()["simulation"]["population"] == 0 and action != "pause":
        raise HTTPException(status_code=409, detail="Everyone has died, so the simulation cannot continue")

    if action == "step":
        await runner.advance_day()
    else:
        runner.is_running = action == "start"
        await runner.notify()
    return {"isRunning": runner.is_running, "day": runner.snapshot["simulation"]["day"]}


@app.post("/api/control/day-length/{seconds}")
async def set_day_length(seconds: float):
    """Set how many real seconds one day takes to watch."""
    if not math.isfinite(seconds):
        raise HTTPException(status_code=422, detail="The day length must be a number")
    runner.day_seconds = max(MIN_DAY_SECONDS, min(MAX_DAY_SECONDS, seconds))
    await runner.notify()
    return {"daySeconds": runner.day_seconds}


@app.post("/api/send/{wish}")
async def send_trouble(wish: str):
    """Let weather or trouble come over people tomorrow. What they make of it is up to them."""
    if wish not in SENDINGS:
        raise HTTPException(status_code=404, detail=f"Unknown: {wish}")
    runner.require_snapshot()
    await runner.send(wish)
    return {"sent": runner.snapshot["simulation"]["sent"]}


class SaveRequest(BaseModel):
    name: str


@contextmanager
def explain_save_errors():
    try:
        yield
    except savegame.SaveError as e:
        raise HTTPException(status_code=400, detail=str(e)) from e
    except OSError as e:
        raise HTTPException(status_code=500, detail=f"The disk refused: {e.strerror or e}") from e


@app.get("/api/saves")
async def get_saves():
    """Every saved world, the latest first."""
    runner.require_snapshot()
    return {"saves": await asyncio.to_thread(savegame.list_saves, runner.engine.save_dir)}


@app.post("/api/saves")
async def save_world(request: SaveRequest):
    """Save the world as it is right now. A save with the same name is replaced."""
    runner.require_snapshot()
    name = request.name.strip()
    if name.casefold() in (AUTOSAVE.casefold(), PREVIOUS.casefold()):
        raise HTTPException(status_code=400, detail=f"“{name}” is kept up to date by SimuLife. Choose another name")
    with explain_save_errors():
        return await runner.save(name)


@app.post("/api/worlds/open")
async def open_saved_world(request: SaveRequest):
    """Continue a saved world. The current one is kept as the previous world."""
    runner.require_snapshot()
    with explain_save_errors():
        await runner.open_world(request.name)
    return {"day": runner.snapshot["simulation"]["day"]}


@app.post("/api/worlds/new")
async def begin_new_world():
    """Begin again with the first people. The current world is kept as the previous world."""
    runner.require_snapshot()
    with explain_save_errors():
        await runner.open_world(None)
    return {"day": runner.snapshot["simulation"]["day"]}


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
