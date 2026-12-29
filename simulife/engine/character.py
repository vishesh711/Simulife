"""
How life changes people.

What someone goes through leaves a mark: a birth, a loss, a quarrel, hunger, a craft
mastered. Small marks shift their temperament a little. When enough has come together,
they reach a turning point and become someone slightly different, for a reason that can
be named. With a language model, the model decides who they become. Otherwise it follows
from what happened and from who they were.
"""

import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

DAYS_BETWEEN_CHANGES = 360
OLD_ENOUGH = 8
MOST_TRAITS = 4
FADING = 0.996  # per day: what was not enough to change someone is slowly forgotten
PATIENCE = 3  # days the language model has to answer before life goes on without it


@dataclass(frozen=True)
class Mark:
    weight: float  # 1 is a turning point
    shifts: Dict[str, float]
    may_become: tuple


MARKS = {
    "birth": Mark(0.5, {"agreeableness": 0.03, "openness": -0.01}, ("protective", "patient", "cautious", "optimistic")),
    "love": Mark(0.5, {"agreeableness": 0.03, "neuroticism": -0.03}, ("kind", "optimistic", "loyal")),
    "loss": Mark(1.0, {"neuroticism": 0.06, "extraversion": -0.04}, ("withdrawn", "bitter", "empathetic", "wise")),
    "quarrel": Mark(0.3, {"agreeableness": -0.02, "neuroticism": 0.02}, ("stubborn", "suspicious", "bitter")),
    "peace": Mark(0.25, {"agreeableness": 0.04, "neuroticism": -0.02}, ("patient", "kind", "gentle")),
    "helped": Mark(0.25, {"agreeableness": 0.02, "extraversion": 0.02}, ("wise", "patient", "empathetic")),
    "grudge": Mark(0.8, {"agreeableness": -0.06, "neuroticism": 0.03}, ("bitter", "suspicious", "proud", "stubborn")),
    "too_late": Mark(0.8, {"neuroticism": 0.04, "agreeableness": 0.04}, ("gentle", "withdrawn", "empathetic")),
    "discovery": Mark(0.4, {"openness": 0.05, "neuroticism": -0.02}, ("curious", "proud", "ambitious")),
    "mastery": Mark(0.4, {"conscientiousness": 0.04}, ("proud", "ambitious", "practical")),
    "calling": Mark(0.25, {"conscientiousness": 0.02}, ("practical", "loyal", "proud")),
    "making": Mark(0.15, {"openness": 0.03}, ("curious", "gentle", "optimistic")),
    "founding": Mark(0.7, {"openness": 0.04, "neuroticism": -0.03}, ("brave", "proud", "ambitious", "optimistic")),
    "parting": Mark(0.4, {"neuroticism": 0.02}, ("withdrawn", "bitter", "patient")),
    "disappointed": Mark(0.35, {"extraversion": -0.02, "agreeableness": -0.01}, ("bitter", "stubborn", "patient")),
    "together": Mark(0.25, {"extraversion": 0.02, "conscientiousness": 0.02}, ("loyal", "patient", "wise")),
    "solved": Mark(0.35, {"conscientiousness": 0.03, "neuroticism": -0.02}, ("proud", "patient", "optimistic", "curious")),
    "at_peace": Mark(0.4, {"neuroticism": -0.05}, ("patient", "wise", "gentle", "optimistic")),
    "gave_up": Mark(0.2, {"conscientiousness": -0.02, "neuroticism": 0.02}, ("cautious", "bitter", "practical")),
    "heartbreak": Mark(0.6, {"neuroticism": 0.05, "extraversion": -0.03}, ("withdrawn", "bitter", "empathetic", "stubborn")),
    "attacked": Mark(0.7, {"neuroticism": 0.05, "openness": -0.02}, ("cautious", "brave", "withdrawn", "suspicious", "protective")),
    "stood": Mark(0.45, {"neuroticism": -0.04, "extraversion": 0.02}, ("brave", "protective", "proud", "loyal")),
    "ran": Mark(0.35, {"neuroticism": 0.04}, ("withdrawn", "bitter", "cautious", "brave")),
    "disaster": Mark(0.35, {"neuroticism": 0.02, "agreeableness": 0.01}, ("cautious", "practical", "protective", "bitter", "wise")),
    "hunger": Mark(0.05, {"neuroticism": 0.004}, ("cautious", "practical", "suspicious")),
    "illness": Mark(0.05, {"neuroticism": 0.003, "extraversion": -0.002}, ("cautious", "brave", "gentle")),
}

# What each word says about someone's temperament. It decides who is likely to become what.
TRAITS = {
    "kind": {"agreeableness": 1},
    "gentle": {"agreeableness": 1, "extraversion": -0.5},
    "empathetic": {"agreeableness": 1, "openness": 0.5},
    "patient": {"agreeableness": 0.5, "neuroticism": -1},
    "wise": {"openness": 0.7, "neuroticism": -0.7},
    "loyal": {"agreeableness": 0.7, "conscientiousness": 0.5},
    "protective": {"conscientiousness": 0.7, "agreeableness": 0.3},
    "optimistic": {"neuroticism": -1, "extraversion": 0.5},
    "curious": {"openness": 1},
    "brave": {"neuroticism": -1, "openness": 0.3},
    "ambitious": {"extraversion": 0.7, "agreeableness": -0.7},
    "proud": {"agreeableness": -0.7, "extraversion": 0.5},
    "practical": {"conscientiousness": 1},
    "cautious": {"neuroticism": 0.7, "openness": -0.5},
    "stubborn": {"agreeableness": -0.7, "openness": -0.5},
    "suspicious": {"agreeableness": -0.7, "neuroticism": 0.7},
    "bitter": {"agreeableness": -0.8, "neuroticism": 0.8},
    "withdrawn": {"extraversion": -1, "neuroticism": 0.5},
}

