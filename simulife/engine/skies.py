"""
What each kind of weather is like for people who live outdoors.

Every weather has hours of its own: rain comes over in the afternoon, fog lifts before
noon, a storm breaks in the evening. Who carries on in it and who takes shelter is
decided in hardships.py, from what somebody is like and from what the village lacks.
"""

import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

DAWN, NIGHT = 6.0, 30.0  # hours of a day, which ends at the next dawn

# Work under the open sky. The rest can be done at home.
OUTSIDE = {"hunt", "forage", "fish", "farm", "wood", "herbs", "explore", "water", "well", "build", "guard"}
FAR = {"hunt", "forage", "herbs", "explore"}  # work that leads out of sight of the village
HEAVY = {"wood", "farm", "build", "hunt"}  # work that makes people sweat


@dataclass(frozen=True)
class Sky:
    rough: float  # how much it takes to go on outside, from 0 to 1
    going_on: Tuple[str, ...]  # how people look who do, fits after "chops firewood"
    wet: float = 0.0  # how soaked somebody gets in half a day
    chill: float = 0.0  # how cold they get
    heat: float = 0.0
    gains: Dict[str, float] = field(default_factory=dict)  # what work yields in it
    only: Optional[frozenset] = None  # the work it spoils, or None for everything outside
    run: str = "looks for shelter"  # what people do when it takes them by surprise
    remarks: Tuple[str, ...] = ()  # what they say about it
    answers: Tuple[str, ...] = ()


SKIES: Dict[str, Sky] = {
    "rainy": Sky(
        0.64,
        ("in the rain, with a hide over the head", "although the rain runs down their neck", "in the pouring rain"),
        wet=0.6,
        chill=0.12,
        gains={"wood": 0.7, "farm": 0.6, "hunt": 0.75, "forage": 0.8, "build": 0.6, "fish": 1.15, "water": 1.4},
        run="runs for shelter from the rain",
        remarks=("Everything I own is wet. Even my dreams.", "Listen to it. It does not even breathe in between.", "It rains into the soup again."),
        answers=("Sit closer. It is dry on this side.", "The ground was thirsty. Let it drink.", "Put a bowl under it. Water that comes to us, for once."),
    ),
    "stormy": Sky(
        1.0,
        ("while branches fly past", "in the middle of the storm, bent double"),
        wet=0.9,
        chill=0.2,
        gains={"wood": 0.4, "farm": 0.3, "hunt": 0.3, "forage": 0.4, "build": 0.3, "fish": 0.4, "water": 1.2, "explore": 0.4, "herbs": 0.4, "guard": 1},
        run="runs home from the storm",
        remarks=("That one was close. Did you count?", "The poles are bending. Do you see it?", "Is everybody in? Say your names."),
        answers=("Hold on to this rope and do not let go.", "It passes. It has always passed.", "Do not look at the light. Look at me."),
    ),
    "snowy": Sky(
        0.6,
        ("knee-deep in the snow", "with snow in their hair", "and blows into their hands between two strokes"),
        wet=0.2,
        chill=0.42,
        gains={"wood": 0.75, "forage": 0.4, "herbs": 0.3, "fish": 0.7, "build": 0.6, "hunt": 1.1, "explore": 0.6},
        run="hurries home through the snow",
        remarks=("It is so quiet since it snows. As if somebody had put a hide over the world.", "I cannot feel my toes. Are they still there?"),
        answers=("Move them. And do not stop.", "You can read in the snow who was here last night.", "Come to the fire. All the way."),
    ),
    "icy": Sky(
        0.64,
        ("with small, careful steps on the ice", "with stiff fingers"),
        chill=0.5,
        gains={"wood": 0.7, "forage": 0.4, "herbs": 0.3, "fish": 0.5, "water": 0.6, "build": 0.6, "explore": 0.5, "farm": 0.4},
        run="goes back to the fire",
        remarks=("The water was hard this morning. I had to break it with a stone.", "Careful. I have been on my back twice today."),
        answers=("Throw ash on the path. That helps a little.", "My beard is frozen. Do not laugh.", "Stay near the fire. The wood will come to you."),
    ),
    "cold": Sky(
        0.46,
        ("and stamps their feet against the cold", "wrapped up to the nose"),
        chill=0.34,
        gains={"forage": 0.6, "herbs": 0.5, "fish": 0.8, "build": 0.85},
        run="goes back to the fire",
        remarks=("The cold sits in my bones today.", "Even the dog does not want to get up."),
        answers=("Then sit where I sit. This stone is warm.", "Two hides are not twice as warm. I tried it.", "Work, and you will be warm."),
    ),
    "windy": Sky(
        0.52,
        ("against the wind", "and holds on to everything that is not tied down"),
        chill=0.08,
        gains={"fish": 0.8, "hunt": 0.85, "build": 0.7},
        only=frozenset({"build", "explore", "fish", "study"}),
        run="gives up because of the wind",
        remarks=("Speak louder! The wind eats half of it!", "This wind makes everybody angry. Have you noticed?"),
        answers=("Tie it down. Tie all of it down.", "It brings something. It always does.", "I cannot hear my own thoughts. It is almost restful."),
    ),
    "hot": Sky(
        0.62,
        ("in the glaring sun", "with sweat running into their eyes"),
        heat=0.4,
        gains={"wood": 0.8, "farm": 0.8, "build": 0.8, "hunt": 0.8, "water": 0.85},
        only=frozenset(HEAVY | {"explore", "forage"}),
        run="looks for shade",
        remarks=("The stones burn through my soles.", "I could drink the river. All of it.", "Nobody should move before the evening."),
        answers=("Go and put your feet in the river. I just did.", "Drink. No, more than that.", "Work early, sleep at noon. The goats have always known that."),
    ),
    "foggy": Sky(
        0.62,
        ("in the thick fog, always calling out to the others", "although nobody can see ten steps ahead"),
        chill=0.08,
        gains={"hunt": 0.6, "forage": 0.8, "explore": 0.5, "guard": 1},
        only=frozenset(FAR),
        run="turns back before the fog swallows the path",
        remarks=("I heard steps out there. They stopped when I stopped.", "The river has gone. I can hear it, but it is gone."),
        answers=("It was you. The fog throws everything back.", "Do not go where you cannot see the fire.", "Wait until it lifts. It always lifts."),
    ),
}
MILD = Sky(0.0, ("",))


