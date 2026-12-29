"""
Couples and families: whether they want a child, whose roof they sleep under, and how they part.

Wanting a child is up to each of the two. It depends on who they are, on what they live
for, on how many children there are already and on whether there is enough to eat. If only
one of them wants it, they talk about it. Huts belong to somebody: to families first, or
to whoever builds one with their own hands.
"""

import random
from typing import Any, Dict, List, Optional

from ..agents.lifespan import DAYS_PER_YEAR
from .daily_life import Asking
from .settlements import ADULT, household

HUTS = 6  # places for homes around the fire, as in civilisation.py
DAYS_BETWEEN_TALKS = 15
LONG = 3 * DAYS_PER_YEAR  # days of hoping after which people ask themselves why no child comes
DAYS_BETWEEN_MOVES = 8
CROWDED = 16  # from this many people on, a village feels full
WITH_CHILDREN = (0.35, 0.25, -0.15, -0.35)  # how the wish for another changes with every child
WARM = {"kind", "protective", "patient", "loyal", "optimistic", "gentle", "empathetic"}
FREE = {"ambitious", "restless", "withdrawn", "bitter", "adventurous", "suspicious", "proud"}


class Households:
    def __init__(self) -> None:
        self.nature: Dict[str, float] = {}  # name -> how much someone is made for children, settled once
        self.talked: Dict[str, float] = {}  # name -> how far talking to the partner moved them
        self.hoping_since: Dict[str, int] = {}  # "A|B" -> since when both have wanted a child
        self.last_talk: Dict[str, int] = {}
        self.hope: Dict[str, int] = {}  # when someone last did something about it
        self.owners: Dict[int, List[Optional[str]]] = {}  # village -> who each hut belongs to
        self.last_move: Dict[int, int] = {}

    # A child?

    def wish(self, agent: Any, engine: Any) -> float:
        """How much someone wants a child now. From 0.5 on they do."""
        traits = set(agent.traits)
        wish = 0.5 + self.nature.setdefault(agent.name, random.gauss(0, 0.12)) + self.talked.get(agent.name, 0.0)
        wish += 0.08 * min(3, len(WARM & traits)) - 0.08 * min(3, len(FREE & traits))
        wish += 0.25 * (engine.purposes.of(agent.name) == "family")
        living = engine._living()
        children = sum(name in living for name in agent.family.get("children", []))
        wish += WITH_CHILDREN[min(children, len(WITH_CHILDREN) - 1)]
        neighbours = sum(other.village == agent.village for other in living.values())
        wish -= 0.03 * max(0, neighbours - CROWDED)
        return wish - 0.5 * (agent.name in engine._hungry()) - 0.15 * (agent.health < 0.6)

    def readiness(self, a: Any, b: Any, engine: Any) -> float:
        """How much a couple leaves to chance. Some children come without being asked."""
        willing = (self.wish(a, engine) >= 0.5) + (self.wish(b, engine) >= 0.5)
        return (0.05, 0.2, 1.0)[willing]

    def askings(self, engine: Any) -> List[Asking]:
        """Who brings it up today."""
        askings, day = [], engine.world.current_day
        for a, b in self._couples(engine):
            if day - self.last_talk.get(a.name, -DAYS_BETWEEN_TALKS) < DAYS_BETWEEN_TALKS or self._cannot(a, b, engine):
                continue
            wants = [agent for agent in (a, b) if self.wish(agent, engine) >= 0.5]
            if len(wants) == 1:
                by, other = (a, b) if wants[0] is a else (b, a)
                askings.append(
                    Asking(
                        by.name,
                        other.name,
                        "having a child",
                        f"{by.name} wants a child and {other.name} does not, or not now. They talk about it honestly.",
                        random.choice(
                            (
                                "I want a child with you. There, I said it.",
                                "I looked at the little ones today, and I thought, what about us?",
                            )
                        ),
                        "child",
                    )
                )
        return askings

    def questions(self, engine: Any) -> Dict[str, str]:
        """The same for a language model, which answers for the one who has doubts."""
        return {
            asking.other: f"{asking.by} wants a child with {asking.other}. Does {asking.other} want one too?"
            for asking in self.askings(engine)
        }

    def thought(self, agent: Any, engine: Any) -> str:
        partner = engine._living().get(agent.romantic_partner)
        if (
            not partner
            or partner.name not in {b.name for pair in self._couples(engine) for b in pair}
            or self._cannot(agent, partner, engine)
        ):
            return ""
        wants = self.wish(agent, engine) >= 0.5
        if wants and self.wish(partner, engine) < 0.5:
            return f"How do I tell {partner.name} that I want a child?"
        return "Maybe this year there will be three of us." if wants and not agent.family.get("children") else ""

    def describe_wish(self, agent: Any, engine: Any) -> str:
        """Fits after the name."""
        partner = engine._living().get(agent.romantic_partner)
        if engine.family_manager.is_agent_pregnant(agent.name):
            return "expects a child"
        if not partner or partner.relationships.get(agent.name) != "spouse" or self._cannot(agent, partner, engine):
            return ""
        wants, too = self.wish(agent, engine) >= 0.5, self.wish(partner, engine) >= 0.5
        if wants:
            return f"hopes for a child with {partner.name}" if too else f"wants a child, but {partner.name} is not sure"
        return f"is not sure about having a child, but {partner.name} wants one" if too else ""

    def waiting_for_child(self, agent: Any, engine: Any, day: int) -> bool:
        since = self.hoping_since.get(_pair(agent.name, agent.romantic_partner or ""))
        return since is not None and day - since > LONG

    def _couples(self, engine: Any) -> List[Any]:
        return [
            c for c in engine.love_romance_system.married_couples(engine.agents) if c[0].whereabouts == c[1].whereabouts
        ]

    @staticmethod
    def _cannot(a: Any, b: Any, engine: Any) -> bool:
        return not engine.family_manager.can_reproduce(a, b, engine.world.current_day)[0]

    # In the evening

    def evening(self, engine: Any) -> List[Dict[str, Any]]:
        day = engine.world.current_day
        news = self._talk_it_over(engine, day)
        for a, b in self._couples(engine):
            key = _pair(a.name, b.name)
            hoping = self.readiness(a, b, engine) == 1.0 and not self._cannot(a, b, engine)
            if hoping and key not in self.hoping_since:
                self.hoping_since[key] = day
                news.append(_news("child_wish", [a.name, b.name], f"{a.name} and {b.name} hope for a child", 0.55))
                for agent, other in ((a, b), (b, a)):
                    agent.memory.store_memory(
                        f"{other.name} and I want a child", 0.85, "hopeful", memory_type="relationship"
                    )
            elif not hoping:
                self.hoping_since.pop(key, None)
        return news + self._move_in(engine, day)

    def _talk_it_over(self, engine: Any, day: int) -> List[Dict[str, Any]]:
        life, living = engine.daily_life, engine._living()
        asked = {(a.by, a.other) for c in life.all_circumstances.values() for a in c.askings if a.about == "child"}
        for by, other in sorted(asked):
            if by not in living or other not in living:
                continue
            if not any(
                talk.occasion == "child" and {by, other} == set(talk.participants) for talk in life.conversations
            ):
                continue
            self.last_talk[by] = self.last_talk[other] = day
            plan = life.plans.get(other)
            if plan and plan.decides is not None:
                moved = 0.3 if plan.decides else -0.1
            else:
                moved = random.uniform(-0.05, 0.2)
            self.talked[other] = min(0.5, max(-0.3, self.talked.get(other, 0.0) + moved))
            if moved < 0:
                self.talked[by] = max(-0.3, self.talked.get(by, 0.0) - 0.05)
            yes = self.wish(living[other], engine) >= 0.5
            living[by].memory.store_memory(
                f"{other} wants a child too" if yes else f"{other} does not want a child, not yet",
                0.8,
                "happy" if yes else "sad",
                memory_type="relationship",
            )
        return []

    # A roof

    def hut_of(self, agent: Any, living: Dict[str, Any]) -> Optional[int]:
        """The hut someone lives in, or None for a tent or a place in somebody else's."""
        owners = self.owners.get(agent.village, [])
        for hut, owner in enumerate(owners):
            if owner == agent.name:
                return hut
        for hut, owner in enumerate(owners):
            if owner in living and agent in household(living[owner], list(living.values())):
                return hut
        return None

    def needs_roof(self, agent: Any, engine: Any, living: Dict[str, Any]) -> bool:
        civilisation = engine.settlements.villages[agent.village].civilisation
        if not civilisation.knows("huts") or int(civilisation.homes) >= HUTS or self.hut_of(agent, living) is not None:
            return False
        partner = living.get(agent.romantic_partner)
        family = partner is not None and partner.village == agent.village
        return (family or agent.age >= 22) and not (
            partner and any(s.kind == "home" for s in engine.struggles.of(partner.name))
        )

    def build_own(self, agent: Any, engine: Any, day: int) -> Optional[Dict[str, Any]]:
        """A hut someone built with their own hands is theirs."""
        civilisation = engine.settlements.villages[agent.village].civilisation
        owners = self._owners(agent.village, civilisation)
        if int(civilisation.homes) < HUTS:
            civilisation.homes = min(HUTS, civilisation.homes + 1)
            owners = self._owners(agent.village, civilisation)
        if None not in owners:
            return None
        owners[owners.index(None)] = agent.name
        self.last_move[agent.village] = day
        partner = engine._living().get(agent.romantic_partner)
        together = f" and {partner.name}" if partner and partner.village == agent.village else ""
        agent.memory.store_memory("I built us a home with my own hands", 0.95, "proud", memory_type="life_milestone")
        engine._leave_mark(agent.name, "solved", "building a home")
        text = f"{agent.name} finished a hut with their own hands" + (
            f", and moves in with {partner.name}" if together else " and moves in"
        )
        return _news("home", [agent.name] + ([partner.name] if together else []), text, 0.75)

    def _owners(self, village: int, civilisation: Any) -> List[Optional[str]]:
        count = min(HUTS, int(civilisation.homes)) if civilisation.knows("huts") else 0
        owners = self.owners.setdefault(village, [])
        owners.extend([None] * (count - len(owners)))
        del owners[count:]
        return owners

    def _move_in(self, engine: Any, day: int) -> List[Dict[str, Any]]:
        """Empty huts go to those who need them most, a family before anyone else."""
        news, living = [], engine._living()
        for village in engine.settlements.villages:
            owners = self._owners(village.id, village.civilisation)
            for hut, owner in enumerate(owners):
                if owner and (owner not in living or living[owner].village != village.id):
                    owners[hut] = self._heir(owner, engine, village.id, owners)
            if None not in owners or day - self.last_move.get(village.id, -DAYS_BETWEEN_MOVES) < DAYS_BETWEEN_MOVES:
                continue
            people = engine.settlements.residents(engine.agents, village.id)
            waiting = [agent for agent in people if agent.age >= ADULT and self.hut_of(agent, living) is None]
            if not waiting:
                continue
            first = max(waiting, key=lambda agent: self._need(agent, people, engine))
            owners[owners.index(None)] = first.name
            self.last_move[village.id] = day
            names = [first.name] + [other.name for other in household(first, people) if other.age >= ADULT]
            text = f"{' and '.join(names)} {'move' if len(names) > 1 else 'moves'} out of the tent and into a hut"
            news.append(_news("home", names, text, 0.6))
            for name in names:
                living[name].memory.store_memory(
                    "I sleep under a real roof now", 0.8, "happy", memory_type="life_milestone"
                )
        return news

    @staticmethod
    def _heir(owner: str, engine: Any, village: int, owners: List[Optional[str]]) -> Optional[str]:
        """Whoever lived there with them, the partner or a grown child, stays."""
        gone = next((agent for agent in engine.agents if agent.name == owner), None)
        people = [
            a for a in engine.settlements.residents(engine.agents, village) if a.age >= ADULT and a.name not in owners
        ]
        near = [
            a
            for a in people
            if gone and (gone.relationships.get(a.name) == "spouse" or owner in a.family.get("parents", []))
        ]
        return near[0].name if near else None

    @staticmethod
    def _need(agent: Any, people: List[Any], engine: Any) -> float:
        with_them = household(agent, people)
        built = engine.skill_system.practice.get(agent.name, {}).get("build", 0.0)
        return (
            2.0 * sum(other.age < ADULT for other in with_them)
            + 1.5 * bool(with_them)
            + (agent.age > 55)
            + 0.02 * built
        )

    # Parting

    def part(self, engine: Any, names: List[str], reason: str, day: int) -> Optional[Dict[str, Any]]:
        """Some couples do not survive a grudge."""
        a, b = (engine._living().get(name) for name in names)
        if not a or not b or a.romantic_partner != b.name or random.random() < 0.4:
            return None
        engine.love_romance_system.separate(a, b, day)
        self.hoping_since.pop(_pair(a.name, b.name), None)
        for agent, other in ((a, b), (b, a)):
            agent.life_satisfaction = max(0.0, agent.life_satisfaction - 0.15)
            agent.emotion, agent.emotion_intensity = "heartbroken", 0.8
            agent.memory.store_memory(
                f"{other.name} and I are no longer together", 0.95, "sad", memory_type="relationship"
            )
            engine._leave_mark(agent.name, "heartbreak", f"parting from {other.name}")
        return _news(
            "separation", names, f"{a.name} and {b.name} go separate ways, after all that talk about {reason}", 0.85
        )


def _pair(a: str, b: str) -> str:
    return "|".join(sorted((a, b)))


def _news(kind: str, people: List[str], text: str, importance: float) -> Dict[str, Any]:
    return {"type": kind, "people": people, "news": text, "importance": importance}