OPPOSITES = [
    ({"kind", "gentle", "empathetic", "compassionate"}, {"bitter", "suspicious", "competitive", "ruthless"}),
    ({"optimistic"}, {"bitter", "withdrawn"}),
    ({"patient", "gentle"}, {"restless", "stubborn", "aggressive"}),
    ({"brave", "adventurous", "bold"}, {"cautious"}),
    ({"wise"}, {"restless", "competitive"}),
]


@dataclass
class Life:
    weight: float = 0.0
    moments: List[List[str]] = field(default_factory=list)  # [kind, what it was], the latest last
    waiting_since: Optional[int] = None
    changes: List[Dict[str, Any]] = field(default_factory=list)


class CharacterSystem:
    def __init__(self):
        self.lives: Dict[str, Life] = {}

    def happened(self, agent: Any, kind: str, what: str) -> None:
        """`what` fits after "since", such as "the birth of Elan"."""
        if not agent.is_alive:
            return
        mark, life = MARKS[kind], self.lives.setdefault(agent.name, Life())
        young = 1.5 if agent.age < 18 else 1.0
        life.weight += mark.weight * young
        life.moments = [moment for moment in life.moments if moment[1] != what][-5:] + [[kind, what]]
        shift(agent, mark.shifts, young)

    def at_turning_point(self, agents: List[Any], day: int) -> Dict[str, List[str]]:
        """Who is about to change, and what brought them there."""
        ripe = {}
        for agent in agents:
            life = self.lives.get(agent.name)
            if not life or not agent.is_alive or agent.age < OLD_ENOUGH:
                continue
            if life.weight < 1 and life.waiting_since is None:  # once there, nobody turns back
                continue
            if life.changes and day - life.changes[-1]["day"] < DAYS_BETWEEN_CHANGES:
                continue
            ripe[agent.name] = [what for _, what in life.moments]
        return ripe

    def live_on(self, agents: List[Any], day: int, chosen: Dict[str, str], can_ask: bool) -> List[Dict[str, Any]]:
        """End the day. `chosen` is who becomes what in the model's eyes. Returns who changed."""
        ripe = self.at_turning_point(agents, day)
        changes = []
        for agent in agents:
            life = self.lives.get(agent.name)
            if not life:
                continue
            life.weight *= FADING
            if agent.name not in ripe:
                continue
            if life.waiting_since is None:
                life.waiting_since = day
            word = chosen.get(agent.name)
            if word not in TRAITS or word in agent.traits:
                if can_ask and day - life.waiting_since < PATIENCE:
                    continue
                word = likely(agent, life)
            if word:
                changes.append(self._become(agent, life, word, day))
            else:
                life.weight, life.waiting_since = 0.0, None
        return changes

    @staticmethod
    def _become(agent: Any, life: Life, word: str, day: int) -> Dict[str, Any]:
        fitting = [moment for moment in life.moments if word in MARKS[moment[0]].may_become]
        because = (fitting or life.moments)[-1][1]
        lost = [name for name in agent.traits if opposed(name, word)]
        kept = [name for name in agent.traits if name not in lost]
        if len(kept) >= MOST_TRAITS:
            weakest = min(kept, key=lambda name: fits(agent, name))
            kept.remove(weakest)
            lost.append(weakest)
        agent.traits = kept + [word]
        shift(agent, {name: 0.08 * amount for name, amount in TRAITS[word].items()})
        change = {"agent": agent.name, "day": day, "became": word, "lost": lost, "because": because}
        life.changes.append(change)
        life.weight, life.moments, life.waiting_since = 0.0, [], None
        agent.memory.store_memory(
            f"I am not the same since {because}. I have become {word}",
            importance=0.9,
            emotion="thoughtful",
            memory_type="reflection",
        )
        return change

    def changes_of(self, name: str) -> List[Dict[str, Any]]:
        life = self.lives.get(name)
        return life.changes if life else []


def likely(agent: Any, life: Life) -> Optional[str]:
    """Who someone becomes by themselves: open to what happened, but true to who they were."""
    options: Dict[str, float] = {}
    for kind, _ in life.moments:
        for word in MARKS[kind].may_become:
            if word not in agent.traits:
                options[word] = options.get(word, 0.0) + MARKS[kind].weight
    if not options:
        return None
    weights = [weight * max(0.05, 0.5 + fits(agent, word)) for word, weight in options.items()]
    return random.choices(list(options), weights=weights)[0]


def fits(agent: Any, word: str) -> float:
    """How well a word describes someone, from about -1 to 1. Words we do not know fit neither well nor badly."""
    return sum(
        amount * (agent.personality_scores.get(name, 0.5) - 0.5) for name, amount in TRAITS.get(word, {}).items()
    )


def opposed(a: str, b: str) -> bool:
    return any((a in one and b in other) or (b in one and a in other) for one, other in OPPOSITES)


def shift(agent: Any, shifts: Dict[str, float], strength: float = 1.0) -> None:
    for name, amount in shifts.items():
        current = agent.personality_scores.get(name, 0.5)
        agent.personality_scores[name] = round(max(0.05, min(0.95, current + amount * strength)), 4)
