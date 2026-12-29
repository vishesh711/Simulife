"""
Has a language model write everything people say in one day.

The whole day goes into a single request. That keeps free API plans usable, and
lets the talk by the fire pick up what was said at noon. The model gets what is
true for the speakers: character, mood, goals, relationships, work and memories
of each other. Besides the lines, it says what each person takes away from the
talk and whether it brought them closer.
"""

import json
import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..agents.llm_integration import LLMProvider, UnusableAnswer

MAX_TOKENS = 4000
MAX_LINES = 10
MAX_LINE_LENGTH = 200

INSTRUCTIONS = """You write the dialogue for a living simulation of early humans who build their own civilisation.
Below are the villagers and today's talks, in the order they happen. Write what people say in each talk.

- Speak like real people who have known each other for years: funny, stubborn, evasive, sometimes unfinished.
- Vary the length. Some lines are two words, but most have 8 to 20, with a concrete detail: a thing, a place, a smell, what someone did.
- Nobody announces an aim, a feeling or a trait. It shows in what they ask for, complain about or avoid.
  Flat: "I want to lead the band." "You speak well." "I trust you."
  Alive: "Three of us at the river and nobody watching the meat. Who decided that?" "Nobody decided. That's how it goes here." "Then maybe somebody should."
  The example only shows the manner. Never reuse its words.
- Each talk has a spark that sets it off. Follow it, but fit it to the work each of them really did before the talk. Whoever was in the forest did not spoil a stone in the village.
  Then let something small change by the last line: a promise, a refusal, a secret, a laugh.
- Each voice is different and fits the person's age, character and mood. Show traits, never name them.
- People react to what was just said. They may disagree, tease, change the subject or keep something to themselves.
- What someone thought this morning may slip out, or be hidden.
- Whoever racks their brains over something talks about it as people do: proud, embarrassed, or not at all. Others help, doubt or laugh.
- Build on what they remember of each other. Do not repeat an earlier talk.
- People know only what has already happened at that hour, and nothing about our time. No word or comparison from a later age.
- Use only the villagers and facts given. Do not invent deaths, births, disasters or new people.
- A talk between two people has 5 to 7 lines. A talk by the fire has 7 to 10, and most of those present speak.
- Every line has at most 22 words. Only spoken words, no stage directions.

Answer with JSON only, in this form:
{"talks": [{"id": 1, "topic": "what it was about, 2 to 6 words that fit after 'talks about'",
"lines": [{"speaker": "Name", "text": "spoken words"}],
"remember": {"Name": "what this person takes away from it, one short sentence starting with I"},
"bond": "closer, same or colder"}]}"""


@dataclass
class WrittenTalk:
    topic: str
    lines: List[Dict[str, str]]
    remember: Dict[str, str] = field(default_factory=dict)
    bond: str = "same"


def write_day(
    provider: LLMProvider,
    world: Any,
    people: List[Any],
    activities: List[Any],
    talks: List[Any],
    way_of_life: str = "",
    thoughts: Optional[Dict[str, str]] = None,
    circumstances: Any = None,
) -> Dict[str, WrittenTalk]:
    """The day's talks by conversation id. Talks the model got wrong are left out. Raises ModelError if all are."""
    prompt = f"{INSTRUCTIONS}\n\n{describe_day(world, people, activities, talks, way_of_life, thoughts or {}, circumstances)}"
    answer = parse_json(provider.generate_response(prompt, max_tokens=MAX_TOKENS, temperature=None))
    written = {}
    rows = answer.get("talks")
    for row in rows if isinstance(rows, list) else []:
        number = str(row.get("id")) if isinstance(row, dict) else ""
        if number.isdigit() and 1 <= int(number) <= len(talks):
            talk = talks[int(number) - 1]
            result = read_talk(row, talk.participants)
            if result:
                written[talk.id] = result
    if not written:
        raise UnusableAnswer("The model's answer could not be used.")
    return written


