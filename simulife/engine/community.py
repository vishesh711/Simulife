"""
Where what people want meets everybody else.

Ties together the parts in which people shape their own society: their wishes and what
comes of them, the villages they start, what they keep up together, how villages get on,
what each of them lives for and the days they remember. In the morning it tells everyone
what concerns them, in the evening it lets the day's decisions become real.
"""

from typing import Any, Dict, List

from .character import MARKS
from .daily_life import CLOSE, HOSTILE, Circumstances, average, listed, relationship, relationship_word
from .institutions import ADULT, KINDS, Need
from .purposes import KINDS as PURPOSES
from .undertakings import VILLAGE, Situation

HALF_A_YEAR = 180
LATELY_LOST = 200


def morning(engine: Any) -> Dict[int, Circumstances]:
    """What people in each village should know before the day begins."""
    day = engine.world.current_day
    changes = {name: engine.character_system.changes_of(name) for name in engine._living()}
    callings = {name: engine.specialization_system.title(name) for name in engine._living()}
    engine.struggles.think(engine, tries := engine.struggles.tries(engine))
    shared = {
        "tries": tries,
        "struggles": {name: engine.struggles.of(name) for name in engine._living()},
        "minds": _together(engine.struggles.notes(engine), engine.wild_animals.notes(engine), engine.hardships.notes(engine)),
        "beliefs": {name: [b.answer for b in engine.struggles.believed_by(name)] for name in engine._living()},
        "quarrels": list(engine.conflict_system.active_conflicts.values()),
        "turning_points": engine.character_system.at_turning_point(engine.agents, day),
        "callings": {name: calling for name, calling in callings.items() if calling},
        "changes": {name: f"{past[-1]['became']} since {past[-1]['because']}" for name, past in changes.items() if past},
        "purposes": {name: engine.purposes.text(name) for name in engine.purposes.found},
        "drawn_to": {name: list(PURPOSES[found.kind].work) for name, found in engine.purposes.found.items()},
        "questions": {**engine.households.questions(engine), **engine.undertakings.questions(day)},
        "askings": _one_each(
            engine.undertakings.askings(engine.agents) + engine.households.askings(engine) + engine.struggles.askings(engine)
        ),
    }
    several = len(engine.settlements.lived_in) > 1
    circumstances = {}
    for village in engine.settlements.lived_in:
        people = [agent for agent in engine._living().values() if agent.whereabouts == village.id]
        homely = [agent for agent in people if agent.guest_of is None]
        circumstances[village.id] = Circumstances(
            **shared,
            stories=engine.cultural_artifact_system.told(by={agent.name for agent in people}),
            # What they have to decide right now comes before everything else.
            gatherings=engine.hardships.gatherings(village.id, people, day)
            or engine.institutions.gather(village.id, homely, shared["quarrels"], _dead(engine, village.id), day),
            dangers=engine.hardships.describe(village.id) + engine.wild_animals.describe(village.id),
            troubles=engine.hardships.troubles(village.id),
            customs=[
                f"{one.title} ({', '.join(one.members)})" for one in engine.institutions.active(village.id) if one.members
            ],
            hears_of=engine.neighbours.heard_of(village.id, day) if several else None,
            village=village.name if several else "",
            neighbours=[_what_they_know(engine, village, other) for other in engine.settlements.lived_in if other is not village],
        )
    return circumstances


def _together(*notes: Dict[str, str]) -> Dict[str, str]:
    """What different parts know about the same people, in one line each."""
    names = {name for part in notes for name in part}
    return {name: " ".join(part[name] for part in notes if part.get(name)) for name in names}


def _one_each(askings: List[Any]) -> List[Any]:
    """Nobody has two such talks on one day."""
    busy, kept = set(), []
    for asking in askings:
        if not {asking.by, asking.other} & busy:
            busy |= {asking.by, asking.other}
            kept.append(asking)
    return kept


