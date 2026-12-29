"""
What someone lives for.

Nobody is given a purpose. It grows out of the work people keep doing, out of who they are
and above all out of what happened to them, until one thing matters clearly more than the
rest. From then on it draws them to certain work and to certain ideas, days spent on it
feel well spent, and it can still change when life does.
"""

import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

OLD_ENOUGH = 16
STRONG_ENOUGH = 90.0  # about what a season of one kind of work, or a season and a great loss, adds up to
CLEARLY = 1.2  # how much more it has to matter than everything else
MUCH_MORE = 1.6  # ... to take the place of what someone lived for until now
DAYS_BETWEEN_CHANGES = 360
FADING = 0.997


@dataclass(frozen=True)
class Kind:
    text: str  # fits after "lives to"
    work: Dict[str, float]  # what brings people to it, and what they do for it
    traits: Tuple[str, ...]
    moments: Tuple[str, ...]  # see MARKS in character.py


KINDS: Dict[str, Kind] = {
    "provide": Kind(
        "see that nobody here goes hungry",
        {"hunt": 0.35, "forage": 0.35, "fish": 0.35, "farm": 0.45, "water": 0.2, "well": 0.2},
        ("loyal", "practical", "protective"),
        ("hunger",),
    ),
    "heal": Kind(
        "keep the others from suffering",
        {"herbs": 1.2},
        ("kind", "empathetic", "gentle", "compassionate"),
        ("illness", "loss"),
    ),
    "make": Kind(
        "leave something behind that lasts",
        {"build": 0.6, "craft": 0.6, "wood": 0.2},
        ("practical", "patient", "proud", "creative"),
        ("mastery", "making", "calling", "solved"),
    ),
    "understand": Kind(
        "understand how the world works",
        {"study": 0.6, "explore": 0.2, "craft": 0.1},
        ("curious", "wise", "clever"),
        ("discovery",),
    ),
    "roam": Kind(
        "see what lies beyond the hills",
        {"explore": 0.6, "hunt": 0.1},
        ("adventurous", "restless", "brave", "curious"),
        (),
    ),
    "unite": Kind(
        "hold these people together",
        {"guard": 0.5, "build": 0.1},
        ("loyal", "wise", "empathetic", "optimistic", "diplomatic"),
        ("peace", "helped", "too_late"),
    ),
    "family": Kind(
        "give the children a good life",
        {"water": 0.1, "well": 0.1, "guard": 0.2, "build": 0.1},
        ("protective", "kind", "patient"),
        ("birth", "love"),
    ),
    "freedom": Kind(
        "live where nobody tells them what to do",
        {"explore": 0.3, "fish": 0.1},
        ("stubborn", "ambitious", "proud", "bitter", "withdrawn", "suspicious", "restless"),
        ("grudge", "quarrel"),
    ),
}

DAYS_OF = {
    "hunt": "all those days in the forest",
    "forage": "all those days in the forest",
    "herbs": "all those days looking for herbs",
    "fish": "all those days at the river",
    "water": "all those days at the river",
    "well": "all those days at the well",
    "farm": "all those days in the fields",
    "wood": "all those days in the forest",
    "build": "all those days of building",
    "craft": "all those days over the workbench",
    "study": "all those days under the open sky",
    "explore": "all those days on the mountain paths",
    "guard": "all those days of keeping watch",
}


@dataclass
class Purpose:
    kind: str
    since: int
    because: str  # fits after "after", such as "the birth of Elan"


@dataclass
class Search:
    """How much each thing matters to someone so far, and why."""

    pull: Dict[str, float] = field(default_factory=dict)
    moments: Dict[str, str] = field(default_factory=dict)


class Purposes:
    def __init__(self) -> None:
        self.found: Dict[str, Purpose] = {}
        self.searches: Dict[str, Search] = {}

    def of(self, name: str) -> Optional[str]:
        return self.found[name].kind if name in self.found else None

    def text(self, name: str) -> str:
        """Fits after "lives to"."""
        return KINDS[self.found[name].kind].text if name in self.found else ""

    def happened(self, agent: Any, moment: str, what: str, weight: float) -> None:
        search = self.searches.setdefault(agent.name, Search())
        for name, kind in KINDS.items():
            if moment in kind.moments:
                search.pull[name] = search.pull.get(name, 0.0) + 40 * weight
                search.moments[name] = what

    def live_on(self, agents: List[Any], worked: Dict[str, List[str]], day: int) -> List[Dict[str, Any]]:
        """Returns whose life has found its direction, or a new one, today."""
        events = []
        for agent in agents:
            if not agent.is_alive:
                continue
            search = self.searches.setdefault(agent.name, Search())
            kinds = worked.get(agent.name, [])
            for name, kind in KINDS.items():
                gained = sum(kind.work.get(work, 0.0) for work in kinds) + 0.12 * len(set(kind.traits) & set(agent.traits))
                search.pull[name] = search.pull.get(name, 0.0) * FADING + gained
            self._feel(agent, kinds)
            if agent.age >= OLD_ENOUGH:
                event = self._look_for(agent, search, kinds, day)
                if event:
                    events.append(event)
        return events

    def _feel(self, agent: Any, worked: List[str]) -> None:
        """A day spent on what matters is a good day."""
        kind = self.of(agent.name)
        if kind and any(work in KINDS[kind].work for work in worked):
            agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.002)

    def _look_for(self, agent: Any, search: Search, worked: List[str], day: int) -> Optional[Dict[str, Any]]:
        best, second = sorted(search.pull, key=lambda name: -search.pull[name])[:2]
        current = self.found.get(agent.name)
        if current is None:
            ready = search.pull[best] >= STRONG_ENOUGH and search.pull[best] >= CLEARLY * search.pull[second]
        else:
            enough = max(STRONG_ENOUGH, MUCH_MORE * search.pull[current.kind])
            ready = best != current.kind and search.pull[best] >= enough and day - current.since >= DAYS_BETWEEN_CHANGES
        if not ready:
            return None
        fitting = [work for work in worked if work in KINDS[best].work and work in DAYS_OF]
        usual = max(KINDS[best].work, key=KINDS[best].work.get)
        because = search.moments.get(best) or DAYS_OF[random.choice(fitting) if fitting else usual]
        self.found[agent.name] = Purpose(best, day, because)
        agent.memory.store_memory(
            f"After {because} I know what I live for: to {KINDS[best].text.replace('tells them', 'tells me')}",
            importance=0.95,
            emotion="determined",
            memory_type="reflection",
        )
        return {
            "type": "purpose",
            "agent": agent.name,
            "kind": best,
            "news": f"{agent.name} now lives to {KINDS[best].text}, after {because}",
            "first": current is None,
        }
