"""
The animals around the villages, and what happens when people and animals meet.

Animals have lives of their own: they grow hungry, follow the seasons, get used to people
or learn to fear them. Whether somebody meets one depends on where they work, how many
they are and what the animal is after. What people do then depends on who they are, on
whom they are with, and on what the village has learned so far. Some are hurt, a few die,
and wounds need days and somebody who looks after them.

Out of all this grows what a village does about it: going out together, fires at night,
a fence, and perhaps a cub that somebody could not leave behind.
"""

import random
from dataclasses import asdict, dataclass, field
from typing import Any, Collection, Dict, List, Optional, Tuple

from .beasts import (
    BACK,
    BY,
    CALLS,
    CARE,
    CLIMB,
    COME,
    DID,
    DID_MYSELF,
    FREEZE,
    LEANINGS,
    PLACES,
    PRECAUTIONS,
    RUN,
    SHIELD,
    SHOUT,
    SPECIES,
    STAND,
    THROW,
    called,
    names_left,
)

SEASONS = ("spring", "summer", "autumn", "winter")
SMALL = 12  # children up to this age mostly run or freeze
ADULT = 16
OFTEN = 0.022  # how likely an animal is met in one half of a day, before anything else counts
NIGHTLY = 0.012
LEARNED = 1.0  # when a lesson has become common knowledge
RETURNS = (120, 320)  # days until others of a kind move into an empty valley
ENOUGH = {"together": 1.0, "fires": 2.0, "fence": 3.2}  # how much has to happen before people act
MEETING = 1.25  # hours an encounter takes to watch
WEAPONS = (("iron", 0.45), ("bronze", 0.35), ("copper", 0.25), ("bow", 0.25))
IN_BED = 2  # from this depth on a wound keeps someone at home


@dataclass
class Beast:
    """One animal, or the group it lives in."""

    id: int
    species: str
    village: int
    count: int
    hunger: float = 0.4
    fear: float = 0.2  # of people
    cubs: int = 0
    name: str = ""  # what people call it, once it has hurt somebody
    place: str = "forest"  # where it is today
    back_on: Optional[int] = None  # when others of its kind come, if these are gone
    hurt: List[str] = field(default_factory=list)  # whom it has hurt

    @property
    def text(self) -> str:
        if self.species == "bear" and self.cubs:
            return f"a bear with {'two cubs' if self.cubs > 1 else 'a cub'}"
        return called(self.species, self.count)


@dataclass
class Wound:
    kind: str
    where: str
    by: str  # "a wolf", or the name of the animal
    day: int
    depth: int  # 1 is a scratch, 2 deep, 3 may kill
    left: float  # how much of it still has to heal, from 1 to 0
    tended_by: str = ""
    inflamed: bool = False
    healed: bool = False

    def to_dict(self, day: int) -> Dict[str, Any]:
        return {**asdict(self), "day": self.day + 1, "left": round(self.left, 2), "fresh": day - self.day <= 1}


@dataclass
class Encounter:
    id: str
    village: int
    animal: str
    text: str  # "three wolves"
    name: str  # of the animal, or ""
    count: int
    cubs: int
    place: str
    start: float
    end: float
    people: List[Dict[str, Any]]  # {"name", "did", "hurt", "for"}, the one it began with first
    ending: str  # "passed", "driven off", "hurt", "killed" or "raid"
    killer: str
    calls: List[Dict[str, str]]
    story: str
    news: str

    def of(self, name: str) -> Optional[Dict[str, Any]]:
        return next((person for person in self.people if person["name"] == name), None)