def _what_they_know(engine: Any, village: Any, other: Any) -> str:
    bond = engine.neighbours.bond(village.id, other.id)
    names = [agent.name for agent in engine.settlements.residents(engine.agents, other.id) if agent.age >= ADULT]
    text = f"Half a day away lies {other.name}, where {listed(names[:6]) or 'nobody'} live."
    if other.founder:
        text += f" {other.founder} started it because {other.why}."
    if bond.dispute:
        text += f" The two villages argue about {bond.dispute}."
    elif bond.agreed is not None:
        text += " The two villages promised to help each other."
    return text


def _dead(engine: Any, village: int) -> List[str]:
    """Those who died here, the latest last. Until somebody does, people think of those who died elsewhere."""
    deaths = [event for event in engine.world.events if event.event_type == "death" and event.participants]
    here = [event for event in deaths if event.village in (village, None)]
    return [event.participants[0] for event in here or deaths]


def evening(engine: Any) -> Dict[str, List[Dict[str, Any]]]:
    """What came of people's wishes, visits and work today."""
    day = engine.world.current_day
    summary = {
        "animal_events": _tell(engine, engine.wild_animals.evening(engine)),
        "hardship_events": _tell(engine, engine.hardships.evening(engine)),
        "institutional_events": _keep_up(engine, day),
        "undertaking_events": _undertake(engine, day),
        "diplomacy_events": _be_neighbours(engine, day),
        "purpose_events": _live_for(engine, day),
    }
    summary["struggle_events"] = _tell(engine, engine.struggles.evening(engine))
    summary["household_events"] = _tell(engine, engine.households.evening(engine))
    _go_back_if_too_few(engine, day)
    _find_balance(engine)
    summary["milestone_events"] = _remember(engine, day)
    return summary


def _tell(engine: Any, news: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    for event in news:
        village = {"village": event["village"]} if "village" in event else {}
        engine._announce(event["people"], event["type"], event["news"], event["importance"], **village)
    return news


def _keep_up(engine: Any, day: int) -> List[Dict[str, Any]]:
    events = engine.institutions.live_on(engine.agents, engine.purposes, engine.specialization_system, day)
    for event in events:
        engine._announce(event["people"], event["type"], event["news"], 0.6, event["village"])
    return events


def _undertake(engine: Any, day: int) -> List[Dict[str, Any]]:
    life = engine.daily_life
    met = [
        (asking.by, asking.other)
        for circumstances in life.all_circumstances.values()
        for asking in circumstances.askings
        if not asking.about
        and any(talk.occasion == "asking" and {asking.by, asking.other} == set(talk.participants) for talk in life.conversations)
    ]
    events = engine.undertakings.live_on(
        engine.agents,
        {village.id: _situation(engine, village.id, day) for village in engine.settlements.lived_in},
        engine.purposes,
        engine.specialization_system,
        engine.institutions,
        {name: plan.decides for name, plan in life.plans.items() if plan.decides is not None},
        met,
        bool(life.model and not life.plan_problem),
        day,
    )
    for event in events:
        founder = event["founder"]
        if event["type"] == "founding":
            _leave(engine, founder, event["followers"], event["why"], day)
        elif event["type"] == "institution":
            _begin(engine, event, day)
        else:
            engine._leave_mark(founder.name, "disappointed", "nobody coming along")
            if event["kind"] == VILLAGE:
                news = f"{founder.name} wanted to {event['wish']}, but {event['reason']}"
                engine._announce([founder.name], "given_up", news, 0.7)
    return events


def _begin(engine: Any, event: Dict[str, Any], day: int) -> None:
    founder, helpers, kind = event["founder"], event["helpers"], event["kind"]
    engine.institutions.found(kind, founder, helpers, event["why"], day)
    names = [founder.name, *(helper.name for helper in helpers)]
    engine._announce(names, "institution", f"{KINDS[kind].news.format(names=listed(names))}, because {event['why']}", 0.9)
    for name in names:
        engine._leave_mark(name, "together", f"the beginning of {KINDS[kind].title}")


def _leave(engine: Any, founder: Any, followers: List[Any], why: str, day: int) -> None:
    old = founder.village
    village = engine.settlements.found(founder, followers, why, day)
    group = [founder, *followers]
    for agent in group:
        agent.guest_of = old  # they spend the last night here and set out in the morning
        agent.memory.store_memory(
            f"I left with {founder.name} to live in {village.name}" if agent is not founder else f"I founded {village.name}",
            importance=1.0,
            emotion="hopeful",
            memory_type="life_milestone",
        )
        agent.emotion, agent.emotion_intensity = "hopeful", 0.8
        agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.08)
        engine._leave_mark(agent.name, "founding", f"the founding of {village.name}")
    grown = [agent.name for agent in group if agent.age >= ADULT]
    children = len(group) - len(grown)
    along = f" and {children} {'child' if children == 1 else 'children'}" if children else ""
    engine._announce(
        grown, "founding", f"{listed(grown)}{along} leave to start a village of their own, {village.name}, because {why}", 1.0, None
    )
    for agent in engine.settlements.residents(engine.agents, old):
        missed = [other.name for other in group if relationship(agent, other) in CLOSE and other.age >= ADULT]
        if missed and agent.age >= 4:
            agent.memory.store_memory(
                f"{listed(missed)} went away to {village.name}. It is quiet here without them",
                importance=0.85,
                emotion="sad",
                memory_type="relationship",
            )
            agent.life_satisfaction = max(0.0, agent.life_satisfaction - 0.04)
            engine._leave_mark(agent.name, "parting", f"{listed(missed[:2])} leaving")


