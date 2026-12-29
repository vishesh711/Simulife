"""
What people keep up together: a council, lessons for the children, care for the sick,
stones for the dead, a feast in autumn.

None of it exists until somebody misses it and finds others who want it too (see
undertakings.py). Then it has members who really do it: they meet on certain days, the
others can watch them, and it helps. It lasts as long as someone carries it on.
"""

import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .daily_life import CLOSE, Gathering, skill_level

ADULT = 16
MOST_MEMBERS = 5
DAYS_TO_FIND_SOMEONE = 120  # an institution with too few members ends after this
FEAST_DAY = 240  # of 360, late in autumn's first half, when the stores are full


@dataclass(frozen=True)
class Kind:
    title: str
    wish: str  # fits after "wants to"
    news: str  # "{names} ..." when it begins
    ended: str
    members: int  # how many it takes
    traits: Tuple[str, ...]
    purposes: Tuple[str, ...]
    callings: Tuple[str, ...]
    ask: Tuple[str, ...]  # how someone asks another to join


KINDS: Dict[str, Kind] = {
    "council": Kind(
        "the council",
        "bring people together who settle quarrels before they grow",
        "{names} will sit down with everyone who quarrels, and people call them the council",
        "The council does not meet any more",
        3,
        ("wise", "patient", "diplomatic", "empathetic", "loyal", "ambitious", "protective"),
        ("unite",),
        ("guard", "storyteller"),
        (
            "Two people quarrel and everyone looks at the ground. I want us to sit down with them. Will you?",
            "Someone has to listen before it gets worse. You would be good at that.",
        ),
    ),
    "lessons": Kind(
        "the lessons",
        "teach the children together",
        "{names} will teach the children what they know",
        "Nobody teaches the children together any more",
        2,
        ("wise", "patient", "curious", "kind"),
        ("understand", "family"),
        ("storyteller", "toolmaker", "hunter"),
        (
            "The little ones pick up what they can, by chance. We could teach them properly, you and I.",
            "Who will know all this when we are gone? Help me teach them.",
        ),
    ),
    "care": Kind(
        "the healers",
        "look after the sick together",
        "{names} will look after everyone who is ill, and people call them the healers",
        "Nobody goes from tent to tent to look after the sick any more",
        2,
        ("kind", "empathetic", "gentle", "compassionate"),
        ("heal",),
        ("healer", "gatherer"),
        (
            "I cannot look after the sick alone. Come with me, I will show you which leaves help.",
            "Nobody should lie there alone when they are ill. Will you help me?",
        ),
    ),
    "stones": Kind(
        "the stones for the dead",
        "raise a stone for everyone who died",
        "{names} raise a stone for everyone who died, so that nobody is forgotten",
        "Nobody looks after the stones for the dead any more",
        2,
        ("empathetic", "wise", "loyal", "withdrawn", "gentle"),
        ("unite", "heal"),
        ("storyteller", "builder"),
        (
            "I do not want them to be forgotten. Help me carry a stone up from the river.",
            "There should be a place to go to when we miss them. Will you build it with me?",
        ),
    ),
    "feast": Kind(
        "the autumn feast",
        "hold a feast every autumn",
        "{names} want everyone to feast together each autumn when the stores are full",
        "Nobody prepares the autumn feast any more",
        2,
        ("optimistic", "kind", "adventurous", "creative", "proud"),
        ("unite", "make", "family"),
        ("hunter", "fisher", "storyteller", "farmer"),
        (
            "When the stores are full we should all stop working for a day and eat until we fall over. Help me with it?",
            "We work and we sleep. I want one evening a year that is different. Are you in?",
        ),
    ),
}


@dataclass
class Institution:
    kind: str
    village: int
    founder: str
    since: int
    why: str
    members: List[str]
    met: int = 0  # how many times
    last_met: int = -1
    alone_since: Optional[int] = None  # when it last had enough members
    ended: Optional[int] = None

    @property
    def title(self) -> str:
        return KINDS[self.kind].title


@dataclass
class Need:
    """What could make somebody in this village wish for something."""

    people: List[Any]
    children: int
    quarrels: int  # that began here within half a year
    sick: List[Any]
    dead: List[str]  # who died here or was close to someone here, the latest last
    lost: Dict[str, str] = field(default_factory=dict)  # name -> whom they lost lately
    had: List[str] = field(default_factory=list)  # what existed here once and ended


