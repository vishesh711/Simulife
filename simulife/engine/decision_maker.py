"""
Lets a language model decide, each morning, what everyone does with the day.

One request covers the whole village, so that people can react to the same news in
different ways. The model gets what each person knows about themselves and chooses
their work, whom they look for at noon, and now and then a new aim in life. It also
says why, and that thought is remembered and colours what people say later.

It can only choose what is possible. Whoever gets no usable choice follows habit,
which means the rules in daily_life.py.
"""

from dataclasses import dataclass
from typing import Any, Dict, List, Optional

from ..agents.llm_integration import LLMProvider, UnusableAnswer
from .character import TRAITS
from .dialogue_writer import describe_community, describe_state, memories_of, one_line, parse_json, recent_events

DECIDING_AGE = 6
DAYS_BETWEEN_AIMS = 10

INSTRUCTIONS = """You decide what each person does today in a living simulation of early humans who build their own civilisation.
Decide as that person would, from their character, mood, aims, relationships and memories.

- Two people with different characters choose differently in the same situation. Some choices are selfish, stubborn or unwise.
- People can feel hunger, cold and fear. When stores run low most of them do something about it, but not all of them.
- They live outdoors and see the weather coming. In rain, storm, snow, frost, great heat or fog most people stay close to shelter or do work that suits the weather. Some go out all the same, because they are stubborn or because the others need it.
- When there is TROUBLE in the village, it is on everybody's mind. Some act, some are afraid, some think of themselves first.
- Nobody does the same thing day after day without a reason. A strange idea is worth following.
- "morning" and "afternoon" are one word each from the list of work. The ill and the exhausted should rest.
- "meet" is the name of a villager they look for at noon, or "anyone", or "nobody" if they want to be alone.
- "thought" is what they think to themselves about today, in the first person, 8 to 20 words. It says why, with a concrete detail, and does not repeat their aim. Avoid starting with "I will".
  Flat: "I will make strong tools to keep my family safe." Alive: "That blade snapped in my hand yesterday. Not again, not with a child behind me."
  The example only shows the manner. Never reuse its words. People know nothing about our time.
- "aim" is only for someone whose life has just changed direction: what they now want, starting with a verb, at most 8 words. Leave it out for nearly everyone.
- "becomes" is only for those who are at a turning point. It is one word for who they are from now on: BECOMES.
  Choose what follows from what they went through and from who they were. The same loss makes one person gentle and another bitter.
- "decides" is only for those who have to DECIDE something. It is "yes" or "no". Leaving friends behind is hard, and so is staying where one is unhappy.
  Answer as that person would. Many people say no to what others dream of.
- "tries" is only for someone who is READY TO TRY SOMETHING. It says what they try this afternoon to solve what they rack their brains over:
  a concrete deed with things they have, at most 10 words, beginning with a word in -ing. Build on what failed before, and never repeat it. You do not know whether it works.
- "gives_up": true is only for someone who has failed and has had enough. "gives_up": false is for someone who is CLOSE TO GIVING UP but goes on.
  Patient, proud and stubborn people go on for a long time, and a few never stop. Others know when to let go.
- "believes" is only for someone who racks their brains over a question without an answer and has now found one they can live with:
  a short statement that fits after "believes that", as early humans might have seen it. Leave it out as long as they are still searching.
- Use only the people, work and facts given.

Answer with JSON only, in this form, with one entry for every person:
{"people": [{"name": "Name", "morning": "work", "afternoon": "work", "meet": "Name", "thought": "..."}]}""".replace(
    "BECOMES", ", ".join(TRAITS)
)


@dataclass
class Plan:
    morning: Optional[str] = None
    afternoon: Optional[str] = None
    meet: Optional[str] = None  # a name, "nobody", or None for whoever is around
    thought: str = ""
    aim: str = ""
    becomes: str = ""  # who they are from now on, for those at a turning point
    decides: Optional[bool] = None  # yes or no, for those who have to make up their mind
    tries: str = ""  # their own idea for what they try today, fits after "tries"
    gives_up: Optional[bool] = None  # whether they have had enough of what will not work
    believes: str = ""  # an answer they have found, fits after "believes that"


def plan_day(
    provider: LLMProvider,
    world: Any,
    people: List[Any],
    work: Dict[str, str],
    stock: Dict[str, float],
    civilisation: Any,
    circumstances: Any,
) -> Dict[str, Plan]:
    """What each person decided, by name. `work` says what can be done today. Raises ModelError if nothing is usable."""
    deciding = [agent for agent in people if agent.age >= DECIDING_AGE]
    if not deciding:
        return {}
    prompt = f"{INSTRUCTIONS}\n\n{describe_morning(world, deciding, work, stock, civilisation, circumstances)}"
    answer = parse_json(provider.generate_response(prompt, max_tokens=600 + 120 * len(deciding), temperature=None))
    names = {agent.name.lower(): agent.name for agent in people}
    can_decide = {agent.name for agent in deciding}
    plans: Dict[str, Plan] = {}
    rows = answer.get("people")
    for row in rows if isinstance(rows, list) else []:
        name = names.get(word(row.get("name"))) if isinstance(row, dict) else None
        if name in can_decide and name not in plans:
            plan = read_plan(row, name, names, work)
            if plan:
                plans[name] = plan
    if not plans:
        raise UnusableAnswer("The model's answer could not be used.")
    return plans


