"""
The animals early people had to reckon with: where they live, how they behave, what they do to people.

Every kind has its own nature, and so there is a right and a wrong thing to do in front of
it. Whoever runs from a wolf is chased, whoever shouts at a boar is charged. Nobody knows
that at first. How they find out is in wild_animals.py.
"""

from dataclasses import dataclass
from typing import Dict, List, Tuple

# What somebody may do when a dangerous animal stands in front of them
STAND, SHOUT, THROW, BACK, RUN, FREEZE, CLIMB, SHIELD, COME = (
    "stands", "shouts", "throws", "backs", "runs", "freezes", "climbs", "shields", "comes",
)  # fmt: skip


@dataclass(frozen=True)
class Species:
    one: str  # "a wolf"
    few: str  # "{n} wolves", for more than one of them
    group: Tuple[int, int]
    where: Dict[str, Tuple[float, ...]]  # place -> how likely it is there in spring, summer, autumn and winter
    danger: float  # how badly it hurts people, from 0 to 1
    toughness: float  # what it takes to stand up to one of them
    hunts_people: float  # how much hunger drives it to them. The others only defend themselves
    wise: Tuple[str, ...]  # what helps against it
    foolish: Tuple[str, ...]  # what makes it worse
    lesson: str  # what people learn in the end, fits after "that"
    wounds: Tuple[Tuple[str, Tuple[str, ...]], ...]  # what kind and where
    names: Tuple[str, ...]  # what people call one they are afraid of
    comes: Tuple[str, ...]  # how it begins, for {who} "in the forest"
    signs: Tuple[str, ...]  # what people notice before they ever see it
    leaves: Tuple[str, ...]
    raids: str = ""  # what it takes at night, "" if it keeps away from homes
    meat: float = 0.0  # for each of them


# Always these sides, because the page has a bandage for the left arm and one for the right leg
LIMBS = ("left arm", "left hand", "right leg", "right thigh")

