"""
How far the village has come, from a band of travellers to a people with neighbours.

Every step is something that really happened, read from the village's own history with the
day it happened. A phase begins when all its steps are done. What was reached stays
reached, also when people die or leave a hut empty later.
"""

from dataclasses import dataclass
from typing import Any, Callable, Dict, List, Optional, Tuple

from ..agents.lifespan import DAYS_PER_YEAR

A_PEOPLE = 12

Found = Optional[Tuple[int, str]]  # the day, and what happened


@dataclass
class Past:
    """What the steps are read from."""

    world: Any
    agents: List[Any]
    civilisation: Any

    def first(self, event_type: str) -> Found:
        return next(((e.day, e.description) for e in self.world.events if e.event_type == event_type), None)

    def discovery(self, name: Optional[str] = None) -> Found:
        known = [found for found in self.civilisation.known if name in (None, found["id"])]
        return (known[0]["day"], f"{known[0]['by']} made the discovery") if known else None

    def crowd(self, size: int) -> Found:
        """When this many people first lived here."""
        came = {"arrival": 1, "birth": 1, "death": -1}
        changes = [(e.day, came[e.event_type]) for e in self.world.events if e.event_type in came]
        count = len(self.agents) - sum(change > 0 for _, change in changes)
        if count >= size:
            return 0, f"{count} people came here together"
        for day, change in changes:
            count += change
            if count >= size:
                return day, f"{count} people lived here"
        return None

    def first_year(self) -> Found:
        """When a child born here first turned one."""
        today = self.world.current_day
        born_here = {e.participants[0] for e in self.world.events if e.event_type == "birth"}
        grown = [
            (agent.birth_day + DAYS_PER_YEAR, f"{agent.name} turned one")
            for agent in self.agents
            if agent.name in born_here and agent.is_alive and agent.birth_day + DAYS_PER_YEAR <= today
        ]
        return min(grown, default=None)


@dataclass(frozen=True)
class Step:
    title: str
    find: Callable[[Past], Found]
    waits_for: str = ""  # why it has not happened, if that is not plain to see


@dataclass(frozen=True)
class Phase:
    title: str
    news: str
    steps: Tuple[Step, ...] = ()


PHASES = (
    Phase("A band of travellers", ""),
    Phase(
        "Makers",
        "They are no longer just a band of travellers, they are makers",
        (
            Step("Find out something new", lambda past: past.discovery()),
            Step("Somebody becomes known for their work", lambda past: past.first("calling")),
        ),
    ),
    Phase(
        "Couples",
        "People here have begun to bind their lives together",
        (
            Step("End a quarrel in peace", lambda past: past.first("peace")),
            Step("Celebrate a wedding", lambda past: past.first("marriage_ceremony")),
        ),
    ),
    Phase(
        "Families",
        "The camp has become a home for families",
        (
            Step("Build the first hut", lambda past: past.discovery("huts")),
            Step("Welcome the first child born here", lambda past: past.first("birth")),
        ),
    ),
    Phase(
        "One people",
        "They have become one people, with a land and laws of their own",
        (
            Step("Live from their own fields", lambda past: past.discovery("farming")),
            Step("Agree on laws", lambda past: past.discovery("laws")),
            Step("Be a dozen people", lambda past: past.crowd(A_PEOPLE)),
            Step("See a child born here turn one", lambda past: past.first_year()),
        ),
    ),
    Phase(
        "Neighbours",
        "They are no longer alone in this land",
        (
            Step(
                "Some leave to start a village of their own",
                lambda past: past.first("founding"),
                "Nobody has wanted to leave yet, or too few would come along",
            ),
            Step("Visit each other", lambda past: past.first("first_visit"), "There is nobody to visit yet"),
        ),
    ),
)


class Phases:
    def __init__(self) -> None:
        self.reached: Dict[str, List[Any]] = {}  # title of the step -> [day, what happened]
        self.began: List[int] = [0]  # the day each phase so far began

    @property
    def current(self) -> Phase:
        return PHASES[len(self.began) - 1]

    @property
    def next(self) -> Optional[Phase]:
        return PHASES[len(self.began)] if len(self.began) < len(PHASES) else None

    def look_back(self, world: Any, agents: List[Any], civilisation: Any) -> List[Phase]:
        """Returns the phases that begin today. In a world from an older save, earlier ones are filled in quietly."""
        past = Past(world, agents, civilisation)
        for phase in PHASES:
            for step in phase.steps:
                if step.title not in self.reached:
                    found = step.find(past)
                    if found:
                        self.reached[step.title] = list(found)
        begun = []
        while self.next and all(step.title in self.reached for step in self.next.steps):
            self.began.append(max(self.began[-1], *(self.reached[step.title][0] for step in self.next.steps)))
            if self.began[-1] == world.current_day:
                begun.append(self.current)
        return begun

    def describe(self) -> List[Dict[str, Any]]:
        """Every phase and step, with its day if it was reached."""
        return [
            {
                "title": phase.title,
                "day": self.began[number] if number < len(self.began) else None,
                "steps": [
                    {
                        "title": step.title,
                        "day": self.reached.get(step.title, [None])[0],
                        "news": self.reached.get(step.title, [None, None])[1],
                        "waitsFor": step.waits_for,
                    }
                    for step in phase.steps
                ],
            }
            for number, phase in enumerate(PHASES)
        ]
