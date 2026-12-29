"""
Daily life: what everyone does and says in one day.

Each living agent works twice, choosing by what the village lacks, what they are
good at and what they want. In between they meet and talk, and in the evening
everyone gathers around the fire to eat. Work and meals change the agents' real
resources, health and energy; talks become memories and shape relationships.

Conversations are written by the agents' language model when one is configured
(see config.py.example). Otherwise they are composed here from the agents' actual
goals, moods, relationships, work and recent events.
"""

import random
from dataclasses import asdict, dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from ..agents.llm_integration import MockLLMProvider

FAMILY = {"family", "sister", "brother", "mother", "father", "son", "daughter", "parent", "child", "sibling"}
HOSTILE = {"rival", "enemy", "suspicious", "potential threat"}
CLOSE = FAMILY | {"friend", "old friend", "close friend", "best friend", "partner", "spouse", "ally", "mentor"}

FIRST_WORK = (7.0, 11.0)
MIDDAY_TALK = (11.75, 13.75)
SECOND_WORK = (14.25, 16.75)
AFTERNOON_TALK = (17.0, 18.75)
CAMPFIRE = (19.25, 21.75)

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
        ("provide", "defenses"),
        {"materials": 0.30},
    ),
    "build": Work(
        "village_center",
        "repairs the huts",
        "worked on the huts",
        ("crafting", "strategy"),
        ("defenses", "protect"),
        {"shelter": 0.30, "materials": -0.10},
    ),
    "craft": Work(
        "village_center",
        "makes tools",
        "made a few new tools",
        ("crafting",),
        ("defenses", "resources"),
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
        ("research", "magic_theory", "wisdom", "politics"),
        ("learn", "ancient", "magic", "power"),
        {"knowledge": 0.15},
    ),
    "guard": Work(
        "village_center",
        "keeps watch over the village",
        "kept watch over the village",
        ("combat", "strategy", "leadership"),
        ("protect", "power", "superiority"),
        {},
    ),
    "rest": Work("village_center", "rests by the hut", "rested for a while", ("meditation",), ("peace",), {}),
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


