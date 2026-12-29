"""
The days a village remembers.

Not achievements that somebody counts from above, but firsts and records its own people
would tell their grandchildren about: a winter that everyone survived, three generations
around one fire, a hut for everybody. Such a day lifts spirits, and people make songs
about it.
"""

from collections import Counter
from dataclasses import dataclass, field
from typing import Any, Dict, List, Tuple

from .civilisation import HOMES

YEAR = 360
SETTLED = 40  # days until a new village begins to have memories of its own
WINTER = 270  # the day of the year it begins
CROWDS = (10, 15, 20, 25, 30, 40)
OLD = (60, 70, 80, 90)


@dataclass
class MemorableDay:
    day: int
    village: int
    key: str
    news: str
    subject: str  # what a song or a carving about it would be about


@dataclass
class Memory:
    """What has to be kept in mind until something is complete."""

    since: int = 0
    lost_this_winter: int = 0
    last_hunger: int = 0
    last_quarrel: int = 0


@dataclass
class MemorableDays:
    days: List[MemorableDay] = field(default_factory=list)
    memories: Dict[int, Memory] = field(default_factory=dict)

    def look_around(
        self, agents: List[Any], villages: List[Any], events: List[Any], hungry: List[int], works: List[Any], day: int
    ) -> List[MemorableDay]:
        """`events` are those of today. Returns what will be remembered from today."""
        new = []
        for village in villages:
            memory = self.memories.setdefault(village.id, Memory(day, 0, day, day))
            if memory.since < village.founded:  # new people live in an old place
                memory = self.memories[village.id] = Memory(day, 0, day, day)
                self.days = [entry for entry in self.days if entry.village != village.id]
            here = [agent for agent in agents if agent.is_alive and agent.village == village.id]
            if not here:
                continue
            today = Counter(event.event_type for event in events if event.village == village.id)
            if village.id in hungry:
                memory.last_hunger = day
            if today["quarrel"]:
                memory.last_quarrel = day
            settled = day - memory.since >= SETTLED or not memory.since
            for key, news, subject in self._today(village, memory, here, today, works, day):
                if not settled or any(old.key == key and old.village == village.id for old in self.days):
                    continue
                self.days.append(MemorableDay(day, village.id, key, news, subject))
                new.append(self.days[-1])
                for agent in here:
                    agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.03)
                    if agent.age >= 6:
                        agent.memory.store_memory(news, importance=0.8, emotion="proud", memory_type="experience")
        return new

    @staticmethod
    def _today(village, memory, here, today, works, day) -> List[Tuple[str, str, str]]:
        found = []
        season_day = day % YEAR
        if season_day == WINTER:
            memory.lost_this_winter = 0
        if season_day >= WINTER:
            memory.lost_this_winter += today["death"]
        if season_day == 0 and day - memory.since >= YEAR - WINTER:
            if not memory.lost_this_winter:
                found.append(("winter", "The snow melts, and everyone who sat by the fire in autumn is still here", "the winter that took nobody"))
        for size in CROWDS:
            if len(here) >= size and day > memory.since:
                found.append((f"crowd {size}", f"There are {size} of them around the fire now", f"the evening when {size} sat around the fire"))
        for age in OLD:
            elder = next((agent for agent in here if agent.age >= age), None)
            if elder and day > memory.since:
                found.append((f"old {age}", f"{elder.name} is {age} years old, older than anyone here has ever been", f"the {age} summers of {elder.name}"))
        parents = {agent.name: agent.family.get("parents", []) for agent in here}
        for agent in here:
            grand = next((old for parent in parents[agent.name] for old in parents.get(parent, []) if old in parents), None)
            if grand:
                found.append(("generations", f"{grand} holds a grandchild, {agent.name}", f"{grand} and the first grandchild"))
                break
        if village.civilisation.homes >= HOMES:
            found.append(("homes", "The last tent is gone, everyone sleeps under a roof of straw", "the last night in the tents"))
        if day - max(memory.last_hunger, memory.since) >= YEAR:
            found.append(("no hunger", "For a whole year nobody here has gone to sleep hungry", "the year without hunger"))
        if day - max(memory.last_quarrel, memory.since) >= 200 and len(here) >= 6:
            found.append(("peace", "Half a year and more has passed without a single quarrel", "the quiet half-year"))
        songs = [work for work in works if work.kind in ("song", "story") and not work.lost]
        if len([work for work in songs if any(name in parents for name in work.known_by)]) >= 5:
            found.append(("songs", "They know so many songs and stories that no evening is long enough for all of them", "the longest evening"))
        return found
