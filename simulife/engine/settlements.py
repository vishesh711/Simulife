"""
Where people live: the village they came to, and those that some of them start later.

Nobody plans a second village. It comes into being when people leave to found one (see
undertakings.py), and it ends when too few are left to keep it alive. Each has its own
fire, stores, huts and discoveries, so that two villages of the same people grow apart.
"""

import random
from collections import Counter
from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from .civilisation import Civilisation

PLACES = 3  # stretches of the river where a village can stand
FEWEST = 2  # a daughter village with fewer adults gives up and goes back
ADULT = 16

NAMES = [
    "Alderbend",
    "Reedwater",
    "Stonebank",
    "Heronsford",
    "Fernside",
    "Willowmere",
    "Elderhill",
    "Otterholm",
    "Ashhollow",
    "Larkfield",
]


@dataclass
class Village:
    id: int  # also its place along the river
    name: str
    civilisation: Civilisation
    founded: int = 0
    founder: Optional[str] = None
    why: str = ""  # fits after "because"
    left: Optional[int] = None  # the day the last people went away


class Settlements:
    def __init__(self, civilisation: Civilisation):
        self.villages: List[Village] = [Village(0, "the old village", civilisation)]

    @property
    def lived_in(self) -> List[Village]:
        return [village for village in self.villages if village.left is None]

    def name(self, number: int) -> str:
        return self.villages[number].name

    @staticmethod
    def residents(agents: List[Any], number: int) -> List[Any]:
        """Everyone whose home it is, also those who are away on a visit."""
        return [agent for agent in agents if agent.is_alive and agent.village == number]

    def has_room_for_another(self) -> bool:
        return len(self.lived_in) < PLACES

    def found(self, founder: Any, followers: List[Any], why: str, day: int) -> Village:
        """Give a group a home of its own. They bring what they know, but not what they built."""
        old = self.villages[founder.village]
        free = [village.id for village in self.villages if village.left is not None]
        number = free[0] if free else len(self.villages)
        taken = {village.name for village in self.villages}
        name = random.choice([name for name in NAMES if name not in taken] or [f"{founder.name}'s fire"])
        village = Village(number, name, old.civilisation.carried_along(), day, founder.name, why)
        if free:
            # Whoever comes to an old place finds what the weather left of the huts.
            village.civilisation.homes = int(self.villages[number].civilisation.homes) // 2
            self.villages[number] = village
        else:
            self.villages.append(village)
        for agent in [founder, *followers]:
            agent.village = number
        return village

    def give_up(self, agents: List[Any], day: int) -> List[Dict[str, Any]]:
        """Daughter villages that are too small end, and whoever is left goes to where most of their people are."""
        ended = []
        for village in self.lived_in[1:]:
            people = self.residents(agents, village.id)
            if sum(agent.age >= ADULT for agent in people) >= FEWEST:
                continue
            others = [other for other in self.lived_in if other is not village]
            known = Counter(
                other.village for agent in people for other in agents if other.is_alive and other.name in agent.relationships
            )
            goal = max(others, key=lambda other: (known[other.id], -other.id))
            village.left = day
            for agent in people:
                agent.village = goal.id
            ended.append({"village": village, "people": [agent.name for agent in people], "goal": goal})
        return ended


def household(agent: Any, agents: List[Any]) -> List[Any]:
    """Those who go where this person goes: the partner, and the children who still need them."""
    parents = {agent.name, agent.romantic_partner} - {None}
    return [
        other
        for other in agents
        if other.is_alive
        and other is not agent
        and other.village == agent.village
        and (other.name in parents or (other.age < ADULT and parents & set(other.family.get("parents", []))))
    ]