def _be_neighbours(engine: Any, day: int) -> List[Dict[str, Any]]:
    events = engine.neighbours.live_on(engine.agents, engine.settlements, day)
    for event in events:
        importance = 0.5 if event["type"] == "visit" else 0.85
        both = event.get("made") or event["type"] == "first_visit"
        engine._announce(event["people"], event["type"], event["news"], importance, None if both else event["village"])
    return events


def _go_back_if_too_few(engine: Any, day: int) -> None:
    for ended in engine.settlements.give_up(engine.agents, day):
        village, goal, people = ended["village"], ended["goal"], ended["people"]
        for name in people:
            agent = engine._living()[name]
            if agent.guest_of is None:
                agent.guest_of = village.id
        for found in village.civilisation.known:
            if found["id"] in goal.civilisation.within_reach() and people:
                goal.civilisation.learn_from(found["id"], people[0], day, village.name)
        if people:
            news = f"{listed(people)} give up {village.name}, too few are left there, and come to {goal.name}"
        else:
            news = f"Nobody lives in {village.name} any more"
        engine._announce(people, "village_ended", news, 0.95, None)


def move_together(engine: Any, couple: List[str]) -> None:
    """Newlyweds from two villages choose one of them: where more of those they love live."""
    a, b = (engine._living().get(name) for name in couple)
    if not a or not b or a.village == b.village:
        return
    dear = {
        home.village: sum(
            relationship(agent, other) in CLOSE
            for agent in (a, b)
            for other in engine._living().values()
            if other.village == home.village and other not in (a, b)
        )
        for home in (a, b)
    }
    mover, stays = (a, b) if dear[a.village] < dear[b.village] else (b, a)
    old = mover.village
    children = [
        agent for agent in engine._living().values() if agent.age < ADULT and mover.name in agent.family.get("parents", [])
    ]
    for agent in [mover, *(child for child in children if child.village == old)]:
        agent.guest_of = agent.whereabouts if agent.whereabouts != stays.village else None
        agent.village = stays.village
    news = f"{mover.name} moves to {engine.settlements.name(stays.village)} to live with {stays.name}"
    engine._announce([mover.name, stays.name], "move", news, 0.8, None)


