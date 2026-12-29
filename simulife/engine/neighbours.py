"""
How villages get on with each other.

There is nothing to manage while everyone lives around one fire. Once some have left to
start a village of their own, people walk over to see the ones they miss, to fetch what
runs short or out of curiosity, and sleep there. All that connects two villages comes from
these visits: news, trade, teaching, promises, disputes, and sometimes somebody who stays.
"""

import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .civilisation import DISCOVERIES
from .daily_life import CLOSE, FAMILY, HOSTILE, average, change_resource, relationship, trait

GROWN = 16
DAYS_BETWEEN_VISITS = 20  # for one person
MOST_VISITORS = 2  # from one village on one day
STOCKS = {"food": "food", "materials": "wood", "tools": "tools"}
MUCH_MORE = 0.2  # how far apart the stores are before someone asks for a share
DAYS_UNTIL_A_TALK = 12  # nobody wants to hear about peace right after a dispute
DISPUTES = ("who may hunt in the forest between them", "the fish that no longer come upstream", "a debt nobody wrote down")
CALM = {"wise", "patient", "kind", "diplomatic", "empathetic", "gentle"}


@dataclass
class Bond:
    trust: float = 0.5
    visits: int = 0
    trades: int = 0
    agreed: Optional[int] = None  # the day they promised to help each other
    dispute: Optional[str] = None
    disputed_since: int = 0
    last_contact: int = -1000


@dataclass
class Journey:
    name: str
    origin: int
    goal: int
    why: str = ""  # empty on the way home


