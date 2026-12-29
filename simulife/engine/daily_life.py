"""
Daily life: what everyone does and says in one day.

Each living agent works twice. A language model decides what they do when one is
configured (see decision_maker.py). Otherwise, and whenever it gives no usable
answer, they choose by what the village lacks, what they are good at and what they
want. In between they meet and talk, and in the evening
everyone gathers around the fire to eat. Work and meals change the agents' real
resources, health and energy; talks become memories and shape relationships.

Conversations are written by a language model when one is configured (see
dialogue_writer.py). Otherwise they are composed here from the agents' actual
goals, moods, relationships, work and recent events.
"""

import math
import random
from collections import Counter
from dataclasses import asdict, dataclass, field, replace
from typing import Any, Dict, List, Optional, Tuple

from ..agents.llm_integration import MockLLMProvider, ModelError, UnusableAnswer
from .beasts import DID_MYSELF, TELLING
from .civilisation import Civilisation
from .decision_maker import DAYS_BETWEEN_AIMS, Plan, plan_day
from .dialogue_writer import WrittenTalk, write_day
from .settlements import Settlements
from .skies import sky_of
from .troubles import in_first_person

FAMILY = {"family", "sister", "brother", "mother", "father", "son", "daughter", "parent", "child", "sibling"}
HOSTILE = {"rival", "enemy", "suspicious", "potential threat"}
CLOSE = FAMILY | {"friend", "old friend", "close friend", "best friend", "partner", "spouse", "ally", "mentor"}

FIRST_WORK = (7.0, 11.0)
MIDDAY_TALK = (11.75, 13.75)
SECOND_WORK = (14.25, 16.75)
AFTERNOON_TALK = (17.0, 18.75)
CAMPFIRE = (19.25, 21.75)
EVENINGS = ("campfire", "roof", "awning")  # where people eat, depending on the weather
UNDER_AN_AWNING = 7  # how many have room under one

TALKING_AGE = 4


@dataclass(frozen=True)
class Work:
    location: str
    does: str  # "Lara ..."
    did: str  # "I ..."
    skills: Tuple[str, ...] = ()
    goals: Tuple[str, ...] = ()
    effects: Dict[str, float] = field(default_factory=dict)  # shared by the village


WORK = {
    "water": Work(
        "river",
        "carries water from the river",
        "carried water up from the river",
        ("survival", "athletics"),
        ("provide",),
        {"water": 0.50},
    ),
    "well": Work(
        "village_center",
        "draws water from the well",
        "drew water from the well",
        ("survival", "athletics"),
        ("provide",),
        {"water": 0.60},
    ),
    "hunt": Work(
        "forest",
        "hunts",
        "went hunting",
        ("survival", "exploration", "combat"),
        ("provide", "explore"),
        {"food": 0.26},
    ),
    "forage": Work(
        "forest",
        "gathers berries and mushrooms",
        "gathered berries in the forest",
        ("herbalism", "survival"),
        ("provide",),
        {"food": 0.24},
    ),
    "fish": Work(
        "river", "fishes in the river", "went fishing", ("survival", "exploration"), ("provide",), {"food": 0.24}
    ),
    "farm": Work(
        "fields",
        "tends the crops",
        "worked in the fields",
        ("crafting", "herbalism"),
        ("provide", "resources"),
        {"food": 0.28},
    ),
    "wood": Work(
        "forest",
        "chops firewood",
        "chopped firewood",
        ("combat", "athletics", "crafting"),
        ("provide", "homes"),
        {"materials": 0.30},
    ),
    "build": Work(
        "village_center",
        "repairs the huts",
        "worked on the huts",
        ("crafting", "strategy"),
        ("homes", "protect"),
        {"shelter": 0.30, "materials": -0.10},
    ),
    "craft": Work(
        "village_center",
        "makes tools",
        "made a few new tools",
        ("crafting",),
        ("homes", "resources"),
        {"tools": 0.20, "materials": -0.08},
    ),
    "herbs": Work(
        "forest",
        "looks for healing herbs",
        "searched for healing herbs",
        ("healing", "herbalism"),
        ("heal", "ancient"),
        {"medicine": 0.05},
    ),
    "explore": Work(
        "mountains",
        "explores the mountain paths",
        "explored the mountain paths",
        ("exploration", "athletics"),
        ("explore", "discover", "ancient"),
        {"knowledge": 0.10},
    ),
    "study": Work(
        "village_center",
        "studies old writings",
        "studied the old writings",
        ("research", "wisdom", "observation", "storytelling"),
        ("learn", "ancient", "understand", "lead"),
        {"knowledge": 0.15},
    ),
    "guard": Work(
        "village_center",
        "keeps watch over the village",
        "kept watch over the village",
        ("combat", "strategy", "leadership"),
        ("protect", "lead"),
        {},
    ),
    "care": Work("village_center", "looks after the wounded", "looked after the wounded", ("healing",), ("heal",), {}),
    "visit": Work("road", "is on the way", "walked a long way", (), (), {}),
    "rest": Work("village_center", "rests at home", "rested for a while", ("meditation",), ("peace",), {}),
}

# What someone's character draws them to
DRAWN_TO = {
    "adventurous": ("explore", "hunt"),
    "restless": ("explore", "hunt"),
    "curious": ("study", "explore"),
    "brave": ("hunt", "explore"),
    "protective": ("guard", "build"),
    "cautious": ("guard", "wood"),
    "suspicious": ("guard",),
    "practical": ("build", "craft", "wood"),
    "patient": ("fish", "farm", "craft"),
    "kind": ("herbs", "forage"),
    "gentle": ("herbs", "forage"),
    "empathetic": ("herbs",),
    "wise": ("study",),
    "withdrawn": ("explore", "fish"),
    "competitive": ("hunt", "craft"),
    "ambitious": ("guard", "craft"),
    "proud": ("hunt", "craft"),
    "loyal": ("water", "well", "farm"),
}

SEASON_HARVEST = {"spring": 1.0, "summer": 1.2, "autumn": 1.3, "fall": 1.3, "winter": 0.75}


@dataclass
class Activity:
    agent: str
    kind: str
    location: str
    start: float
    end: float
    description: str
    conversation: Optional[str] = None
    village: int = 0  # where it happens, or where a walk ends
    came_from: Optional[int] = None  # the village a walk began in
    whom: Optional[str] = None  # who is looked after
    cover: str = ""  # "hide" over the head, or "roof" for those who are out of the weather
    act: str = ""  # what it looks like, if that does not follow from the kind of work


@dataclass
class Conversation:
    id: str
    participants: List[str]
    location: str
    start: float
    end: float
    topic: str
    tone: str
    lines: List[Dict[str, str]]
    by_model: bool = False
    bond: str = "same"  # whether it brought them "closer" or left them "colder", if a model wrote it
    village: int = 0
    occasion: str = ""  # why they came together, such as "council", or "" for an ordinary talk


@dataclass
class Gathering:
    """People who come together for a purpose."""

    occasion: str
    participants: List[str]
    topic: str
    spark: str  # what it is about, for a language model
    lines: List[Tuple[str, str]]  # what they say without one
    evening: bool = False  # by the fire instead of at noon


@dataclass
class Try:
    """What someone tries out this afternoon, see struggles.py."""

    way: str  # fits after "tries"
    work: str
    helper: Optional[str] = None
    idea: Optional[str] = None  # the discovery it may lead to
    first: str = ""  # what they had in mind, if a language model thought of something better

    def __post_init__(self) -> None:
        self.first = self.first or self.way


@dataclass
class Asking:
    """Someone who goes to another person today to win them for something."""

    by: str
    other: str
    topic: str
    spark: str
    words: str
    about: str = ""  # "help" or "child", or "" for something they want to begin together