SPECIES: Dict[str, Species] = {
    "wolf": Species(
        "a wolf",
        "{n} wolves",
        (3, 6),
        {"forest": (0.7, 0.4, 0.8, 1.3), "fields": (0.3, 0.1, 0.3, 0.8), "river": (0.2, 0.1, 0.3, 0.6), "mountains": (0.5, 0.4, 0.5, 0.4)},
        0.45,
        0.45,
        1.0,
        (STAND, SHOUT, THROW),
        (RUN, FREEZE),
        "wolves follow whoever runs, and give way to whoever stands still and shouts",
        (("bite", LIMBS + ("left hand",)),),
        ("One-Ear", "Greyback", "the Pale One", "Broken Tooth", "the Limping One"),
        (
            "{who} hears a twig break {place}, and then a second one on the other side",
            "Grey shapes come out from between the trees and spread out around {who}",
            "{who} smells them before seeing them",
        ),
        (
            "Wolves howled in the night, closer than yesterday",
            "There are paw prints at the edge of the village, wider than a hand",
            "In the morning the snow around the homes was full of tracks",
        ),
        ("The wolves turn away one after the other, as if it had been their own idea",),
        "goat",
        0.05,
    ),
    "bear": Species(
        "a bear",
        "a bear with {n} cubs",
        (1, 1),
        {"forest": (0.6, 0.5, 0.9, 0.0), "river": (0.4, 0.6, 0.6, 0.0), "mountains": (0.6, 0.6, 0.5, 0.0)},
        0.75,
        1.5,
        0.35,
        (BACK, FREEZE, SHIELD),
        (RUN, THROW, STAND),
        "a bear wants to be left alone, and lets go of whoever backs away slowly and speaks softly",
        (("claw wound", ("back", "left shoulder", "face", "chest")), ("bite", LIMBS)),
        ("Old Breaker", "the Brown Mother", "the Honey Thief", "Scarface"),
        (
            "Something that {who} took for a rock {place} gets up",
            "{who} comes around a bush, and there it stands, as surprised as they are",
            "A bear rises on its hind legs in front of {who}, taller than any hut",
        ),
        (
            "Someone found a tree with its bark torn off, higher than anyone can reach",
            "Something large had turned over every stone by the water",
            "The berries on the far side are gone, and the bushes are flattened",
        ),
        ("The bear drops to its feet, huffs, and walks off without looking back",),
        "stores",
        0.35,
    ),
    "lion": Species(
        "a cave lion",
        "{n} cave lions",
        (1, 2),
        {"mountains": (0.5, 0.4, 0.5, 0.6), "forest": (0.1, 0.1, 0.2, 0.35), "fields": (0.1, 0.25, 0.2, 0.15)},
        0.85,
        1.2,
        0.8,
        (STAND, SHOUT, BACK),
        (RUN, FREEZE),
        "a lion only comes from behind, and never at someone who looks it in the eye",
        (("claw wound", ("back", "left shoulder", "neck")), ("bite", LIMBS)),
        ("the Silent One", "Yellow Eye", "the Shadow", "Longtooth"),
        (
            "All the birds {place} fall silent. {who} turns around slowly",
            "{who} has had the feeling of being watched all morning. Now the grass moves",
            "What {who} took for dry grass {place} has eyes",
        ),
        (
            "Somebody saw two yellow eyes above the village, and then they were gone",
            "Half a deer lay on a rock in the hills, dragged up there by something strong",
            "The goats did not want to leave the pen, and nobody knew why",
        ),
        ("The lion looks at them for a long time, and is gone between one breath and the next",),
        "goat",
        0.25,
    ),
    "boar": Species(
        "a wild boar",
        "{n} wild boars",
        (1, 4),
        {"forest": (0.6, 0.5, 0.9, 0.5), "fields": (0.5, 0.6, 0.9, 0.2)},
        0.4,
        0.7,
        0.0,
        (CLIMB, BACK, STAND),
        (RUN, SHOUT, THROW),
        "a boar charges at noise, and runs past whoever steps aside or climbs up somewhere",
        (("gash", ("right leg", "right thigh")),),
        ("Split Tusk", "the Digger", "Black Bristle", "the Old Sow"),
        (
            "{who} hears grunting {place}, and the bushes begin to shake",
            "A boar shoots out of the undergrowth, right at {who}",
            "{who} steps between a sow and her young without knowing it",
        ),
        (
            "Half a night was enough: the ground at the edge of the field is dug up",
            "There is black hair and mud on the trunk of an oak, at the height of a hip",
        ),
        ("The boar shakes its head, turns, and crashes away through the bushes",),
        "field",
        0.2,
    ),
    "snake": Species(
        "a viper",
        "{n} vipers",
        (1, 1),
        {"fields": (0.6, 1.1, 0.5, 0.0), "forest": (0.3, 0.6, 0.3, 0.0), "river": (0.3, 0.7, 0.3, 0.0), "mountains": (0.4, 0.7, 0.3, 0.0)},
        0.5,
        0.15,
        0.0,
        (FREEZE, BACK),
        (RUN, STAND, THROW, SHOUT),
        "a snake never follows anyone, and strikes only at what moves close to it",
        (("snake bite", ("right foot", "left hand", "right leg")),),
        ("the Crooked One", "the Grass Ghost"),
        (
            "{who} reaches between two stones {place}, and something hisses",
            "Right in front of {who}, the ground {place} moves",
            "A viper lies in the sun {place}, one step away from {who}",
        ),
        ("Someone found the skin of a snake between the stones, whole and empty",),
        ("The snake pours itself into a gap between the stones",),
    ),
}

BY = {"wolf": "a wolf", "bear": "a bear", "lion": "a lion", "boar": "a boar", "snake": "a snake"}

# Where it happens
PLACES = {
    "forest": "in the forest",
    "river": "down by the river",
    "fields": "out in the fields",
    "mountains": "on the mountain path",
    "village_center": "between the homes",
}

# How others tell afterwards what somebody did. After a name
DID = {
    STAND: "stood their ground",
    SHOUT: "shouted and waved both arms",
    THROW: "threw stones",
    BACK: "backed away, step by step",
    RUN: "ran",
    FREEZE: "could not move",
    CLIMB: "climbed up out of reach",
    SHIELD: "stepped in front of {other}",
    COME: "came running to help",
}
DID_MYSELF = {
    STAND: "I stood my ground",
    SHOUT: "I shouted and waved my arms",
    THROW: "I threw stones",
    BACK: "I backed away, step by step",
    RUN: "I ran",
    FREEZE: "I could not move",
    CLIMB: "I climbed up out of reach",
    SHIELD: "I stepped in front of {other}",
    COME: "I heard the shouting and ran there",
}