@dataclass
class Neighbours:
    bonds: Dict[str, Bond] = field(default_factory=dict)  # "0|1"
    last_visit: Dict[str, int] = field(default_factory=dict)
    today: List[Journey] = field(default_factory=list)

    def bond(self, a: int, b: int) -> Bond:
        return self.bonds.setdefault("|".join(str(number) for number in sorted((a, b))), Bond())

    def heard_of(self, village: int, day: int) -> List[int]:
        """The villages whose latest news has reached this one."""
        return [village] + [
            other
            for key, bond in self.bonds.items()
            for one, other in (map(int, key.split("|")), map(int, reversed(key.split("|"))))
            if one == village and day - bond.last_contact <= 2
        ]

    # In the morning

    def goal_of(self, agent: Any, agents: List[Any], lived_in: List[Any]) -> Optional[int]:
        """Where someone would go if they went: to where most of the people they love live."""
        others = [village.id for village in lived_in if village.id != agent.village]
        if not others:
            return None
        dear = {number: 0.0 for number in others}
        for other in agents:
            if other.is_alive and other.village in dear and relationship(agent, other) in CLOSE:
                dear[other.village] += 3 if other.name == agent.romantic_partner else 1
        return max(others, key=lambda number: (dear[number], -abs(number - agent.village)))

    def can_go(self, agent: Any, season: str, day: int) -> bool:
        return (
            agent.age >= GROWN
            and agent.health > 0.5
            and agent.energy > 0.3
            and season != "winter"
            and agent.guest_of is None
            and day - self.last_visit.get(agent.name, -DAYS_BETWEEN_VISITS) >= DAYS_BETWEEN_VISITS
        )

    def set_out(
        self, agents: List[Any], lived_in: List[Any], chosen: Dict[str, bool], season: str, day: int
    ) -> List[Journey]:
        """Yesterday's guests go home and others set out. `chosen` holds those for whom a language model decided."""
        self.today = []
        for agent in agents:
            if agent.is_alive and agent.guest_of is not None:
                if agent.guest_of != agent.village:
                    self.today.append(Journey(agent.name, agent.guest_of, agent.village))
                agent.guest_of = None
        returning = {journey.name for journey in self.today}
        if len(lived_in) < 2:
            return self.today
        leaving = {village.id: 0 for village in lived_in}
        for agent in random.sample(agents, len(agents)):
            if not agent.is_alive or agent.name in returning or not self.can_go(agent, season, day):
                continue
            goal = self.goal_of(agent, agents, lived_in)
            if goal is None or leaving[agent.village] >= MOST_VISITORS:
                continue
            chance, why = self._wish_to_go(agent, goal, agents)
            if not chosen.get(agent.name, random.random() < chance):
                continue
            leaving[agent.village] += 1
            self.last_visit[agent.name] = day
            agent.guest_of = goal
            self.today.append(Journey(agent.name, agent.village, goal, why))
        return self.today

    def _wish_to_go(self, agent: Any, goal: int, agents: List[Any]) -> Tuple[float, str]:
        there = [other for other in agents if other.is_alive and other.village == goal]
        home = [other for other in agents if other.is_alive and other.village == agent.village]
        dear = [other for other in there if relationship(agent, other) in CLOSE]
        reasons = {"to see how they live there": 0.004 + 0.008 * bool({"curious", "adventurous"} & set(agent.traits))}
        if dear:
            closest = max(dear, key=lambda other: (other.name == agent.romantic_partner, relationship(agent, other) in FAMILY))
            reasons[f"to see {closest.name}"] = 0.05 if closest.name == agent.romantic_partner else 0.006 * min(4, len(dear))
        for stock, title in STOCKS.items():
            if average(home, stock) < min(0.65, average(there, stock) - MUCH_MORE):
                reasons[f"to ask for {title}"] = 0.05
        bond = self.bond(agent.village, goal)
        if bond.dispute and CALM & set(agent.traits):
            reasons["to end the dispute"] = 0.03
        return sum(reasons.values()), max(reasons, key=reasons.get)

    # In the evening

    def live_on(self, agents: List[Any], settlements: Any, day: int) -> List[Dict[str, Any]]:
        """What today's visits led to. Every event has the village it happened in."""
        living = {agent.name: agent for agent in agents if agent.is_alive}
        events = []
        for journey in self.today:
            guest = living.get(journey.name)
            if not journey.why or not guest or guest.guest_of != journey.goal:
                continue
            bond = self.bond(journey.origin, journey.goal)
            hosts = [a for a in living.values() if a.village == journey.goal and a.guest_of is None]
            home = [a for a in living.values() if a.village == journey.origin]
            if not hosts:
                continue
            here, there = settlements.villages[journey.goal], settlements.villages[journey.origin]
            bond.visits += 1
            bond.last_contact = day
            bond.trust += 0.03 * (0.6 - bond.trust)  # visits alone make acquaintances, not allies
            events.append(
                {
                    "type": "first_visit" if bond.visits == 1 else "visit",
                    "people": [guest.name],
                    "village": here.id,
                    "news": f"{guest.name} walked over from {there.name} to {here.name} {journey.why}",
                }
            )
            events += self._settle(bond, guest, hosts, here, there, day)
            if not bond.dispute:
                events += self._trade(bond, guest, home, hosts, here, there, day)
                events += self._teach(bond, guest, hosts, here, there, day)
                events += self._stay(guest, hosts, home, here, there)
        return events

    def _settle(self, bond, guest, hosts, here, there, day) -> List[Dict[str, Any]]:
        if bond.dispute:
            calm = bool(CALM & set(guest.traits)) + any(CALM & set(host.traits) for host in hosts)
            if day - bond.disputed_since < DAYS_UNTIL_A_TALK or random.random() >= 0.1 + 0.2 * calm:
                bond.trust = max(0.0, bond.trust - 0.04)
                return []
            over, bond.dispute = bond.dispute, None
            bond.trust = min(1.0, bond.trust + 0.15)
            news = f"{there.name[:1].upper()}{there.name[1:]} and {here.name} no longer argue about {over}, after {guest.name} came to talk"
            return [{"type": "settled", "people": [guest.name], "village": here.id, "news": news, "made": True}]
        rivals = [host for host in hosts if relationship(guest, host) in HOSTILE]
        chance = 0.02 * (1.3 - bond.trust) * (1 + 2 * bool(rivals)) * (0.4 if bond.agreed is not None else 1)
        if random.random() >= chance:
            return []
        bond.dispute, bond.disputed_since = random.choice(DISPUTES), day
        bond.trust = max(0.0, bond.trust - 0.2)
        host = random.choice(rivals or hosts)
        news = f"{guest.name} and {host.name} shouted at each other over {bond.dispute}, and now the villages keep apart"
        return [{"type": "dispute", "people": [guest.name, host.name], "village": here.id, "news": news}]

    @staticmethod
    def _trade(bond, guest, home, hosts, here, there, day) -> List[Dict[str, Any]]:
        """Whoever has plenty gives to those who run short, and gets something back if there is anything to give."""
        lacks = [stock for stock in STOCKS if average(home, stock) < min(0.65, average(hosts, stock) - MUCH_MORE)]
        if not lacks:
            return []
        lack = min(lacks, key=lambda stock: average(home, stock))
        offers = [stock for stock in STOCKS if stock != lack and average(home, stock) > 0.5]
        offer = max(offers, key=lambda stock: average(home, stock) - average(hosts, stock), default=None)
        amount = 0.15
        pairs = [(hosts, home, lack)] + ([(home, hosts, offer)] if offer else [])
        for givers, takers, stock in pairs:
            for agent in givers:
                change_resource(agent, stock, -amount * min(1.0, len(takers) / len(givers)))
            for agent in takers:
                change_resource(agent, stock, amount * min(1.0, len(givers) / len(takers)))
        bond.trades += 1
        bond.trust = min(1.0, bond.trust + 0.08)
        change = f" for {STOCKS[offer]}" if offer else " and asked nothing in return"
        news = f"{here.name[:1].upper()}{here.name[1:]} gave {guest.name} {STOCKS[lack]}{change} to take back to {there.name}"
        events = [{"type": "trade", "people": [guest.name], "village": here.id, "news": news}]
        if bond.agreed is None and bond.trades >= 3 and bond.trust >= 0.6:
            bond.agreed = day
            news = f"{there.name[:1].upper()}{there.name[1:]} and {here.name} promised to help each other whenever one runs short"
            events.append({"type": "agreement", "people": [guest.name], "village": here.id, "news": news, "made": True})
        return events

    @staticmethod
    def _teach(bond, guest, hosts, here, there, day) -> List[Dict[str, Any]]:
        """Guests show what is done differently at home, or see something they have never seen."""
        ways = [(guest.name, there, here)] + [(random.choice(hosts).name, here, there)]
        for teacher, knowing, learning in ways:
            new = [found["id"] for found in knowing.civilisation.known if found["id"] in learning.civilisation.within_reach()]
            if new and random.random() < 0.25 * (0.5 + bond.trust):
                learning.civilisation.learn_from(new[0], teacher, day, knowing.name)
                title = DISCOVERIES[new[0]].title.lower()
                news = f"{teacher} from {knowing.name} showed people from {learning.name} how it is done: {title}"
                return [{"type": "teaching", "people": [teacher], "village": learning.id, "news": news}]
        return []

    @staticmethod
    def _stay(guest, hosts, home, here, there) -> List[Dict[str, Any]]:
        """Someone alone at home may find that their people are here now."""
        if guest.romantic_partner or any(guest.name in a.family.get("parents", []) and a.age < GROWN for a in home):
            return []
        dear_here = sum(relationship(guest, other) in CLOSE for other in hosts)
        dear_there = sum(relationship(guest, other) in CLOSE for other in home)
        if sum(a.age >= GROWN for a in home) <= 4 or dear_here <= dear_there + 1:
            return []
        if random.random() >= 0.08 + 0.1 * (trait(guest, "openness") - 0.5):
            return []
        guest.village, guest.guest_of = here.id, None
        news = f"{guest.name} stays in {here.name}, because most of their friends live there now"
        return [{"type": "move", "people": [guest.name], "village": here.id, "news": news, "made": True}]