class DailyLife:
    def __init__(self):
        self.activities: List[Activity] = []
        self.conversations: List[Conversation] = []

    def live_day(self, world: Any, agents: List[Any]) -> List[Dict[str, Any]]:
        """Play out one day. Returns the conversations in the engine's interaction format."""
        self.activities, self.conversations = [], []
        people = [agent for agent in agents if agent.is_alive]
        if not people:
            return []

        worked: Dict[str, str] = {}
        self._work(world, people, FIRST_WORK, worked)
        self._meet(world, people, MIDDAY_TALK, worked)
        self._work(world, people, SECOND_WORK, worked)
        self._meet(world, people, AFTERNOON_TALK, worked)
        self._gather_at_fire(world, people, worked)
        self._share_and_recover(people)

        return [
            {
                "participants": talk.participants,
                "type": "debate" if talk.tone == "hostile" else "conversation",
                "description": f"{' and '.join(talk.participants)} talk about {talk.topic}",
                "location": talk.location,
            }
            for talk in self.conversations
        ]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "activities": [asdict(activity) for activity in self.activities],
            "conversations": [asdict(conversation) for conversation in self.conversations],
        }

    # Work

    def _work(self, world: Any, people: List[Any], hours: Tuple[float, float], worked: Dict[str, str]) -> None:
        stock = {name: average(people, name) for name in ("food", "water", "shelter", "materials", "tools")}
        healthy = min(agent.health for agent in people) > 0.7
        for agent in random.sample(people, len(people)):
            kind = "rest" if agent.age < 6 else self._choose_work(agent, stock, worked.get(agent.name), healthy)
            work = WORK[kind]
            worked[agent.name] = kind
            agent.location = work.location
            agent.energy = max(0.0, min(1.0, agent.energy + (0.15 if kind == "rest" else -0.12)))
            agent.last_action = f"{agent.name} {work.does}"
            agent.action_history = (agent.action_history + [agent.last_action])[-50:]
            agent.memory.store_memory(f"I {work.did}", importance=0.3, emotion=agent.emotion, memory_type="experience")

            skill = max([skill_level(agent, name) for name in work.skills] or [0.5])
            for resource, amount in work.effects.items():
                if amount > 0:
                    amount *= (0.7 + 0.6 * skill) * (0.6 + 0.4 * agent.health)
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

            self.activities.append(
                Activity(agent.name, kind, work.location, *hours, description=f"{agent.name} {work.does}")
            )

    def _choose_work(self, agent: Any, stock: Dict[str, float], previous: Optional[str], healthy: bool) -> str:
        wants = " ".join([agent.current_goal or "", *agent.goals]).lower()
        scores = {}
        for kind, work in WORK.items():
            score = random.uniform(0, 0.5)
            score += 0.8 * max([skill_level(agent, name) for name in work.skills] or [0])
            score += 0.5 * any(word in wants for word in work.goals)
            for resource, amount in work.effects.items():
                if resource in stock and amount > 0:
                    lack = max(0.0, 0.7 - stock[resource])
                    score += lack * (5 if resource in ("food", "water") else 2)
                elif resource == "medicine" and healthy:
                    score -= 0.6
                elif resource in stock and stock[resource] < -amount:
                    score -= 5  # not enough materials
            if kind == previous:
                score -= 0.6
            scores[kind] = score
        scores["rest"] = 2.5 if agent.energy < 0.2 or agent.health < 0.25 else 0.2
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
        while free:
            speaker = free.pop(0)
            if not free or (random.random() > 0.55 + 0.45 * trait(speaker, "extraversion")):
                self._rest(speaker, hours)
                continue
            partner = max(free, key=lambda other: closeness(speaker, other) + random.random())
            free.remove(partner)
            together = speaker.location == partner.location
            location = speaker.location if together else "village_center"
            self._talk(world, [speaker, partner], location, hours, worked)

    def _rest(self, agent: Any, hours: Tuple[float, float]) -> None:
        agent.location = "village_center"
        agent.energy = min(1.0, agent.energy + 0.08)
        self.activities.append(
            Activity(agent.name, "rest", "village_center", *hours, description=f"{agent.name} takes a quiet break")
        )

    def _gather_at_fire(self, world: Any, people: List[Any], worked: Dict[str, str]) -> None:
        talkers = self._talkers(people, CAMPFIRE)
        if talkers:
            self._talk(world, talkers, "campfire", CAMPFIRE, worked)

    def _talkers(self, people: List[Any], hours: Tuple[float, float]) -> List[Any]:
        """Those old enough to talk. The smallest ones rest at home meanwhile."""
        for agent in people:
            if agent.age < TALKING_AGE:
                self._rest(agent, hours)
        return [agent for agent in people if agent.age >= TALKING_AGE]

    def _talk(
        self, world: Any, people: List[Any], location: str, hours: Tuple[float, float], worked: Dict[str, str]
    ) -> None:
        group = location == "campfire"
        relation = "" if len(people) < 2 else relationship(people[0], people[1])
        tone = "warm" if group or relation in CLOSE else "hostile" if relation in HOSTILE else "neutral"
        writer = Dialogue(world, people, worked, tone)
        topic, lines = writer.campfire() if group else writer.pair()
        lines = self._ask_language_model(world, people, topic, tone, worked) or lines

        talk = Conversation(
            f"day{world.current_day}-talk{len(self.conversations) + 1}",
            [agent.name for agent in people],
            location,
            *hours,
            topic=topic,
            tone=tone,
            lines=lines,
        )
        self.conversations.append(talk)
        for agent in people:
            agent.location = "village_center" if group else location
            others = [person.name for person in people if person is not agent]
            if group:
                description = f"{agent.name} eats and talks by the fire"
            else:
                description = f"{agent.name} talks with {others[0]} about {topic}"
            self.activities.append(Activity(agent.name, "talk", location, *hours, description, talk.id))
            if others:
                company = "everyone by the fire" if group else others[0]
                manner = {"warm": "good", "hostile": "tense", "neutral": "polite"}[tone]
                agent.memory.store_memory(
                    f"I had a {manner} conversation with {company} about {topic}",
                    importance=0.5 if tone == "warm" else 0.4,
                    emotion=agent.emotion,
                    memory_type="relationship",
                )
        if not group:
            self._shape_relationship(people[0], people[1], tone)
            self._shape_relationship(people[1], people[0], tone)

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

    @staticmethod
    def _ask_language_model(
        world: Any, people: List[Any], topic: str, tone: str, worked: Dict[str, str]
    ) -> Optional[List[Dict[str, str]]]:
        """Let the first speaker's language model write the talk. None if there is none, or it answers badly."""
        provider = people[0].brain.provider
        if len(people) < 2 or isinstance(provider, MockLLMProvider):
            return None
        cast = "\n".join(
            f"- {agent.name}, {agent.age}, {', '.join(agent.traits)}. Feels {agent.emotion}. "
            f"Wants to {agent.current_goal}. Today {agent.name} {WORK[worked[agent.name]].did}. "
            f"Relationships: {', '.join(f'{name} ({relationship_word(r)})' for name, r in agent.relationships.items())}"
            for agent in people
        )
        news = "; ".join(event.description for event in world.events[-3:]) or "nothing unusual"
        prompt = (
            f"Villagers in a small pre-industrial village are talking. It is {world.season} and {world.weather}.\n"
            f"{cast}\nRecent events: {news}\nTopic: {topic}. Mood: {tone}.\n\n"
            f"Write what they say: {4 if len(people) == 2 else len(people) + 2} spoken lines, each under 20 words,"
            " in character, reacting to each other. One per line, exactly in the form\nName: words"
        )
        names = {agent.name.lower(): agent.name for agent in people}
        lines = []
        for row in provider.generate_response(prompt, max_tokens=400, temperature=0.9).splitlines():
            name, colon, text = row.strip(" *-").partition(":")
            text = text.strip(' *"')
            if colon and text and name.strip(" *").lower() in names:
                lines.append({"speaker": names[name.strip(" *").lower()], "text": text[:200]})
        return lines[:10] if len(lines) >= 2 else None