# What people call out while it happens
CALLS: Dict[str, Tuple[str, ...]] = {
    STAND: ("Get back! Go!", "Not one step closer.", "Behind me, all of you!"),
    SHOUT: ("HEY! HEY! Away with you!", "Make noise! Everybody, make noise!", "Away! AWAY!"),
    THROW: ("Take that!", "Stones! Use the stones!"),
    BACK: ("Slowly. Nobody runs.", "Easy. Easy now. We are leaving.", "Do not turn your back on it."),
    RUN: ("RUN!", "To the fire! Run!", "Help! HELP!"),
    FREEZE: ("...", "It has seen me."),
    CLIMB: ("Up here! Climb!", "Get off the ground!"),
    SHIELD: ("Behind me! Stay behind me!", "{other}, do not move. I am here.", "You will have to get past me."),
    COME: ("Hold on! I am coming!", "You are not alone!", "Leave them alone!"),
}

# How people who were there talk about it on the same day
TELLING: Dict[str, Tuple[str, ...]] = {
    STAND: (
        "I looked at it and thought: one of us has to go, and it will not be me.",
        "My knees were shaking the whole time. I only hope nobody saw it.",
    ),
    SHOUT: ("I have no voice left. I have never shouted like that.", "I made myself as big as I could. I did not feel big."),
    THROW: ("I must have thrown every stone there was.", "One of them hit. It looked at me then, only at me."),
    BACK: ("I kept talking to it. I have no idea what I said.", "Every step backwards took a whole year."),
    RUN: ("I ran. I did not think. I just ran.", "I can still hear it behind me."),
    FREEZE: ("I could not move. Not even a finger.", "I stood there like a tree. I wanted to scream and nothing came."),
    CLIMB: ("I did not know that I can climb that fast.", "I sat up there and shook until it was gone."),
    SHIELD: ("I did not decide it. I was just suddenly standing there.", "What else should I have done?"),
    COME: ("I heard the scream and my feet were already running.", "I thought I would be too late."),
}

# What a village starts to do once people have had enough. Effect, what sets it off, and how it is told
PRECAUTIONS = {
    "together": ("Nobody goes into the forest alone any more", "going out in twos and threes"),
    "fires": ("From now on, fires burn at the edge of the village all night", "keeping fires burning through the night"),
    "fence": ("A fence of thorns and sharpened posts now runs around the homes", "building a fence around the village"),
}

CARE = {
    "bite": ("washes the bite and binds it with moss", "presses moss on the bite"),
    "claw wound": ("sews the wound with a bone needle", "cleans the deep scratches with hot water"),
    "gash": ("binds the leg tightly", "closes the gash with honey and cloth"),
    "snake bite": ("sucks out the poison and ties off the limb", "keeps the limb low and gives them bitter tea"),
}


# What character makes likely, before anybody has learned better
LEANINGS: Dict[str, Dict[str, float]] = {
    "brave": {STAND: 1.0, SHIELD: 0.8, COME: 0.8, RUN: -0.8, FREEZE: -0.6},
    "protective": {SHIELD: 1.2, COME: 1.0, STAND: 0.6, RUN: -0.6},
    "loyal": {SHIELD: 0.6, COME: 0.8},
    "proud": {STAND: 0.6, RUN: -0.5},
    "stubborn": {STAND: 0.6, BACK: -0.3},
    "competitive": {THROW: 0.5, STAND: 0.4},
    "adventurous": {THROW: 0.4, STAND: 0.3, FREEZE: -0.4},
    "restless": {RUN: 0.4, THROW: 0.3},
    "cautious": {BACK: 0.8, RUN: 0.4, CLIMB: 0.4, STAND: -0.4},
    "suspicious": {BACK: 0.4, RUN: 0.2},
    "patient": {BACK: 0.6, FREEZE: 0.2, RUN: -0.3},
    "wise": {BACK: 0.7, SHOUT: 0.3, RUN: -0.5},
    "clever": {CLIMB: 0.5, BACK: 0.4},
    "practical": {SHOUT: 0.4, CLIMB: 0.4},
    "gentle": {BACK: 0.4, FREEZE: 0.4, THROW: -0.5},
    "kind": {SHIELD: 0.4, COME: 0.4},
    "empathetic": {SHIELD: 0.4, COME: 0.3, FREEZE: 0.2},
    "withdrawn": {FREEZE: 0.5, RUN: 0.2},
    "bitter": {THROW: 0.3},
    "curious": {FREEZE: 0.3, BACK: 0.2},
    "optimistic": {SHOUT: 0.3},
    "ambitious": {STAND: 0.3},
}


def called(species: str, count: int) -> str:
    """Such as "4 wolves"."""
    kind = SPECIES[species]
    words = {2: "two", 3: "three", 4: "four", 5: "five", 6: "six"}
    if count == 1:
        return kind.one
    return kind.few.format(n=words.get(count, "many"))


def names_left(species: str, taken: List[str]) -> List[str]:
    return [name for name in SPECIES[species].names if name not in taken]
