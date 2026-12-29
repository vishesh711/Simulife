"""
Newcomers: travellers who settle in the village.

A handful of founders is too few to last. While the village is small, now and
then someone comes over the mountains and stays, bringing their own character
and skills. Nobody travels in winter, or settles where people go hungry.
"""

import random
from typing import Any, Dict, List, Optional

SMALL_VILLAGE = 8  # Below this many adults, people are welcome and come often
FULL_VILLAGE = 12  # From this many adults on, nobody new settles

DAYS_BETWEEN = {"small": 45, "growing": 240}

NAMES = {
    "female": ["Maren", "Sela", "Tamsin", "Orla", "Wren", "Isolde", "Hanne", "Yara", "Runa", "Petra", "Zora", "Linnea"],
    "male": [
        "Bram",
        "Tobias",
        "Idris",
        "Marek",
        "Rowan",
        "Joren",
        "Callum",
        "Emric",
        "Stellan",
        "Davin",
        "Osric",
        "Hale",
    ],
}

# What someone is like, what they are good at and what they want
CALLINGS = [
    (["practical", "patient"], {"crafting": 0.8, "strategy": 0.5}, ["build homes that last", "protect the village"]),
    (["kind", "patient"], {"herbalism": 0.7, "healing": 0.6}, ["heal the sick", "live in peace"]),
    (["loyal", "practical"], {"survival": 0.8, "athletics": 0.6}, ["provide for everyone", "find a home"]),
    (["curious", "wise"], {"research": 0.7, "wisdom": 0.6}, ["learn the old stories", "discover new things"]),
    (
        ["optimistic", "adventurous"],
        {"exploration": 0.8, "storytelling": 0.6},
        ["explore unknown lands", "make friends"],
    ),
    (["protective", "loyal"], {"combat": 0.7, "leadership": 0.5}, ["protect the village", "raise a family"]),
]


def traveller(world: Any, agents: List[Any], everyone: Optional[List[Any]] = None) -> Optional[Dict[str, Any]]:
    """Who arrives today where `agents` live, as an agent configuration, or None on most days."""
    adults = [agent for agent in agents if agent.is_alive and agent.age >= 18]
    if not adults or len(adults) >= FULL_VILLAGE or world.season == "winter" or hungry(adults):
        return None
    pace = "small" if len(adults) < SMALL_VILLAGE else "growing"
    if random.random() >= 1 / DAYS_BETWEEN[pace]:
        return None

    women = sum(agent.gender == "female" for agent in adults)
    fewer = "female" if women < len(adults) / 2 else "male"
    gender = fewer if random.random() < 0.75 else random.choice(["female", "male"])
    taken = {agent.name for agent in everyone or agents}
    names = [name for name in NAMES[gender] if name not in taken]
    if not names:
        return None

    name = random.choice(names)
    traits, skills, goals = random.choice(CALLINGS)
    return {
        "id": f"newcomer_{name.lower()}",
        "name": name,
        "age": random.randint(20, 34),
        "gender": gender,
        "traits": list(traits),
        "personality_scores": {
            score: round(random.uniform(0.35, 0.9), 2)
            for score in ("openness", "conscientiousness", "extraversion", "agreeableness", "neuroticism")
        },
        "goals": list(goals),
        "current_goal": goals[0],
        "emotion": "hopeful",
        "emotion_intensity": 0.6,
        "relationships": {},
        "family": {"parents": [], "siblings": [], "children": []},
        "location": "village_center",
        "health": 0.8,
        "energy": 0.6,
        "skills": dict(skills),
        "beliefs": {},
        "values": ["community"],
        "reputation": 0.5,
        "life_satisfaction": 0.6,
    }


def hungry(people: List[Any]) -> bool:
    stores = [min(person.personal_resources["food"], person.personal_resources["water"]) for person in people]
    return sum(stores) / len(stores) < 0.4
