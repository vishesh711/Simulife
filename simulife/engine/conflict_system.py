"""
Quarrels: how people fall out, and how they make peace.

A quarrel starts between two people who really met that day, more likely if they are
rivals, proud or hungry. It makes their talks hostile until one of them gives in,
someone who is close to both steps in, or it hardens into a grudge.
"""

import random
from dataclasses import dataclass
from typing import Any, Collection, Dict, List, Optional, Tuple

from .daily_life import CLOSE, FAMILY, HOSTILE, relationship, step_bond, trait

QUARRELLING_AGE = 12
CHANCE = 0.006  # for two ordinary people on a day they meet
DAYS_UNTIL_GRUDGE = 60
PEACEMAKERS = {"wise", "empathetic", "patient", "kind", "diplomatic", "gentle"}
QUARRELSOME = {"ambitious", "competitive", "stubborn", "bitter", "proud", "suspicious", "aggressive", "restless"}

REASONS = [
    "who does the harder work",
    "a borrowed knife that never came back",
    "an unkind word by the fire",
    "whose turn it was to carry water",
    "where the wood should be stacked",
    "who sleeps closest to the fire",
    "a promise that was forgotten",
]


@dataclass
class Quarrel:
    people: Tuple[str, str]
    reason: str
    since: int
    heard: int = -1  # the day others last sat down with them