@dataclass
class Circumstances:
    """What the rest of the simulation knows about people that shapes their day."""

    quarrels: List[Any] = field(default_factory=list)  # see conflict_system.py
    turning_points: Dict[str, List[str]] = field(default_factory=dict)  # name -> what brought them there
    callings: Dict[str, str] = field(default_factory=dict)  # name -> "hunter"
    changes: Dict[str, str] = field(default_factory=dict)  # name -> how life last changed them
    stories: List[str] = field(default_factory=list)  # what they tell each other by the fire
    drawn_to: Dict[str, List[str]] = field(default_factory=dict)  # name -> work that serves what they live for
    purposes: Dict[str, str] = field(default_factory=dict)  # name -> what they live for, after "lives to"
    questions: Dict[str, str] = field(default_factory=dict)  # name -> what they have to make up their mind about
    askings: List[Asking] = field(default_factory=list)
    gatherings: List[Gathering] = field(default_factory=list)
    tries: Dict[str, Try] = field(default_factory=dict)  # name -> what they try out today
    struggles: Dict[str, List[Any]] = field(default_factory=dict)  # name -> what they rack their brains over
    minds: Dict[str, str] = field(default_factory=dict)  # name -> the same in words, with what they believe
    beliefs: Dict[str, List[str]] = field(default_factory=dict)  # name -> what they believe
    customs: List[str] = field(default_factory=list)  # what people here keep up together
    hears_of: Optional[List[int]] = None  # the villages whose news people here know, or None for all
    village: str = ""  # its name, once there is more than one
    neighbours: List[str] = field(default_factory=list)  # what they know about the other villages
    dangers: List[str] = field(default_factory=list)  # what they know about the animals around them
    troubles: List[Any] = field(default_factory=list)  # what has come over the village, see hardships.py
    encounters: List[Any] = field(default_factory=list)  # with animals, today, see wild_animals.py

    def quarrel_of(self, *people: str) -> Optional[Any]:
        return next((quarrel for quarrel in self.quarrels if set(quarrel.people) == set(people)), None)

    def asking_between(self, *people: str) -> Optional[Asking]:
        return next((asking for asking in self.askings if {asking.by, asking.other} == set(people)), None)