def _live_for(engine: Any, day: int) -> List[Dict[str, Any]]:
    worked: Dict[str, List[str]] = {}
    for activity in engine.daily_life.activities:
        worked.setdefault(activity.agent, []).append(activity.kind)
    events = engine.purposes.live_on(engine.agents, worked, day)
    for event in events:
        engine._announce([event["agent"]], "purpose", event["news"], 0.6)
    return events


def _find_balance(engine: Any) -> None:
    """Joy and disappointment wear off. What stays is how someone's life is: whom they have, and what troubles them."""
    hungry = hungry_villages(engine)
    people = list(engine._living().values())
    quarrelling = {name for quarrel in engine.conflict_system.active_conflicts.values() for name in quarrel.people}
    for agent in people:
        words = [relationship(agent, other) for other in people if other.village == agent.village and other is not agent]
        usual = 0.42 + 0.04 * min(5, sum(word in CLOSE for word in words)) + 0.1 * bool(agent.romantic_partner)
        usual += 0.08 * (agent.name in engine.purposes.found) - 0.12 * min(2, sum(word in HOSTILE for word in words))
        usual -= 0.1 * (agent.name in quarrelling) + 0.2 * (agent.village in hungry) + 0.15 * (agent.health < 0.5)
        agent.life_satisfaction = max(0.0, min(1.0, agent.life_satisfaction + 0.05 * (usual - agent.life_satisfaction)))


def happened(engine: Any, agent: Any, kind: str, what: str) -> None:
    """Something left a mark on someone: it changes who they are, and what matters to them."""
    engine.character_system.happened(agent, kind, what)
    if agent.is_alive:
        engine.purposes.happened(agent, kind, what, MARKS[kind].weight)


def _remember(engine: Any, day: int) -> List[Dict[str, Any]]:
    today = [event for event in engine.world.events[-60:] if event.day == day]
    remembered = engine.memorable_days.look_around(
        engine.agents,
        engine.settlements.lived_in,
        today,
        hungry_villages(engine),
        list(engine.cultural_artifact_system.artifacts.values()),
        day,
    )
    for entry in remembered:
        engine._announce([], "milestone", entry.news, 0.9, entry.village)
    return [{"type": "milestone", "village": entry.village, "news": entry.news} for entry in remembered]


def hungry_villages(engine: Any) -> List[int]:
    hungry = []
    for village in engine.settlements.lived_in:
        people = engine.settlements.residents(engine.agents, village.id)
        if people and min(average(people, "food"), average(people, "water")) < 0.3:
            hungry.append(village.id)
    return hungry


def _situation(engine: Any, village: int, day: int) -> Situation:
    people = engine.settlements.residents(engine.agents, village)
    names = {agent.name for agent in people}
    quarrels, lost = 0, {}
    for event in reversed(engine.world.events):
        if event.day < day - max(HALF_A_YEAR, LATELY_LOST):
            break
        if event.event_type == "quarrel" and event.day >= day - HALF_A_YEAR and set(event.participants) <= names:
            quarrels += 1
        elif event.event_type == "death" and event.participants:
            gone = event.participants[0]
            for agent in people:
                if agent.name not in lost and relationship_to(agent, gone) in CLOSE:
                    lost[agent.name] = gone
    need = Need(
        people,
        sum(4 <= agent.age < ADULT for agent in people),
        quarrels,
        sorted((agent for agent in people if agent.health < 0.45), key=lambda agent: agent.health),
        _dead(engine, village),
        lost,
        [one.kind for one in engine.institutions.all if one.village == village and one.ended is not None],
    )
    return Situation(
        need,
        [quarrel for quarrel in engine.conflict_system.active_conflicts.values() if set(quarrel.people) <= names],
        engine.settlements.has_room_for_another(),
        village in hungry_villages(engine),
        engine.world.season,
    )


def relationship_to(agent: Any, name: str) -> str:
    return relationship_word(agent.relationships.get(name, "stranger"))
