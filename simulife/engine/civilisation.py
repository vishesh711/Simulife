"""
Civilisation: how a small band of gatherers becomes a settled people.

Everyone starts with what humans had long before villages: fire, stone tools,
stories and tents of hide. New ideas grow out of daily work, in the order they
could build on each other in real history. Whoever gathers plants notices how
seeds sprout, whoever tends the fire finds out what it does to clay. When enough
has been tried, somebody has the decisive idea, and it changes what the village
does, eats, wears and lives in.

Each idea carries a note on when and where it happened in our own past. Human
history took tens of thousands of years over this; here it takes a year or two.
"""

import random
from dataclasses import dataclass, field
from typing import Any, Dict, Iterable, List, Optional, Tuple

from .troubles import DAILY

HOMES = 6  # places for homes around the fire
HOME_PER_DAY = 0.12  # how much of a hut one good day of building gets done


@dataclass(frozen=True)
class Discovery:
    title: str
    news: str  # "{name} ..."
    idea: str  # what people say while it is still only a hunch
    history: str
    after: Tuple[str, ...]
    work: Tuple[str, ...]  # the kinds of work it grows out of
    effort: float  # good days of work until it is found
    gains: Dict[str, float] = field(default_factory=dict)  # work that now yields more
    warmth: float = 0.0  # how much more of the weather it keeps out


DISCOVERIES: Dict[str, Discovery] = {
    "bow": Discovery(
        "Bow and arrow",
        "{name} bent a branch with a cord and shot the first arrow",
        "A bent branch wants to snap back. Could it throw a spear for me?",
        "Stone and bone points from Sibudu Cave in South Africa suggest bows over 60,000 years ago.",
        (),
        ("hunt", "craft"),
        9,
        {"hunt": 1.3},
    ),
    "sewing": Discovery(
        "Sewn clothes",
        "{name} made a needle from bone and sewed the first warm clothes",
        "If I could pull a thin cord through the hides, the wind would stay out.",
        "A bone needle with an eye from Denisova Cave in Siberia is about 50,000 years old.",
        (),
        ("craft", "hunt", "build"),
        16,
        warmth=0.06,
    ),
    "pottery": Discovery(
        "Pottery",
        "{name} left wet clay in the fire and took out a pot that holds water",
        "The mud around the fire has gone hard as stone. Even the rain does not melt it.",
        "The oldest known pots were made about 20,000 years ago in Xianrendong Cave, China.",
        ("sewing",),
        ("water", "forage", "herbs"),
        30,
        {"water": 1.2, "forage": 1.2},
    ),
    "nets": Discovery(
        "Fishing nets",
        "{name} knotted cords into the first fishing net",
        "One spear, one fish. But many cords tied together, across the whole stream?",
        "A willow net found at Antrea, now in Russia, is about 10,000 years old. Cord is far older.",
        ("sewing",),
        ("fish",),
        18,
        {"fish": 1.4},
    ),
    "huts": Discovery(
        "Permanent homes",
        "{name} persuaded everyone to stay and built a house that does not move",
        "Why do we carry our homes around? The river is here. We could stay.",
        "The Natufians at Ain Mallaha in the Levant lived in stone-walled houses about 14,000 years ago.",
        ("sewing",),
        ("build", "wood"),
        34,
    ),
    "farming": Discovery(
        "Farming",
        "{name} put seeds into the ground on purpose, and they grew",
        "Where I dropped seeds last time, there is grass with grain now. What if I drop them on purpose?",
        "People in the Fertile Crescent began to farm wheat, barley, peas and lentils over 10,000 years ago.",
        ("huts", "pottery"),
        ("forage", "herbs"),
        48,
    ),
    "well": Discovery(
        "The well",
        "{name} dug down until the hole filled with clear water",
        "The ground is wet when I dig deep. Maybe the river runs below us too.",
        "Stone Age wells in western Cyprus are up to 10,500 years old and 8 metres deep.",
        ("huts", "pottery"),
        ("water", "build"),
        55,
    ),
    "herding": Discovery(
        "Herding",
        "{name} raised two wild kids by hand, and the goats stayed",
        "That young goat follows me. If we fed it instead of eating it, there would be more goats.",
        "Goats were herded at Ganj Dareh in the Zagros Mountains of Iran about 10,000 years ago.",
        ("farming",),
        ("hunt", "farm"),
        55,
        {"farm": 1.25},
    ),
    "weaving": Discovery(
        "Weaving",
        "{name} crossed threads over and under each other and held up the first cloth",
        "Look, one thread over, one under. It holds together by itself.",
        "Woven cloth from Catalhoyuk in Turkey, made of tree fibre, is about 8,500 years old.",
        ("farming",),
        ("craft", "farm"),
        60,
        warmth=0.06,
    ),
    "copper": Discovery(
        "Copper",
        "{name} melted green stones in a hot kiln and poured out copper",
        "The green stones weep something shiny when the kiln is very hot.",
        "Copper was smelted at Belovode in Serbia about 7,000 years ago.",
        ("farming", "well"),
        ("craft", "explore"),
        80,
        {"wood": 1.2, "build": 1.3, "craft": 1.2},
    ),
    "wheel": Discovery(
        "The wheel",
        "{name} put two round slices of a trunk on a pole and rolled a load home",
        "The log rolls so easily. It is only the carrying that breaks my back.",
        "Wagons appear in Mesopotamia and Europe at about the same time, some 5,500 years ago.",
        ("copper", "herding"),
        ("wood", "farm"),
        85,
        {"wood": 1.3, "farm": 1.2},
    ),
    "writing": Discovery(
        "Writing",
        "{name} pressed signs into wet clay so that nobody can forget",
        "I scratch one line for every basket. Why not a sign for every word?",
        "The first writing, on clay tablets from Uruk in Mesopotamia, is over 5,200 years old.",
        ("copper", "weaving"),
        ("study",),
        75,
        {"study": 1.5},
    ),
    "bronze": Discovery(
        "Bronze",
        "{name} mixed tin into the copper and made a metal harder than both",
        "Copper bends too soon. That other grey stone, what if I melt them together?",
        "Tin bronze spread through the Near East about 5,000 years ago and gave an age its name.",
        ("copper", "wheel"),
        ("craft", "explore"),
        120,
        {"wood": 1.2, "craft": 1.3},
    ),
    "laws": Discovery(
        "Laws",
        "{name} wrote down rules that are the same for everyone",
        "Yesterday it was allowed and today it is not. It should be written down.",
        "The oldest law code that survives, by King Ur-Nammu of Ur, is about 4,100 years old.",
        ("writing",),
        ("study", "guard"),
        110,
    ),
    "iron": Discovery(
        "Iron",
        "{name} drew glowing iron out of red stones and hammered it into a blade",
        "The red stones must hold metal too. The fire is only not hot enough yet.",
        "Iron was smelted in Anatolia about 4,000 years ago and became common after 1200 BC.",
        ("bronze", "laws"),
        ("craft", "wood"),
        190,
        {"farm": 1.2, "wood": 1.2, "build": 1.2},
    ),
}