class DailyLife:
    wild: Optional[Any] = None  # the animals around, see wild_animals.py
    hardships: Optional[Any] = None  # the weather and what else comes over people, see hardships.py

    def __init__(
        self,
        civilisation: Optional[Civilisation] = None,
        settlements: Optional[Settlements] = None,
        neighbours: Optional[Any] = None,  # see neighbours.py
    ):
        self.civilisation = civilisation or Civilisation()  # of the village that is living its day
        self.settlements = settlements or Settlements(self.civilisation)
        self.neighbours = neighbours
        self.village = 0
        self.today, self.season = 0, "spring"
        self.done: Dict[str, str] = {}  # what kept people from their work today, fits after "I"
        self.discoveries: List[Dict[str, Any]] = []  # what people found out on the last day, and in which village
        self.activities: List[Activity] = []
        self.conversations: List[Conversation] = []
        self.model: Optional[str] = None  # the language model asked for the last day, if any
        self.model_problem: Optional[str] = None  # why it did not write that day
        self.reachable = True  # whether it answers at all
        self.plans: Dict[str, Plan] = {}  # what the model decided for the last day, by name
        self.plan_problem: Optional[str] = None  # why it did not decide that day
        self.tried: Dict[str, Try] = {}  # what people tried out on the last day, by name
        self.aims_since: Dict[str, int] = {}  # when someone last found a new aim
        self.circumstances = Circumstances()  # of the village that is living its day
        self.all_circumstances: Dict[int, Circumstances] = {}  # by village

    def live_day(self, world: Any, agents: List[Any]) -> List[Dict[str, Any]]:
        """Play out one day in every village. Returns the conversations in the engine's interaction format."""
        self.activities, self.conversations, self.discoveries = [], [], []
        self.plans, self.plan_problem, self.tried = {}, None, {}
        self.model, self.model_problem, self.reachable = None, None, True
        self.today, self.season = world.current_day, world.season
        people = [agent for agent in agents if agent.is_alive]
        if not people:
            return []

        provider = self._model_of(people)
        lived_in = [village for village in self.settlements.lived_in if self._present(people, village.id)]
        for village in lived_in:
            self._enter(village)
            if provider and not self._let_model_decide(provider, world, self._present(people, village.id), people):
                provider = None
        # Somebody may arrive today where nobody was this morning.
        journeys = self._set_out(world, people, self.settlements.lived_in)
        for village in self.settlements.lived_in:
            self._enter(village)
            here = self._present(people, village.id)
            if here and not self._live_in_village(world, here, journeys, provider):
                provider = None
        self._enter(self.settlements.villages[0])

        return [
            {
                "participants": talk.participants,
                "type": "debate" if talk.tone == "hostile" else "conversation",
                "description": f"{' and '.join(talk.participants)} talk about {talk.topic}",
                "location": talk.location,
            }
            for talk in self.conversations
        ]

    @staticmethod
    def _present(people: List[Any], village: int) -> List[Any]:
        return [agent for agent in people if agent.whereabouts == village]

    def _enter(self, village: Any) -> None:
        self.village, self.civilisation = village.id, village.civilisation
        self.circumstances = self.all_circumstances.get(village.id, self.circumstances)

    def _set_out(self, world: Any, people: List[Any], lived_in: List[Any]) -> Dict[str, Any]:
        """Who is on the road between two villages this morning, by name."""
        if self.neighbours is None:
            return {}
        chosen = {name: "visit" in (plan.morning, plan.afternoon) for name, plan in self.plans.items()}
        journeys = self.neighbours.set_out(people, lived_in, chosen, world.season, world.current_day)
        return {journey.name: journey for journey in journeys}

    def _live_in_village(
        self, world: Any, people: List[Any], journeys: Dict[str, Any], provider: Optional[Any]
    ) -> bool:
        """The day of everyone who is in one village. Returns whether the model can still be reached."""
        worked: Dict[str, str] = {}
        self.circumstances.encounters = []
        self.done = {}
        self._work(world, people, FIRST_WORK, worked, journeys)
        self._beware(world, people, FIRST_WORK)
        self._meet(world, people, MIDDAY_TALK, worked)
        self._work(world, people, SECOND_WORK, worked)
        self._beware(world, people, SECOND_WORK)
        self._meet(world, people, AFTERNOON_TALK, worked)
        self._gather_at_fire(world, people, worked)
        written = self._let_model_write(provider, world, people)
        self._take_away(world, people, written)
        self._share_and_recover(people)
        self._learn(world, people)
        return self.reachable

    @property
    def _talks_here(self) -> List[Conversation]:
        return [talk for talk in self.conversations if talk.village == self.village]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "activities": [asdict(activity) for activity in self.activities],
            "conversations": [asdict(conversation) for conversation in self.conversations],
        }

    # Work

    def _learn(self, world: Any, people: List[Any]) -> None:
        """What people tried today may lead to something nobody has known before."""
        work: Dict[str, List[str]] = {}
        for activity in self.activities:
            if activity.kind in WORK:
                work.setdefault(activity.agent, []).append(activity.kind)
        here = {agent.name for agent in people}
        trying = {name: tried.idea for name, tried in self.tried.items() if tried.idea and name in here}
        discovery = self.civilisation.learn_from_work(people, work, world.current_day, trying)
        if discovery:
            self.discoveries.append({**discovery, "village": self.village})
            for agent in people:
                own = agent.name == discovery["by"]
                agent.memory.store_memory(
                    f"I found out something new. {discovery['news']}" if own else discovery["news"],
                    importance=0.95 if own else 0.8,
                    emotion="proud" if own else "amazed",
                    day=world.current_day,
                    memory_type="experience",
                )

    def _beware(self, world: Any, people: List[Any], hours: Tuple[float, float]) -> None:
        """Out there, they are not alone."""
        if self.wild is None:
            return
        doing = [a for a in self.activities if a.village == self.village and (a.start, a.end) == hours]
        self.circumstances.encounters += self.wild.meet(world, self.village, people, doing, hours, self.civilisation)

    def _forced(self, people: List[Any], morning: bool, stock: Dict[str, float]) -> Dict[str, Tuple[str, ...]]:
        """What wounds, and those who have them, leave no choice about: {name: (kind, "does", "did", for whom)}."""
        if self.wild is None:
            return self._ill_and_nurses(people, {}, stock)
        forced = {}
        if min(stock["food"], stock["water"]) >= 0.25:
            for name, (hurt, how) in self.wild.care(people, self.today).items():
                first = how.partition(" ")[0]
                past = {"washes": "washed", "presses": "pressed", "sews": "sewed", "cleans": "cleaned", "binds": "bound"}
                past |= {"closes": "closed", "sucks": "sucked", "keeps": "kept", "changes": "changed"}
                own = how.replace(first, past.get(first, first), 1).replace("and binds", "and bound").replace("and ties", "and tied")
                own = own.replace("and gives", "and gave").replace("and brings", "and brought")
                forced[name] = ("care", f"sits with {hurt} and {how}", f"sat with {hurt} and {own}", hurt)
            if morning:
                for name, does in self.wild.hunters(self.village, people).items():
                    forced.setdefault(name, ("hunt", does, does.replace("goes", "went")))
        for agent in people:
            wound = self.wild.in_bed(agent.name)
            if wound:
                lies = f"with a {wound.kind} on the {wound.where}"
                forced[agent.name] = ("rest", f"lies at home {lies}", f"lay at home {lies}")
        return self._ill_and_nurses(people, forced, stock)

    def _ill_and_nurses(
        self, people: List[Any], forced: Dict[str, Tuple[str, ...]], stock: Dict[str, float]
    ) -> Dict[str, Tuple[str, ...]]:
        if self.hardships is None:
            return forced
        if min(stock["food"], stock["water"]) >= 0.2:
            for name, (ill, does, did) in self.hardships.care(people, forced).items():
                forced[name] = ("care", does, did, ill)
        for agent in people:
            ill = self.hardships.in_bed(agent.name)
            if ill and forced.get(agent.name, ("",))[0] != "rest":
                forced[agent.name] = ("rest", f"lies at home with {ill.text}", f"lay at home with {ill.text}")
        return forced

    def _troubled(self, agent: Any, hours: Tuple[float, float], worked: Dict[str, str]) -> Optional[float]:
        """What trouble demands of somebody in these hours, and from when on. None if it demands nothing."""
        job = self.hardships and self.hardships.job_of(agent.name, hours)
        if not job:
            return None
        start = max(hours[0], job.hours[0])
        agent.location = job.place
        agent.energy = max(0.0, agent.energy - 0.12)
        agent.last_action = f"{agent.name} {job.does}"
        agent.action_history = (agent.action_history + [agent.last_action])[-50:]
        agent.memory.store_memory(f"I {job.did}", importance=0.5, emotion=agent.emotion, memory_type="experience")
        self._did(agent, "crisis", job.place, (start, hours[1]), agent.last_action, act=job.act)
        self.done[agent.name] = job.did
        if start <= hours[0]:
            worked[agent.name] = "rest"
        return start

    def _work(
        self,
        world: Any,
        people: List[Any],
        hours: Tuple[float, float],
        worked: Dict[str, str],
        journeys: Optional[Dict[str, Any]] = None,
    ) -> None:
        stock = stores(people)
        healthy = min(agent.health for agent in people) > 0.7
        cold_ahead = world.season in ("autumn", "winter")
        busy: Counter = Counter()  # how many already do each kind of work
        decided = self._decided_work(people, hours == FIRST_WORK, stock, cold_ahead)
        tries = self._start_to_try(people, stock) if hours == SECOND_WORK else {}
        helped = {tried.helper: name for name, tried in tries.items() if tried.helper}
        forced = self._forced(people, hours == FIRST_WORK, stock)
        for agent in random.sample(people, len(people)):
            if journeys and agent.name in journeys:
                self._walk(agent, journeys[agent.name], hours, worked)
                continue
            must = forced.get(agent.name)
            until = hours[1]
            if not must or must[0] == "hunt":
                until = min(hours[1], start) if (start := self._troubled(agent, hours, worked)) is not None else hours[1]
                if until <= hours[0]:
                    continue
            kind = (
                must[0]
                if must
                else "rest"
                if agent.age < 6 and agent.name not in tries
                else decided.get(agent.name)
                or self._choose_work(agent, stock, worked.get(agent.name), healthy, cold_ahead, busy)
            )
            work = WORK[kind]
            does, did = must[1:3] if must else self.civilisation.manner(kind, work.does, work.did)
            whom = None if must else agent.name if agent.name in tries else helped.get(agent.name)
            if whom and self._possible(tries[whom].work, stock) and (whom == agent.name or self._can_work(agent)):
                kind, way = tries[whom].work, tries[whom].way
                work = WORK[kind]
                does = f"tries {way}" if whom == agent.name else f"helps {whom} with {way}"
                did = f"tried {way}" if whom == agent.name else f"helped {whom} with {way}"
            reaction = None
            if self.hardships and not must:
                reaction = self.hardships.react(
                    agent, kind, (hours[0], until), stock, people, agent.name in decided, self.civilisation.warmth
                )
                if reaction.stays_in:
                    self._wait_it_out(agent, reaction, worked)
                    continue
                if reaction.how:
                    does, did = f"{does} {reaction.how}", f"{did} {reaction.how}".replace("their ", "my ")
            worked[agent.name] = kind
            busy[kind] += 1
            agent.location = work.location
            agent.energy = max(0.0, min(1.0, agent.energy + (0.15 if kind == "rest" else -0.12)))
            agent.last_action = f"{agent.name} {does}"
            agent.action_history = (agent.action_history + [agent.last_action])[-50:]
            if whom != agent.name or must:  # what came of a try is remembered in the evening
                agent.memory.store_memory(f"I {did}", importance=0.3, emotion=agent.emotion, memory_type="experience")

            skill = max([skill_level(agent, name) for name in work.skills] or [0.5])
            for resource, amount in work.effects.items():
                if amount > 0:
                    amount *= (0.7 + 0.6 * skill) * (0.6 + 0.4 * agent.health) * self.civilisation.gain(kind)
                    amount *= (until - hours[0]) / (hours[1] - hours[0])
                    if reaction:
                        amount *= reaction.gain * self.hardships.gain(kind, self.village)
                if resource == "food":
                    amount *= SEASON_HARVEST.get(world.season, 1.0)
                if resource == "medicine":
                    weakest = min(people, key=lambda person: person.health)
                    weakest.health = min(1.0, weakest.health + amount)
                elif resource == "knowledge":
                    change_resource(agent, "knowledge", amount)
                else:
                    stock[resource] += amount
                    for person in people:
                        change_resource(person, resource, amount * 5 / max(5, len(people)))

            if reaction:
                for part in reaction.parts:
                    if part.out:
                        self._did(agent, kind, work.location, (part.start, part.end), f"{agent.name} {does}", cover=reaction.cover)
                    else:
                        self._shelter(agent, part)
            elif must and must[0] == "care":
                self._did(agent, "care", work.location, hours, f"{agent.name} {does}", whom=must[3])
            else:
                self._did(agent, "lie" if must and must[0] == "rest" else kind, work.location, hours, f"{agent.name} {does}")

    def _wait_it_out(self, agent: Any, reaction: Any, worked: Dict[str, str]) -> None:
        """Somebody does not go out at all in this weather."""
        worked[agent.name] = "rest"
        does = reaction.parts[0].does
        agent.location = "village_center"
        agent.energy = min(1.0, agent.energy + 0.1)
        agent.last_action = f"{agent.name} {does}"
        agent.action_history = (agent.action_history + [agent.last_action])[-50:]
        weather = reaction.parts[0].weather
        self.done[agent.name] = {"rainy": "waited for the rain to stop", "stormy": "waited for the storm to pass", "hot": "stayed out of the sun", "foggy": "waited for the fog to lift", "windy": "stayed out of the wind"}.get(weather, "stayed near the fire")
        agent.memory.store_memory(f"I {self.done[agent.name]}", 0.25, agent.emotion, memory_type="experience")
        for part in reaction.parts:
            self._shelter(agent, part)

    def _shelter(self, agent: Any, part: Any) -> None:
        place = "river" if part.act == "wade" else "village_center"
        self._did(agent, "wait", place, (part.start, part.end), f"{agent.name} {part.does}", cover="roof", act=part.act)

    def _start_to_try(self, people: List[Any], stock: Dict[str, float]) -> Dict[str, Try]:
        """Who tries something out this afternoon. When people go hungry or thirsty, it has to wait."""
        if min(stock["food"], stock["water"]) < 0.3:
            return {}
        tries = {}
        for agent in people:
            tried, plan = self.circumstances.tries.get(agent.name), self.plans.get(agent.name)
            if not tried or not (self._can_work(agent) or 5 <= agent.age < 6) or not self._possible(tried.work, stock):
                continue
            if plan and plan.tries:
                tried = replace(tried, way=plan.tries)
            tries[agent.name] = tried
        self.tried.update(tries)
        return tries

    def _did(
        self,
        agent: Any,
        kind: str,
        location: str,
        hours: Tuple[float, float],
        description: str,
        conversation: Optional[str] = None,
        came_from: Optional[int] = None,
        whom: Optional[str] = None,
        cover: str = "",
        act: str = "",
    ) -> None:
        self.activities.append(
            Activity(agent.name, kind, location, *hours, description, conversation, self.village, came_from, whom, cover, act)
        )

    def _walk(self, agent: Any, journey: Any, hours: Tuple[float, float], worked: Dict[str, str]) -> None:
        """The morning of someone who is on the way to another village, or back from it."""
        goal, home = self.settlements.name(journey.goal), journey.goal == agent.village
        does = f"walks home to {goal}" if home else f"walks to {goal} {journey.why}"
        if home and self.settlements.villages[journey.goal].founded >= self.today - 1:
            does = f"sets out for {goal} with everything they can carry"
        worked[agent.name] = "visit"
        agent.location = "road"
        agent.energy = max(0.0, agent.energy - 0.1)
        agent.last_action = f"{agent.name} {does}"
        agent.action_history = (agent.action_history + [agent.last_action])[-50:]
        agent.memory.store_memory(
            f"I {does.replace('walks', 'walked').replace('sets out', 'set out').replace('they can', 'I could')}", importance=0.5, emotion=agent.emotion, memory_type="experience"
        )
        self._did(agent, "visit", "road", hours, agent.last_action, came_from=journey.origin)

    def _decided_work(
        self, people: List[Any], morning: bool, stock: Dict[str, float], cold_ahead: bool
    ) -> Dict[str, str]:
        """What the model chose, as far as it is possible. When something vital runs out, some have to go and get it."""
        decided = {}
        for agent in people:
            plan = self.plans.get(agent.name)
            kind = plan and (plan.morning if morning else plan.afternoon)
            if kind and kind != "visit" and self._can_work(agent) and self._possible(kind, stock):
                decided[agent.name] = kind
        needed = {"water": 0.4, "food": 0.4, **({"materials": 0.25, "shelter": 0.4} if cold_ahead else {})}
        for resource, least in needed.items():
            providers = [name for name, kind in decided.items() if WORK[kind].effects.get(resource, 0) > 0]
            missing = math.ceil(len(people) / 5) - len(providers)
            # Those who follow habit see the need themselves, so only what is decided has to give way.
            if stock[resource] < least and missing > 0:
                idle = [
                    name for name, kind in decided.items() if not any(WORK[kind].effects.get(r, 0) > 0 for r in needed)
                ]
                for name in random.sample(idle, min(missing, len(idle))):
                    del decided[name]
        return decided

    @staticmethod
    def _can_work(agent: Any) -> bool:
        return agent.age >= 6 and agent.energy >= 0.2 and agent.health >= 0.25

    def _possible(self, kind: str, stock: Dict[str, float]) -> bool:
        return self.civilisation.possible(kind) and all(
            amount >= 0 or stock.get(resource, 0) >= -amount for resource, amount in WORK[kind].effects.items()
        )

    def _choose_work(
        self,
        agent: Any,
        stock: Dict[str, float],
        previous: Optional[str],
        healthy: bool,
        cold_ahead: bool,
        busy: Counter,
    ) -> str:
        wants = " ".join([agent.current_goal or "", *agent.goals]).lower()
        scores = {}
        for kind, work in WORK.items():
            if kind in ("visit", "care") or not self.civilisation.possible(kind):
                continue
            score = random.uniform(0, 0.5)
            score += 0.8 * max([skill_level(agent, name) for name in work.skills] or [0])
            score += 0.5 * any(word in wants for word in work.goals)
            for resource, amount in work.effects.items():
                if resource in stock and amount > 0:
                    # People repair huts and stack firewood before the cold comes
                    enough = 0.9 if cold_ahead and resource in ("shelter", "materials") else 0.7
                    lack = max(0.0, enough - stock[resource])
                    score += lack * (5 if resource in ("food", "water") else 2)
                elif resource == "medicine" and healthy:
                    score -= 0.6
                elif resource in stock and stock[resource] < -amount:
                    score -= 5  # not enough materials
            if self.wild:
                score -= self.wild.shies_from(agent.name, work.location, self.season)
            score += 0.35 * (kind in self.circumstances.drawn_to.get(agent.name, ()))
            score += 0.25 * any(kind in DRAWN_TO.get(name, ()) for name in agent.traits)
            if kind == previous:
                score -= 0.6
            score -= 0.35 * busy[kind]  # people spread out over what there is to do
            scores[kind] = score
        scores["rest"] = 0.2 if self._can_work(agent) else 2.5
        return max(scores, key=scores.get)

    def _share_and_recover(self, people: List[Any]) -> None:
        """A shared meal evens out food and water, and a night's sleep restores the well fed."""
        for resource in ("food", "water"):
            share = average(people, resource)
            for agent in people:
                agent.personal_resources[resource] = share
        for agent in people:
            agent.location = "village_center"
            agent.energy = min(1.0, agent.energy + 0.25)
            if min(agent.personal_resources["food"], agent.personal_resources["water"]) >= 0.4:
                agent.health = min(1.0, agent.health + 0.03)
                if agent.emotion == "suffering":
                    agent.emotion, agent.emotion_intensity = "relieved", 0.5

    # Meeting and talking

    def _meet(self, world: Any, people: List[Any], hours: Tuple[float, float], worked: Dict[str, str]) -> None:
        """Pair people up. Close friends and outgoing people find each other more often."""
        free = sorted(self._talkers(people, hours), key=lambda agent: -trait(agent, "extraversion") - random.random())
        if hours == MIDDAY_TALK:
            self._come_together(world, free, hours, worked)
            self._ask_along(world, free, hours, worked)
            self._meet_as_planned(world, free, hours, worked)
        while free:
            speaker = free.pop(0)
            if not free or (random.random() > 0.55 + 0.45 * trait(speaker, "extraversion")):
                self._rest(speaker, hours)
                continue
            partner = max(free, key=lambda other: self._drawn_to(speaker, other) + random.random())
            free.remove(partner)
            self._talk_where_they_are(world, speaker, partner, hours, worked)

    def _drawn_to(self, agent: Any, other: Any) -> float:
        """People keep clear of those they quarrel with, though a village is small."""
        return closeness(agent, other) - (0.4 if self.circumstances.quarrel_of(agent.name, other.name) else 0)

    def _meet_as_planned(self, world: Any, free: List[Any], hours: Tuple[float, float], worked: Dict[str, str]) -> None:
        """Whoever decided to look for someone finds them, unless somebody else was faster."""
        wishes = {agent.name: self.plans[agent.name].meet for agent in free if agent.name in self.plans}
        for agent in [agent for agent in free if wishes.get(agent.name) == "nobody"]:
            free.remove(agent)
            self._rest(agent, hours)
        by_name = {agent.name: agent for agent in free}
        # Those who look for each other come first.
        for seeker in sorted(free, key=lambda agent: wishes.get(wishes.get(agent.name)) != agent.name):
            sought = by_name.get(wishes.get(seeker.name))
            if seeker in free and sought in free:
                free.remove(seeker)
                free.remove(sought)
                self._talk_where_they_are(world, seeker, sought, hours, worked)

    def _come_together(self, world: Any, free: List[Any], hours: Tuple[float, float], worked: Dict[str, str]) -> None:
        """A council, a lesson or whatever else people meet for today."""
        for gathering in self.circumstances.gatherings:
            present = [agent for agent in free if agent.name in gathering.participants]
            if gathering.occasion == "crisis" and len(present) > 1:  # with whoever is there
                gathering.participants = [name for name in gathering.participants if name in {agent.name for agent in present}]
            if gathering.evening or len(present) < len(gathering.participants):
                continue
            for agent in present:
                free.remove(agent)
            by_name = {agent.name: agent for agent in present}
            order = [by_name[name] for name in gathering.participants]
            self._talk(world, order, "village_center", hours, worked, gathering)

    def _ask_along(self, world: Any, free: List[Any], hours: Tuple[float, float], worked: Dict[str, str]) -> None:
        """Whoever wants to win someone for an idea goes to them."""
        by_name = {agent.name: agent for agent in free}
        for asking in self.circumstances.askings:
            a, b = by_name.get(asking.by), by_name.get(asking.other)
            if a in free and b in free:
                free.remove(a)
                free.remove(b)
                self._talk_where_they_are(world, a, b, hours, worked)

    def _talk_where_they_are(
        self, world: Any, a: Any, b: Any, hours: Tuple[float, float], worked: Dict[str, str]
    ) -> None:
        self._talk(world, [a, b], a.location if a.location == b.location else "village_center", hours, worked)

    def _rest(self, agent: Any, hours: Tuple[float, float]) -> None:
        agent.location = "village_center"
        agent.energy = min(1.0, agent.energy + 0.08)
        wound = self.wild and self.wild.in_bed(agent.name)
        ill = self.hardships and self.hardships.in_bed(agent.name)
        does = f"lies at home with a {wound.kind} on the {wound.where}" if wound else f"lies at home with {ill.text}" if ill else "takes a quiet break"
        self._did(agent, "lie" if wound or ill else "rest", "village_center", hours, f"{agent.name} {does}", cover=self._cover(hours))

    def _cover(self, hours: Tuple[float, float]) -> str:
        return "roof" if self.hardships and self.hardships.seeks_cover(hours) else ""

    def _gather_at_fire(self, world: Any, people: List[Any], worked: Dict[str, str]) -> None:
        talkers = self._talkers(people, CAMPFIRE)
        if talkers:
            feast = next((gathering for gathering in self.circumstances.gatherings if gathering.evening), None)
            place = self.hardships.evening_place(self.village) if self.hardships else "campfire"
            if place == "awning" and len(talkers) > UNDER_AN_AWNING:
                # Nobody has a roof for all of them. Everyone stays with those they are close to.
                while talkers:
                    host = talkers[0]
                    size = math.ceil(len(talkers) / math.ceil(len(talkers) / UNDER_AN_AWNING))
                    circle = sorted(talkers, key=lambda other: (other is not host, -self._drawn_to(host, other)))[:size]
                    talkers = [agent for agent in talkers if agent not in circle]
                    self._talk(world, circle, place, CAMPFIRE, worked)
                return
            self._talk(world, talkers, place, CAMPFIRE, worked, feast)

    def _talkers(self, people: List[Any], hours: Tuple[float, float]) -> List[Any]:
        """Those old enough to talk. The smallest ones rest at home meanwhile."""
        lying = {agent.name for agent in people if self._lies_down(agent, hours)}
        for agent in people:
            if agent.age < TALKING_AGE or agent.name in lying:
                self._rest(agent, hours)
        return [agent for agent in people if agent.age >= TALKING_AGE and agent.name not in lying]

    def _lies_down(self, agent: Any, hours: Tuple[float, float]) -> bool:
        """Those with deep wounds are only carried to the fire once the worst is over."""
        ill = self.hardships and self.hardships.in_bed(agent.name)
        if ill:
            return True
        wound = self.wild and self.wild.in_bed(agent.name)
        return bool(wound) and (hours != CAMPFIRE or wound.depth > 2 and wound.left > 0.8)

    def _talk(
        self,
        world: Any,
        people: List[Any],
        location: str,
        hours: Tuple[float, float],
        worked: Dict[str, str],
        gathering: Optional[Gathering] = None,
    ) -> None:
        group = location in EVENINGS
        names = [agent.name for agent in people]
        relation = "" if len(people) < 2 else relationship(people[0], people[1])
        tone = "warm" if group or gathering or relation in CLOSE else "hostile" if relation in HOSTILE else "neutral"
        quarrel = None if group or gathering else self.circumstances.quarrel_of(*names)
        asking = None if group or gathering else self.circumstances.asking_between(*names)
        if gathering:
            topic = gathering.topic
            lines = [{"speaker": name, "text": text} for name, text in gathering.lines if name in names]
        else:
            if quarrel:
                tone = "hostile"
            news = latest_event(world, self.circumstances.hears_of)
            if self.circumstances.encounters:
                news = f"{self.circumstances.encounters[-1].news}."
            writer = Dialogue(
                world, people, worked, tone, self.civilisation, quarrel and quarrel.reason, news, self.circumstances, self.tried
            )
            writer.done, writer.weather = self.done, self.hardships.at(hours[0]) if self.hardships else world.weather
            topic, lines = writer.campfire() if group else writer.asking(asking) if asking else writer.pair()
        talk = Conversation(
            f"day{world.current_day}-talk{len(self.conversations) + 1}",
            names,
            location,
            *hours,
            topic=topic,
            tone=tone,
            lines=lines,
            village=self.village,
            occasion=gathering.occasion if gathering else (asking.about or "asking") if asking else "",
        )
        self.conversations.append(talk)
        for agent in people:
            agent.location = "village_center" if group else location
            self._did(agent, "talk", location, hours, "", talk.id, cover=self._cover(hours))

    # What a language model adds

    @staticmethod
    def _model_of(people: List[Any]) -> Optional[Any]:
        providers = [agent.brain.provider for agent in people]
        return next((p for p in providers if not isinstance(p, MockLLMProvider)), None)

    def _let_model_decide(self, provider: Any, world: Any, people: List[Any], everyone: List[Any]) -> bool:
        """Have the model plan the day here. Returns whether it can be reached, so a dead line is not tried twice."""
        self.model = getattr(provider, "model", type(provider).__name__)
        stock = stores(people)
        work = {
            kind: self.civilisation.manner(kind, work.does, work.did)[0]
            for kind, work in WORK.items()
            if kind not in ("visit", "care") and self._possible(kind, stock)
        }
        goals = self._visits(world, people, everyone)
        if goals:
            work["visit"] = f"walks to {' or '.join(sorted(set(goals.values())))}, half a day away, and sleeps there"
        try:
            plans = plan_day(provider, world, people, work, stock, self.civilisation, self.circumstances)
        except ModelError as problem:
            self.plan_problem = str(problem)
            print(f"⚠️ {self.model} did not decide what people do today. {problem}")
            if not isinstance(problem, UnusableAnswer):
                self.model_problem = str(problem)
                return False
            return True
        self.plans.update(plans)
        by_name = {agent.name: agent for agent in people}
        for name, plan in plans.items():
            agent = by_name[name]
            if plan.thought:
                agent.memory.store_memory(
                    f"I thought: {plan.thought}", 0.5, agent.emotion, world.current_day, memory_type="reflection"
                )
            if plan.aim and world.current_day - self.aims_since.get(name, -DAYS_BETWEEN_AIMS) >= DAYS_BETWEEN_AIMS:
                self.aims_since[name] = world.current_day
                agent.goals = [plan.aim] + [goal for goal in agent.goals if goal != plan.aim][:4]
                agent.current_goal = plan.aim
                agent.memory.store_memory(
                    f"From now on I want to {plan.aim}", 0.8, agent.emotion, world.current_day, memory_type="goal"
                )
        return True

    def _visits(self, world: Any, people: List[Any], everyone: List[Any]) -> Dict[str, str]:
        """Who could walk to another village today, and to which."""
        if self.neighbours is None:
            return {}
        goals = {
            agent.name: self.neighbours.goal_of(agent, everyone, self.settlements.lived_in)
            for agent in people
            if self.neighbours.can_go(agent, world.season, world.current_day)
        }
        return {name: self.settlements.name(goal) for name, goal in goals.items() if goal is not None}

    def _let_model_write(self, provider: Optional[Any], world: Any, people: List[Any]) -> Dict[str, WrittenTalk]:
        """The talks as a language model wrote them. Without a model, or if it fails, the composed lines stay."""
        talks = [talk for talk in self._talks_here if len(talk.participants) > 1]
        if provider is None or not talks:
            return {}
        thoughts = {name: plan.thought for name, plan in self.plans.items()}
        try:
            written = write_day(
                provider,
                world,
                people,
                self.activities,
                talks,
                self.civilisation.describe(),
                thoughts,
                self.circumstances,
            )
        except ModelError as problem:
            self.model_problem = str(problem)
            print(f"⚠️ {self.model} did not write today's conversations. {problem}")
            self.reachable = isinstance(problem, UnusableAnswer)
            return {}
        for talk in talks:
            if talk.id in written:
                talk.topic, talk.lines, talk.by_model = written[talk.id].topic, written[talk.id].lines, True
                talk.bond = written[talk.id].bond
        return written

    def _take_away(self, world: Any, people: List[Any], written: Dict[str, WrittenTalk]) -> None:
        """What was said becomes memories and changes how people stand with each other."""
        by_name = {agent.name: agent for agent in people}
        plans = {(activity.agent, activity.conversation): activity for activity in self.activities}
        for talk in self._talks_here:
            supper = talk.location in EVENINGS
            by_the_fire = {"campfire": "by the fire", "roof": "under the big roof"}.get(talk.location, "under the awning while it rains")
            group = supper or len(talk.participants) > 2
            told = written.get(talk.id)
            for name in talk.participants:
                others = [other for other in talk.participants if other != name]
                plans[name, talk.id].description = (
                    f"{name} eats and talks {by_the_fire}"
                    if supper
                    else f"{name} talks with {listed(others) if len(others) < 4 else 'the others'} about {talk.topic}"
                )
                if not others:
                    continue
                company = f"everyone {by_the_fire}" if supper else listed(others)
                manner = {"warm": "good", "hostile": "tense", "neutral": "polite"}[talk.tone]
                memory = f"I had a {manner} conversation with {company} about {talk.topic}"
                if told and name in told.remember:
                    memory = f"I talked with {company} about {talk.topic}. {told.remember[name]}"
                by_name[name].memory.store_memory(
                    memory,
                    importance=0.5 if talk.tone == "warm" else 0.4,
                    emotion=by_name[name].emotion,
                    day=world.current_day,
                    memory_type="relationship",
                )
            if not group:
                a, b = (by_name[name] for name in talk.participants)
                for agent, other in ((a, b), (b, a)):
                    if told:
                        self._change_bond(agent, other, told.bond)
                    else:
                        self._shape_relationship(agent, other, talk.tone)

    @staticmethod
    def _change_bond(agent: Any, other: Any, bond: str) -> None:
        """One talk only sometimes changes a relationship, and never who is family or a partner."""
        current = relationship(agent, other)
        step = step_bond(current, bond)
        if step != current and random.random() < (0.4 if bond == "closer" else 0.25):
            agent.relationships[other.name] = step

    @staticmethod
    def _shape_relationship(agent: Any, other: Any, tone: str) -> None:
        """Talking slowly turns strangers into friends, and sometimes softens a rivalry."""
        current = relationship(agent, other)
        kindness = (trait(agent, "agreeableness") + trait(other, "agreeableness")) / 2
        if current == "stranger" and random.random() < 0.5:
            agent.relationships[other.name] = "acquaintance"
        elif current == "acquaintance" and random.random() < 0.3 * kindness:
            agent.relationships[other.name] = "friend"
        elif tone == "hostile" and random.random() < 0.08 * kindness:
            agent.relationships[other.name] = "acquaintance"