class ConflictSystem:
    def __init__(self):
        self.active_conflicts: Dict[str, Quarrel] = {}
        self.stats = {"started": 0, "peace": 0, "grudges": 0}

    def process_daily_conflicts(
        self, agents: List[Any], current_day: int, conversations: List[Any], hungry: Collection[str]
    ) -> List[Dict[str, Any]]:
        """`hungry` names those who go hungry. Returns the quarrels that started or ended today."""
        living = {agent.name: agent for agent in agents if agent.is_alive}
        # Who talked to whom alone today, and how it went if a language model wrote it
        met = {pair(*talk.participants): talk.bond for talk in conversations if len(talk.participants) == 2}
        events = []
        for key, quarrel in list(self.active_conflicts.items()):
            event = self._continue(quarrel, living, current_day, met.get(key))
            if event:
                del self.active_conflicts[key]
                events.append(event)
        ended = {pair(*event["people"]) for event in events}
        for key in met:
            if key not in self.active_conflicts and key not in ended:
                a, b = (living.get(name) for name in key.split("|"))
                starving = a is not None and a.name in hungry
                if a and b and random.random() < self._tension(a, b, starving):
                    events.append(self._start(a, b, current_day, starving))
        return events

    @staticmethod
    def _tension(a: Any, b: Any, hungry: bool) -> float:
        if min(a.age, b.age) < QUARRELLING_AGE:
            return 0.0
        relation = relationship(a, b)
        chance = CHANCE * (1.6 - trait(a, "agreeableness") / 2 - trait(b, "agreeableness") / 2)
        chance *= 4 if relation in HOSTILE else 0.5 if relation in CLOSE else 1
        chance *= 1 + 0.5 * sum(bool(QUARRELSOME & set(agent.traits)) for agent in (a, b))
        return chance * (3 if hungry else 1)

    def _start(self, a: Any, b: Any, day: int, hungry: bool) -> Optional[Dict[str, Any]]:
        wants = [(agent.current_goal or "").lower() for agent in (a, b)]
        if hungry:
            reason = "who eats more than their share"
        elif any("lead" in want or "control" in want for want in wants) and random.random() < 0.6:
            reason = "who decides for everyone"
        else:
            reason = random.choice(REASONS)
        return self.fall_out(a, b, reason, day)

    def fall_out(self, a: Any, b: Any, reason: str, day: int) -> Optional[Dict[str, Any]]:
        """Two people begin to quarrel, unless they already do."""
        if pair(a.name, b.name) in self.active_conflicts:
            return None
        self.active_conflicts[pair(a.name, b.name)] = Quarrel((a.name, b.name), reason, day)
        self.stats["started"] += 1
        for agent, other in ((a, b), (b, a)):
            agent.emotion, agent.emotion_intensity = "angry", 0.7
            agent.life_satisfaction = max(0.0, agent.life_satisfaction - 0.05)
            agent.relationships[other.name] = step_bond(relationship(agent, other), "colder")
            remember(agent, f"I fell out with {other.name} over {reason}", 0.8, "angry")
        return {"type": "quarrel", "people": [a.name, b.name], "reason": reason, "news": f"fell out over {reason}"}

    def _continue(self, quarrel: Quarrel, living: Dict[str, Any], day: int, bond: Optional[str]) -> Optional[Dict]:
        a, b = (living.get(name) for name in quarrel.people)
        event = {"people": list(quarrel.people), "reason": quarrel.reason}
        if not a or not b:
            for agent, gone in ((a, quarrel.people[1]), (b, quarrel.people[0])):
                if agent:
                    remember(agent, f"{gone} died before we made peace", 0.95, "sad")
            return {**event, "type": "too_late", "news": ""}

        helper = self._helper(a, b, living.values()) if day - quarrel.since > 7 else None
        willing = 0.004 + 0.012 * (trait(a, "agreeableness") + trait(b, "agreeableness"))
        willing *= (2 if helper else 1) * (6 if bond == "closer" else 1)
        willing *= 8 if quarrel.heard == day else 1
        if random.random() < willing:
            self.stats["peace"] += 1
            for agent, other in ((a, b), (b, a)):
                agent.emotion, agent.emotion_intensity = "relieved", 0.5
                agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.05)
                agent.relationships[other.name] = step_bond(relationship(agent, other), "closer")
                thanks = f", and {helper.name} helped" if helper else ""
                remember(agent, f"I made peace with {other.name}{thanks}", 0.8, "relieved")
            news = f"made peace after {helper.name} talked to both" if helper else "made peace"
            return {**event, "type": "peace", "helper": helper.name if helper else None, "news": news}

        if day - quarrel.since >= DAYS_UNTIL_GRUDGE:
            self.stats["grudges"] += 1
            for agent, other in ((a, b), (b, a)):
                if relationship(agent, other) not in FAMILY | {"partner", "spouse"}:
                    agent.relationships[other.name] = "rival"
                remember(agent, f"I will not forgive {other.name} for {quarrel.reason}", 0.85, "bitter")
            return {**event, "type": "grudge", "news": "no longer speak a kind word to each other"}
        return None

    def reconcile(self, quarrel: Quarrel, a: Any, b: Any) -> Dict[str, Any]:
        """One of the two did something about it."""
        self.active_conflicts.pop(pair(a.name, b.name), None)
        self.stats["peace"] += 1
        for agent, other in ((a, b), (b, a)):
            agent.emotion, agent.emotion_intensity = "relieved", 0.5
            agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.05)
            agent.relationships[other.name] = step_bond(relationship(agent, other), "closer")
            remember(agent, f"I made peace with {other.name}", 0.8, "relieved")
        news = f"made peace because {a.name} took the first step"
        return {"type": "peace", "people": [a.name, b.name], "reason": quarrel.reason, "helper": None, "news": news}

    @staticmethod
    def _helper(a: Any, b: Any, living: Any) -> Optional[Any]:
        """Someone close to both of them who has the patience for it."""
        helpers = [
            agent
            for agent in living
            if agent.age >= 18
            and agent not in (a, b)
            and PEACEMAKERS & set(agent.traits)
            and all(relationship(agent, other) in CLOSE for other in (a, b))
        ]
        return random.choice(helpers) if helpers else None


def pair(a: str, b: str) -> str:
    return "|".join(sorted((a, b)))


def remember(agent: Any, text: str, importance: float, emotion: str) -> None:
    agent.memory.store_memory(text, importance=importance, emotion=emotion, memory_type="relationship")
