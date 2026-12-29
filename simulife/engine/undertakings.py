"""
What people start together, because one of them wants it.

A wish grows in somebody out of their own life: an old grudge, too many people around one
fire, a death, children who learn nothing, or simply a restless heart. When it is strong
enough they decide whether to act on it, and then ask the others, one a day, face to face.
Everyone who is asked makes up their own mind. If enough come along it really happens. If
not, that hurts, and life goes on.

With a language model, the model decides for each person whether they act on a wish and
what they answer. Otherwise it follows from who they are and how they stand with each other.
"""

import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from . import institutions
from .daily_life import CLOSE, HOSTILE, Asking, relationship
from .settlements import ADULT, household

VILLAGE = "village"
ENOUGH = 3  # adults it takes to start a village
ENOUGH_TO_STAY = 4  # adults it takes to keep the old one going
PATIENCE = 3  # days the language model has to answer before life goes on without it
REST = 240  # days until someone who was disappointed, or decided against it, wishes for the same again
DAYS_BETWEEN = 25  # between two undertakings in the same village
WAIT_FOR_SPRING = 330

ADVENTUROUS = {"adventurous", "restless", "curious", "brave", "ambitious", "proud", "stubborn", "withdrawn"}
SETTLED = {"cautious", "loyal", "practical", "patient"}

ASK_ALONG = (
    "I want to leave, {b}. Down the river, a fire of our own. Come with me.",
    "What if we did not have to live like this? There is good land further down. Would you come?",
)


@dataclass
class Undertaking:
    kind: str  # "village" or one of institutions.KINDS
    by: str
    village: int
    why: str  # fits after "because"
    since: int
    asked: Dict[str, int] = field(default_factory=dict)  # name -> the day
    said: Dict[str, bool] = field(default_factory=dict)
    ready_since: Optional[int] = None

    @property
    def wish(self) -> str:
        """Fits after "wants to"."""
        return "start a village of their own" if self.kind == VILLAGE else institutions.KINDS[self.kind].wish

    @property
    def along(self) -> List[str]:
        return [name for name, yes in self.said.items() if yes]


@dataclass
class Wish:
    kind: str
    why: str
    since: int


@dataclass
class Situation:
    """What the undertakings need to know about one village today."""

    need: institutions.Need
    quarrels: List[Any]
    room: bool  # whether there is a place for another village
    hungry: bool
    season: str