# The latest of these that is known names the age.
AGES = [
    (None, "Age of gatherers"),
    ("huts", "First settlement"),
    ("farming", "Age of farmers"),
    ("copper", "Copper Age"),
    ("bronze", "Bronze Age"),
    ("iron", "Iron Age"),
]

# What people are seen doing changes with what they know: kind -> (known, does, did), the last one known counts.
MANNERS: Dict[str, List[Tuple[Optional[str], str, str]]] = {
    "hunt": [
        (None, "hunts with a spear", "went hunting with my spear"),
        ("bow", "hunts with bow and arrow", "went hunting with my bow"),
    ],
    "fish": [
        (None, "spears fish in the river", "speared fish in the river"),
        ("nets", "fishes with a net", "went fishing with the net"),
    ],
    "build": [
        (None, "mends the tents", "mended the tents"),
        ("huts", "builds and repairs the huts", "worked on the huts"),
    ],
    "craft": [
        (None, "chips tools from stone", "chipped a few stone tools"),
        ("pottery", "makes tools and pots", "made tools and pots"),
        ("weaving", "weaves cloth and makes tools", "wove cloth and made tools"),
        ("copper", "hammers copper tools", "hammered copper into tools"),
        ("bronze", "casts bronze tools", "cast tools from bronze"),
        ("iron", "forges iron", "forged iron tools"),
    ],
    "study": [
        (None, "watches the sky and thinks up stories", "watched the sky and thought up a story"),
        ("writing", "writes on clay tablets", "wrote on a clay tablet"),
        ("laws", "studies the laws and records", "studied the records"),
    ],
    "farm": [
        (None, "tends the crops", "worked in the fields"),
        ("herding", "tends the crops and the goats", "looked after the crops and the goats"),
    ],
}

NEEDS = {"farm": "farming", "well": "well"}
REPLACED = {"water": "well"}