def read_plan(row: Dict[str, Any], name: str, names: Dict[str, str], work: Dict[str, str]) -> Optional[Plan]:
    morning, afternoon = (
        kind if kind in work else None for kind in (word(row.get("morning")), word(row.get("afternoon")))
    )
    decides = {"yes": True, "no": False}.get(word(row.get("decides")))
    if not morning and not afternoon and decides is None:
        return None
    meet = word(row.get("meet"))
    aim = one_line(row.get("aim"), 80).rstrip(".")
    if aim.lower().startswith("to "):
        aim = aim[3:]
    return Plan(
        morning,
        afternoon,
        "nobody" if meet == "nobody" else names[meet] if meet in names and names[meet] != name else None,
        thought=one_line(row.get("thought"), 200),
        aim=aim[:1].lower() + aim[1:] if 2 <= len(aim.split()) <= 12 else "",
        becomes=word(row.get("becomes")) if word(row.get("becomes")) in TRAITS else "",
        decides=decides,
        tries=read_try(row.get("tries")),
        gives_up=row.get("gives_up") if isinstance(row.get("gives_up"), bool) else None,
        believes=read_belief(row.get("believes")),
    )


def read_try(value: Any) -> str:
    """Something that fits after "tries", or nothing."""
    text = one_line(value, 90).rstrip(".")
    words = text.split()
    if not 2 <= len(words) <= 14 or words[0].lower() in ("i", "he", "she", "they"):
        return ""
    text = text[:1].lower() + text[1:]
    return text if words[0].lower().endswith("ing") or words[0].lower() == "to" else f"to {text}"


def read_belief(value: Any) -> str:
    text = one_line(value, 120).rstrip(".")
    text = text[5:] if text.lower().startswith("that ") else text
    first = text.partition(" ")[0]
    return (text if first == "I" else text[:1].lower() + text[1:]) if len(text.split()) >= 3 else ""


def word(value: Any) -> str:
    return value.strip().lower() if isinstance(value, str) else ""


def describe_morning(
    world: Any, people: List[Any], work: Dict[str, str], stock: Dict[str, float], civilisation: Any, circumstances: Any
) -> str:
    recent = recent_events(world, 4, circumstances)
    stores = ", ".join(f"{amount_word(stock[name])} {title}" for name, title in STORES.items())
    parts = [
        f"Morning of day {world.current_day}. It is {world.season}.",
        civilisation.describe(),
        f"The village has {stores}.",
        *describe_community(circumstances),
        "Recent events: " + ("; ".join(recent) or "nothing unusual"),
        "\nWORK",
        *(f"- {kind}: {does}" for kind, does in work.items()),
        "\nPEOPLE",
        *(describe_person(agent, people, work, civilisation, circumstances) for agent in people),
    ]
    return "\n".join(parts)


STORES = {"food": "food", "water": "water", "materials": "firewood and wood", "shelter": "shelter", "tools": "tools"}


def amount_word(amount: float) -> str:
    return "almost no" if amount < 0.2 else "little" if amount < 0.45 else "enough" if amount < 0.8 else "plenty of"


def describe_person(agent: Any, people: List[Any], work: Dict[str, str], civilisation: Any, circumstances: Any) -> str:
    skills = sorted((s for s in agent.skills.items() if isinstance(s[1], (int, float))), key=lambda skill: -skill[1])[
        :3
    ]
    lately = [action.replace(f"{agent.name} ", "", 1) for action in agent.action_history[-2:]]
    text = f"{describe_state(agent, circumstances)} Good at {', '.join(name.replace('_', ' ') for name, _ in skills) or 'little yet'}."
    if lately:
        text += f" Yesterday: {', then '.join(lately)}."
    idea = civilisation.hunch([kind for kind, does in work.items() if does in lately])
    if idea:
        text += f' Has a strange idea: "{idea}"'
    turning = circumstances.turning_points.get(agent.name)
    if turning:
        text += f" IS AT A TURNING POINT after {', '.join(turning)}."
    question = circumstances.questions.get(agent.name)
    if question:
        text += f" HAS TO DECIDE: {question}"
    present = {person.name for person in people}
    remembered = [memory for name in agent.relationships if name in present for memory in memories_of(agent, name, 1)]
    for memory in remembered[-3:]:
        text += f"\n   remembers: {memory}"
    return text
