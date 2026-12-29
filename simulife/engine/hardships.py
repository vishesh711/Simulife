"""
Weather that people feel, and the troubles that come over a village.

Rain, storms, frost and heat have hours. Whoever is outside then goes on, covers up or
runs for shelter, depending on who they are and how badly the village needs the work.
Whoever gets soaked too often falls ill, and then somebody has to look after them.

Now and then something bigger happens: the river rises, it does not rain for weeks, a
fever goes round, a home burns down. Nobody knows what helps. Two people want different
things, the others follow whoever convinces them, and in the evening they see who was
right. What worked is remembered, and the next time the village is prepared. The words
for all of this are in skies.py and ordeals.py.
"""

import math
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .ordeals import KINDS, RITE, SENDINGS, Way, way_of
from .skies import DAWN, NIGHT, OUTSIDE, WAITING, hours_of, sky_of

ADULT = 16
HOMES = 6  # places for homes around the fire
MORNING, AFTERNOON = (7.0, 11.0), (14.25, 16.75)
EVENING = (19.25, 21.75)
WET = {"rainy", "stormy"}
SHORTEST = 0.6  # hours. Nobody goes back to work for less
COUNCIL_EVERY = {"flood": 1, "wreck": 1, "fire": 1, "sickness": 2, "frost": 2, "hunger": 2, "drought": 3}
LASTS = {"flood": (5, 9), "drought": (14, 28), "frost": (5, 9), "sickness": (9, 20), "hunger": (8, 40), "wreck": (30, 30), "fire": (30, 30)}
SUDDEN = {"wreck", "fire"}  # what happens within an hour instead of over days
VALLEY = {"flood", "drought", "frost"}  # what comes over every village at once
BUILT_PER_DAY = 0.36
BED = 2  # from this depth on an illness keeps someone at home

BOLD = {"brave", "stubborn", "adventurous", "proud", "restless", "practical", "competitive", "protective"}
CAREFUL = {"cautious", "gentle", "withdrawn", "patient", "wise"}
LOUD = {"brave", "ambitious", "wise", "practical", "protective", "stubborn", "proud"}
CONTRARY = {"stubborn", "proud", "suspicious", "bitter", "competitive"}

ILLS = {
    "cough": ("a cough", 0.3),
    "fever": ("a fever", 0.17),
    "sunstroke": ("sunstroke", 0.55),
    "ankle": ("a twisted ankle", 0.2),
    "burn": ("burned hands", 0.16),
    "frostbite": ("frostbitten fingers", 0.2),
}
NURSING = {
    "fever": (("cools the forehead of {ill} with wet moss", "cooled the forehead of {ill} with wet moss"), ("holds a bowl of bitter tea to the lips of {ill}", "held a bowl of bitter tea to the lips of {ill}")),
    "sunstroke": (("pours cool water over the neck of {ill}", "poured cool water over the neck of {ill}"),),
    "ankle": (("wraps the ankle of {ill} tightly", "wrapped the ankle of {ill} tightly"),),
    "burn": (("puts honey on the burned hands of {ill}", "put honey on the burned hands of {ill}"),),
    "frostbite": (("warms the fingers of {ill} between both hands", "warmed the fingers of {ill} between both hands"),),
    "cough": (("rubs the chest of {ill} with warm fat", "rubbed the chest of {ill} with warm fat"),),
}  # fmt: skip


@dataclass
class Illness:
    kind: str
    since: int
    depth: int  # 1 is a nuisance, 2 keeps them in bed, 3 may kill
    left: float = 1.0

    @property
    def text(self) -> str:
        return ILLS[self.kind][0]


@dataclass
class Attempt:
    way: str
    by: str
    day: int
    worked: bool


@dataclass
class Ordeal:
    id: int
    kind: str
    village: int
    began: int
    ends: int
    who: List[str] = field(default_factory=list)  # whom it hit first
    home: Optional[int] = None  # the home it destroyed
    at: Optional[float] = None  # the hour in which it happened on the first day
    built: float = 0.0  # how much of the home stands again
    host: str = ""  # who took them in
    leader: str = ""
    way: str = ""  # what they do about it today, or what has helped
    rival: str = ""
    other: str = ""  # what the rival would rather do
    alone: bool = False  # whether the rival does it all the same
    followers: List[str] = field(default_factory=list)
    attempts: List[Attempt] = field(default_factory=list)
    handled: bool = False
    prepared: bool = False  # because of what they learned the last time
    met: int = -99  # the last day on which they talked about it
    over: Optional[int] = None
    story: List[Dict[str, Any]] = field(default_factory=list)  # {"day", "text"}

    @property
    def lost(self) -> List[str]:
        """What has not helped so far."""
        return [one.way for one in self.attempts if not one.worked]


@dataclass
class Job:
    """What somebody has to do because of it, instead of what they had in mind."""

    does: str
    did: str
    act: str
    place: str
    hours: Tuple[float, float]


@dataclass
class Trouble:
    """How people talk about it."""

    title: str
    said: List[str]
    answers: List[str]
    handled: bool


@dataclass
class Part:
    """A stretch of somebody's work: they carry on, or they wait until it is over."""

    start: float
    end: float
    weather: str
    out: bool
    does: str = ""  # what they do while they wait
    act: str = ""


@dataclass
class Reaction:
    parts: List[Part]
    gain: float = 1.0  # how much of the work gets done
    how: str = ""  # fits after "chops firewood"
    cover: str = ""  # "hide" over the head, or "roof"

    @property
    def stays_in(self) -> bool:
        return not any(part.out for part in self.parts)