class Civilisation:
    tricks: Tuple[Dict[str, Any], ...] = ()  # {"id", "by", "way", "day"}: what made daily life easier, see troubles.py

    def __init__(self) -> None:
        self.effort: Dict[str, float] = {}
        self.known: List[Dict[str, Any]] = []  # {"id", "day", "by"}, oldest first
        self.homes = 0.0

    def knows(self, discovery: Optional[str]) -> bool:
        return discovery is None or any(found["id"] == discovery for found in self.known)

    @property
    def age(self) -> str:
        return [name for discovery, name in AGES if self.knows(discovery)][-1]

    def possible(self, kind: str) -> bool:
        return self.knows(NEEDS.get(kind)) and not (kind in REPLACED and self.knows(REPLACED[kind]))

    def manner(self, kind: str, does: str, did: str) -> Tuple[str, str]:
        """How this work is done today."""
        for discovery, now_does, now_did in MANNERS.get(kind, []):
            if self.knows(discovery):
                does, did = now_does, now_did
        return does, did

    def gain(self, kind: str) -> float:
        gain = 1.0
        for found in self.known:
            gain *= DISCOVERIES[found["id"]].gains.get(kind, 1.0)
        for trick in self.tricks:
            gain *= DAILY[trick["id"]].gains.get(kind, 1.0)
        return gain

    def find_trick(self, name: str, by: str, way: str, day: int) -> None:
        self.tricks = (*self.tricks, {"id": name, "by": by, "way": way, "day": day})

    @property
    def warmth(self) -> float:
        better = [DAILY[trick["id"]] for trick in self.tricks if not self.knows(DAILY[trick["id"]].until or "nothing")]
        return sum(DISCOVERIES[found["id"]].warmth for found in self.known) + sum(trouble.warmth for trouble in better)

    @property
    def housing(self) -> float:
        """From 0.6 when everyone sleeps in a tent to 1 when everyone has a hut."""
        return 0.6 + 0.4 * int(self.homes) / HOMES

    def within_reach(self) -> List[str]:
        return [
            name
            for name, discovery in DISCOVERIES.items()
            if not self.knows(name) and all(self.knows(needed) for needed in discovery.after)
        ]

    def hunch(self, kinds: Iterable[str]) -> Optional[str]:
        """What someone who does this work begins to suspect."""
        ideas = [
            DISCOVERIES[name].idea
            for name in self.within_reach()
            if self.effort.get(name, 0) > 0.35 * DISCOVERIES[name].effort
            and any(kind in DISCOVERIES[name].work for kind in kinds)
        ]
        return random.choice(ideas) if ideas else None

    def learn_from_work(
        self, agents: List[Any], worked: Dict[str, List[str]], day: int, trying: Optional[Dict[str, str]] = None
    ) -> Optional[Dict[str, str]]:
        """Everyone's work today brings ideas closer, above all the work of those who are `trying` to make one
        come true (name -> discovery). Returns the discovery someone makes, at most one a day."""
        trying = trying or {}
        within_reach = self.within_reach()
        found = None
        for agent in random.sample(agents, len(agents)):
            for kind in worked.get(agent.name, []):
                if kind == "build" and self.knows("huts"):
                    self.homes = min(HOMES, self.homes + HOME_PER_DAY * self.gain("build"))
                for name in within_reach:
                    if kind not in DISCOVERIES[name].work:
                        continue
                    self.effort[name] = self.effort.get(name, 0) + insight(agent) * (2 if trying.get(agent.name) == name else 1)
                    if found is None and self.effort[name] >= DISCOVERIES[name].effort:
                        # Whoever tried for it today is the one who gets there.
                        found = {"id": name, "by": next((who for who, what in trying.items() if what == name), agent.name)}
        if found is None:
            return None
        self.known.append({**found, "day": day})
        if found["id"] == "huts":
            self.homes = 1.0
        return {**found, "news": DISCOVERIES[found["id"]].news.format(name=found["by"])}

    def describe(self) -> str:
        """What these people know, for whoever writes their words."""
        known = ["fire", "stone tools", "hide tents"] + [DISCOVERIES[found["id"]].title.lower() for found in self.known]
        unknown = [discovery.title.lower() for name, discovery in DISCOVERIES.items() if not self.knows(name)]
        text = f"They live like real humans in the {self.age}. They know {', '.join(known)}."
        return text + (f" They have never heard of {', '.join(unknown)} and never mention them." if unknown else "")

    def carried_along(self) -> "Civilisation":
        """What people take with them to a new place. Huts and the well stay behind."""
        other = Civilisation()
        other.known = [dict(found) for found in self.known if found["id"] != "well"]
        other.tricks = self.tricks
        reachable = other.within_reach()
        other.effort = {name: effort * 0.6 for name, effort in self.effort.items() if name in reachable}
        return other

    def learn_from(self, name: str, by: str, day: int, village: str) -> None:
        """Someone from another village shows how it is done there."""
        self.known.append({"id": name, "by": by, "day": day, "from": village})
        if name == "huts":
            self.homes = max(self.homes, 1.0)

    def to_dict(self) -> Dict[str, Any]:
        return {"effort": self.effort, "known": self.known, "homes": self.homes, "tricks": list(self.tricks)}

    def restore(self, data: Dict[str, Any]) -> None:
        self.effort, self.known, self.homes = dict(data["effort"]), list(data["known"]), data["homes"]
        self.tricks = tuple(data.get("tricks", ()))


def insight(agent: Any) -> float:
    """How much a day's work teaches: more to the curious and open-minded, little to children."""
    openness = agent.personality_scores.get("openness", 0.5)
    curious = 0.25 if {"curious", "clever", "wise", "adventurous"} & set(agent.traits) else 0.0
    return (0.4 + 0.6 * openness + curious) * (0.3 if agent.age < 14 else 1.0)