def reasons(need: Need, agent: Any) -> Dict[str, Tuple[float, str]]:
    """How much someone misses each thing that does not exist yet, and why (after "because")."""
    grown = sum(person.age >= ADULT for person in need.people)
    missed = {}
    if grown >= 5 and need.quarrels >= 2:
        missed["council"] = (0.25 * min(need.quarrels, 5), "too many quarrels end in silence")
    if need.children >= 2:
        missed["lessons"] = (0.3 * min(need.children, 4), "there are children here who learn only by chance")
    if need.sick:
        missed["care"] = (0.7, f"{need.sick[0].name} lies ill")
    if agent.name in need.lost:
        missed["stones"] = (1.1, f"{need.lost[agent.name]} should not be forgotten")
    elif len(need.dead) >= 2:
        missed["stones"] = (0.3, f"{need.dead[-1]} should not be forgotten")
    if len(need.people) >= 8:
        never = "feast" not in need.had
        missed["feast"] = (0.4, "they have never celebrated together" if never else "autumn is not the same without it")
    return missed


def suits(kind: str, agent: Any, purpose: Optional[str], calling: str) -> float:
    """How much of this someone has in them, from 0 to about 1.3."""
    wanted = KINDS[kind]
    fits = 0.25 * min(2, len(set(wanted.traits) & set(agent.traits)))
    return fits + 0.5 * (purpose in wanted.purposes) + 0.3 * (calling in wanted.callings)