def describe_day(
    world: Any,
    people: List[Any],
    activities: List[Any],
    talks: List[Any],
    way_of_life: str,
    thoughts: Dict[str, str],
    circumstances: Any = None,
) -> str:
    recent = recent_events(world, 3, circumstances)
    parts = [f"Day {world.current_day}. It is {world.season}."]
    if way_of_life:
        parts.append(way_of_life)
    parts.append("Recent events: " + ("; ".join(recent) or "nothing unusual"))
    if circumstances and circumstances.stories:
        parts.append(f"They tell each other the {', the '.join(circumstances.stories)}.")
    parts += describe_community(circumstances)
    parts += [f"TODAY at {clock(met.start)}: {met.story}" for met in (circumstances.encounters if circumstances else [])]
    parts.append("\nVILLAGERS")
    parts += [describe_person(agent, activities, thoughts, circumstances) for agent in people]
    parts.append("\nTALKS")
    by_name = {agent.name: agent for agent in people}
    sparks_today: List[str] = []
    for number, talk in enumerate(talks, 1):
        place = EVENING_PLACES.get(talk.location) or place_name(talk.location)
        parts.append(f"{number}. {clock(talk.start)}, {place}: {', '.join(talk.participants)}. Mood: {talk.tone}.")
        parts.append(f"   Spark: {spark(talk, activities, circumstances, sparks_today)}")
        if len(talk.participants) == 2:
            for name, other in (talk.participants, talk.participants[::-1]):
                for memory in memories_of(by_name[name], other):
                    parts.append(f"   {name} remembers: {memory}")
    return "\n".join(parts)


EVENING_PLACES = {
    "campfire": "by the fire, over the evening meal",
    "roof": "under the big roof, while it rains outside",
    "awning": "crowded together under an awning, while it rains outside",
}
AFTERMATH = "deals with the aftermath of"  # worlds saved by an older version are full of these


def recent_events(world: Any, limit: int, circumstances: Any = None) -> List[str]:
    """What people here heard of in the last days. The routine notes about older events say nothing and are left out."""
    hears_of = circumstances.hears_of if circumstances else None
    happened = [
        event.description
        for event in world.events
        if event.day >= world.current_day - 3 and (hears_of is None or event.village is None or event.village in hears_of)
    ]
    return [text for text in happened if AFTERMATH not in text][-limit:]


def describe_community(circumstances: Any) -> List[str]:
    """What people here keep up together, and what they know of other villages."""
    if not circumstances:
        return []
    parts = [f"This is {circumstances.village}."] if circumstances.village else []
    parts += [f"People here have {', '.join(circumstances.customs)}."] if circumstances.customs else []
    return parts + circumstances.dangers + circumstances.neighbours


# What sets a talk off, for {a} and {b}. By the fire {a} and {b} are two of those present.
SPARKS = {
    "warm": [
        "{a} teases {b} about how today's work went",
        "{a} asks {b} for help with tomorrow's work, and {b} wants something in return",
        "{b} notices that something bothers {a}, who first denies it",
        "{a} did a part of today's work badly and admits it to {b}",
        "{a} saw something odd while working and {b} does not quite believe it",
        "{a} and {b} disagree about how a job should be done",
    ],
    "neutral": [
        "{a} needs a favour from {b} and does not like asking",
        "{a} thinks {b} did less than their share today",
        "{a} is curious about {b} and asks a question that is a little too personal",
        "{b} gives {a} advice that nobody asked for",
        "{a} and {b} both think they know the better way to do today's work",
    ],
    "hostile": [
        "{a} blames {b} for something that went wrong with today's work",
        "{a} has to ask {b} for something, and {b} enjoys it",
        "{a} overheard what {b} said about them",
        "{a} tries to make peace, but {b} is not ready",
    ],
}


def spark(talk: Any, activities: List[Any], circumstances: Any = None, used: Optional[List[str]] = None) -> str:
    """Why two people start talking, and what each of them did just before. Avoids the ideas in `used`."""
    if circumstances:
        occasion = next((g for g in circumstances.gatherings if g.occasion == talk.occasion), None)
        asking = talk.occasion in ("asking", "help", "child") and circumstances.asking_between(*talk.participants)
        if occasion or asking:
            return (occasion or asking).spark
    met = circumstances and next(
        (one for one in circumstances.encounters if one.end <= talk.start and {p["name"] for p in one.people} & set(talk.participants)), None
    )
    if met:
        return f"{met.news}, only a while ago. They cannot talk about anything else: what each of them did, what they felt, what comes next."
    a, b = random.sample(talk.participants, 2)
    used = [] if used is None else used
    choice = random.choice([idea for idea in SPARKS[talk.tone] if idea not in used] or SPARKS[talk.tone])
    used.append(choice)
    text = choice.format(a=a, b=b) + "."
    quarrel = circumstances and len(talk.participants) == 2 and circumstances.quarrel_of(a, b)
    if quarrel:
        text = f"{a} and {b} quarrel over {quarrel.reason}. They go on with it, or one of them tries to end it."
    for name in (a, b):
        done = [
            activity.description
            for activity in activities
            if activity.agent == name and activity.kind != "talk" and activity.end <= talk.start
        ]
        if done:
            text += f" Before this: {done[-1]}."
    return text