class Dialogue:
    """Composes spoken lines out of what is true for the speakers right now."""

    def __init__(
        self,
        world: Any,
        people: List[Any],
        worked: Dict[str, str],
        tone: str,
        civilisation: Optional[Civilisation] = None,
        quarrel: Optional[str] = None,
        news: Optional[str] = None,
        circumstances: Optional[Circumstances] = None,
        tried: Optional[Dict[str, Try]] = None,
    ):
        self.circumstances = circumstances or Circumstances()
        self.tried = tried or {}  # what they have tried out today
        self.done: Dict[str, str] = {}  # what kept them from their work, fits after "I"
        self.weather = world.weather
        self.news = news  # the latest thing people here have heard
        self.civilisation = civilisation or Civilisation()
        self.world, self.people, self.worked, self.tone = world, people, worked, tone
        self.quarrel = quarrel  # what the two are quarrelling about
        self.lines: List[Dict[str, str]] = []

    def say(self, agent: Any, *options: str) -> None:
        said = {line["text"] for line in self.lines}
        fresh = [option for option in options if option not in said] or list(options)
        self.lines.append({"speaker": agent.name, "text": random.choice(fresh)})

    def pair(self) -> Tuple[str, List[Dict[str, str]]]:
        a, b = self.people
        self._greet(a, b)
        topics = [self._goal, self._work, self._weather] + [self._weather] * 2 * bool(sky_of(self.weather).rough > 0.4)
        if self.circumstances.troubles:
            topics += [self._trouble] * 5
        if self._encounter_of(a, b):
            topics = [self._beast] * 12
        if self.quarrel:
            topics = [self._quarrel]
        if self.tone != "hostile" and self.civilisation.hunch([self.worked[a.name]]):
            topics += [self._hunch] * 2
        if self.tone != "hostile" and self._on_their_mind(a):
            topics += [self._struggle] * 4
        if self.tone != "hostile" and self.circumstances.beliefs.get(a.name):
            topics.append(self._belief)
        if min(a.health, b.health) < 0.5:
            topics = [self._health] * 2 + topics
        if self._latest_event():
            topics.append(self._event)
        if average(self.people, "food") < 0.35 or average(self.people, "water") < 0.35:
            topics = [self._shortage] * 2 + topics
        topic = random.choice(topics)(a, b)
        self._part(b, a)
        return topic, self.lines

    def campfire(self) -> Tuple[str, List[Dict[str, str]]]:
        order = sorted(self.people, key=lambda agent: -trait(agent, "extraversion") - random.random() * 0.6)
        if len(order) == 1:
            self.say(order[0], "It is very quiet here now.", "I still talk to them, you know. By the fire.")
            return "being alone", self.lines
        host, second, *others = order
        self.say(
            host,
            *(
                ["Come closer, there is still a dry place here.", "Listen to that rain. Pass me the bowl.", "Shake yourself outside, not over the food."]
                if self.weather in ("rainy", "stormy")
                else ["Come, sit. The food is hot.", "Move closer, there is room for everyone.", "Another day done. Sit down, eat."]
            ),
        )
        self.say(
            second,
            f"I {self._did(second)} today. My legs feel it.",
            f"I {self._did(second)}. I could eat all of this myself.",
        )
        trier = next((agent for agent in others if agent.name in self.tried), None)
        if trier:
            self.say(host, f"{trier.name}, what were you doing out there today?", f"And you, {trier.name}? I saw you with your sleeves rolled up.")
            self.say(trier, f"I tried {self.tried[trier.name].way}. Do not ask.", f"I tried {self.tried[trier.name].way}. We will see.")
        event = self._latest_event()
        trouble = next(iter(self.circumstances.troubles), None)
        met = max(self.circumstances.encounters, key=lambda one: one.ending in ("hurt", "killed"), default=None)
        if met:
            topic = f"{met.name or met.text}"
            self._tell_of(met, host)
        elif trouble:
            topic = trouble.title
            self.say(host, *trouble.said)
        elif event:
            topic = "recent events"
            self.say(host, f"Have you all heard? {event}")
        elif average(self.people, "food") < 0.35:
            topic = "how little food is left"
            self.say(host, "We need to talk about food. The stores are nearly empty.")
        else:
            topic = "their hopes"
            self.say(host, f"One day I will {infinitive(host)}. You will all see.")
        for agent in others:
            there = met and met.of(agent.name)
            answers = trouble.answers if trouble and not met and random.random() < 0.5 else self._opinion(agent, topic)
            self.say(agent, *(TELLING[there["did"]] if there and agent is not host else answers))
        self.say(second, *self._opinion(second, topic))
        self.say(host, "Sleep well, all of you.", *(["Let the fire burn low. Good night."] if self.weather not in ("rainy", "stormy") else ["Maybe it is dry tomorrow. Good night."]), "Rest now. Tomorrow is early.")
        return topic, self.lines

    def _greet(self, a: Any, b: Any) -> None:
        relation = relationship(a, b)
        if self.tone == "hostile":
            self.say(a, f"{b.name}. I did not expect you here.", f"Still following me around, {b.name}?")
            self.say(b, "I go where I please.", "Say what you came to say.")
        elif relation in FAMILY:
            self.say(a, f"There you are, {b.name}. Have you eaten?", f"{b.name}, walk with me a little.")
            self.say(b, "Always looking after me.", "Gladly. I missed you today.")
        elif relation == "stranger":
            self.say(a, f"We have not really talked. I am {a.name}.", "I have seen you around. Do you mind company?")
            self.say(b, f"I am {b.name}. Please, sit.", f"{b.name}. Company sounds good.")
        else:
            self.say(a, f"Good to see you, {b.name}.", f"{b.name}! Do you have a moment?")
            self.say(b, f"For you, always, {a.name}.", "Of course. I needed a break.")

    def _part(self, a: Any, b: Any) -> None:
        if self.tone == "hostile":
            self.say(a, "We are done here.", "Remember what I said.", "Then stay out of my way.")
        else:
            self.say(
                a,
                "I should get back. See you at the fire.",
                f"Thank you, {b.name}. This helped.",
                "Let us talk again tomorrow.",
            )

    def _encounter_of(self, *people: Any) -> Optional[Any]:
        """The meeting with an animal that one of them was in today."""
        names = {agent.name for agent in people}
        return next((one for one in self.circumstances.encounters if names & {p["name"] for p in one.people}), None)

    def _tell_of(self, met: Any, host: Any) -> None:
        """By the fire, whoever was there has to tell it."""
        names = [person["name"] for person in met.people]
        teller = next((agent for name in names for agent in self.people if agent.name == name and agent is not host), None)
        self.say(host, f"{met.news}.", "Before anybody eats: you all saw what happened today.")
        if teller:
            self.say(host, f"{teller.name}, tell us how it was.", f"{teller.name}. From the beginning.")
            self.say(teller, f"{DID_MYSELF[met.of(teller.name)['did']].format(other=names[0])}. {random.choice(TELLING[met.of(teller.name)['did']])}")

    def _beast(self, a: Any, b: Any) -> str:
        """One of them stood in front of an animal this morning. Nothing else matters now."""
        met = self._encounter_of(a, b)
        there, other = (a, b) if met.of(a.name) else (b, a)
        what, mine, theirs = met.name or met.text, met.of(there.name), met.of(other.name)
        first = met.people[0]["name"]
        if self.tone == "hostile":
            self.say(other, f"I heard about {what}. You look as if it had eaten your tongue.")
            self.say(there, "You were not there.", "Go out there yourself, then we can talk.")
            return what
        if theirs:
            self.say(other, "My hands are still shaking. Look.", "Are you all right? Really?")
            self.say(there, *TELLING[mine["did"]])
            if mine["did"] in ("shields", "comes") and other.name == first:
                self.say(other, "You could have died. For me.", "I will not forget that. Not ever.")
                self.say(there, "You would have done the same.", "Do not talk about it. Just stay in sight tomorrow.")
            elif mine["did"] == "runs" and there.name != first:
                self.say(other, "You were gone. I turned around, and you were gone.", "I do not blame you. I only wish you had stayed.")
                self.say(there, "I know. I will hear that every night.", "I was so afraid that I forgot you. I am sorry.")
            else:
                self.say(other, *TELLING[theirs["did"]])
        else:
            self.say(other, f"Is it true? {what[:1].upper()}{what[1:]}?", "You are as white as snow. What happened?")
            self.say(there, f"{DID_MYSELF[mine['did']].format(other=first)}. {random.choice(TELLING[mine['did']])}")
            self.say(other, "Sit down. Drink something. You are here now.", "You are not going out there alone again, do you hear me?")
        if mine["hurt"]:
            self.say(there, f"It only hurts when I breathe. A {mine['wound']}, they say.", "I keep seeing its teeth.")
            self.say(other, "Let me look at it.", "It will be a scar to tell stories about.")
        else:
            self.say(there, "It looked at me. I cannot explain it. It really looked at me.", "And tomorrow somebody has to go out there again.")
        return what

    def _goal(self, a: Any, b: Any) -> str:
        self.say(
            a,
            f"I keep thinking about it. I want to {infinitive(a)}.",
            f"Nothing matters more to me than to {infinitive(a)}.",
        )
        if self.tone == "hostile":
            self.say(b, "You? That will never happen.", "And who will pay the price for that?")
            self.say(a, "Watch me.", "You sound afraid of it.")
        else:
            self.say(b, *self._opinion(b, "hopes"))
            self.say(a, f"And you? Still hoping to {infinitive(b)}?")
            self.say(b, "Every single day.", "Slowly. But yes.")
        return f"wanting to {infinitive(a)}"

    def _work(self, a: Any, b: Any) -> str:
        self.say(a, f"I {self._did(a)} earlier. What about you?")
        self.say(b, f"I {self._did(b)}. {self._tired(b)}")
        if self.tone == "hostile":
            self.say(a, "Is that all? I did more before breakfast.")
        else:
            self.say(a, "We would be lost without you.", "Next time, call me. I will help.")
        return "the day's work"

    def _did(self, agent: Any) -> str:
        if agent.name in self.done:
            return self.done[agent.name]
        kind = self.worked[agent.name]
        return self.civilisation.manner(kind, WORK[kind].does, WORK[kind].did)[1]

    def _hunch(self, a: Any, b: Any) -> str:
        """Before a discovery comes somebody with a strange idea."""
        self.say(a, self.civilisation.hunch([self.worked[a.name]]))
        self.say(b, "You think too much. Eat something.", "Nobody has ever done that.", "Show me. I want to see it.")
        self.say(a, "Maybe it is foolish. I will try it anyway.", "Give me a few more days. You will see.")
        return "a strange idea"

    def _on_their_mind(self, agent: Any) -> Optional[Any]:
        """What someone would talk about. Not whom they love, or whom they cannot stand."""
        open_ones = self.circumstances.struggles.get(agent.name, [])
        return next((one for one in open_ones if one.kind not in ("love", "peace", "friend")), None)

    def _struggle(self, a: Any, b: Any) -> str:
        """Somebody racks their brains, and the other has an opinion about that."""
        one = self._on_their_mind(a)
        question = in_first_person(one.question)
        last = one.attempts[-1] if one.attempts else None
        if one.kind == "grief":
            self.say(a, f"I still turn around when I hear steps. Then I remember that {one.about} is gone.", f"Tell me something about {one.about}. Anything.")
            self.say(b, "I miss them too.", "It does not get smaller. We get bigger around it, they say.")
            self.say(a, "Stay a little.", "Nobody else says the name any more.")
            return f"{one.about}, who is gone"
        if last is None:
            self.say(a, f"Do you ever wonder {question}?", f"Something will not leave me alone: {question}.")
        elif last.well:
            self.say(a, f"I tried {last.way}, and {last.came}.")
        else:
            self.say(a, f"I tried {last.way}, but {last.came}.")
        doubting = {"practical", "suspicious", "bitter", "cautious", "proud"} & set(b.traits)
        if one.kind == "riddle":
            known = self.circumstances.beliefs.get(b.name, [])
            self.say(b, *(["Nobody knows that. Eat."] if doubting else ["I used to ask that too.", "What do you think it is?"]))
            self.say(a, "But somebody has to know.", "I will keep asking.")
            if known:
                self.say(b, f"I tell you what I believe. {known[-1][:1].upper()}{known[-1][1:]}.")
        elif doubting:
            self.say(b, "And if it cannot be done?", "Others have tried that before you, you know.", "Leave it. You look tired.")
            self.say(a, "Then at least I know." if not one.sworn else "I will not leave it. Not ever.", "Maybe you are right. Maybe not.")
        else:
            self.say(b, "Then you know one way that is wrong. That is something.", "Show me tomorrow. Four eyes see more.", "Do not stop now. You are close.")
            self.say(a, "You really think so?", "One more try, then. For you.", "I needed to hear that.")
        return question

    def _belief(self, a: Any, b: Any) -> str:
        belief = random.choice(self.circumstances.beliefs[a.name])
        self.say(a, f"I am sure of it now. {belief[:1].upper()}{belief[1:]}.")
        others = [other for other in self.circumstances.beliefs.get(b.name, []) if other != belief]
        self.say(b, *([f"No. {others[0][:1].upper()}{others[0][1:]}."] if others and random.random() < 0.5 else ["How can you know that?", "I like that. I hope you are right.", *self._opinion(b, "hopes")]))
        self.say(a, "Think about it when you cannot sleep.", "You do not have to believe me.")
        return "what they believe"

    def _quarrel(self, a: Any, b: Any) -> str:
        self.say(
            a, f"It is still about {self.quarrel}, is it not?", f"I have not forgotten. You know what I mean, {b.name}."
        )
        self.say(b, "You started this.", "I have nothing more to say about it.", "Then say you were wrong.")
        self.say(a, "Never.", "I am tired of it too, you know.", "Not before you do.")
        return self.quarrel

    def _weather(self, a: Any, b: Any) -> str:
        sky = sky_of(self.weather)
        if sky.remarks:
            self.say(a, *sky.remarks)
            self.say(b, *sky.answers)
            return {"rainy": "the rain", "stormy": "the storm", "snowy": "the snow", "icy": "the ice", "cold": "the cold", "windy": "the wind", "hot": "the heat", "foggy": "the fog"}[self.weather]
        remark = {
            "winter": "The cold gets into everything these days.",
            "spring": "Everything is turning green again.",
            "summer": "These long warm evenings, I could live in them.",
        }.get(self.world.season, "The leaves are falling. Winter is not far.")
        self.say(a, remark)
        self.say(
            b,
            "We should store more wood, to be safe.",
            "My grandmother could read the sky. I just guess.",
            "I like it. It makes me feel small, in a good way.",
        )
        return "the weather"

    def _trouble(self, a: Any, b: Any) -> str:
        """Something has come over all of them, and they talk about it wherever they meet."""
        trouble = random.choice(self.circumstances.troubles)
        self.say(a, *trouble.said)
        self.say(b, *trouble.answers)
        self.say(a, *(["Look at us. We are still here."] if trouble.handled else [line for line in trouble.said] + ["What if nothing helps?"]))
        self.say(b, *self._opinion(b, "recent events"))
        return trouble.title

    def _health(self, a: Any, b: Any) -> str:
        weak, other = (a, b) if a.health < b.health else (b, a)
        if self.tone == "hostile":
            self.say(other, "You look weak. Does everyone know?")
            self.say(weak, "I am still standing, am I not?")
        else:
            self.say(other, f"{weak.name}, you look pale. Tell me the truth, how are you?")
            self.say(weak, "Tired. My whole body aches.", "I have been better. Do not tell the others.")
            self.say(other, "Then you rest, and I take your share of the work.")
        return f"{weak.name}'s health"

    def _shortage(self, a: Any, b: Any) -> str:
        what = "food" if average(self.people, "food") < average(self.people, "water") else "water"
        self.say(a, f"We are running out of {what}. I counted twice.")
        self.say(b, "Then tomorrow that comes first.", "I know. I went to sleep hungry again.")
        return f"running out of {what}"

    def _event(self, a: Any, b: Any) -> str:
        self.say(a, f"Did you hear? {self._latest_event()}")
        self.say(b, *self._opinion(b, "recent events"))
        return "recent events"

    def asking(self, asking: Asking) -> Tuple[str, List[Dict[str, str]]]:
        """Someone wants to win the other for an idea. The answer comes later."""
        a, b = sorted(self.people, key=lambda agent: agent.name != asking.by)
        self.say(a, f"{b.name}, walk a few steps with me. Not here.", f"{b.name}, I have to ask you something.")
        self.say(a, asking.words)
        if asking.about == "help":
            self.say(b, "You? Asking me? Then it must be hard.", "Show me what you have so far.", "Two heads, then. Let me see it.")
            self.say(a, "Do not laugh when you see it.", "I would not ask if I knew what else to do.")
            self.say(b, "I will come and look.", "Tomorrow, when the light is good.")
            return asking.topic, self.lines
        if asking.about == "child":
            self.say(b, "I am not sure I would be good at it.", "Now? With everything there is to do?", "I have thought about it too. It frightens me.")
            self.say(a, "It frightens me as well.", "I do not need an answer today.")
            self.say(b, "Hold my hand and let me think.", "Ask me again when the days are longer.")
            return asking.topic, self.lines
        self.say(b, *self._opinion(b, "hopes"))
        self.say(a, "You do not have to answer now.", "Sleep on it. But think about it, will you?")
        self.say(b, "I will tell you tomorrow.", "Give me the night.", "That is not a small thing you ask.")
        return asking.topic, self.lines

    def _latest_event(self) -> Optional[str]:
        return self.news

    @staticmethod
    def _tired(agent: Any) -> str:
        return "I can barely lift my arms." if agent.energy < 0.35 else "It went well."

    @staticmethod
    def _opinion(agent: Any, topic: str) -> List[str]:
        by_trait = {
            "curious": ["I want to understand why. There is always a reason.", "Tell me more. I mean it."],
            "kind": ["As long as we look after each other, I am not worried."],
            "ambitious": ["Then we should use it before someone else does.", "Good. Small lives are for small people."],
            "protective": ["I will make sure everyone stays safe.", "Whatever comes, it goes through me first."],
            "practical": ["Fine words. Who brings the wood tomorrow?", "One step after the other. That is how."],
            "loyal": ["You know I stand with you.", "We do it together or not at all."],
            "clever": ["There is more to this than it seems.", "Think two steps ahead, that is all I say."],
            "competitive": ["I could do it faster.", "Let us see who gets there first."],
            "wise": ["I have seen many seasons. This too will pass.", "Be patient. Roots grow before branches."],
            "empathetic": ["I can hear that it weighs on you.", "It is all right to be unsure."],
            "patient": ["There is time. There is always more time than we think."],
            "adventurous": ["Then let us go and see for ourselves!", "I would leave tonight if someone came along."],
            "optimistic": ["It will turn out well. I can feel it.", "See? Good things find us."],
            "restless": ["I cannot sit still when I hear that."],
            "bitter": ["Nothing good ever came of that.", "Of course. And who pays for it again?"],
            "withdrawn": ["If you say so.", "I would rather not talk about it."],
            "suspicious": ["And who told you that?", "Something about this is not right."],
            "stubborn": ["I said what I said.", "You will not change my mind."],
            "cautious": ["Let us not hurry.", "And what if it goes wrong?"],
            "brave": ["I am not afraid of it.", "Someone has to go first."],
            "proud": ["Without me it would not have come this far."],
            "gentle": ["Softly. There is no need to shout.", "Come, sit down first."],
        }
        options = [line for name in agent.traits for line in by_trait.get(name, [])]
        return options or ["I need to think about that.", "Maybe you are right."]