class Institutions:
    def __init__(self) -> None:
        self.all: List[Institution] = []

    def active(self, village: Optional[int] = None) -> List[Institution]:
        return [one for one in self.all if one.ended is None and village in (None, one.village)]

    def has(self, village: int, kind: str) -> bool:
        return any(one.kind == kind for one in self.active(village))

    def found(self, kind: str, founder: Any, helpers: List[Any], why: str, day: int) -> Institution:
        members = [founder.name, *(helper.name for helper in helpers)]
        begun = Institution(kind, founder.village, founder.name, day, why, members[:MOST_MEMBERS])
        self.all.append(begun)
        return begun

    # What happens on the days they meet

    def gather(self, village: int, people: List[Any], quarrels: List[Any], dead: List[str], day: int) -> List[Gathering]:
        """Who comes together here at noon today, and what for. At most one gathering a day."""
        here = {agent.name: agent for agent in people}
        for one in random.sample(self.active(village), len(self.active(village))):
            members = [here[name] for name in one.members if name in here and here[name].health > 0.3]
            if members:
                gathering = getattr(self, f"_{one.kind}")(one, members, here, quarrels, dead, day)
                if gathering:
                    one.met, one.last_met = one.met + 1, day
                    return [gathering]
        return []

    @staticmethod
    def _council(one, members, here, quarrels, dead, day) -> Optional[Gathering]:
        open_ones = [q for q in quarrels if all(name in here for name in q.people) and day - q.since >= 3]
        if not open_ones or day - one.last_met < 8:
            return None
        quarrel = min(open_ones, key=lambda q: q.heard)
        a, b = quarrel.people
        judges = [member for member in members if member.name not in quarrel.people]
        if not judges:
            return None
        quarrel.heard = day
        speaker = judges[0].name
        return Gathering(
            "council",
            [*(judge.name for judge in judges), a, b],
            f"the quarrel over {quarrel.reason}",
            f"The council sits down with {a} and {b}, who quarrel over {quarrel.reason}. They want an end to it.",
            [
                (speaker, f"Sit down, both of you. It is about {quarrel.reason}. {a}, you first."),
                (a, random.choice(["I was in the right, and everyone knows it.", "It is not the thing itself. It is how."])),
                (b, random.choice(["You could have asked me. You never ask.", "That is only half of it."])),
                (judges[-1].name, random.choice(["You both have to live here tomorrow.", "What would it take to end this?"])),
                (a, random.choice(["Let me think about it.", "I would settle for an honest word."])),
                (b, random.choice(["So would I.", "We will see."])),
            ],
        )

    @staticmethod
    def _lessons(one, members, here, quarrels, dead, day) -> Optional[Gathering]:
        children = [agent for agent in here.values() if 4 <= agent.age < ADULT]
        if not children or day - one.last_met < 6:
            return None
        teacher = random.choice(members)
        skill = max(teacher.skills, key=lambda name: skill_level(teacher, name), default=None)
        if skill is None:
            return None
        for child in children:
            level = skill_level(child, skill)
            child.skills[skill] = round(max(level, min(0.7 * skill_level(teacher, skill), level + 0.02)), 4)
        child = random.choice(children).name
        what = skill.replace("_", " ")
        return Gathering(
            "lessons",
            [teacher.name, *(pupil.name for pupil in children)],
            what,
            f"{teacher.name} teaches the children about {what}. One of them asks something nobody has an answer to.",
            [
                (teacher.name, f"Come closer. Today I show you something about {what}."),
                (child, random.choice(["Why does it work like that?", "My way is faster. Look!", "Can I try it first?"])),
                (teacher.name, random.choice(["Slowly. Watch my hands.", "Good question. I asked the same once."])),
                (random.choice(children).name, random.choice(["Again! Show it again.", "I want to do that too."])),
            ],
        )

    @staticmethod
    def _care(one, members, here, quarrels, dead, day) -> Optional[Gathering]:
        sick = [agent for agent in here.values() if agent.health < 0.6]
        if not sick or day - one.last_met < 4:
            return None
        weakest = min(sick, key=lambda agent: agent.health)
        helpers = [member for member in members if member is not weakest][:2]
        if not helpers:
            return None
        weakest.health = min(1.0, weakest.health + 0.08)
        return Gathering(
            "care",
            [*(helper.name for helper in helpers), weakest.name],
            f"{weakest.name}'s health",
            f"The healers sit with {weakest.name}, who is ill, and bring something bitter to drink.",
            [
                (helpers[0].name, random.choice(["Drink this. All of it.", "Let me feel your forehead."])),
                (weakest.name, random.choice(["It tastes like the bottom of the river.", "I am fine. Truly."])),
                (helpers[-1].name, random.choice(["You are not. Lie down.", "Tomorrow it will be better."])),
                (weakest.name, random.choice(["Stay a little, will you?", "Thank you. I mean it."])),
            ],
        )

    @staticmethod
    def _stones(one, members, here, quarrels, dead, day) -> Optional[Gathering]:
        if not dead or (one.last_met >= 0 and day - one.last_met < 90):
            return None
        gone, speaker = dead[-1], members[0].name
        there = [agent for agent in here.values() if agent.age >= 4]
        second = random.choice([agent.name for agent in there if agent.name != speaker] or [speaker])
        for agent in there:
            if agent.emotion in ("grieving", "sad"):
                agent.emotion, agent.emotion_intensity = "at peace", 0.4
            agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.03)
        return Gathering(
            "stones",
            [agent.name for agent in there],
            f"{gone} and the others who died",
            f"They stand by the stones for the dead and remember {gone}. Nobody hurries.",
            [
                (speaker, f"This one is for {gone}. Put your hand on it, it is warm from the sun."),
                (second, random.choice([f"{gone} would have laughed at us, standing here.", "I still listen for the footsteps."])),
                (speaker, random.choice(["As long as we come here, they are not gone.", "Say their names. All of them."])),
            ],
        )

    @staticmethod
    def _feast(one, members, here, quarrels, dead, day) -> Optional[Gathering]:
        if day % 360 != FEAST_DAY:
            return None
        for agent in here.values():
            agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.05)
            agent.emotion, agent.emotion_intensity = "joyful", 0.8
        for quarrel in quarrels:
            quarrel.heard = day  # it is hard to stay angry with a full mouth
        host = members[0].name
        others = [agent.name for agent in here.values() if agent.age >= 4 and agent.name != host] or [host]
        return Gathering(
            "feast",
            [host, *others],
            "the autumn feast",
            "It is the autumn feast. Everyone has eaten too much, and nobody wants to go to sleep.",
            [
                (host, "No work tomorrow before noon! The stores are full, and tonight we eat."),
                (random.choice(others), "Who made this? Tell me, or I will marry whoever it was."),
                (random.choice(others), "Sing the one about the hunt. No, the long one!"),
                (host, "To those who are here. And to those who should be."),
                (random.choice(others), "Every year. Promise me, every year."),
            ],
            evening=True,
        )

    # How they go on

    def live_on(self, agents: List[Any], purposes: Any, callings: Any, day: int) -> List[Dict[str, Any]]:
        """Members die or leave, and others take their place. Returns what ended."""
        events = []
        for one in self.active():
            people = [agent for agent in agents if agent.is_alive and agent.village == one.village]
            grown = {agent.name: agent for agent in people if agent.age >= ADULT}
            one.members = [name for name in one.members if name in grown]
            least = KINDS[one.kind].members
            if len(one.members) < least:
                one.alone_since = one.alone_since if one.alone_since is not None else day
                self._find_someone(one, grown, purposes, callings)
            if len(one.members) >= least:
                one.alone_since = None
            elif not one.members or day - one.alone_since >= DAYS_TO_FIND_SOMEONE:
                one.ended = day
                if people:
                    names = [agent.name for agent in people if agent.name in one.members]
                    events.append(
                        {"type": "institution_ended", "people": names, "village": one.village, "news": KINDS[one.kind].ended}
                    )
        return events

    @staticmethod
    def _find_someone(one: Institution, grown: Dict[str, Any], purposes: Any, callings: Any) -> None:
        for name, agent in grown.items():
            if name in one.members or not one.members:
                continue
            fit = suits(one.kind, agent, purposes.of(name), callings.title(name))
            friend = any(agent.relationships.get(member) in CLOSE for member in one.members)
            if random.random() < 0.02 * (fit + 0.3 * friend):
                one.members.append(name)
                agent.memory.store_memory(
                    f"I will help with {one.title} from now on", importance=0.7, emotion="determined", memory_type="goal"
                )
                return
