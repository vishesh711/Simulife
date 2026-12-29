"""
What people make that nobody needs: stories, songs, paintings and carvings.

They are about what really happened in the village. Things stay, but a story or a
song lives only as long as someone alive still knows it. Told by the fire, it passes
to the children.
"""

import random
from dataclasses import dataclass, field
from typing import Any, Collection, Dict, List, Optional

LISTENING_AGE = 6
DAYS_TO_REMEMBER = 90  # what happened longer ago is no subject for something new

# For each kind of work: what may come of it, what one has to know first, and how the village tells it
MAKING = {
    "study": [
        ("story", None, "tells a new story about {subject}"),
        ("song", None, "made a song about {subject}"),
        ("painting", None, "painted {subject} on the rock wall"),
    ],
    "craft": [
        ("carving", None, "carved {subject} into a piece of bone"),
        ("pot", "pottery", "made a pot that shows {subject}"),
        ("cloth", "weaving", "wove a cloth that shows {subject}"),
        ("bronze", "bronze", "cast {subject} in bronze"),
    ],
}
ALIVE = {"story", "song"}  # these need someone who knows them
SKILL = {"study": ("storytelling", "wisdom", "observation"), "craft": ("crafting",)}

SUBJECTS = {
    "birth": "the birth of {0}",
    "marriage_ceremony": "the wedding of {0} and {1}",
    "arrival": "the day {0} came over the mountains",
    "death": "the life of {0}",
    "grudge": "the quarrel of {0} and {1}",
    "animal": "the day {0} stood before the animal",
    "vow_kept": "how {0} kept the promise",
    "tame_wolf": "{0} and the wolf that stayed",
    "founding": "the morning {0} left to start a new village",
}
TIMELESS = ["the great herds", "the first snow", "the night sky", "the hunt", "the river in flood", "the old ones"]


@dataclass
class Artifact:
    kind: str
    subject: str
    creator: str
    day: int
    known_by: List[str] = field(default_factory=list)
    lost: bool = False


class CulturalArtifactSystem:
    def __init__(self):
        self.artifacts: Dict[str, Artifact] = {}

    def process_daily_artifacts(
        self, agents: List[Any], current_day: int, activities: List[Any], events: List[Any],
        known: Dict[int, List[str]], remembered: Dict[int, List[str]],
    ) -> List[Dict[str, Any]]:
        """`known` and `remembered` hold the discoveries and memorable days of each village. Returns what was made, and what was lost with the last one who knew it."""
        living = {agent.name: agent for agent in agents if agent.is_alive}
        listeners = [agent for agent in living.values() if agent.age >= LISTENING_AGE]
        news = []
        for activity in activities:
            maker = living.get(activity.agent)
            if maker and activity.kind in MAKING and random.random() < self._inspiration(maker, activity.kind):
                made = self._make(
                    maker, activity.kind, current_day, events,
                    known.get(maker.whereabouts, []), remembered.get(maker.village, []),
                )
                if made:
                    news.append({"type": "made", "agent": maker.name, "news": made})
                    for agent in listeners:
                        if agent.whereabouts != maker.whereabouts:
                            continue
                        agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.01)
        for village in sorted({agent.whereabouts for agent in listeners}):
            self._tell_by_the_fire([agent for agent in listeners if agent.whereabouts == village])

        for artifact in self.artifacts.values():
            if artifact.kind in ALIVE and not artifact.lost and not any(name in living for name in artifact.known_by):
                artifact.lost = True
                news.append({"type": "lost", "agent": None, "news": f"Nobody knows the {title(artifact)} any more"})
        return news

    @staticmethod
    def _inspiration(maker: Any, kind: str) -> float:
        """About once a year for someone who is good at it and open to it."""
        skill = max(maker.skills.get(name, 0) for name in SKILL[kind])
        return 0.012 * skill * (0.4 + maker.personality_scores.get("openness", 0.5)) if skill >= 0.4 else 0.0

    def _make(self, maker: Any, work: str, day: int, events: List[Any], known: List[str],
              remembered: List[str]) -> Optional[str]:
        taken = {(artifact.kind, artifact.subject) for artifact in self.artifacts.values()}
        lately = [event for event in events if event.participants and event.day >= day - DAYS_TO_REMEMBER]
        recent = [SUBJECTS[e.event_type].format(*e.participants, "") for e in lately if e.event_type in SUBJECTS]
        recent += [f"how {event.description}" for event in lately if event.event_type == "discovery"]
        recent += remembered[-3:]
        kind, _, words = random.choice([way for way in MAKING[work] if way[1] is None or way[1] in known])
        subjects = [subject for subject in recent + TIMELESS if (kind, subject) not in taken]
        if not subjects:
            return None
        subject = random.choice(subjects)
        self.artifacts[f"{day}-{len(self.artifacts) + 1}"] = Artifact(kind, subject, maker.name, day, [maker.name])
        maker.reputation = min(1.0, maker.reputation + 0.05)
        text = words.format(subject=subject)
        maker.memory.store_memory(f"I {past(text)}", importance=0.85, emotion="proud", memory_type="experience")
        return f"{maker.name} {text}"

    def _tell_by_the_fire(self, listeners: List[Any]) -> None:
        """Now and then somebody tells an old story, and whoever listens knows it from then on."""
        names = {agent.name for agent in listeners}
        tellable = [a for a in self.artifacts.values() if a.kind in ALIVE and names & set(a.known_by)]
        if tellable and random.random() < 0.1:
            artifact = random.choice(tellable)
            for agent in listeners:
                if agent.name not in artifact.known_by:
                    artifact.known_by.append(agent.name)
                    agent.memory.store_memory(
                        f"By the fire I heard the {title(artifact)}",
                        importance=0.6,
                        emotion="moved",
                        memory_type="experience",
                    )

    def told(self, limit: int = 3, by: Optional[Collection[str]] = None) -> List[str]:
        """The latest stories and songs that are still alive, or those that one of `by` knows."""
        alive = [a for a in self.artifacts.values() if a.kind in ALIVE and not a.lost]
        return [title(a) for a in alive if by is None or any(name in by for name in a.known_by)][-limit:]


def title(artifact: Artifact) -> str:
    return f"{artifact.kind} of {artifact.subject}"


def past(text: str) -> str:
    return text.replace("tells a", "told a", 1)