class Hardships:
    def __init__(self) -> None:
        self.sky: List[Dict[str, Any]] = []  # today, hour by hour, see skies.hours_of
        self.weather = "clear"  # of the day that people live right now
        self.wet, self.dry = 0.0, 0.0  # days with rain and without, the older ones count less
        self.river = 0.0  # -1 is a trickle, 0 as always, 1 is over the banks
        self.quiet = 0  # days since the last trouble
        self.truth: Dict[str, List[str]] = {}  # what helps in this world
        self.ordeals: List[Ordeal] = []
        self.known: Dict[int, List[Dict[str, Any]]] = {}  # village -> {"kind", "way", "by", "day"} that has helped
        self.useless: Dict[int, Dict[str, List[str]]] = {}  # village -> kind -> what has not
        self.ills: Dict[str, Illness] = {}
        self.bodies: Dict[str, Dict[str, float]] = {}  # how wet, cold and hot people got today
        self.word: Dict[str, float] = {}  # how much weight people give to what somebody says
        self.jobs: Dict[str, List[Job]] = {}
        self.nurses: List[str] = []  # who sat with the ill today
        self.sent: List[str] = []  # what comes tomorrow because somebody watching wants it to
        self.roofless: Dict[int, int] = {}  # rainy evenings without a fire
        self.roofs: Dict[int, Dict[str, Any]] = {}  # village -> {"by", "day"}
        self.news: List[Dict[str, Any]] = []
        self.next_id = 1

    # What others want to know

    def active(self, village: Optional[int] = None) -> List[Ordeal]:
        return [one for one in self.ordeals if one.over is None and village in (None, one.village)]

    def has(self, village: int, kind: str) -> Optional[Ordeal]:
        return next((one for one in self.active(village) if one.kind == kind), None)

    def knows(self, village: int, kind: str) -> Optional[Dict[str, Any]]:
        """What has helped against this before."""
        return next((one for one in reversed(self.known.get(village, [])) if one["kind"] == kind), None)

    def at(self, hour: float) -> str:
        return next((one["weather"] for one in self.sky if one["from"] <= hour < one["to"]), self.weather)

    def during(self, hours: Tuple[float, float]) -> List[Tuple[float, float, str]]:
        spells = self.sky or [{"from": DAWN, "to": NIGHT, "weather": self.weather}]
        return [
            (max(one["from"], hours[0]), min(one["to"], hours[1]), one["weather"])
            for one in spells
            if one["to"] > hours[0] and one["from"] < hours[1]
        ]

    def in_wet(self, hours: Tuple[float, float]) -> bool:
        """Whether it rains for a good part of these hours."""
        return sum(end - start for start, end, weather in self.during(hours) if weather in WET) > 0.35 * (hours[1] - hours[0])

    def seeks_cover(self, hours: Tuple[float, float]) -> bool:
        """Whether people sit down under the hides, to stay dry or for the shade."""
        return self.in_wet(hours) or any(weather == "hot" for _, _, weather in self.during(hours))

    def in_bed(self, name: str) -> Optional[Illness]:
        ill = self.ills.get(name)
        return ill if ill and ill.depth >= BED and ill.left > 0.25 else None

    def evening_place(self, village: int) -> str:
        """Where people eat: by the fire, or out of the rain."""
        if not self.in_wet(EVENING):
            return "campfire"
        return "roof" if village in self.roofs else "awning"

    def gain(self, kind: str, village: int) -> float:
        """What a trouble leaves of the work."""
        much = 1.0
        for one in self.active(village):
            bad = 0.5 if one.handled else 1.0
            if one.kind == "drought":
                much *= 1 - bad * {"water": 0.35, "farm": 0.4, "forage": 0.3, "fish": 0.3}.get(kind, 0)
            elif one.kind == "flood":
                much *= 1 - bad * {"fish": 0.4, "farm": 0.3}.get(kind, 0)
        return much

    # The morning

    def dawn(self, engine: Any) -> List[str]:
        """The weather of the day, what comes with it, and who has to do what. Returns who died in the night."""
        day = engine.world.current_day
        self.jobs, self.bodies, self.nurses = {}, {}, []
        for village in engine.settlements.lived_in:
            if village.id not in self.known:  # people take along what they have learned
                home = 0 if village.id else None
                self.known[village.id] = [dict(one) for one in self.known.get(home, [])]
                self.useless[village.id] = {kind: list(ways) for kind, ways in self.useless.get(home, {}).items()}
        wanted, self.sent = self.sent, []
        self._make_weather(engine.world, wanted)
        self.quiet += 1
        self._begin_new(engine, wanted, day)
        dead = self._nurse(engine, day)
        for village in engine.settlements.lived_in:
            people = [agent for agent in engine._living().values() if agent.whereabouts == village.id and agent.name not in dead]
            if people:
                self._take_on(engine, village.id, people, day)
        return dead

    def _make_weather(self, world: Any, wanted: List[str]) -> None:
        asked = {"rain": "rainy", "storm": "stormy", "snow": "snowy", "fog": "foggy", "heat": "hot", "flood": "rainy", "frost": "icy", "drought": "hot", "fire": "windy"}
        kinds = {one.kind for one in self.active()}
        for wish in wanted:
            world.weather = asked.get(wish, world.weather)
        if not any(wish in asked for wish in wanted):
            if "frost" in kinds:
                world.weather = random.choice(("icy", "icy", "cold", "snowy"))
            elif "drought" in kinds:
                world.weather = random.choice(("clear", "sunny", "hot", "hot", "windy")) if world.season != "winter" else "clear"
            elif "flood" in kinds and self.river < 0.8:
                world.weather = "rainy"
            elif world.weather == "rainy" and self.wet > 9:
                world.weather = "cloudy"
        self.weather = world.weather
        self.sky = hours_of(world.weather, world.season)
        rains = world.weather in WET
        self.wet = 0.85 * self.wet + 1.5 * rains
        self.dry = 0.0 if rains or world.weather == "snowy" else self.dry + 1
        goal = 1.0 if "flood" in kinds else -1.0 if "drought" in kinds else 0.5 * min(1.0, self.wet / 7) - 0.3 * min(1.0, self.dry / 25)
        self.river += 0.45 * (goal - self.river)

    def can_come(self, season: str) -> List[Dict[str, str]]:
        """What somebody watching can send at this time of the year."""
        never = {
            "winter": {"heat", "flood", "drought", "fog", "storm", "rain"},
            "summer": {"snow", "frost", "fog"},
            "spring": {"snow", "frost"},
        }.get(season, {"snow", "frost", "heat"})
        going_on = {one.kind for one in self.active()}
        return [
            {"id": name, "title": title, "text": text}
            for name, (title, text) in SENDINGS.items()
            if name not in never and name not in going_on
        ]

    def _begin_new(self, engine: Any, wanted: List[str], day: int) -> None:
        season, weather = engine.world.season, self.weather
        villages = [village.id for village in engine.settlements.lived_in]
        begun = [wish for wish in wanted if wish in KINDS]
        for kind in begun:
            for village in villages if kind in VALLEY else villages[:1]:
                self.begin(engine, kind, village, day)
        if begun or day < 5:
            return
        # The longer nothing has happened, the more likely it is that something does.
        luck = min(4.0, self.quiet / 7) * (0.25 if self.active() else 1.0)
        chances = {
            "flood": 0.05 * (self.wet > 5.5),
            "drought": 0.03 * (self.dry > 12 and season in ("spring", "summer")),
            "frost": 0.012 * (season == "winter"),
        }
        for kind, chance in chances.items():
            if random.random() < chance * luck:
                for village in villages:
                    self.begin(engine, kind, village, day)
                return
        for village in villages:
            people = [agent for agent in engine._living().values() if agent.whereabouts == village]
            if not people:
                continue
            food = sum(agent.personal_resources.get("food", 0.5) for agent in people) / len(people)
            ill = sum(agent.name in self.ills for agent in people)
            own = {
                "wreck": (0.6 if "storm" in wanted else 0.16) * (weather == "stormy"),
                "fire": 0.02 * (weather in ("hot", "windy", "stormy") or season == "winter") * 0.6,
                "sickness": (0.004 + 0.012 * ill) * (len(people) > 5),
                "hunger": 0.35 * (food < 0.3) + 0.002 * luck * (season != "summer"),
            }
            for kind, chance in own.items():
                chance *= 0.25 if kind in SUDDEN and self.knows(village, kind) else 1
                if random.random() < chance * (1 if kind in ("hunger", "wreck") else luck):
                    self.begin(engine, kind, village, day)
                    break

    def begin(self, engine: Any, kind: str, village: int, day: int) -> Optional[Ordeal]:
        """Something comes over a village."""
        people = [agent for agent in engine._living().values() if agent.whereabouts == village]
        if self.has(village, kind) or not people:
            return None
        self.truth.setdefault(kind, random.sample([way.id for way in KINDS[kind].ways if way.id != RITE], random.choice((0, 1, 1, 1, 1, 2, 2, 2))))
        one = Ordeal(self.next_id, kind, village, day, day + random.randint(*LASTS[kind]))
        grown = [agent for agent in people if agent.age >= ADULT] or people
        if kind in SUDDEN:
            homes = {home: names for home, names in self.sleepers(engine, village).items() if self._stands(village, home)}
            if not homes:
                return None
            huts = int(engine.settlements.villages[village].civilisation.homes)
            # A tent gives way sooner than a hut.
            one.home = random.choices(list(homes), [1 if home < huts else 3 for home in homes])[0]
            one.who = homes[one.home]
            storm = next((spell["from"] for spell in self.sky if spell["weather"] == "stormy"), None)
            one.at = round(storm + random.uniform(0.5, 1.2) if kind == "wreck" and storm else random.uniform(14.7, 15.2), 2)
        elif kind == "sickness":
            one.who = [random.choice(people).name]
            self._fall_ill(one.who[0], "fever", 2, day)
            one.ends = day + random.randint(*LASTS[kind])
        else:
            one.who = [random.choice(grown).name]
        if kind == "flood":
            self.river = max(self.river, 0.55)
        if kind == "hunger":
            for agent in people:
                agent.personal_resources["food"] = min(0.24, agent.personal_resources.get("food", 0.5))
        self.next_id += 1
        self.quiet = 0
        self.ordeals = [old for old in self.ordeals if old.over is None or day - old.over < 400][-40:] + [one]
        text = random.choice(KINDS[kind].comes).format(who=_and(one.who[:3]))
        lesson = self.knows(village, kind)
        if lesson and kind not in SUDDEN:
            way = way_of(kind, lesson["way"])
        if lesson and kind not in SUDDEN and random.random() < 0.3:
            # What has helped once does not help forever.
            text += f". {way.lasting}, but this time that is not enough"
            one.attempts.append(Attempt(way.id, lesson["by"], day, False))
            others = [other.id for other in KINDS[kind].ways if other.id not in (RITE, way.id, *self.truth[kind])]
            if others and len(self.truth[kind]) < 2:
                self.truth[kind].append(random.choice(others))
        elif lesson and kind not in SUDDEN:
            one.handled, one.prepared, one.way, one.leader = True, True, way.id, lesson["by"]
            text += f". But this time they are prepared. {way.lasting}"
        one.story.append({"day": day, "text": text})
        self.news.append({"people": one.who, "type": "ordeal", "news": text, "importance": 1.0, "village": village})
        return one

    def sleepers(self, engine: Any, village: int) -> Dict[int, List[str]]:
        """Who sleeps in which of the homes. The page lays people down in the same way."""
        living = engine._living()
        residents = [agent for agent in living.values() if agent.village == village]
        homes: Dict[int, List[str]] = {}
        others = []
        for agent in residents:
            hut = engine.households.hut_of(agent, living)
            homes.setdefault(hut, []).append(agent.name) if hut is not None else others.append(agent.name)
        free = [home for home in range(HOMES) if home not in homes] or list(range(HOMES))
        for turn, name in enumerate(others):
            homes.setdefault(free[turn % len(free)], []).append(name)
        return homes

    def _stands(self, village: int, home: int) -> bool:
        return not any(one.home == home for one in self.active(village))

    # What people do about it

    def _take_on(self, engine: Any, village: int, people: List[Any], day: int) -> None:
        """Who has to do something today, and what they agree on at noon."""
        fit = [a for a in people if a.age >= 12 and a.health > 0.4 and not self._lies(engine, a.name)]
        met = False
        for one in self.active(village):
            if one.at is not None and day == one.began:
                self._come_running(one, fit)
                continue
            if one.handled:
                if one.prepared and day == one.began:
                    self._set_to_work(one, fit, way_of(one.kind, one.way), MORNING)
                elif one.home is not None and one.built < 1:
                    self._set_to_work(one, fit, way_of(one.kind, one.way), AFTERNOON)
                continue
            one.leader = one.way = one.rival = one.other = ""
            one.alone, one.followers = False, []
            grown = [agent for agent in fit if agent.age >= ADULT]
            if met or not grown or day - one.met < COUNCIL_EVERY[one.kind]:
                continue
            if day == one.began or random.random() < 0.3:
                self._be_alarmed(one, fit)
            if self._argue(one, grown, day):
                met = True
                self._set_to_work(one, fit, way_of(one.kind, one.way), AFTERNOON)

    def _lies(self, engine: Any, name: str) -> bool:
        return bool(self.in_bed(name) or engine.wild_animals.in_bed(name))

    def _give(self, name: str, job: Job) -> bool:
        """Nobody can be in two places in the same half of a day."""
        jobs = self.jobs.setdefault(name, [])
        if any(other.hours[0] < job.hours[1] and job.hours[0] < other.hours[1] for other in jobs):
            return False
        jobs.append(job)
        return True

    def _be_alarmed(self, one: Ordeal, fit: List[Any]) -> None:
        """Before anybody has a plan, some already do something."""
        ill = next((name for name in one.who if name in self.ills), None)
        for agent in random.sample(fit, min(len(fit), max(1, round(0.3 * len(fit))))):
            choices = [pair for pair in KINDS[one.kind].alarm if ill and ill != agent.name or "{ill}" not in pair[0]]
            does, act = random.choice(choices)
            does = does.format(ill=ill)
            self._give(agent.name, Job(does, _past(does), act, "river" if one.kind == "flood" and act in ("look", "tend") else "village_center", MORNING))

    def _come_running(self, one: Ordeal, fit: List[Any]) -> None:
        """A home burns, or the storm tears it down. Everybody who hears it comes."""
        slot = next((hours for hours in (MORNING, AFTERNOON) if hours[0] <= one.at < hours[1] - 0.4), None)
        if slot is None:
            return
        hours = (one.at, slot[1])
        for agent in fit:
            theirs = agent.name in one.who
            brave = bool(BOLD & set(agent.traits)) or theirs
            if not brave and random.random() > 0.7:
                continue
            if one.kind == "fire":
                does, act = random.choice((("runs with a full water skin to the burning home", "douse"), ("passes water skins from hand to hand", "douse"), ("beats at the flames with a wet hide", "douse")))
            else:
                does, act = random.choice((("holds on to what the storm has left of the home", "brace"), ("runs after the hides that fly away", "haul"), ("pulls the bedding out of the rain", "haul")))
            if theirs and agent.age < ADULT or (not brave and random.random() < 0.3):
                does, act = "stands there and cannot move", "cower"
            self._give(agent.name, Job(does, _past(does), act, "village_center", hours))

    def _voice(self, agent: Any) -> float:
        """How much weight it has when somebody speaks."""
        voice = 0.4 * agent.personality_scores.get("extraversion", 0.5) + self.word.get(agent.name, 0.0)
        return voice + 0.15 * len(LOUD & set(agent.traits)) + (0.15 if agent.age > 45 else 0)

    def _favourite(self, agent: Any, one: Ordeal, taste: float = 0.8) -> Way:
        """What somebody thinks would help, by who they are and what they have seen."""
        known, useless = self.knows(one.village, one.kind), self.useless.get(one.village, {}).get(one.kind, [])
        obstinate = bool({"stubborn", "proud"} & set(agent.traits))

        def appeal(way: Way) -> float:
            much = random.uniform(0, taste) + len(set(way.draws) & set(agent.traits)) - 0.25 * (way.id == RITE)
            much += 4 * bool(known and known["way"] == way.id)
            return much - (0.8 if obstinate else 2.5) * (way.id in one.lost) - 0.8 * (way.id in useless)

        return max(KINDS[one.kind].ways, key=appeal)

    def _argue(self, one: Ordeal, grown: List[Any], day: int) -> bool:
        """Two people want different things, and everybody else takes a side."""
        from .daily_life import closeness

        # Those who could not convince anybody twice stay silent for a while.
        speakers = sorted(grown, key=lambda agent: -self._voice(agent) - 0.6 * random.random())
        first = speakers[0]
        plan = self._favourite(first, one)
        against, other = None, None
        for agent in speakers[1:7]:
            wants = self._favourite(agent, one)
            if wants.id != plan.id:
                against, other = agent, wants
                break
        sides: Dict[str, List[str]] = {first.name: [], against.name if against else "": []}
        for agent in grown:
            if agent in (first, against):
                continue
            if not against:
                sides[first.name].append(agent.name)
                continue
            wants = self._favourite(agent, one).id
            pull = {
                speaker.name: self._voice(speaker) + closeness(agent, speaker) + 0.7 * (wants == way.id) + 0.3 * random.random()
                for speaker, way in ((first, plan), (against, other))
            }
            sides[max(pull, key=pull.get)].append(agent.name)
        leader, way, rival, rest = first, plan, against, other
        if against and len(sides[against.name]) > len(sides[first.name]):
            leader, way, rival, rest = against, other, first, plan
        one.leader, one.way, one.followers, one.met = leader.name, way.id, sides[leader.name], day
        one.rival, one.other = (rival.name, rest.id) if rival else ("", "")
        one.alone = bool(rival) and random.random() < (0.55 if CONTRARY & set(rival.traits) else 0.08)
        return True

    def _set_to_work(self, one: Ordeal, fit: List[Any], way: Way, hours: Tuple[float, float]) -> None:
        """Those who are convinced come first, the others are asked."""
        if one.rival and one.alone and not one.handled:
            own = way_of(one.kind, one.other)
            self._give(one.rival, Job(f"{own.does}, alone", f"{own.did}, alone", own.act, own.place, hours))
        needed = max(1, math.ceil(way.hands * len(fit)))
        order = {name: turn for turn, name in enumerate([one.leader, *one.followers])}
        for agent in sorted(fit, key=lambda a: order.get(a.name, 99) + 40 * (a.age < ADULT) + random.random()):
            if needed and self._give(agent.name, Job(way.does, way.did, way.act, way.place, hours)):
                needed -= 1

    def gatherings(self, village: int, people: List[Any], day: int) -> List[Any]:
        """The talk at noon in which it is decided."""
        from .daily_life import Gathering

        one = next((o for o in self.active(village) if o.met == day and o.leader and not o.handled), None)
        if not one:
            return []
        here = {agent.name: agent for agent in people}
        if one.leader not in here:
            return []
        kind, way = KINDS[one.kind], way_of(one.kind, one.way)
        listeners = [name for name in one.followers if name in here]
        doubter = next((name for name in here if name not in (one.leader, one.rival, *listeners) and here[name].age >= ADULT and not self.in_bed(name)), None)
        lines = [(listeners[0] if listeners else one.leader, random.choice(kind.dread))]
        if one.lost:
            last = way_of(one.kind, one.lost[-1])
            lines.append((one.rival or one.leader, f"We tried {last.text}. You all saw what it was good for."))
        lines.append((one.leader, way.says))
        spark = f"They have to decide what to do about {kind.title}. {one.leader} wants to try {way.text}."
        if one.rival in here:
            other = way_of(one.kind, one.other)
            lines += [(one.rival, random.choice(kind.doubts)), (one.rival, other.says)]
            spark += f" {one.rival} is against it and wants {other.text}. They argue, it gets loud, and most of the others side with {one.leader}."
            lines.append((listeners[-1] if listeners else one.leader, random.choice((f"I am with {one.leader}.", "We cannot do both. Decide.", "Talking does not make it better. Hands do."))))
        elif doubter:
            lines.append((doubter, random.choice(kind.doubts)))
        lines.append((one.leader, random.choice(("Then we begin. Now, while there is light.", "If I am wrong, you may tell me every evening until I die.", "Everybody who has two hands comes with me."))))
        if one.rival in here:
            last = "Then I do it alone." if one.alone else random.choice(("Do it, then. But remember who warned you.", "I hope that you are right. I really do.", "Good. Give me something to carry."))
            lines.append((one.rival, last))
            spark += f" {one.rival} {'walks away to do it alone' if one.alone else 'gives in'}."
        if one.lost:
            spark += f" So far they have tried {_and([way_of(one.kind, name).text for name in dict.fromkeys(one.lost)])}, and it did not help."
        order = [one.leader, *([one.rival] if one.rival in here else []), *listeners[:3], *([doubter] if doubter else [])]
        return [Gathering("crisis", list(dict.fromkeys(order)), kind.title, spark, lines)]

    def job_of(self, name: str, hours: Tuple[float, float]) -> Optional[Job]:
        return next((job for job in self.jobs.get(name, []) if job.hours[0] < hours[1] and hours[0] < job.hours[1]), None)

    # The weather during the day

    def react(self, agent: Any, kind: str, hours: Tuple[float, float], stock: Dict[str, float], people: List[Any], decided: bool, warmth: float = 0.0) -> Reaction:
        """What the weather makes of somebody's work in these hours."""
        spells = self.during(hours)
        if kind not in OUTSIDE:
            covered = self.in_wet(hours) or any(weather == "snowy" for _, _, weather in spells)
            return Reaction([Part(*hours, spells[0][2], True)], cover="roof" if covered and kind != "visit" else "")
        will = self._will(agent, kind, stock, decided)
        parts: List[Part] = []
        for start, end, weather in spells:
            sky = sky_of(weather)
            bothers = sky.rough > 0 and (sky.only is None or kind in sky.only)
            out = not bothers or will + random.uniform(-0.12, 0.12) + warmth * bool(sky.chill > 0.3) > sky.rough
            # Whoever has gone in because of the weather waits until it is really over.
            if parts and not parts[-1].out and bothers:
                out = False
            if parts and (parts[-1].out == out or end - start < SHORTEST):
                parts[-1].end = end
                parts[-1].weather = weather if sky.rough > sky_of(parts[-1].weather).rough else parts[-1].weather
            else:
                parts.append(Part(start, end, weather, out))
        if len(parts) > 1 and parts[0].end - parts[0].start < SHORTEST:
            begins = parts.pop(0).start
            parts[0].start = begins
        total, gain = hours[1] - hours[0], 0.0
        body = self.bodies.setdefault(agent.name, {"wet": 0.0, "chill": 0.0, "heat": 0.0})
        how, cover = "", ""
        for start, end, weather in spells:
            sky = sky_of(weather)
            inside = next((part for part in parts if part.start <= start < part.end), parts[-1])
            if not inside.out:
                continue
            gain += (end - start) / total * (sky.gains.get(kind, 0.85) if sky.rough else 1.0)
            for what in body:
                body[what] += getattr(sky, what) * (end - start) / 4 * (1 - 2 * warmth if what == "chill" else 1)
            if sky.rough and (sky.only is None or kind in sky.only):
                how = random.choice(sky.going_on)
                cover = "hide" if weather in WET | {"snowy"} and (agent.age >= ADULT or random.random() < 0.5) else cover
        for part in parts:
            if not part.out:
                part.does, part.act = self._wait(agent, part.weather, people)
                body["wet"] *= 0.5  # they dry by the time it is over
        return Reaction(parts, gain, how, cover)

    @staticmethod
    def _will(agent: Any, kind: str, stock: Dict[str, float], decided: bool) -> float:
        """How much it takes to make somebody stop working."""
        traits = set(agent.traits)
        will = 0.4 + min(0.3, 0.11 * len(BOLD & traits)) - min(0.2, 0.09 * len(CAREFUL & traits)) + 0.12 * decided
        needs = {"water": "water", "well": "water", "hunt": "food", "forage": "food", "fish": "food", "farm": "food", "wood": "materials", "build": "shelter"}
        lack = max(0.0, (0.3 if kind in ("wood", "build") else 0.5) - stock.get(needs.get(kind, ""), 1.0))
        will += 1.7 * lack
        will -= 0.25 * (agent.age < 12) + 0.18 * (agent.age > 60) + 0.25 * (agent.health < 0.6)
        return will

    def _wait(self, agent: Any, weather: str, people: List[Any]) -> Tuple[str, str]:
        """What somebody does until the weather lets them go on, and what the page shows."""
        traits = set(agent.traits)
        child = next((one for one in people if one.age < 10 and agent.name in one.family.get("parents", [])), None)
        fits = {
            "child": agent.age < 12,
            "parent": child is not None,
            "restless": bool({"restless", "adventurous", "competitive"} & traits),
            "brave": bool({"brave", "proud", "stubborn"} & traits),
            "afraid": agent.personality_scores.get("neuroticism", 0.5) > 0.55 or "cautious" in traits,
            "strong": 14 <= agent.age < 60 and agent.health > 0.6,
        }
        choices = [
            (does.format(child=child.name if child else ""), act)
            for who, does, act in WAITING.get(weather, WAITING["rainy"])
            if (fits.get(who, agent.age >= 12) if agent.age >= 12 else who == "child")
        ]
        return random.choice(choices or [("waits for it to pass", "huddle")])

    # The ill

    def _fall_ill(self, name: str, kind: str, depth: int, day: int) -> None:
        old = self.ills.get(name)
        if old is None or old.depth * old.left < depth:
            self.ills[name] = Illness(kind, day, depth)

    def _nurse(self, engine: Any, day: int) -> List[str]:
        """A night passes over every illness. Returns who did not live through it."""
        living, dead = engine._living(), []
        for name, ill in list(self.ills.items()):
            agent = living.get(name)
            if agent is None:
                del self.ills[name]
                continue
            epidemic = ill.kind == "fever" and self.has(agent.whereabouts, "sickness")
            pace = ILLS[ill.kind][1] * (0.7 + 0.5 * agent.personal_resources.get("food", 0.5)) / (1 + 0.35 * (ill.depth > 1))
            pace *= 1.7 if epidemic and epidemic.handled else 1
            ill.left -= pace * random.uniform(0.6, 1.4)
            if ill.depth > 1:
                agent.health = max(0.12, min(agent.health, 1 - 0.4 * ill.left * (ill.depth - 1)))
            frail = agent.age > 62 or agent.age < 3 or agent.personal_resources.get("food", 0.5) < 0.15
            if ill.depth > 2 and random.random() < (0.07 if frail else 0.012):
                dead.append(name)
                del self.ills[name]
            elif ill.left <= 0:
                del self.ills[name]
                if ill.depth > 1:
                    agent.memory.store_memory(f"I am well again after {ill.text}", 0.6, "relieved", day, memory_type="experience")
                    if ill.depth > 2:
                        self.news.append({"people": [name], "type": "healed", "news": f"{name} got up this morning and asked for food. The fever is gone", "importance": 0.8})
        return dead

    def care(self, people: List[Any], taken: Any) -> Dict[str, Tuple[str, str, str]]:
        """Who looks after which of the ill: {healer: (ill, what they do, what they did)}."""
        from .daily_life import closeness, skill_level

        caring: Dict[str, Tuple[str, str, str]] = {}
        for agent in people:
            ill = self.in_bed(agent.name)
            if not ill:
                continue
            free = [a for a in people if a.age >= ADULT and a.health > 0.4 and a.name not in caring and a.name not in taken and not self.in_bed(a.name) and a.name not in self.jobs]
            if len(free) < 3:
                break
            healer = max(free, key=lambda a: 1.2 * skill_level(a, "healing") + closeness(a, agent) + bool({"kind", "gentle", "empathetic"} & set(a.traits)) * 0.4)
            does, did = random.choice(NURSING[ill.kind])
            self.nurses.append(healer.name)
            caring[healer.name] = (agent.name, does.format(ill=agent.name), did.format(ill=agent.name))
        return caring

    # The evening

    def evening(self, engine: Any) -> List[Dict[str, Any]]:
        """What the day has done to people, and whether they have found out what helps."""
        living, day = engine._living(), engine.world.current_day
        for village in engine.settlements.lived_in:
            people = [agent for agent in living.values() if agent.whereabouts == village.id]
            if not people:
                continue
            for one in self.active(village.id):
                self._see_what_came_of_it(engine, one, people, day)
            self._get_ill_from_it(engine, village.id, people, day)
            self._want_a_roof(engine, village.id, people, day)
        for name in self.word:
            self.word[name] *= 0.997
        told, self.news = self.news, []
        return told

    def _tell(self, one: Ordeal, day: int, people: List[str], text: str, importance: float, kind: str = "ordeal") -> None:
        one.story.append({"day": day, "text": text})
        self.news.append({"people": people, "type": kind, "news": text, "importance": importance, "village": one.village})

    def _see_what_came_of_it(self, engine: Any, one: Ordeal, people: List[Any], day: int) -> None:
        living = {agent.name: agent for agent in people}
        kind = KINDS[one.kind]
        if one.at is not None and day == one.began:
            self._lose_a_home(engine, one, living, day)
            return
        worked = False
        if one.met == day and one.leader and not one.handled:
            worked = self._judge(engine, one, living, day)
        if one.home is not None and any(job.act == "rebuild" for jobs in self.jobs.values() for job in jobs):
            one.built = min(1.0, one.built + (BUILT_PER_DAY if worked or one.handled else 0.12))
        self._suffer(engine, one, people, day)
        ends = one.built >= 1 if one.home is not None else day >= one.ends
        if one.kind == "hunger":
            food = sum(agent.personal_resources.get("food", 0.5) for agent in people) / len(people)
            ends = day - one.began > 2 and food > 0.45 or ends and food > 0.3
        elif one.kind == "sickness":
            ends = day - one.began > 4 and not any(name in self.ills and self.ills[name].kind == "fever" for name in living)
        if ends:
            self._end(engine, one, living, kind, day)

    def _judge(self, engine: Any, one: Ordeal, living: Dict[str, Any], day: int) -> bool:
        """By the evening everybody can see whether it helped."""
        way, truth = way_of(one.kind, one.way), self.truth[one.kind]
        worked = way.id in truth and random.random() < 0.85
        one.attempts.append(Attempt(way.id, one.leader, day, worked))
        helpers = [name for name, jobs in self.jobs.items() if name in living and any(job.does == way.does for job in jobs)]
        outcome = way.helped if worked else way.failed
        # Now and then the one who went off alone was right.
        alone = way_of(one.kind, one.other) if one.alone and one.rival in living else None
        saved = bool(alone) and not worked and alone.id in truth and random.random() < 0.6
        text = f"They followed {one.leader} and tried {way.text}, {'and' if worked else 'but'} {outcome}"
        if alone:
            one.attempts.append(Attempt(alone.id, one.rival, day, saved))
            text += f". {one.rival} had gone off alone and tried {alone.text}, {'and' if saved else 'but'} {alone.helped if saved else alone.failed}"
        self._tell(one, day, [one.leader] + [one.rival] * bool(alone), text, 0.95 if worked or saved else 0.85)
        for name in helpers:
            living[name].memory.store_memory(f"I {way.did}, {'and' if worked else 'but'} {outcome}", 0.75, "relieved" if worked else "worried", day, memory_type="experience")
        useless = self.useless.setdefault(one.village, {}).setdefault(one.kind, [])
        for attempt in one.attempts:
            if not attempt.worked and attempt.way not in useless and attempt.way not in truth:
                useless.append(attempt.way)
        right, wrong = (one.leader, "") if worked else (one.rival, one.leader) if saved else ("", one.leader)
        if right:
            self._learn(engine, one, right, one.way if worked else one.other, helpers, day)
        if wrong:
            self.word[wrong] = self.word.get(wrong, 0.0) - 0.12
            if one.rival in living and wrong in living and random.random() < (0.3 if CONTRARY & set(living[one.rival].traits) else 0.08):
                event = engine.conflict_system.fall_out(living[one.rival], living[wrong], f"who was right about {kind_title(one)}", day)
                if event:
                    engine._feel_quarrels([event])
        return bool(right)

    def _learn(self, engine: Any, one: Ordeal, by: str, way: str, helpers: List[str], day: int) -> None:
        one.handled, one.way, one.leader = True, way, by
        self.word[by] = min(0.8, self.word.get(by, 0.0) + 0.3)
        known = self.known.setdefault(one.village, [])
        if not any((old["kind"], old["way"]) == (one.kind, way) for old in known):
            known.append({"kind": one.kind, "way": way, "by": by, "day": day})
        engine._leave_mark(by, "solved", f"finding out what helps against {kind_title(one)}")
        for name in helpers:
            if name != by:
                engine._leave_mark(name, "together", f"standing against {kind_title(one)} together")
        # What once was only an idea of one person is now what everybody does.
        for agent in engine._living().values():
            if agent.whereabouts == one.village and agent.age >= 4:
                agent.emotion, agent.emotion_intensity = "relieved", 0.6
                agent.memory.store_memory(f"We know now what helps against {kind_title(one)}: {way_of(one.kind, way).text}. It was the idea of {by}", 0.85, "relieved", day, memory_type="experience")

    def _lose_a_home(self, engine: Any, one: Ordeal, living: Dict[str, Any], day: int) -> None:
        """The home is gone. Somebody takes them in."""
        from .daily_life import closeness

        family = [name for name in one.who if name in living]
        inside = next((living[name] for name in family if living[name].age >= ADULT), None)
        hosts = [a for a in living.values() if a.age >= ADULT and a.name not in family]
        if inside and hosts:
            one.host = max(hosts, key=lambda a: closeness(a, inside) + 0.4 * bool({"kind", "loyal", "gentle", "empathetic"} & set(a.traits)) + 0.2 * random.random()).name
            self._tell(one, day, [one.host, *family[:2]], f"{_and(family[:3])} {'sleep' if len(family) > 1 else 'sleeps'} at the home of {one.host} until their own stands again", 0.7)
            engine._leave_mark(one.host, "helped", f"taking in {_and(family[:2])}")
        for name in family:
            agent = living[name]
            for what in ("shelter", "materials", "food"):
                agent.personal_resources[what] = max(0.0, agent.personal_resources.get(what, 0.5) - 0.2)
            agent.emotion, agent.emotion_intensity = "shaken", 0.8
            engine._leave_mark(name, "disaster", kind_mark(one))
            agent.memory.store_memory(f"We lost our home. {one.host + ' took us in' if one.host else 'We sleep under the open sky'}", 0.95, "sad", day, memory_type="life_milestone")
        if one.kind == "fire":
            near = [living[name] for name, jobs in self.jobs.items() if name in living and any(job.act == "douse" for job in jobs)]
            for agent in near:
                if random.random() < 0.05:
                    self._fall_ill(agent.name, "burn", 2, day)
                    self._tell(one, day, [agent.name], f"{agent.name} burned both hands while putting out the fire", 0.8)

    def _suffer(self, engine: Any, one: Ordeal, people: List[Any], day: int) -> None:
        """What it takes from people every day, and much less once they know what helps."""
        bad = 0.2 if one.handled else 1.0
        takes = {"flood": {"food": 0.05, "materials": 0.05}, "drought": {"water": 0.05, "food": 0.02}, "frost": {"materials": 0.06}, "hunger": {"food": 0.01}}.get(one.kind, {})
        for agent in people:
            for what, much in takes.items():
                agent.personal_resources[what] = max(0.0, agent.personal_resources.get(what, 0.5) - bad * much)
            if one.handled and one.kind in ("hunger", "drought"):
                what = "food" if one.kind == "hunger" else "water"
                agent.personal_resources[what] = min(1.0, agent.personal_resources.get(what, 0.5) + 0.05)
            if one.kind == "frost" and agent.name not in self.ills and random.random() < 0.02 * bad * (1.4 - agent.health):
                self._fall_ill(agent.name, "frostbite", 2, day)
                self._tell(one, day, [agent.name], f"{agent.name} cannot feel two fingers any more. They have turned white", 0.7)
        if one.kind == "sickness":
            ill = [agent for agent in people if agent.name in self.ills and self.ills[agent.name].kind == "fever"]
            well = [agent for agent in people if agent.name not in self.ills]
            chance = 0.012 * len(ill) * (0.25 if one.handled else 1)
            caught = [agent for agent in well if random.random() < chance * (1.3 if agent.name in self.nurses else 1)][:2]
            for agent in caught:
                frail = agent.age > 60 or agent.age < 5 or agent.health < 0.5
                self._fall_ill(agent.name, "fever", 3 if random.random() < (0.45 if frail else 0.12) else 2, day)
                one.who.append(agent.name)
                engine._leave_mark(agent.name, "illness", kind_mark(one))
            if caught:
                self._tell(one, day, [agent.name for agent in caught], f"{_and([agent.name for agent in caught])} {'have' if len(caught) > 1 else 'has'} caught the fever too", 0.8)
        if one.kind == "hunger" and not one.handled and random.random() < 0.08:
            self._take_in_secret(engine, one, people, day)

    def _take_in_secret(self, engine: Any, one: Ordeal, people: List[Any], day: int) -> None:
        """Hunger makes some people take more than their share, and others notice."""
        grown = [agent for agent in people if agent.age >= ADULT]
        tempted = [a for a in grown if {"suspicious", "ambitious", "bitter", "restless", "protective", "withdrawn", "clever"} & set(a.traits)]
        if not tempted or len(grown) < 3:
            return
        thief = random.choice(tempted)
        witness = random.choice([a for a in grown if a is not thief])
        child = next((a for a in people if a.age < 12 and thief.name in a.family.get("parents", [])), None)
        whom = f"for {child.name}" if child else "and ate it alone in the dark"
        self._tell(one, day, [thief.name, witness.name], f"{witness.name} saw how {thief.name} took food from the last basket {whom}", 0.9)
        event = engine.conflict_system.fall_out(witness, thief, "the food that was taken from the last basket", day)
        if event:
            engine._feel_quarrels([event])

    def _end(self, engine: Any, one: Ordeal, living: Dict[str, Any], kind: Any, day: int) -> None:
        one.over = day
        text = random.choice(kind.over).format(who=_and([name for name in one.who if name in living][:3]) or "those who are gone")
        if one.handled and not one.prepared:
            text += f". What helped was {way_of(one.kind, one.way).text}, and that was the idea of {one.leader}"
        elif not one.handled:
            text += ". It went by itself. Nobody has found out what helps"
        self._tell(one, day, [one.leader] if one.leader in living else [], text, 0.9)
        for agent in living.values():
            if agent.age >= 4:
                engine._leave_mark(agent.name, "disaster", kind.mark)

    def _get_ill_from_it(self, engine: Any, village: int, people: List[Any], day: int) -> None:
        frost = self.has(village, "frost")
        for agent in people:
            body = self.bodies.get(agent.name)
            if not body or agent.name in self.ills:
                continue
            weak = (1.5 - agent.health) * (1.5 if agent.age > 60 or agent.age < 8 else 1)
            cold = 0.07 * max(0.0, body["wet"] - 0.25) + 0.05 * max(0.0, body["chill"] - 0.3) * (0.5 if frost and frost.handled else 1)
            what = kind = None
            if random.random() < cold * weak:
                kind, depth = random.choice((("cough", 1), ("cough", 1), ("fever", 2)))
                what = "caught a cough" if kind == "cough" else "came home soaked and lies there with a fever" if body["wet"] > body["chill"] else "came home shaking and lies there with a fever"
            elif body["heat"] > 0.3 and random.random() < 0.02 * weak:
                kind, depth, what = "sunstroke", 2, "fell down in the heat and was carried into the shade"
            elif self.weather == "icy" and body["chill"] > 0.2 and random.random() < 0.012:
                kind, depth, what = "ankle", 2, "slipped on the ice and twisted an ankle"
            if kind:
                self._fall_ill(agent.name, kind, depth, day)
                self.news.append({"people": [agent.name], "type": "illness", "news": f"{agent.name} {what}", "importance": 0.45 if depth < 2 else 0.65, "village": village})
                engine._leave_mark(agent.name, "illness", what)

    def _want_a_roof(self, engine: Any, village: int, people: List[Any], day: int) -> None:
        """After enough cold suppers in the rain somebody has had enough."""
        if village in self.roofs or self.evening_place(village) != "awning":
            return
        self.roofless[village] = self.roofless.get(village, 0) + 1
        wood = sum(agent.personal_resources.get("materials", 0) for agent in people) / len(people)
        grown = [a for a in people if a.age >= ADULT and not self._lies(engine, a.name)]
        if self.roofless[village] < 5 or wood < 0.35 or len(grown) < 3 or random.random() > 0.35:
            return
        by = max(grown, key=lambda a: bool({"practical", "kind", "protective", "optimistic", "loyal"} & set(a.traits)) + random.random()).name
        self.roofs[village] = {"by": by, "day": day}
        for agent in people:
            agent.personal_resources["materials"] = max(0.0, agent.personal_resources.get("materials", 0) - 0.2)
        self.news.append({"people": [by], "type": "precaution", "news": f"{by} did not want to eat in the rain any more. Now a big roof stands beside the fire, with room for everybody", "importance": 0.95, "village": village})
        engine._leave_mark(by, "solved", "building the big roof")

    # For a language model

    def forecast(self) -> str:
        """The day's weather in words, as people see it coming."""
        if len(self.sky) < 2:
            return f"It is {self.weather} all day."
        names = {"clear": "clear", "sunny": "sunny"}
        parts = [f"{names.get(one['weather'], one['weather'])} from {_oclock(one['from'])}" for one in self.sky[1:] if one["from"] < 22]
        return f"The day begins {self.sky[0]['weather']}" + (f", then it is {', then '.join(parts)}." if parts else ".")

    def describe(self, village: int) -> List[str]:
        parts = [self.forecast()]
        for one in self.active(village):
            kind = KINDS[one.kind]
            text = f"TROUBLE: {kind.title}. {one.story[0]['text']}."
            if one.handled:
                text += f" What helps is {way_of(one.kind, one.way).text}."
            elif one.lost:
                text += f" They have tried {_and([way_of(one.kind, name).text for name in dict.fromkeys(one.lost)])}, and it did not help."
            else:
                text += " Nobody knows yet what helps."
            if one.host and one.built < 1:
                text += f" {_and(one.who[:3])} sleep at the home of {one.host}."
            parts.append(text)
        return parts

    def troubles(self, village: int) -> List[Trouble]:
        """What people cannot stop talking about."""
        found = []
        for one in self.active(village):
            kind = KINDS[one.kind]
            if one.handled:
                said = [f"Since then I sleep better. {way_of(one.kind, one.way).lasting}." if one.prepared else f"It was {one.leader} who saw what helps. I would never have thought of it.", "We are not through it yet. But I am no longer afraid."]
                answers = ["Ask me again when it is over.", "Next time we know it from the first day.", "I only did what everybody did."]
            else:
                said, answers = list(kind.dread), list(kind.doubts)[1:] + ["Then we try something else tomorrow.", "Do not say it so loud. The children listen."]
                if one.lost:
                    said.append(f"We tried {way_of(one.kind, one.lost[-1]).text}, and for what?")
            found.append(Trouble(kind.title, said, answers, one.handled))
        return found

    def notes(self, engine: Any) -> Dict[str, str]:
        notes: Dict[str, List[str]] = {}
        for name, ill in self.ills.items():
            notes.setdefault(name, []).append(f"Has {ill.text}{' and has to lie down' if ill.depth > 1 else ''}.")
        for one in self.active():
            if one.home is not None:
                for name in one.who:
                    notes.setdefault(name, []).append("Has lost the home they slept in.")
            for attempt in one.attempts[-2:]:
                notes.setdefault(attempt.by, []).append(
                    f"Was {'right' if attempt.worked else 'wrong'} about {way_of(one.kind, attempt.way).text}."
                )
        return {name: " ".join(dict.fromkeys(texts)) for name, texts in notes.items()}

    # For the page

    def describe_person(self, name: str) -> Optional[Dict[str, Any]]:
        ill = self.ills.get(name)
        return {"kind": ill.kind, "text": ill.text, "inBed": self.in_bed(name) is not None, "left": round(max(0.0, ill.left), 2)} if ill else None

    def describe_village(self, village: int, shown_day: Any) -> Dict[str, Any]:
        return {
            "roof": {"by": self.roofs[village]["by"], "day": shown_day(self.roofs[village]["day"])} if village in self.roofs else None,
            "known": [
                {"kind": one["kind"], "by": one["by"], "day": shown_day(one["day"]), "text": way_of(one["kind"], one["way"]).lasting, "way": one["way"]}
                for one in self.known.get(village, [])
            ],
            "ordeals": [
                {
                    "id": one.id,
                    "kind": one.kind,
                    "title": KINDS[one.kind].title,
                    "began": shown_day(one.began),
                    "over": None if one.over is None else shown_day(one.over),
                    "handled": one.handled,
                    "home": one.home,
                    "built": round(one.built, 2),
                    "story": [{"day": shown_day(part["day"]), "text": part["text"]} for part in one.story],
                }
                for one in self.ordeals
                if one.village == village
            ][-6:],
        }

    def describe_day(self, day: int) -> Dict[str, Any]:
        """What has to be seen on the day that was just lived."""
        wrecks = [one for one in self.ordeals if one.home is not None and (one.over is None or one.over >= day)]
        return {
            "sky": self.sky,
            "river": round(self.river, 3),
            "dry": round(min(1.0, self.dry / 20) if self.has_anywhere("drought") else 0.3 * min(1.0, self.dry / 25), 3),
            "wrecks": [
                {"village": one.village, "home": one.home, "kind": one.kind, "at": one.at if one.began == day else None, "built": round(one.built, 2), "who": one.who, "host": one.host or None}
                for one in wrecks
            ],
        }

    def has_anywhere(self, kind: str) -> bool:
        return any(one.kind == kind for one in self.active())


def kind_title(one: Ordeal) -> str:
    return KINDS[one.kind].title


def kind_mark(one: Ordeal) -> str:
    return KINDS[one.kind].mark


def _oclock(hour: float) -> str:
    hour = round(hour) % 24
    return f"{hour} o'clock"


def _and(names: List[str]) -> str:
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]])) if names else ""


PAST = {
    "stares": "stared", "carries": "carried", "pushes": "pushed", "looks": "looked", "counts": "counted", "digs": "dug", "finds": "found",
    "rubs": "rubbed", "puts": "put", "feels": "felt", "keeps": "kept", "brings": "brought", "scrapes": "scraped", "says": "said",
    "goes": "went", "holds": "held", "cannot": "could not", "runs": "ran", "passes": "passed", "beats": "beat", "pulls": "pulled", "stands": "stood",
}  # fmt: skip


def _past(does: str) -> str:
    """What somebody says about it later: "looks at the sky" -> "looked at the sky"."""
    words = [PAST.get(word, word) for word in does.split()]
    text = " ".join(words).replace(" they own", " I own").replace("their own things", "my own things").replace("their things", "my things")
    return text.replace("that they are not hungry", "that I was not hungry").replace("their own forehead", "my own forehead")