class WildAnimals:
    def __init__(self) -> None:
        self.beasts: List[Beast] = []
        self.wounds: Dict[str, List[Wound]] = {}
        self.lore: Dict[int, Dict[str, float]] = {}  # village -> species -> how well people know what to do
        self.dread: Dict[str, Dict[str, float]] = {}  # name -> species -> fear that stays
        self.worry: Dict[int, float] = {}  # village -> how much has happened lately
        self.precautions: Dict[int, List[Dict[str, Any]]] = {}  # village -> {"kind", "by", "day"}
        self.dogs: Dict[int, List[Dict[str, Any]]] = {}  # village -> {"name", "owner", "day"}
        self.trophies: Dict[str, int] = {}  # name -> how many dangerous animals they have killed
        self.vows: Dict[int, Dict[str, Any]] = {}  # village -> who swore to go after which animal
        self.today: List[Encounter] = []
        self.signs: Dict[int, str] = {}  # what people noticed this morning
        self.news: List[Dict[str, Any]] = []  # waiting to be told in the evening
        self.dying: Dict[str, str] = {}  # name -> what is killing them
        self.next_id = 1

    # What others want to know

    def wounds_of(self, name: str) -> List[Wound]:
        return self.wounds.get(name, [])

    def open_wound(self, name: str) -> Optional[Wound]:
        """The worst one that has not healed."""
        return max((w for w in self.wounds_of(name) if not w.healed), key=lambda w: w.depth * w.left, default=None)

    def in_bed(self, name: str) -> Optional[Wound]:
        wound = self.open_wound(name)
        return wound if wound and wound.depth >= IN_BED and wound.left > (0.35 if wound.depth > 2 else 0.55) else None

    def has(self, village: int, precaution: str) -> bool:
        return any(one["kind"] == precaution for one in self.precautions.get(village, []))

    def living_near(self, village: int) -> List[Beast]:
        return [beast for beast in self.beasts if beast.village == village and beast.back_on is None]

    def shies_from(self, name: str, place: str, season: str) -> float:
        """How little someone wants to go there, after what happened to them."""
        fear = self.dread.get(name)
        if not fear:
            return 0.0
        when = SEASONS.index(season if season in SEASONS else "autumn")
        return min(1.2, sum(much * SPECIES[kind].where.get(place, (0,) * 4)[when] for kind, much in fear.items()))

    def notes(self, engine: Any) -> Dict[str, str]:
        """What a language model should know about each person's wounds and fears."""
        notes = {}
        for name in engine._living():
            wound, fear = self.open_wound(name), self.dread.get(name, {})
            words = f"Has a {'deep ' if wound.depth > 1 else ''}{wound.kind} on the {wound.where} from {wound.by}." if wound else ""
            worst = max(fear, key=fear.get, default=None)
            if worst and fear[worst] > 0.4:
                words += f" Is still afraid of {called(worst, 2) if worst == 'wolf' else BY[worst].split(' ', 1)[1] + 's'}."
            if words:
                notes[name] = words.strip().replace("two wolves", "wolves")
        return notes

    def describe(self, village: int) -> List[str]:
        """What a language model should know about the dangers around a village."""
        parts = [self.signs[village] + "."] if village in self.signs else []
        feared = [f"{beast.name} ({BY[beast.species]})" for beast in self.living_near(village) if beast.name]
        if feared:
            parts.append(f"People are afraid of {' and '.join(feared)}.")
        vow = self.vows.get(village)
        if vow:
            parts.append(f"{vow['by']} has sworn to hunt down {vow['name']}.")
        if self.dogs.get(village):
            parts.append(f"They have {' and '.join(dog['name'] for dog in self.dogs[village])}, tame wolves that keep watch.")
        return parts

    # The animals' own lives

    def dawn(self, engine: Any) -> List[str]:
        """The animals move, the wounded heal or do not. Returns who died in the night."""
        self.today, self.signs = [], {}
        living, day, season = engine._living(), engine.world.current_day, engine.world.season
        season = season if season in SEASONS else "autumn"
        for village in engine.settlements.lived_in:
            self._settle(village.id, day)
        for beast in self.beasts:
            self._live(beast, season, day)
        for village in engine.settlements.lived_in:
            here = self.living_near(village.id)
            self.worry[village.id] = 0.992 * self.worry.get(village.id, 0.0)
            close = [beast for beast in here if beast.hunger > 0.5 or beast.name]
            if close and random.random() < 0.05:
                self.signs[village.id] = random.choice(SPECIES[random.choice(close).species].signs)
                if season != "winter" and "snow" in self.signs[village.id]:
                    self.signs[village.id] = SPECIES["wolf"].signs[0]
        for fear in self.dread.values():
            for kind in fear:
                fear[kind] *= 0.994
        return self._heal(engine, living, day)

    def _settle(self, village: int, day: int) -> None:
        """Every valley has its animals. Where they were killed off, others come one day."""
        for species, kind in SPECIES.items():
            here = next((b for b in self.beasts if (b.village, b.species) == (village, species)), None)
            if here is None:
                here = Beast(self.next_id, species, village, 0, back_on=day)
                self.next_id += 1
                self.beasts.append(here)
            if here.back_on is not None and day >= here.back_on:
                here.count, here.back_on, here.name, here.hurt = random.randint(*kind.group), None, "", []
                here.hunger, here.fear = random.uniform(0.2, 0.6), random.uniform(0.1, 0.3)

    @staticmethod
    def _live(beast: Beast, season: str, day: int) -> None:
        if beast.back_on is not None:
            return
        kind, now = SPECIES[beast.species], SEASONS.index(season)
        beast.hunger = min(1.0, beast.hunger + random.uniform(0, 0.05) + 0.02 * (season == "winter"))
        if random.random() < (0.03 if season == "winter" else 0.09):  # it found something to eat
            beast.hunger = max(0.0, beast.hunger - 0.6)
        beast.fear = max(0.05, beast.fear * 0.996)
        if beast.species == "bear":
            beast.cubs = beast.cubs if day % 360 else random.choice((0, 0, 1, 2))
        if beast.species in ("wolf", "boar", "lion") and day % 360 == 60 and beast.count < kind.group[1]:
            beast.count += 1
        weights = {place: chances[now] for place, chances in kind.where.items()}
        if sum(weights.values()) and random.random() < 0.4:
            beast.place = random.choices(list(weights), list(weights.values()))[0]

    # The day

    def meet(self, world: Any, village: int, people: List[Any], doing: List[Any], hours: Tuple[float, float], known: Any) -> List[Encounter]:
        """What happens during this half of the day. `doing` are the activities of the people in the village."""
        met = []
        now = SEASONS.index(world.season if world.season in SEASONS else "autumn")
        by_name = {agent.name: agent for agent in people}
        busy = {name for one in self.today for name in (person["name"] for person in one.people)}
        for beast in random.sample(self.living_near(village), len(self.living_near(village))):
            kind = SPECIES[beast.species]
            out = [by_name[a.agent] for a in doing if a.location == beast.place and a.agent not in busy and a.kind != "rest"]
            hunted = self._hunted(village, beast, doing, out)
            if not out or not kind.where.get(beast.place, (0,) * 4)[now]:
                continue
            alone = 1.6 if len(out) == 1 else 1.0 if len(out) < 4 else 0.7
            if self.has(village, "together"):
                alone = min(alone, 0.75)
            drive = 0.55 + kind.hunts_people * beast.hunger * 1.3 + 0.35 * bool(beast.cubs)
            chance = OFTEN * kind.where[beast.place][now] * drive * alone * (1.1 - beast.fear)
            chance *= 1 - 0.3 * any(name["owner"] in by_name for name in self.dogs.get(village, []))
            if random.random() < (0.3 if hunted else chance):
                encounter = self._face(world, village, beast, out, people, hours, known, bool(hunted))
                met.append(encounter)
                busy |= {person["name"] for person in encounter.people}
        self.today += met
        return met

    def hunters(self, village: int, people: List[Any]) -> Dict[str, str]:
        """Who goes after an animal this morning because of a vow, and what they say they do."""
        vow = self.vows.get(village)
        if not vow:
            return {}
        beast = next((b for b in self.beasts if b.id == vow["beast"] and b.back_on is None), None)
        ready = [a for a in people if a.name in vow["with"] and a.health > 0.7 and not self.in_bed(a.name)]
        if beast is None or vow["by"] not in {agent.name for agent in ready} or random.random() > 0.35:
            return {}
        return {agent.name: f"goes after {vow['name']}" for agent in ready}

    def _hunted(self, village: int, beast: Beast, doing: List[Any], out: List[Any]) -> List[Any]:
        vow = self.vows.get(village)
        if not vow or vow["beast"] != beast.id:
            return []
        after = {a.agent for a in doing if vow["name"] in a.description}
        return [agent for agent in out if agent.name in after]

    def _face(
        self, world: Any, village: int, beast: Beast, out: List[Any], people: List[Any], hours: Tuple[float, float], known: Any, hunted: bool
    ) -> Encounter:
        """One meeting between people and an animal, from the first twig that breaks to the end."""
        kind = SPECIES[beast.species]
        first = random.choices(out, [self._tempting(agent, kind) for agent in out])[0]
        there = [first] + random.sample([a for a in out if a is not first], min(3, len(out) - 1))
        did = {agent.name: self._react(agent, first, beast, there, village, hunted) for agent in there}
        if (did[first.name] in (SHOUT, RUN) or beast.species != "snake" and did[first.name] in (STAND, THROW)) and not hunted:
            # Whoever cares and is near enough hears the shouting.
            near = [a for a in people if a not in out and a.age >= ADULT and a.health > 0.6 and a.location != "road" and not self.in_bed(a.name)]
            for agent in random.sample(near, len(near)):
                if len(there) < 4 and random.random() < 0.06 + 0.3 * self._cares(agent, first) + 0.15 * bool({"brave", "protective"} & set(agent.traits)):
                    did[agent.name] = COME
                    there.append(agent)
        strength, threat = self._strength(there, did, known), self._threat(beast)
        wise = did[first.name] in kind.wise or any(way in (STAND, SHIELD, SHOUT) and way in kind.wise for way in did.values())
        foolish = did[first.name] in kind.foolish
        risk = kind.danger * (1.35 if foolish else 0.45 if wise else 0.85) * min(1.4, threat / max(0.25, strength))
        risk *= 0.9 if hunted else 0.8
        hurt: List[Any] = []
        for agent in there:
            exposed = 1.0 if agent is first and not hunted else 0.75 if did[agent.name] == SHIELD else 0.4 if did[agent.name] in (STAND, THROW, COME) else 0.06
            if any(way == SHIELD for name, way in did.items() if name != agent.name) and agent is first:
                exposed *= 0.35
            if did[agent.name] == CLIMB:
                exposed *= 0.2
            if len(hurt) < 2 and random.random() < min(0.75, risk * exposed):
                hurt.append(agent)
        armed = [a for a in there if a.age >= ADULT and did[a.name] in (STAND, SHIELD, THROW, COME)]
        kills = armed and random.random() < (0.42 if hunted else 0.1) * min(1.6, strength / threat) * (0.4 if beast.species == "snake" else 1)
        killer = max(armed, key=lambda a: self._skill(a) + random.random() * 0.5) if kills else None
        passed = not hurt and not killer and beast.species in ("bear", "snake", "lion") and did[first.name] in (BACK, FREEZE)
        ending = "killed" if killer else "hurt" if hurt else "passed" if passed else "driven off"
        start = random.uniform(hours[0] + 1.6, max(hours[0] + 1.6, hours[1] - MEETING - 0.2)) if hours[1] - hours[0] > 3 else hours[0] + 0.95
        wounds = {agent.name: self._wound(agent, beast, did[agent.name] in (RUN, FREEZE), len(there) == 1, world.current_day) for agent in hurt}
        story = self._story(beast, first, there, did, wounds, killer, hunted)
        encounter = Encounter(
            f"day{world.current_day}-animal{len(self.today) + self.next_id}",
            village,
            beast.species,
            beast.text,
            beast.name,
            beast.count,
            beast.cubs,
            beast.place,
            round(start, 2),
            round(start + MEETING, 2),
            [
                {
                    "name": agent.name,
                    "did": did[agent.name],
                    "hurt": agent.name in wounds,
                    "wound": f"{wounds[agent.name].kind} on the {wounds[agent.name].where}" if agent.name in wounds else None,
                    "for": first.name if did[agent.name] in (SHIELD, COME) and agent is not first else None,
                }
                for agent in there
            ],
            ending,
            killer.name if killer else "",
            [
                {"speaker": agent.name, "text": random.choice(CALLS[did[agent.name]]).format(other=first.name)}
                for agent in there[:4]
                if did[agent.name] != FREEZE
            ],
            story,
            self._headline(beast, first, hurt, killer, did, wounds),
        )
        self.next_id += 1
        self._aftermath(world, village, beast, first, there, did, wounds, killer, encounter)
        return encounter

    @staticmethod
    def _tempting(agent: Any, kind: Any) -> float:
        """Animals that hunt choose the small and the weak."""
        small = 1.8 if agent.age < SMALL else 1.4 if agent.age > 60 else 1.0
        return (small * (1.6 - agent.health)) if kind.hunts_people else 1.0

    def _cares(self, agent: Any, other: Any) -> bool:
        from .daily_life import CLOSE, relationship

        return relationship(agent, other) in CLOSE or agent.romantic_partner == other.name

    @staticmethod
    def _skill(agent: Any) -> float:
        levels = [agent.skills.get(name, 0) for name in ("combat", "survival")]
        return max(level if isinstance(level, (int, float)) else 0 for level in levels)

    def _react(self, agent: Any, first: Any, beast: Beast, there: List[Any], village: int, hunted: bool) -> str:
        """What someone does in the moment in which there is no time to think."""
        kind, nerves = SPECIES[beast.species], agent.personality_scores.get("neuroticism", 0.5)
        if hunted:
            return STAND if random.random() < 0.7 + 0.3 * self._skill(agent) else THROW
        likely = {STAND: 0.25, SHOUT: 0.55, THROW: 0.3, BACK: 0.55, RUN: 1.25, FREEZE: 0.7}
        if beast.place == "forest":
            likely[CLIMB] = 0.4
        likely[RUN] += 1.4 * (nerves - 0.4)
        likely[FREEZE] += 1.0 * (nerves - 0.4)
        likely[STAND] += 0.55 * self._skill(agent) + 0.2 * (len(there) - 1)
        likely[RUN] -= 0.2 * (len(there) - 1)
        if agent is not first and self._cares(agent, first):
            likely[SHIELD] = 1.3 + 0.8 * (first.age < SMALL)
        elif agent is not first and first.age < SMALL:
            likely[SHIELD] = 0.9
        for name in agent.traits:
            for way, much in LEANINGS.get(name, {}).items():
                if way in likely:
                    likely[way] += much
        dread = self.dread.get(agent.name, {}).get(beast.species, 0)
        likely[RUN] += dread
        likely[FREEZE] += 0.8 * dread
        # What the village has learned, children are told first of all.
        knows = min(1.0, self.lore.get(village, {}).get(beast.species, 0.0))
        for way in kind.wise:
            if way in likely:
                likely[way] += 2.2 * knows
        for way in kind.foolish:
            if way in likely:
                likely[way] *= 1 - 0.75 * knows
        if agent.age < SMALL:
            likely = {way: likely[way] * much for way, much in ((RUN, 1.5), (FREEZE, 1.3), (SHOUT, 0.6), (BACK, 0.5))}
        ways = list(likely)
        return random.choices(ways, [max(0.02, likely[way]) ** 1.6 for way in ways])[0]

    def _strength(self, there: List[Any], did: Dict[str, str], known: Any) -> float:
        weapon = next((much for name, much in WEAPONS if known.knows(name)), 0.12)
        strength = 0.15
        for agent in there:
            share = {STAND: 1.0, SHIELD: 1.0, COME: 0.8, THROW: 0.7, SHOUT: 0.6, BACK: 0.3}.get(did[agent.name], 0.05)
            grown = 1.0 if agent.age >= ADULT else 0.35
            strength += share * grown * (0.45 + 0.6 * self._skill(agent) + weapon) * (0.4 + 0.6 * agent.health)
        return strength

    @staticmethod
    def _threat(beast: Beast) -> float:
        kind = SPECIES[beast.species]
        return kind.toughness * (0.6 + 0.4 * beast.count) * (0.75 + 0.5 * beast.hunger) * (1.3 if beast.cubs else 1.0)

    def _wound(self, agent: Any, beast: Beast, helpless: bool, alone: bool, day: int) -> Wound:
        kind, where = random.choice(SPECIES[beast.species].wounds)
        worse = SPECIES[beast.species].danger * 0.55 + 0.12 * helpless + 0.12 * alone
        roll = random.random()
        depth = 3 if roll < worse * 0.36 else 2 if roll < 0.2 + worse else 1
        spot = random.choice(where)
        wound = Wound(kind, spot, beast.name or BY[beast.species], day, depth, 1.0)
        self.wounds.setdefault(agent.name, []).append(wound)
        agent.health = max(0.12, agent.health - (0.0, 0.1, 0.32, 0.6)[depth])
        agent.energy = max(0.1, agent.energy - 0.2)
        return wound

    def _aftermath(self, world, village, beast, first, there, did, wounds, killer, encounter) -> None:
        """What it leaves behind in people, in the village and in the animal."""
        kind = SPECIES[beast.species]
        lore = self.lore.setdefault(village, {})
        before = lore.get(beast.species, 0.0)
        lore[beast.species] = before + 0.22 + 0.1 * (did[first.name] in kind.wise) + 0.1 * bool(wounds)
        for agent in there:
            way, wound = did[agent.name], wounds.get(agent.name)
            fear = self.dread.setdefault(agent.name, {})
            fear[beast.species] = min(1.0, fear.get(beast.species, 0) + (0.2 + 0.2 * wound.depth if wound else 0.12) * (0.5 if way in (STAND, COME) else 1))
            agent.emotion, agent.emotion_intensity = ("frightened", 0.9) if way in (RUN, FREEZE) or wound else ("shaken", 0.6)
            if agent is killer:
                agent.emotion, agent.emotion_intensity = "proud", 0.9
            memory = f"We met {beast.name or beast.text} {PLACES[beast.place]}. {DID_MYSELF[way].format(other=first.name)}"
            if wound:
                memory += f", and it got my {wound.where}"
            agent.memory.store_memory(memory, 0.95 if wound or killer is agent else 0.8, agent.emotion, world.current_day, memory_type="experience")
            if way in (SHIELD, COME) and agent is not first:
                first.memory.store_memory(
                    f"{agent.name} {'stepped in front of me' if way == SHIELD else 'came running'} when {beast.name or beast.text} was there. I will never forget that",
                    0.95, "grateful", world.current_day, memory_type="relationship",
                )  # fmt: skip
                self.news.append({"mark": (agent.name, "stood", f"standing by {first.name}"), "closer": (first.name, agent.name)})
            elif way == RUN and agent is not first and self._cares(agent, first):
                agent.memory.store_memory(f"I ran, and {first.name} was still there", 0.95, "ashamed", world.current_day, memory_type="reflection")
                self.news.append({"mark": (agent.name, "ran", f"the day they ran and left {first.name} behind"), "ashamed": agent.name})
            if wound and wound.depth > 2:
                weak = agent.age < SMALL or agent.age > 60
                if random.random() < 0.2 + 0.14 * (len(there) == 1) + 0.12 * weak:
                    self.dying[agent.name] = wound.by
                    self.news.append({"people": [agent.name], "type": "dying", "news": f"Nobody knows whether {agent.name} will live until the morning. They take turns sitting there", "importance": 0.95})
            if wound and wound.depth > 1:
                self.news.append({"mark": (agent.name, "attacked", f"the day {beast.name or BY[beast.species]} came")})
        if killer:
            self._killed(beast, killer, village, world, there)
        else:
            beast.fear = min(1.0, beast.fear + (0.25 if encounter.ending == "driven off" else 0.05))
            beast.hunger = max(0.0, beast.hunger - 0.2 * bool(wounds))
        if wounds:
            beast.hurt += list(wounds)
            if not beast.name and max(w.depth for w in wounds.values()) > 1 and beast.back_on is None and beast.species != "snake":
                free = names_left(beast.species, [other.name for other in self.beasts])
                beast.name = random.choice(free) if free else ""
                if beast.name:
                    encounter.news += f". They call it {beast.name} now"
        self.worry[village] = self.worry.get(village, 0) + 0.15 + sum(0.45 * wound.depth for wound in wounds.values())
        if before < LEARNED <= lore[beast.species]:
            wise = next((a for a in there if did[a.name] in kind.wise and a.age >= SMALL), None) or first
            self.news.append({"people": [wise.name], "type": "lesson", "news": f"{wise.name} tells everyone what they know by now: {kind.lesson}", "importance": 0.75})

    def _killed(self, beast: Beast, killer: Any, village: int, world: Any, there: List[Any]) -> None:
        beast.count -= 1
        beast.fear = min(1.0, beast.fear + 0.4)
        self.trophies[killer.name] = self.trophies.get(killer.name, 0) + (beast.species != "snake")
        self.news.append({"mark": (killer.name, "stood", f"the day they killed {beast.name or BY[beast.species]}"), "meat": (village, SPECIES[beast.species].meat)})
        vow = self.vows.get(village)
        if vow and vow["beast"] == beast.id:
            self.news.append({"people": [vow["by"], killer.name], "type": "vow_kept", "news": f"{_sentence(vow['name'])} is dead. {vow['by']} has kept the promise", "importance": 0.95})
            del self.vows[village]
            beast.name = ""
        pups = beast.species == "wolf" and world.season in ("spring", "summer") and not self.dogs.get(village)
        soft = [a for a in there if {"kind", "gentle", "curious", "empathetic", "patient"} & set(a.traits) or a.age < ADULT]
        if pups and soft and random.random() < 0.5:
            self._tame(village, random.choice(soft).name, world.current_day, "found a cub beside the dead wolf and carried it home under their clothes")
        if beast.count <= 0 or beast.species != "wolf" and beast.count < 1:
            beast.count, beast.name = 0, ""
            beast.back_on = world.current_day + random.randint(*RETURNS)

    def _tame(self, village: int, owner: str, day: int, how: str) -> None:
        taken = {dog["name"] for dogs in self.dogs.values() for dog in dogs}
        name = random.choice([n for n in ("Ash", "Burr", "Flint", "Moss", "Soot", "Bramble") if n not in taken] or ["Shade"])
        self.dogs.setdefault(village, []).append({"name": name, "owner": owner, "day": day})
        self.news.append({"people": [owner], "type": "tame_wolf", "news": f"{owner} {how}. Its name is {name}, and it sleeps at their feet", "importance": 0.95})

    def _headline(self, beast, first, hurt, killer, did, wounds) -> str:
        what = beast.name or beast.text
        place = PLACES[beast.place]
        if killer and hurt:
            return f"{killer.name} killed {beast.name or BY[beast.species]} {place}, and {_and([a.name for a in hurt])} {'is' if len(hurt) == 1 else 'are'} hurt"
        if killer:
            return f"{killer.name} killed {beast.name or BY[beast.species]} {place}"
        if hurt:
            worst = max(hurt, key=lambda a: wounds[a.name].depth)
            wound = wounds[worst.name]
            deep = ("", "a light", "a deep", "a terrible")[wound.depth]
            also = [a.name for a in hurt if a is not worst]
            return f"{_sentence(what)} hurt {worst.name} {place}: {deep} {wound.kind} on the {wound.where}" + (f". {_and(also)} got away with less" if also else "")
        saved = next((name for name, way in did.items() if way in (SHIELD, COME) and name != first.name), None)
        if saved:
            return f"{first.name} met {what} {place}, and {saved} {'stepped in between' if did[saved] == SHIELD else 'came running'}. Nobody was hurt"
        return f"{first.name} met {what} {place} and got away unhurt"

    def _story(self, beast, first, there, did, wounds, killer, hunted) -> str:
        """The whole of it, as people will tell it."""
        kind, place = SPECIES[beast.species], PLACES[beast.place]
        if hunted:
            text = f"They find {beast.name or beast.text} {place}, or it finds them."
        else:
            text = random.choice(kind.comes).format(who=first.name, place=place) + "."
            if beast.species not in ("snake", "boar"):
                text += f" It is {beast.name}." if beast.name else ""
        for agent in there:
            text += f" {agent.name} {DID[did[agent.name]].format(other=first.name)}."
        for name, wound in wounds.items():
            text += f" {name} is left with a {'deep ' if wound.depth > 1 else ''}{wound.kind} on the {wound.where}."
        if killer:
            return text + f" In the end it is {killer.name} who kills it."
        return text + f" {random.choice(kind.leaves)}."

    # The night

    def night(self, engine: Any, village: int, people: List[Any]) -> Optional[Encounter]:
        """What comes while people sleep. Fires, fences, dogs and somebody who is awake keep it away."""
        season, civilisation = engine.world.season, engine.settlements.villages[village].civilisation
        now = SEASONS.index(season if season in SEASONS else "autumn")
        watch = [a.agent for a in engine.daily_life.activities if a.kind == "guard" and a.village == village]
        dogs = self.dogs.get(village, [])
        for beast in self.living_near(village):
            kind = SPECIES[beast.species]
            wants = {"goat": civilisation.knows("herding"), "field": civilisation.knows("farming") and now in (1, 2), "stores": now != 3}
            if not kind.raids or not wants[kind.raids] or not sum(chances[now] for chances in kind.where.values()):
                continue
            chance = NIGHTLY * (0.3 + 1.7 * beast.hunger) * (1.1 - beast.fear)
            for much, helps in ((0.45, self.has(village, "fires")), (0.35, self.has(village, "fence")), (0.5, dogs)):
                chance *= much if helps else 1
            if random.random() > chance:
                continue
            awake = random.choice(watch) if watch and random.random() < 0.6 else ""
            what = beast.name or beast.text
            loss = 0.03 if awake else 0.08
            taken = {"goat": "one of the goats", "field": "a whole corner of the field", "stores": "the dried meat"}[kind.raids]
            if awake:
                news = f"{awake} was awake when {what} came in the night, and drove {'it' if beast.count == 1 else 'them'} off with a burning branch"
                self.news.append({"mark": (awake, "stood", "the night they kept watch")})
                beast.fear = min(1.0, beast.fear + 0.3)
            else:
                news = f"In the night {what} came and took {taken}"
                beast.hunger = 0.1
            for agent in people:
                agent.personal_resources["food"] = max(0.0, agent.personal_resources["food"] - loss)
            self.worry[village] = self.worry.get(village, 0) + (0.2 if awake else 0.5)
            people_there = [{"name": awake, "did": STAND, "hurt": False, "wound": None, "for": None}] if awake else []
            calls = [{"speaker": awake, "text": "Out! Out of here! Wake up, everybody!"}] if awake else []
            encounter = Encounter(
                f"day{engine.world.current_day}-night{beast.id}", village, beast.species, beast.text, beast.name, beast.count,
                beast.cubs, "pen" if kind.raids == "goat" else "fields" if kind.raids == "field" else "village_center",
                23.2, 27.5, people_there, "driven off" if awake else "raid", "", calls, news + ".", news,
            )  # fmt: skip
            self.today.append(encounter)
            return encounter
        return None

    # Wounds

    def _heal(self, engine: Any, living: Dict[str, Any], day: int) -> List[str]:
        """A day passes over every wound. Returns who did not live through the night."""
        dead = []
        for name in [name for name in self.dying if name in living]:
            healer = self._healer(living.values(), living[name])
            if random.random() < 0.15 + 0.5 * (_level(healer, "healing") if healer else 0):
                living[name].health = 0.15
                self.news.append({"people": [name] + [healer.name] * bool(healer), "type": "survived", "news": f"In the grey of the morning {name} opened their eyes and asked for water", "importance": 0.95})
            else:
                dead.append(name)
        self.dying = {}
        for name, wounds in self.wounds.items():
            agent = living.get(name)
            if agent is None or name in dead:
                continue
            for wound in wounds:
                if wound.healed:
                    continue
                healer = self._healer(living.values(), agent)
                skill = _level(healer, "healing") if healer else 0.0
                if healer and wound.depth > 1 and wound.tended_by != healer.name:
                    wound.tended_by = wound.tended_by or healer.name
                pace = (0.0, 0.2, 0.055, 0.028)[wound.depth] * (0.7 + 0.6 * skill) * (0.6 + 0.6 * agent.personal_resources.get("food", 0.5))
                if wound.inflamed:
                    agent.health = max(0.05, agent.health - 0.07)
                    if random.random() < 0.14 + 0.35 * skill:
                        wound.inflamed = False
                    elif agent.health <= 0.1 and random.random() < 0.3:
                        self.dying[name] = wound.by
                    continue
                wound.left = max(0.0, wound.left - pace)
                if wound.depth > 1 and 1 < day - wound.day < 7 and random.random() < (0.045 if wound.depth == 2 else 0.09) * (1.2 - skill):
                    wound.inflamed = True
                    self.news.append({"people": [name], "type": "fever", "news": f"The wound of {name} has turned hot and red, and the fever does not go down", "importance": 0.8})
                agent.health = min(agent.health, 1.0 - (0.0, 0.05, 0.3, 0.55)[wound.depth] * wound.left)
                if wound.left <= 0:
                    wound.healed = True
                    if wound.depth > 1:
                        self.news.append({"people": [name], "type": "healed", "news": f"{name} is on their feet again. The scar on the {wound.where} will stay", "importance": 0.6})
                        agent.memory.store_memory(f"My {wound.where} has healed. The scar from {wound.by} will stay", 0.8, "relieved", day, memory_type="experience")
        return dead

    @staticmethod
    def _healer(people: Any, hurt: Any) -> Optional[Any]:
        near = [a for a in people if a.whereabouts == hurt.whereabouts and a is not hurt and a.age >= ADULT]
        return max(near, key=lambda agent: (_level(agent, "healing"), agent.name), default=None)

    def care(self, people: List[Any], day: int) -> Dict[str, Tuple[str, str]]:
        """Who looks after whom today, and how: {healer: (hurt, what they do)}."""
        caring: Dict[str, Tuple[str, str]] = {}
        for agent in people:
            wound = self.in_bed(agent.name)
            healer = wound and self._healer(people, agent)
            if healer and healer.name not in caring and not self.in_bed(healer.name):
                fresh = day - wound.day < 2
                caring[healer.name] = (agent.name, random.choice(CARE[wound.kind]) if fresh else "changes the bandage and brings something warm to drink")
        return caring

    # What people make of it

    def evening(self, engine: Any) -> List[Dict[str, Any]]:
        """Everything that is told today, and what the villages decide to do about it."""
        from .daily_life import CLOSE, relationship, step_bond

        living, day = engine._living(), engine.world.current_day
        for village in engine.settlements.lived_in:
            here = [agent for agent in living.values() if agent.whereabouts == village.id]
            if here:
                self.night(engine, village.id, here)
                self._take_care(engine, village.id, here, day)
        told = [
            {"people": [p["name"] for p in one.people], "type": "animal" if one.people else "raid", "news": one.news, "importance": 0.95 if one.ending in ("hurt", "killed") else 0.7, "village": one.village}
            for one in self.today
        ]
        for item in self.news:
            if "news" in item:
                told.append(item)
            if "mark" in item and item["mark"][0] in living:
                engine._leave_mark(*item["mark"])
            if "closer" in item and all(name in living for name in item["closer"]):
                a, b = (living[name] for name in item["closer"])
                for one, other in ((a, b), (b, a)):
                    word = relationship(one, other)
                    one.relationships[other.name] = word if word in CLOSE else "friend" if word not in ("rival", "enemy") else step_bond(word, "closer")
            if "ashamed" in item and item["ashamed"] in living:
                engine.struggles.begin_asking_themselves("afraid", living[item["ashamed"]], day)
            if "meat" in item:
                village, much = item["meat"]
                for agent in living.values():
                    if agent.whereabouts == village:
                        agent.personal_resources["food"] = min(1.0, agent.personal_resources["food"] + much)
        self.news = []
        return told

    def _take_care(self, engine: Any, village: int, people: List[Any], day: int) -> None:
        """Fear turns into something people do, once there has been enough of it."""
        grown = [agent for agent in people if agent.age >= ADULT and not self.in_bed(agent.name)]
        if not grown:
            return
        worry = self.worry.get(village, 0.0)
        for kind, enough in ENOUGH.items():
            if self.has(village, kind) or worry < enough or random.random() > 0.06:
                continue
            if kind == "fence" and sum(a.personal_resources.get("materials", 0) for a in people) < 0.35 * len(people):
                continue
            caring = [a for a in grown if {"protective", "practical", "cautious", "wise", "loyal", "clever"} & set(a.traits)] or grown
            by = max(caring, key=lambda a: self.dread.get(a.name, {}).get("wolf", 0) + random.random()).name
            self.precautions.setdefault(village, []).append({"kind": kind, "by": by, "day": day})
            text, _ = PRECAUTIONS[kind]
            if kind == "fence":
                for agent in people:
                    agent.personal_resources["materials"] = max(0.0, agent.personal_resources.get("materials", 0) - 0.2)
            self.news.append({"people": [by], "type": "precaution", "news": f"{text}. It was the idea of {by}", "importance": 0.9})
            self.worry[village] = worry * 0.7
            break
        solved = next((trick for trick in engine.settlements.villages[village].civilisation.tricks if trick["id"] == "wolves"), None)
        if solved and not self.dogs.get(village):
            self._tame(village, solved["by"], day, "has won over a young wolf")
        for dog in self.dogs.get(village, []):
            if dog["owner"] not in {agent.name for agent in people}:
                dog["owner"] = random.choice(grown).name
        self._swear(engine, village, grown, day)

    def _swear(self, engine: Any, village: int, grown: List[Any], day: int) -> None:
        """Somebody may decide that an animal which has hurt one of theirs must die."""
        vow = self.vows.get(village)
        if vow:
            gone = not any(b.id == vow["beast"] and b.back_on is None for b in self.beasts)
            if gone or vow["by"] not in {agent.name for agent in grown} or day - vow["day"] > 90:
                del self.vows[village]
            return
        for beast in self.living_near(village):
            if not beast.name or not beast.hurt or random.random() > 0.06:
                continue
            bold = [
                agent for agent in grown
                if agent.age < 60 and agent.health > 0.75 and self._skill(agent) > 0.25
                and ({"brave", "protective", "proud", "adventurous", "stubborn", "bitter", "loyal", "competitive"} & set(agent.traits))
            ]  # fmt: skip
            near = [a for a in bold if any(name in a.relationships or name == a.name for name in beast.hurt)]
            if not near:
                continue
            leader = max(near, key=lambda a: self._skill(a) + random.random())
            others = [a.name for a in sorted(bold, key=lambda a: -self._skill(a)) if a is not leader][:3]
            self.vows[village] = {"by": leader.name, "beast": beast.id, "name": beast.name, "with": [leader.name, *others], "day": day}
            company = f". {_and(others)} will go along" if others else ". Nobody wants to go along"
            self.news.append({"people": [leader.name, *others], "type": "vow", "news": f"{leader.name} has sworn to hunt down {beast.name}, who hurt {beast.hurt[-1]}{company}", "importance": 0.9})
            return

    # For the page

    def to_dict(self, living: Collection[str]) -> List[Dict[str, Any]]:
        """Today's encounters, without anyone who did not live to see the next day."""
        return [
            {**asdict(one), "people": [person for person in one.people if person["name"] in living]} for one in self.today
        ]

    def describe_village(self, village: int, shown_day: Any) -> Dict[str, Any]:
        lore = self.lore.get(village, {})
        return {
            "animals": [
                {"id": b.id, "species": b.species, "text": b.text, "name": b.name or None, "count": b.count, "cubs": b.cubs, "place": b.place}
                for b in self.living_near(village)
            ],
            "sign": self.signs.get(village),
            "lessons": [SPECIES[kind].lesson for kind, much in lore.items() if much >= LEARNED],
            "precautions": [
                {"kind": one["kind"], "by": one["by"], "day": shown_day(one["day"]), "text": PRECAUTIONS[one["kind"]][0]}
                for one in self.precautions.get(village, [])
            ],
            "dogs": [{**dog, "day": shown_day(dog["day"])} for dog in self.dogs.get(village, [])],
            "vow": {key: self.vows[village][key] for key in ("by", "name", "with")} if village in self.vows else None,
        }


def _level(agent: Any, skill: str) -> float:
    level = agent.skills.get(skill, 0.0)
    return level if isinstance(level, (int, float)) else 0.0


def _and(names: List[str]) -> str:
    return " and ".join(filter(None, [", ".join(names[:-1]), names[-1]])) if names else "nobody"


def _sentence(text: str) -> str:
    return text[:1].upper() + text[1:]