def sky_of(weather: str) -> Sky:
    return SKIES.get(weather, MILD)


def hours_of(weather: str, season: str) -> List[Dict[str, Any]]:
    """How a day with this weather goes, hour by hour: {"from", "to", "weather"}."""

    def day(*changes: Tuple[float, str]) -> List[Dict[str, Any]]:
        ends = [start for start, _ in changes[1:]] + [NIGHT]
        return [
            {"from": round(start, 2), "to": round(end, 2), "weather": name}
            for (start, name), end in zip(changes, ends)
            if end > start
        ]

    if weather == "rainy":
        if random.random() < 0.3:
            return day((DAWN, "rainy"), (random.uniform(20, 26), "cloudy"))
        begins = random.uniform(7.5, 15)
        return day((DAWN, "cloudy"), (begins, "rainy"), (begins + random.uniform(3, 9), "cloudy"))
    if weather == "stormy":
        breaks = random.uniform(8.5, 17.5)
        ends = breaks + random.uniform(2.5, 5)
        before = "hot" if season == "summer" and breaks > 12 else "cloudy"
        return day((DAWN, before), (breaks - 1.2, "windy"), (breaks, "stormy"), (ends, "rainy"), (ends + random.uniform(0.7, 2), "clear"))
    if weather == "snowy":
        begins = random.choice((DAWN, random.uniform(7, 13)))
        return day((DAWN, "cold"), (begins, "snowy"), (begins + random.uniform(6, 14), "cold"))
    if weather == "foggy":
        return day((DAWN, "foggy"), (random.uniform(10, 14), "cloudy"), (random.uniform(15, 17), "clear"))
    if weather == "hot":
        return day((DAWN, "sunny"), (random.uniform(9.5, 11.5), "hot"), (random.uniform(17, 19), "sunny"))
    return day((DAWN, weather))


