"""
What people look like, and why: mostly like their parents, then like the life they have led.

Everybody is born with a set of features. Children take each one from their mother, their
father or somewhere in between, so families can be told by their noses. Age, hunger, work
and wounds do the rest: hair turns grey, skin gets lines, and scars stay.
"""

import random
import zlib
from typing import Any, Dict, List, Tuple

GROWN = 16
# How much of the features typical of the south and of the east someone has, and the shade of their skin
SHADES = ("#d8ab8d", "#c4906b", "#9f6a46", "#6e432a", "#3d271a")

# From -1 to 1. The page shapes faces and bodies with these, see SHAPES in tools/build_people.py.
FEATURES = (
    "nose_wide", "nose_long", "nose_hump", "jaw", "chin", "cheeks", "lips", "mouth", "eyes", "slant", "ridge", "long", "ears",
)  # fmt: skip
OTHERS = ("height", "build", "strength", "freckles", "curls", "bald", "beard", "red")

# What sets the first five apart. Everything else about them is left to chance.
FOUNDERS: Dict[str, Dict[str, float]] = {
    "Lara": {"south": 0, "east": 0, "shade": 0.12, "dark_hair": 0.45, "red": 0.8, "eyes_dark": 0.2, "freckles": 0.8, "height": 0.1},
    "Aedan": {"south": 0, "east": 0, "shade": 0.2, "dark_hair": 0.55, "red": 0.7, "eyes_dark": 0.6, "freckles": 0.3, "beard": 0.8, "strength": 0.7},
    "Kara": {"south": 0, "east": 1, "shade": 0.24, "dark_hair": 0.97, "red": 0, "eyes_dark": 0.9, "freckles": -1, "height": -0.2},
    "Nyla": {"south": 1, "east": 0, "shade": 0.86, "dark_hair": 0.95, "red": 0, "eyes_dark": 0.8, "freckles": -1, "build": 0.4},
    "Theron": {"south": 1, "east": 0, "shade": 0.95, "dark_hair": 1, "red": 0, "eyes_dark": 1, "freckles": -1, "beard": 0.1, "height": 0.5},
}


class Appearances:
    """Who was born with what. Kept by name, also of those who have died, because their children need it."""

    def __init__(self) -> None:
        self.born_with: Dict[str, Dict[str, float]] = {}

    def of(self, agent: Any, agents: List[Any]) -> Dict[str, float]:
        if agent.name not in self.born_with:
            by_name = {other.name: other for other in agents}
            # Nothing else may depend on when somebody is looked at for the first time.
            chance = random.Random(zlib.crc32(agent.name.encode()))
            parents = [
                self.of(by_name[name], agents)
                for name in agent.family.get("parents", [])
                if name in by_name and by_name[name].age > agent.age
            ]
            self.born_with[agent.name] = inherit(parents, chance) if parents else unlike_anyone(agent.name, chance)
        return self.born_with[agent.name]


def unlike_anyone(name: str, chance: random.Random) -> Dict[str, float]:
    """Somebody whose family nobody here knows."""
    look = {feature: limit(chance.gauss(0, 0.45)) for feature in FEATURES + OTHERS}
    south = chance.choice((0, 0, 0.3, 0.7, 1))
    east = 0 if south > 0.5 else chance.choice((0, 0, 0.4, 1))
    look.update(south=south, east=east, shade=limit(0.18 + 0.68 * south + 0.1 * east + chance.gauss(0, 0.06), 0))
    look["dark_hair"] = limit(chance.uniform(0.1, 0.9) + south + 0.7 * east, 0)
    look["eyes_dark"] = limit(chance.uniform(0, 0.9) + south + 0.7 * east, 0)
    look["red"] = limit(chance.uniform(-1.2, 1) - south - east, 0)
    look.update(FOUNDERS.get(name, {}))
    return look


def inherit(parents: List[Dict[str, float]], chance: random.Random) -> Dict[str, float]:
    mother, father = parents[0], parents[-1]
    look = {}
    for feature in mother:
        a, b = mother[feature], father.get(feature, mother[feature])
        mixed = feature in ("shade", "south", "east", "height")
        share = chance.uniform(0.3, 0.7) if mixed else chance.choice((0.05, 0.2, 0.5, 0.8, 0.95))
        look[feature] = a + (b - a) * share
        if feature in FEATURES + OTHERS:
            look[feature] = limit(look[feature] + chance.gauss(0, 0.12))
    return look


def limit(value: float, low: float = -1) -> float:
    return round(max(low, min(1, value)), 3)