class Undertakings:
    last_left = -1  # the day on which people last set out for a village of their own

    def __init__(self) -> None:
        self.open: List[Undertaking] = []
        self.done: List[Dict[str, Any]] = []  # {"kind", "by", "day", "worked"}
        self.longing: Dict[str, Dict[str, float]] = {}
        self.wishes: Dict[str, Wish] = {}  # those who have to decide whether to act
        self.rest_until: Dict[str, int] = {}  # "name kind" -> day
        self.quiet_until: Dict[int, int] = {}  # village -> day

    def of(self, name: str) -> Optional[Undertaking]:
        return next((one for one in self.open if one.by == name), None)

    # In the morning

    def questions(self, day: int) -> Dict[str, str]:
        """What people have to make up their minds about today, for a language model."""
        asked = {}
        for name, wish in self.wishes.items():
            what = Undertaking(wish.kind, name, 0, wish.why, 0).wish
            asked[name] = f"For a long time {name} has wanted to {what}, because {wish.why}. Do they begin today?"
        for one in self.open:
            for name, when in one.asked.items():
                if name not in one.said and when < day:
                    others = f" {' and '.join(one.along)} will." if one.along else ""
                    leave = " It means leaving this place for good." if one.kind == VILLAGE else ""
                    asked[name] = f"{one.by} wants to {one.wish}, because {one.why}, and asked {name} to join.{others}{leave} Do they?"
        return asked

    def askings(self, agents: List[Any]) -> List[Asking]:
        """Who goes to whom today to ask them along."""
        living = {agent.name: agent for agent in agents if agent.is_alive}
        askings = []
        for one in self.open:
            founder = living.get(one.by)
            person = founder and one.ready_since is None and self._next_to_ask(one, founder, agents)
            if not person or founder.guest_of is not None or person.guest_of is not None:
                continue
            words = ASK_ALONG if one.kind == VILLAGE else institutions.KINDS[one.kind].ask
            topic = "leaving together" if one.kind == VILLAGE else institutions.KINDS[one.kind].title
            askings.append(
                Asking(
                    one.by,
                    person.name,
                    topic,
                    f"{one.by} wants to {one.wish}, because {one.why}, and asks {person.name} to join. "
                    f"{person.name} does not decide yet.",
                    random.choice(words).format(b=person.name),
                )
            )
        return askings

    def _next_to_ask(self, one: Undertaking, founder: Any, agents: List[Any]) -> Optional[Any]:
        candidates = [
            agent
            for agent in agents
            if agent.is_alive
            and agent.age >= ADULT
            and agent.village == one.village
            and agent.name != one.by
            and agent.name not in one.asked
            and relationship(founder, agent) not in HOSTILE
        ]
        if one.kind != VILLAGE and len(one.asked) >= 5:
            return None
        order = {founder.romantic_partner: 2.0, **{name: 1.5 for name in self._partners_of(one, agents)}}
        return max(
            candidates,
            key=lambda agent: order.get(agent.name, 0.0) + (relationship(founder, agent) in CLOSE) + 0.3 * random.random(),
            default=None,
        )

    @staticmethod
    def _partners_of(one: Undertaking, agents: List[Any]) -> List[str]:
        return [agent.romantic_partner for agent in agents if agent.name in one.along and agent.romantic_partner]

    # In the evening

    def live_on(
        self,
        agents: List[Any],
        situations: Dict[int, Situation],
        purposes: Any,
        callings: Any,
        founded: institutions.Institutions,
        decided: Dict[str, bool],
        met: List[Tuple[str, str]],
        can_ask: bool,
        day: int,
    ) -> List[Dict[str, Any]]:
        """`decided` holds what a language model chose, `met` who asked whom today. Returns what came of it all."""
        living = {agent.name: agent for agent in agents if agent.is_alive}
        events = []
        self._begin(living, decided, can_ask, day)
        for one in self.open:
            for by, other in met:
                if by == one.by and other not in one.asked:
                    one.asked[other] = day
        for one in list(self.open):
            events += self._go_on(one, living, situations, purposes, callings, decided, can_ask, day)
        for agent in living.values():
            if agent.age >= ADULT and agent.village in situations and agent.guest_of is None:
                self._long_for(agent, situations[agent.village], purposes, callings, founded, day)
        return events

    def _begin(self, living: Dict[str, Any], decided: Dict[str, bool], can_ask: bool, day: int) -> None:
        for name, wish in list(self.wishes.items()):
            agent = living.get(name)
            if agent and name not in decided and can_ask and day - wish.since < PATIENCE:
                continue
            del self.wishes[name]
            if not agent or any(one.village == agent.village for one in self.open):
                continue
            if decided.get(name, random.random() < 0.75):
                self.open.append(Undertaking(wish.kind, name, agent.village, wish.why, day))
                one = self.open[-1]
                agent.memory.store_memory(
                    f"I have made up my mind. I want to {one.wish.replace('their', 'my')}, because {wish.why}",
                    importance=0.9,
                    emotion="determined",
                    memory_type="goal",
                )
            else:
                self.rest_until[f"{name} {wish.kind}"] = day + REST

    def _go_on(self, one, living, situations, purposes, callings, decided, can_ask, day) -> List[Dict[str, Any]]:
        founder = living.get(one.by)
        if not founder or founder.village != one.village or one.village not in situations:
            self.open.remove(one)
            return []
        situation = situations[one.village]
        for name, when in one.asked.items():
            person = living.get(name)
            if name in one.said or when == day or not person:
                continue
            if name in decided:
                self._answer(one, founder, person, decided[name])
            elif not can_ask or day - when > PATIENCE:
                self._answer(one, founder, person, random.random() < self._inclined(one, founder, person, living, purposes, callings))

        partner = living.get(founder.romantic_partner)
        if one.kind == VILLAGE and partner and partner.village == one.village and one.said.get(partner.name) is False:
            return [self._drop(one, founder, day, f"{partner.name} wants to stay")]
        waiting = [name for name in one.asked if name not in one.said and name in living]
        everyone_asked = self._next_to_ask(one, founder, list(living.values())) is None and not waiting

        if one.kind == VILLAGE:
            return self._try_to_leave(one, founder, living, situation, everyone_asked, day)
        helpers = [living[name] for name in one.along if name in living and living[name].village == one.village]
        if len(helpers) + 1 >= institutions.KINDS[one.kind].members:
            self._finish(one, True, day)
            return [{"type": "institution", "kind": one.kind, "founder": founder, "helpers": helpers, "why": one.why}]
        return [self._drop(one, founder, day, "nobody wanted to help")] if everyone_asked or day - one.since > 60 else []

    def _try_to_leave(self, one, founder, living, situation, everyone_asked, day) -> List[Dict[str, Any]]:
        agents = list(living.values())
        group = self.leaving(one, founder, living)
        grown = sum(agent.age >= ADULT for agent in group)
        staying = [a for a in agents if a.village == one.village and a.age >= ADULT and a not in group]
        enough = grown >= ENOUGH and len(staying) >= ENOUGH_TO_STAY
        if one.ready_since is None:
            if not everyone_asked and grown < 7:
                return []
            if not enough or not situation.room:
                return [self._drop(one, founder, day, "too few wanted to come along")]
            one.ready_since = day
        if not enough or not situation.room or day - one.ready_since > WAIT_FOR_SPRING:
            return [self._drop(one, founder, day, "it never came to it")]
        if situation.season not in ("spring", "summer") or situation.hungry:
            return []
        if any(agent.guest_of is not None for agent in group) or self.last_left == day:
            return []  # Two groups on the same day could want the same place
        self.last_left = day
        self._finish(one, True, day)
        for agent in group:
            self.rest_until[f"{agent.name} {VILLAGE}"] = day + 5 * REST  # a new home keeps them busy for years
        return [{"type": "founding", "founder": founder, "followers": [a for a in group if a is not founder], "why": one.why}]

    @staticmethod
    def leaving(one: Undertaking, founder: Any, living: Dict[str, Any]) -> List[Any]:
        """Everyone who would go. Couples go together or not at all, and take their children along."""
        willing = {one.by, *one.along}
        group = [founder]
        for name in one.along:
            person = living.get(name)
            if not person or person.village != one.village:
                continue
            partner = living.get(person.romantic_partner)
            if partner and partner.village == one.village and partner.name not in willing:
                continue
            group.append(person)
        for person in list(group):
            group += [other for other in household(person, list(living.values())) if other not in group and other.age < ADULT]
        return group

    def _answer(self, one: Undertaking, founder: Any, person: Any, yes: bool) -> None:
        one.said[person.name] = yes
        what = "come along when they leave" if one.kind == VILLAGE else f"help with {institutions.KINDS[one.kind].title}"
        person.memory.store_memory(
            f"I told {founder.name} that I will {'' if yes else 'not '}{what}", 0.8, person.emotion, memory_type="relationship"
        )
        founder.memory.store_memory(
            f"{person.name} will {'' if yes else 'not '}{what}",
            0.7,
            "hopeful" if yes else "disappointed",
            memory_type="relationship",
        )

    @staticmethod
    def _inclined(one: Undertaking, founder: Any, person: Any, living: Dict[str, Any], purposes: Any, callings: Any) -> float:
        """How likely someone is to say yes."""
        word = relationship(person, founder)
        score = 0.7 if word in CLOSE else -1.5 if word in HOSTILE else -0.1
        if one.kind != VILLAGE:
            score += 1.5 * institutions.suits(one.kind, person, purposes.of(person.name), callings.title(person.name)) - 0.3
            return 1 / (1 + math.exp(-2 * score))
        here = [other for other in living.values() if other.village == person.village and other is not person]
        dear = [other.name for other in here if relationship(person, other) in CLOSE]
        score += 0.35 * min(3, sum(name in one.along for name in dear)) + 0.8 * (person.romantic_partner in {one.by, *one.along})
        score -= 0.18 * min(4, sum(name not in one.along and name != one.by for name in dear))
        score += 0.35 * min(2, len(ADVENTUROUS & set(person.traits))) - 0.3 * min(2, len(SETTLED & set(person.traits)))
        score += 0.5 * any(relationship(person, other) in HOSTILE for other in here)
        score += 0.5 * (purposes.of(person.name) in ("freedom", "roam")) - 0.3 * (person.age > 60)
        score += 0.4 * (len(here) > 14) + 0.5 * (0.55 - person.life_satisfaction)
        return 1 / (1 + math.exp(-2 * score))

    def _drop(self, one: Undertaking, founder: Any, day: int, reason: str) -> Dict[str, Any]:
        self._finish(one, False, day)
        self.rest_until[f"{founder.name} {one.kind}"] = day + 2 * REST
        founder.life_satisfaction = max(0.0, founder.life_satisfaction - 0.06)
        founder.emotion, founder.emotion_intensity = "disappointed", 0.6
        founder.memory.store_memory(
            f"I wanted to {one.wish.replace('their', 'my')}, but {reason}", 0.85, "disappointed", memory_type="reflection"
        )
        return {"type": "given_up", "founder": founder, "wish": one.wish, "reason": reason, "kind": one.kind}

    def _finish(self, one: Undertaking, worked: bool, day: int) -> None:
        self.open.remove(one)
        self.quiet_until[one.village] = day + DAYS_BETWEEN
        self.done.append({"kind": one.kind, "by": one.by, "day": day, "worked": worked})

    # Where wishes come from

    def _long_for(self, agent, situation: Situation, purposes, callings, founded, day: int) -> None:
        """Every day that something is missing, the wish for it grows a little."""
        longing = self.longing.setdefault(agent.name, {})
        purpose, calling = purposes.of(agent.name), callings.title(agent.name)
        pushes = {}
        for kind, (push, why) in institutions.reasons(situation.need, agent).items():
            if not founded.has(agent.village, kind):
                pushes[kind] = (push + institutions.suits(kind, agent, purpose, calling) - 0.5, why, 0.02)
        if situation.room:
            push, why = self._to_leave(agent, situation, purpose)
            pushes[VILLAGE] = (push, why, 0.009)
        for kind in list(longing):
            longing[kind] *= 0.997
        for kind, (push, why, pace) in pushes.items():
            if push > 0 and day >= self.rest_until.get(f"{agent.name} {kind}", 0):
                longing[kind] = longing.get(kind, 0.0) + pace * push * 2 * random.random()

        busy = any(one.village == agent.village for one in self.open) or any(
            other.name in self.wishes for other in situation.need.people
        )
        if busy or day < self.quiet_until.get(agent.village, 0):
            return
        ripe = [kind for kind in pushes if longing.get(kind, 0.0) >= 1]
        if ripe:
            kind = max(ripe, key=lambda name: longing[name])
            longing[kind] = 0.0
            self.wishes[agent.name] = Wish(kind, pushes[kind][1], day)

    @staticmethod
    def _to_leave(agent: Any, situation: Situation, purpose: Optional[str]) -> Tuple[float, str]:
        """How much draws someone away from here, and what most of all."""
        people = [other for other in situation.need.people if other is not agent]
        grown = sum(other.age >= ADULT for other in people) + 1
        if grown < ENOUGH + ENOUGH_TO_STAY:
            return 0.0, ""
        pulls = {}
        rivals = [other.name for other in people if relationship(agent, other) in HOSTILE]
        if rivals:
            pulls[f"{rivals[0]} and {agent.name} cannot live around the same fire"] = 0.6 + 0.15 * min(2, len(rivals) - 1)
        quarrel = next((q for q in situation.quarrels if agent.name in q.people), None)
        if quarrel and not rivals:
            pulls[f"the quarrel over {quarrel.reason} will not end"] = 0.4
        if len(people) >= 11:
            pulls["there are too many of them around one fire"] = 0.12 * min(8, len(people) - 9)
        if purpose == "freedom":
            pulls["they want to live where nobody tells them what to do"] = 0.7
        elif purpose == "roam" or {"adventurous", "restless"} & set(agent.traits):
            pulls["they cannot stop thinking about the land further down the river"] = 0.5
        elif "ambitious" in agent.traits:
            pulls["they want to build something from the first stone on"] = 0.45
        if not pulls:
            return 0.0, ""
        dear = sum(relationship(agent, other) in CLOSE for other in people)
        push = sum(pulls.values()) + 0.15 * len(ADVENTUROUS & set(agent.traits)) - 0.15 * len(SETTLED & set(agent.traits))
        push += 0.5 * (0.55 - agent.life_satisfaction) - 0.05 * min(6, dear) - 0.4 * (agent.age > 55)
        return push, max(pulls, key=pulls.get)