def latest_event(world: Any, hears_of: Optional[List[int]] = None) -> Optional[str]:
    """What people talk about: the last thing that happened in the past days, as far as they have heard of it."""
    for event in reversed(world.events[-12:]):
        known = hears_of is None or event.village is None or event.village in hears_of
        if known and event.day >= world.current_day - 2 and "aftermath" not in event.description:
            return event.description.rstrip(".") + "."
    return None


def listed(names: List[str]) -> str:
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]])) if names else "nobody"


def infinitive(agent: Any) -> str:
    return (agent.current_goal or (agent.goals or ["live in peace"])[0]).strip().rstrip(".")


def trait(agent: Any, name: str) -> float:
    return agent.personality_scores.get(name, 0.5)


def skill_level(agent: Any, name: str) -> float:
    level = agent.skills.get(name, 0.0)
    return level if isinstance(level, (int, float)) else 0.0


def relationship_word(value: Any) -> str:
    """Relationships are plain words. Some old saves hold dicts instead."""
    return str(value.get("type", "acquaintance") if isinstance(value, dict) else value).lower()


def step_bond(current: str, bond: str) -> str:
    """The next word for a relationship that gets "closer" or "colder". Family stays family."""
    if bond == "closer" and current in HOSTILE:
        return "acquaintance"
    return {
        ("closer", "stranger"): "acquaintance",
        ("closer", "acquaintance"): "friend",
        ("closer", "ally"): "friend",
        ("closer", "friend"): "close friend",
        ("colder", "close friend"): "friend",
        ("colder", "best friend"): "friend",
        ("colder", "old friend"): "friend",
        ("colder", "ally"): "acquaintance",
        ("colder", "friend"): "acquaintance",
        ("colder", "acquaintance"): "rival",
        ("colder", "stranger"): "rival",
    }.get((bond, current), current)


def relationship(agent: Any, other: Any) -> str:
    return relationship_word(agent.relationships.get(other.name, "stranger"))


def closeness(agent: Any, other: Any) -> float:
    word = relationship(agent, other)
    return 0.8 if word in CLOSE else 0.3 if word in HOSTILE else 0.4


def stores(people: List[Any]) -> Dict[str, float]:
    """What the village has, from 0 for nothing to 1 for full stores."""
    return {name: average(people, name) for name in ("food", "water", "shelter", "materials", "tools")}


def average(people: List[Any], resource: str) -> float:
    return sum(agent.personal_resources.get(resource, 0.5) for agent in people) / len(people)


def change_resource(agent: Any, resource: str, amount: float) -> None:
    agent.personal_resources[resource] = max(0.0, min(1.0, agent.personal_resources.get(resource, 0.0) + amount))