def describe_person(agent: Any, activities: List[Any], thoughts: Dict[str, str], circumstances: Any = None) -> str:
    work = [f"{clock(a.start)} {a.description}" for a in activities if a.agent == agent.name and a.kind != "talk"]
    thought = f' Thought this morning: "{thoughts[agent.name]}"' if thoughts.get(agent.name) else ""
    return f"{describe_state(agent, circumstances)} Today: {'; '.join(work) or 'nothing much'}.{thought}"


def describe_state(agent: Any, circumstances: Any = None) -> str:
    """Who someone is and how they are doing."""
    # Imported here because daily_life uses this module.
    from .daily_life import infinitive, relationship_word

    bonds = [f"{name} ({relationship_word(value)})" for name, value in agent.relationships.items()]
    state = "ill or hurt" if agent.health < 0.4 else "weak" if agent.health < 0.7 else "healthy"
    tired = ", exhausted" if agent.energy < 0.3 else ""
    life = ""
    if circumstances:
        calling, change = circumstances.callings.get(agent.name), circumstances.changes.get(agent.name)
        quarrels = [
            f"{next(name for name in quarrel.people if name != agent.name)} over {quarrel.reason}"
            for quarrel in circumstances.quarrels
            if agent.name in quarrel.people
        ]
        purpose = circumstances.purposes.get(agent.name)
        life += f" Known as a {calling}." if calling else ""
        life += f" Lives to {purpose}." if purpose else ""
        life += f" {change[:1].upper()}{change[1:]}." if change else ""
        mind = circumstances.minds.get(agent.name)
        life += f" {mind}" if mind else ""
        life += f" Quarrels with {' and with '.join(quarrels)}." if quarrels else ""
    return (
        f"- {agent.name}, {agent.gender}, {agent.age}. {', '.join(agent.traits)}. "
        f"Feels {agent.emotion}, {state}{tired}. Wants to {infinitive(agent)}. "
        f"Knows {', '.join(bonds) or 'nobody well'}.{life}"
    )


def memories_of(agent: Any, other: str, limit: int = 3) -> List[str]:
    """What someone last took away from talking with another person, oldest first."""
    found: List[str] = []
    for memory in reversed(agent.memory.memories):
        if memory.memory_type == "relationship" and other in memory.content and memory.content not in found:
            found.append(memory.content)
            if len(found) == limit:
                break
    return found[::-1]


def parse_json(text: str) -> Dict[str, Any]:
    """The JSON object in the answer, also when the model wrapped it in other text."""
    text = text.rpartition("</think>")[2]
    start, end = text.find("{"), text.rfind("}")
    try:
        answer = json.loads(text[start : end + 1], strict=False)
    except ValueError:
        raise UnusableAnswer("The model's answer could not be used.") from None
    return answer if isinstance(answer, dict) else {}


def read_talk(row: Dict[str, Any], participants: List[str]) -> "WrittenTalk | None":
    names = {name.lower(): name for name in participants}
    lines = []
    for line in row.get("lines") if isinstance(row.get("lines"), list) else []:
        if not isinstance(line, dict):
            continue
        speaker = names.get(str(line.get("speaker", "")).strip().lower())
        text = one_line(line.get("text"), MAX_LINE_LENGTH)
        if speaker and text:
            lines.append({"speaker": speaker, "text": text})
    topic = one_line(row.get("topic"), 80).rstrip(".")
    if len(lines) < 2 or not topic:
        return None

    remember = row.get("remember") if isinstance(row.get("remember"), dict) else {}
    bond = str(row.get("bond", "")).strip().lower()
    return WrittenTalk(
        topic[0].lower() + topic[1:] if topic.split()[0] not in participants else topic,
        lines[:MAX_LINES],
        {names[k.lower()]: one_line(v, 240) for k, v in remember.items() if k.lower() in names and one_line(v, 240)},
        bond if bond in ("closer", "colder") else "same",
    )


def one_line(value: Any, limit: int) -> str:
    text = " ".join(value.split()).strip('"“” ') if isinstance(value, str) else ""
    if len(text) <= limit:
        return text
    return text[: limit - 1].rsplit(" ", 1)[0] + "…"


def clock(hour: float) -> str:
    return f"{int(hour)}:{round(hour % 1 * 60):02d}"


def place_name(location: str) -> str:
    return "in the village" if location == "village_center" else f"at the {location}"