# What people do under a roof while they wait: (who, "does", what the page shows). {child} and {elder} are filled in.
WAITING: Dict[str, Tuple[Tuple[str, str, str], ...]] = {
    "rainy": (
        ("craft", "scrapes a hide under the awning", "craft"),
        ("craft", "carves a spoon and listens to the rain", "craft"),
        ("tent", "puts bowls where it drips through the hides", "tend"),
        ("anyone", "sits under the awning and watches the rain", "huddle"),
        ("anyone", "waits for the rain to stop", "huddle"),
        ("restless", "walks up and down and curses the rain", "look"),
        ("parent", "tells {child} where the rain comes from", "tell"),
        ("child", "jumps from puddle to puddle", "hop"),
        ("child", "lets the rain run over the face and shrieks", "hop"),
    ),
    "stormy": (
        ("strong", "holds on to the tent poles with both arms", "brace"),
        ("strong", "ties down the hides before the wind takes them", "brace"),
        ("strong", "piles stones on the edge of the hides", "tend"),
        ("anyone", "crouches under the awning and waits", "huddle"),
        ("afraid", "holds both hands over the ears", "cower"),
        ("child", "hides the face at every thunderclap", "cower"),
        ("parent", "holds {child} close and counts between flash and thunder", "tell"),
        ("brave", "stands in the open and shouts back at the thunder", "look"),
    ),
    "snowy": (
        ("fire", "warms the hands over the fire", "campfire"),
        ("fire", "sits so close to the fire that the hides steam", "campfire"),
        ("strong", "clears a path through the snow", "dig"),
        ("craft", "sews by the fire with stiff fingers", "campfire"),
        ("child", "throws snowballs at everything that moves", "throw"),
        ("child", "catches snowflakes with the tongue", "look"),
        ("parent", "wraps {child} into another hide", "tell"),
    ),
    "icy": (
        ("fire", "does not move from the fire", "campfire"),
        ("fire", "warms stones in the fire and hands them round", "campfire"),
        ("strong", "scatters ash on the icy path", "dig"),
        ("child", "slides over the frozen puddles", "hop"),
        ("parent", "rubs the cold hands of {child}", "tell"),
    ),
    "cold": (
        ("fire", "warms up by the fire", "campfire"),
        ("fire", "feeds the fire and turns the other side towards it", "campfire"),
        ("craft", "works close to the fire", "campfire"),
        ("child", "runs around the fire to keep warm", "hop"),
        ("parent", "shares a hide with {child}", "tell"),
    ),
    "windy": (
        ("craft", "works in the lee of the tent", "craft"),
        ("strong", "ties down whatever flaps", "brace"),
        ("anyone", "sits with the back to the wind", "huddle"),
        ("child", "leans into the wind and lets it hold them up", "look"),
    ),
    "hot": (
        ("river", "stands in the river to cool down", "wade"),
        ("river", "pours river water over the neck", "wade"),
        ("shade", "dozes in the shade of the awning", "huddle"),
        ("shade", "fans the face with a piece of bark", "huddle"),
        ("child", "splashes everyone who comes close to the river", "wade"),
        ("parent", "takes {child} into the shade and gives them water", "tell"),
    ),
    "foggy": (
        ("fire", "stays where the fire can be seen", "campfire"),
        ("strong", "calls out so that the others find their way back", "call"),
        ("craft", "works within earshot of the others", "craft"),
        ("anyone", "waits for the fog to lift", "huddle"),
        ("child", "hides in the fog and giggles", "look"),
        ("parent", "holds {child} by the hand and does not let go", "tell"),
    ),
}