class Dialogue:
    """Composes spoken lines out of what is true for the speakers right now."""

    def __init__(self, world: Any, people: List[Any], worked: Dict[str, str], tone: str):
        self.world, self.people, self.worked, self.tone = world, people, worked, tone
        self.lines: List[Dict[str, str]] = []

    def say(self, agent: Any, *options: str) -> None:
        said = {line["text"] for line in self.lines}
        fresh = [option for option in options if option not in said] or list(options)
        self.lines.append({"speaker": agent.name, "text": random.choice(fresh)})

    def pair(self) -> Tuple[str, List[Dict[str, str]]]:
        a, b = self.people
        self._greet(a, b)
        topics = [self._goal, self._work, self._weather]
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
            "Come, sit. The food is hot.",
            "Move closer, there is room for everyone.",
            "Another day done. Sit down, eat.",
        )
        self.say(
            second,
            f"I {WORK[self.worked[second.name]].did} today. My legs feel it.",
            f"I {WORK[self.worked[second.name]].did}. I could eat all of this myself.",
        )
        event = self._latest_event()
        if event:
            topic = "recent events"
            self.say(host, f"Have you all heard? {event}")
        elif average(self.people, "food") < 0.35:
            topic = "how little food is left"
            self.say(host, "We need to talk about food. The stores are nearly empty.")
        else:
            topic = "their hopes"
            self.say(host, f"One day I will {infinitive(host)}. You will all see.")
        for agent in others:
            self.say(agent, *self._opinion(agent, topic))
        self.say(second, *self._opinion(second, topic))
        self.say(host, "Sleep well, all of you.", "Let the fire burn low. Good night.", "Rest now. Tomorrow is early.")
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
        mine, theirs = WORK[self.worked[a.name]], WORK[self.worked[b.name]]
        self.say(a, f"I {mine.did} earlier. What about you?")
        self.say(b, f"I {theirs.did}. {self._tired(b)}")
        if self.tone == "hostile":
            self.say(a, "Is that all? I did more before breakfast.")
        else:
            self.say(a, "We would be lost without you.", "Next time, call me. I will help.")
        return "the day's work"

    def _weather(self, a: Any, b: Any) -> str:
        remark = {
            "winter": "The cold gets into everything these days.",
            "spring": "Everything is turning green again.",
            "summer": "These long warm evenings, I could live in them.",
        }.get(self.world.season, "The leaves are falling. Winter is not far.")
        self.say(a, f"{remark} And now this {self.world.weather} weather.")
        self.say(
            b,
            "We should store more wood, to be safe.",
            "My grandmother could read the sky. I just guess.",
            "I like it. It makes me feel small, in a good way.",
        )
        return "the weather"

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

    def _latest_event(self) -> Optional[str]:
        for event in reversed(self.world.events[-6:]):
            if event.day >= self.world.current_day - 2 and "aftermath" not in event.description:
                return event.description.rstrip(".") + "."
        return None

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
        }
        options = [line for name in agent.traits for line in by_trait.get(name, [])]
        return options or ["I need to think about that.", "Maybe you are right."]


def infinitive(agent: Any) -> str:
    return (agent.current_goal or (agent.goals or ["live in peace"])[0]).strip().rstrip(".")


def trait(agent: Any, name: str) -> float:
    return agent.personality_scores.get(name, 0.5)


def skill_level(agent: Any, name: str) -> float:
    level = agent.skills.get(name, 0.0)
    return level if isinstance(level, (int, float)) else 0.0


def relationship_word(value: Any) -> str:
    """Relationships are plain words, except after a conflict, when they become dicts."""
    return str(value.get("type", "acquaintance") if isinstance(value, dict) else value).lower()


def relationship(agent: Any, other: Any) -> str:
    return relationship_word(agent.relationships.get(other.name, "stranger"))


def closeness(agent: Any, other: Any) -> float:
    word = relationship(agent, other)
    return 0.8 if word in CLOSE else 0.3 if word in HOSTILE else 0.4


def average(people: List[Any], resource: str) -> float:
    return sum(agent.personal_resources.get(resource, 0.5) for agent in people) / len(people)


def change_resource(agent: Any, resource: str, amount: float) -> None:
    agent.personal_resources[resource] = max(0.0, min(1.0, agent.personal_resources.get(resource, 0.0) + amount))