def describe(engine: Any, agent: Any) -> Dict[str, Any]:
    """Everything the page needs to draw this person today."""
    look = engine.appearances.of(agent, engine.agents)
    wounds = engine.wild_animals.wounds_of(agent.name)
    grey = max(0.0, min(1.0, (agent.age - 38 - 8 * look["curls"]) / 28))
    food = getattr(agent, "personal_resources", {}).get("food", 0.5)  # nobody has any before the first day
    expecting = next(
        (one for one in engine.family_manager.pregnancy_manager.active_pregnancies.values() if one["mother"] == agent.name), None
    )
    start = expecting and expecting["conception_day"]
    return {
        "words": in_words(agent, look, grey, wounds),
        "features": {feature: look[feature] for feature in FEATURES},
        "south": look["south"],
        "east": look["east"],
        "skin": shade_of(look["shade"]),
        "hair": hair_of(look, grey),
        "eyes": eyes_of(look),
        "height": look["height"],
        "build": limit(look["build"] * 0.7 + (food - 0.55) * 0.6 - 0.8 * max(0.0, 0.7 - agent.health)),
        "strength": limit(look["strength"] + (0.3 if agent.age < 50 else -0.2)),
        "freckles": max(0.0, look["freckles"]),
        "curls": look["curls"],
        "bald": max(0.0, look["bald"]) * max(0.0, min(1.0, (agent.age - 30) / 30)) if agent.gender == "male" else 0,
        "beard": beard_of(agent, look),
        "old": max(0.0, min(1.0, (agent.age - 34) / 42)),
        "expecting": max(0.0, min(1.0, (engine.world.current_day - start) / (expecting["due_date"] - start))) if expecting else 0,
        "wounds": [wound.to_dict(engine.world.current_day) for wound in wounds],
        "trophies": engine.wild_animals.trophies.get(agent.name, 0),
    }


def beard_of(agent: Any, look: Dict[str, float]) -> float:
    """From 0 for a smooth chin to 1 for a full beard."""
    if agent.gender != "male" or agent.age < 17:
        return 0
    return round(max(0.0, min(1.0, 0.45 + 0.55 * look["beard"])) * min(1.0, (agent.age - 16) / 10), 2)


def mix(a: str, b: str, share: float) -> str:
    pairs = zip((a[1:3], a[3:5], a[5:7]), (b[1:3], b[3:5], b[5:7]))
    return "#" + "".join(f"{round(int(x, 16) + (int(y, 16) - int(x, 16)) * share):02x}" for x, y in pairs)


def shade_of(shade: float) -> str:
    place = shade * (len(SHADES) - 1)
    low = min(int(place), len(SHADES) - 2)
    return mix(SHADES[low], SHADES[low + 1], place - low)


def hair_of(look: Dict[str, float], grey: float) -> str:
    dark = look["dark_hair"]
    brown = mix("#c9a468", "#5a3a22", dark / 0.6) if dark < 0.6 else mix("#5a3a22", "#17120f", (dark - 0.6) / 0.4)
    return mix(mix(brown, "#9a4a22", max(0.0, look["red"]) * (1 - dark * 0.3)), "#c6b9a6", grey * 0.9)


def eyes_of(look: Dict[str, float]) -> str:
    dark = look["eyes_dark"]
    if dark < 0.35:
        return ("green", "grey", "blue")[int(look["ears"] * 50) % 3]
    return "brownlight" if dark < 0.55 else "brown" if dark < 0.8 else "darkbrown"


def hair_words(look: Dict[str, float], grey: float) -> str:
    dark = look["dark_hair"]
    word = "red" if look["red"] > 0.5 and dark < 0.8 else "black" if dark > 0.85 else "brown" if dark > 0.4 else "fair"
    return "white hair" if grey > 0.85 else f"{word} hair with grey in it" if grey > 0.25 else f"{word} hair"


def in_words(agent: Any, look: Dict[str, float], grey: float, wounds: List[Any]) -> str:
    """How others would describe them to somebody who has never met them. Fits after a name and "is"."""
    if agent.age < 3:
        return f"very small, with {hair_words(look, 0)}"
    size = "tall" if look["height"] > 0.3 else "short" if look["height"] < -0.3 else ""
    build = "broad" if look["build"] > 0.35 else "thin" if look["build"] < -0.35 or agent.health < 0.5 else "strong" if look["strength"] > 0.3 else ""
    if agent.age < GROWN:
        size, build = {"tall": "tall for their age", "short": "small for their age"}.get(size, ""), ""
    body = " and ".join(word for word in (size, build) if word) or "of middle height"
    remarkable: List[Tuple[float, str]] = [
        (look["nose_hump"], "a hooked nose"),
        (look["nose_wide"], "a broad nose"),
        (-look["nose_wide"], "a narrow nose"),
        (look["nose_long"], "a long nose"),
        (look["jaw"], "a square jaw"),
        (look["chin"], "a strong chin"),
        (look["cheeks"], "high cheekbones"),
        (look["lips"], "full lips"),
        (-look["lips"], "thin lips"),
        (look["ears"], "ears that stick out"),
        (look["eyes"], "large eyes"),
        (look["ridge"], "heavy brows"),
        (look["freckles"] * 1.2, "freckles"),
    ]
    remarkable.sort(reverse=True)
    # One word about each part of the face: nobody has "a broad nose and a hooked nose".
    striking = {word.split()[-1]: word for _, word in reversed(remarkable)}
    face = [word for strength, word in remarkable if strength > 0.25 and striking[word.split()[-1]] == word][:2]
    if agent.gender == "male" and beard_of(agent, look) > 0.5:
        face.append("a beard")
    text = f"{body}, with {hair_words(look, grey)}, {eyes_of(look).replace('brownlight', 'light brown').replace('darkbrown', 'dark brown')} eyes"
    text += "".join(f", {word}" for word in face[:-1]) + (f" and {face[-1]}" if face else "")
    scars = [wound for wound in wounds if wound.healed and wound.depth > 1]
    if scars:
        text += f", and a scar on the {scars[-1].where} from {scars[-1].by}"
    return text
