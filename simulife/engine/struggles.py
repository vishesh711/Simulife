"""
What people rack their brains over: how they question things, try, fail, and go on or give up.

Something in their own life sets it off: meat that rots, a strange idea at work, a child
that asks where the dead go, somebody they love. They think, try what comes to mind where
everyone can see it, and mostly it goes wrong. Every failure teaches a little and costs a
little will. Some ask a friend for help. Some give up, and then somebody else may start
where they stopped. And a few never give up.

With a language model, the model thinks of what they try, of what they come to believe,
and whether somebody has had enough. What comes of a try is never its choice.
"""

import random
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Tuple

from .beasts import BY
from .civilisation import DISCOVERIES
from .daily_life import (
    CLOSE,
    FAMILY,
    HOSTILE,
    Asking,
    Try,
    relationship,
    relationship_word,
    skill_level,
    step_bond,
    trait,
)
from .daily_life import WORK as WORK_KINDS
from .troubles import DAILY, HEART, IDEAS, RIDDLES, SELF, Way, in_first_person

ADULT = 16
ASKS_WHY = 5  # the age from which children want to know everything
GRIEVING_AGE = 8
PATIENCE = 3  # days the language model has to say whether someone gives up
AT_PEACE = 700  # days until something they settled with themselves can come back
REST = 240  # days until someone takes up again what they gave up
HUNCH = 0.2  # how far an idea must have come before somebody can take it up
WALLS = 3  # good days of building until only the roof is missing
KEPT = 300  # how many past struggles are remembered
PRAISED = 0.004  # what a talk with somebody dear gives back

STEADFAST = {"stubborn", "patient", "ambitious", "curious", "brave", "proud", "loyal", "optimistic", "practical"}
FAINT = {"restless", "withdrawn", "bitter", "cautious", "suspicious"}
SELDOM_ASKS = {"proud", "withdrawn", "suspicious", "stubborn"}
NEVER_GIVEN_UP = {"ill", "grief"}  # nobody decides to stop these

AGAIN = (" once more", " again, more slowly", " again, with more patience")
CAME_TO_NOTHING = (
    "it did not hold",
    "it came to nothing",
    "it went wrong in the end",
    "nothing was different afterwards",
)
WENT_WELL = (
    "{x} smiled for the first time in days",
    "{x} stayed a little longer than usual",
    "{x} remembered it the next day",
)
HELD = ("it held", "it still stood in the morning", "it was straight and firm")


@dataclass
class Attempt:
    day: int
    way: str  # fits after "tries"
    came: str  # what came of it, fits after "but", or after "and" if it went well
    well: bool
    helper: Optional[str] = None


@dataclass
class Struggle:
    kind: str  # "daily", "idea", "riddle", "self" or one of HEART
    about: str  # which one, or whom
    by: str
    village: int
    question: str  # fits after "find out"
    because: str
    since: int
    ready: int  # the day they try again. Until then they think.
    will: float = 1.0
    attempts: List[Attempt] = field(default_factory=list)
    known: List[str] = field(default_factory=list)  # what somebody else tried before
    after: Optional[str] = None  # who gave up on it before
    helper: Optional[str] = None
    asked: List[str] = field(default_factory=list)
    idea: Optional[Way] = None  # what they want to try next
    sworn: bool = False  # they will not give up
    doubts_since: Optional[int] = None  # when their will ran out, while a language model decides
    ended: Optional[int] = None
    solved: bool = False
    gave_up: bool = False
    answer: str = ""  # what it was in the end

    @property
    def of_the_heart(self) -> bool:
        return self.kind in HEART

    @property
    def failures(self) -> int:
        return sum(not attempt.well for attempt in self.attempts)


@dataclass
class Belief:
    riddle: str
    question: str
    answer: str  # fits after "believes that"
    by: str
    day: int
    held_by: List[str]


class Struggles:
    def __init__(self) -> None:
        self.open: List[Struggle] = []
        self.past: List[Struggle] = []
        self.beliefs: List[Belief] = []
        self.rest_until: Dict[str, int] = {}  # "name kind about" -> day
        self.thoughts: Dict[str, str] = {}  # what everyone thinks this morning
        self.argued: List[str] = []  # "A|B riddle", so that nobody makes news with the same argument twice

    def of(self, name: str) -> List[Struggle]:
        return [one for one in self.open if one.by == name]

    def believed_by(self, name: str) -> List[Belief]:
        return [belief for belief in self.beliefs if name in belief.held_by]

    def unsolved(self, engine: Any) -> List[Struggle]:
        """What people work on, or have given up on without anybody finding it out since. The latest try at each."""
        latest: Dict[Tuple[str, str, int], Struggle] = {}
        for one in [*(past for past in self.past if past.gave_up), *self.open]:
            if one.kind not in ("daily", "idea") or not one.attempts:
                continue
            village = engine.settlements.villages[one.village].civilisation
            found = [trick["id"] for trick in village.tricks]
            if one.about not in found and not village.knows(one.about):
                latest[(one.kind, one.about, one.village)] = one
        return list(latest.values())

    # In the morning

    def tries(self, engine: Any) -> Dict[str, Try]:
        """Who tries something today, and what."""
        day, living = engine.world.current_day, engine._living()
        tries = {}
        for one in random.sample(self.open, len(self.open)):
            agent = living.get(one.by)
            if day < one.ready or one.by in tries or not _at_home(agent) or self._wants_help(one, agent, engine):
                continue
            if (
                one.kind in HEART
                and one.kind != "home"
                and one.about in living
                and not _meets(agent, living[one.about])
            ):
                continue
            if one.idea is None:
                one.idea = self._think_of(one)
            tries[one.by] = Try(one.idea.text, one.idea.work, one.helper, one.about if one.kind == "idea" else None)
        return tries

    def askings(self, engine: Any) -> List[Asking]:
        """Who asks whom for help today."""
        askings, living = [], engine._living()
        for one in self.open:
            agent = living.get(one.by)
            if engine.world.current_day < one.ready or not _at_home(agent) or not self._wants_help(one, agent, engine):
                continue
            other = self._helper_for(one, agent, living)
            tried = f"{one.by} tried {one.attempts[-1].way}, but {one.attempts[-1].came}"
            askings.append(
                Asking(
                    one.by,
                    other.name,
                    one.question,
                    f"{one.by} cannot find out {one.question}. {tried}. Now they ask {other.name} for help, which is not easy.",
                    f"I cannot find out {in_first_person(one.question)}. I tried {one.attempts[-1].way}, but {one.attempts[-1].came}. Help me.",
                    "help",
                )
            )
        return askings

    def _wants_help(self, one: Struggle, agent: Any, engine: Any) -> bool:
        if one.helper or one.asked or one.kind not in ("daily", "idea", "home") or one.failures < 1 or agent is None:
            return False
        needed = 3 if SELDOM_ASKS & set(agent.traits) else 1 if trait(agent, "extraversion") > 0.5 else 2
        return one.failures >= needed and self._helper_for(one, agent, engine._living()) is not None

    @staticmethod
    def _helper_for(one: Struggle, agent: Any, living: Dict[str, Any]) -> Optional[Any]:
        """Somebody close who knows the work. The same person all day long."""
        candidates = [
            other
            for other in living.values()
            if other is not agent
            and other.age >= ADULT
            and _at_home(other)
            and other.village == agent.village
            and relationship(agent, other) not in HOSTILE
        ]
        skills = WORK_KINDS[one.idea.work if one.idea else "craft"].skills
        return max(
            candidates,
            key=lambda other: 0.5 * (relationship(agent, other) in CLOSE)
            + max(skill_level(other, name) for name in skills),
            default=None,
        )

    @staticmethod
    def _think_of(one: Struggle) -> Way:
        ways = [Way(way.text.format(x=one.about), way.work, way.failed.format(x=one.about)) for way in ways_of(one)]
        used = {attempt.way for attempt in one.attempts}
        fresh = [way for way in ways if way.text not in used and way.text not in one.known]
        if one.kind == "home":  # trunks, posts, walls, roof
            return ways[(3, 0, 1, 2)[min(WALLS, sum(attempt.well for attempt in one.attempts))]]
        if fresh:
            return random.choice(fresh)
        again = random.choice(ways)
        return Way(again.text + random.choice(AGAIN), again.work, again.failed)

    def notes(self, engine: Any) -> Dict[str, str]:
        """What occupies people, for a language model."""
        day, notes = engine.world.current_day, {}
        for one in self.open:
            text = f"Racks their brains over {one.question}, since {_ago(day - one.since)}, because {one.because}."
            if one.after:
                text += f" {one.after} gave up on it before."
            for attempt in one.attempts[-3:]:
                text += f" Tried {attempt.way}, {'and' if attempt.well else 'but'} {attempt.came}."
            if one.sworn:
                text += " Has sworn not to give up."
            if one.helper:
                text += f" {one.helper} helps."
            if one.doubts_since is not None:
                text += " IS CLOSE TO GIVING UP."
            elif day >= one.ready and one.idea:
                text += f" READY TO TRY SOMETHING, perhaps {one.idea.text}."
            notes[one.by] = f"{notes[one.by]} {text}" if one.by in notes else text
        for belief in self.beliefs:
            for name in belief.held_by:
                notes[name] = f"{notes.get(name, '')} Believes that {belief.answer}.".strip()
        return notes

    def think(self, engine: Any, tries: Dict[str, Try]) -> None:
        """What goes through everyone's head this morning, in words of their own."""
        self.thoughts = {
            name: thought
            for name, agent in engine._living().items()
            if agent.age >= ASKS_WHY and (thought := self._thought(engine, agent, tries.get(name)))
        }

    def _thought(self, engine: Any, agent: Any, trying: Optional[Try]) -> str:
        pick = random.choice
        mine_now = self.of(agent.name)
        one = next(
            (s for s in mine_now if trying and s.idea and s.idea.text == trying.way), mine_now[0] if mine_now else None
        )
        quarrel = next((q for q in engine.conflict_system.active_conflicts.values() if agent.name in q.people), None)
        if one is None:
            if quarrel:
                other = next(name for name in quarrel.people if name != agent.name)
                return pick(
                    (
                        f"{other} should say sorry first.",
                        f"Was it really worth it, all this over {quarrel.reason}?",
                        f"If I sit down first tonight, {other} has to sit somewhere else.",
                        f"I had the right answer for {other}. It only came to me in the night.",
                        "Everybody takes sides and nobody says so.",
                    )
                )
            wish = engine.households.thought(agent, engine)
            if engine.undertakings.of(agent.name):
                return "Will enough of them come along? I think of nothing else."
            if wish and random.random() < 0.4:
                return wish
            return pick(self._musings(engine, agent))
        last = one.attempts[-1] if one.attempts else None
        if trying and last is None:
            return pick(
                (f"What about {trying.way}? Nobody has tried that.", f"Today I find out if {trying.way} does any good.")
            )
        if trying and one.kind == "home":
            return "Post by post. One day I close my own door behind me."
        if trying:
            return pick(
                (
                    f"{sentence(last.way)}, that was not it. Maybe {trying.way}.",
                    f"One more try. This time {trying.way}.",
                    f"I know what I did wrong. Today I am {trying.way}, and then we will see.",
                )
            )
        if one.kind == "grief":
            return pick(
                (
                    f"I still set out food for {one.about}.",
                    f"What would {one.about} say to me now?",
                    f"I heard a voice, and for a moment it was {one.about}.",
                )
            )
        if one.kind == "love":
            return pick(
                (
                    f"Did {one.about} look at me just now?",
                    f"Say something to {one.about}. Anything. Not that.",
                    f"{one.about} is everywhere I look.",
                )
            )
        if one.kind in ("peace", "friend") and last:
            return pick(
                (
                    f"{one.about} and I. How did it get so hard to say one plain word?",
                    f"I will not run after {one.about} forever.",
                    f"{sentence(last.came)}. And still.",
                )
            )
        if one.kind == "ill" and last:
            return pick(
                (
                    f"Please, let {one.about} be better today.",
                    f"There must be something I have not thought of for {one.about}.",
                )
            )
        if one.kind == "self" and random.random() < 0.6:
            return pick(
                (
                    f"I would never say it aloud, but I wonder {in_first_person(one.question)}.",
                    "Does anybody else feel like this, or is it only me?",
                )
            )
        if one.kind == "riddle":
            return pick((f"I keep asking myself {one.question}.", "Everybody shrugs. Does nobody else want to know?"))
        if last is None:
            return pick(
                (
                    f"There must be a way. I only have to find out {in_first_person(one.question)}.",
                    f"Why does nobody ask {in_first_person(one.question)}?",
                )
            )
        if one.will < 0.35 and not one.sworn:
            return pick(
                (
                    "Maybe it cannot be done.",
                    "I am tired of failing in front of everyone.",
                    f"{one.failures} times now. How often does a sensible person try?",
                )
            )
        if one.sworn:
            return pick(("Let them shake their heads. I am not done.", "Everyone else has stopped asking. I have not."))
        if last.well:
            return pick(("It went better than I thought.", "A little further. Now what comes next?"))
        return pick(
            (
                f"{sentence(last.came)}. Why? What did I miss?",
                "I went over it again all night. Something is still wrong with it.",
            )
        )

    def _musings(self, engine: Any, agent: Any) -> List[str]:
        """What may go through the head of somebody whom nothing in particular keeps awake."""
        world, living, traits = engine.world, engine._living(), set(agent.traits)
        if agent.age < ADULT:
            asks = [RIDDLES[name].asked for name in RIDDLES if name != "dead"]
            return [
                random.choice(asks),
                "When I am big, nobody will tell me when to go to bed.",
                "If I am very quiet, they forget that I am here and say interesting things.",
                "I found something under a stone, and I am not telling anyone.",
            ]
        wild = engine.wild_animals
        wound, fears = wild.open_wound(agent.name), wild.dread.get(agent.name, {})
        worst = max(fears, key=fears.get, default=None)
        if wound and wound.depth > 1:
            return [
                f"It throbs. The {wound.where} has a heart of its own now.",
                "I am lying here, and outside they are doing my work.",
                "When I close my eyes, it comes at me again.",
            ]
        afraid = []
        if worst and fears[worst] > 0.35:
            afraid = [
                "Every branch that moves has teeth.",
                f"I walk like somebody who listens. Since {BY[worst]} I cannot walk any other way.",
                f"I dreamed of {BY[worst]} again. In the dream I was slower.",
            ]
        elif village_sign := wild.signs.get(agent.whereabouts):
            afraid = [f"{village_sign}. Nobody says it, but everybody walks a little faster."]
        near = [n for n, word in agent.relationships.items() if n in living and relationship_word(word) in CLOSE]
        children = [n for n in agent.family.get("children", []) if n in living and living[n].age < ADULT]
        partner = agent.romantic_partner if agent.romantic_partner in living else None
        thoughts = {
            "winter": ["I can see my breath. Everybody counts the wood and nobody says the number."],
            "spring": ["It smells of earth again. We made it through."],
            "summer": ["Such long evenings. I do not want to sleep through a single one."],
            "autumn": ["The light has changed. What have we forgotten to do before the cold?"],
        }.get(world.season, [])
        thoughts += afraid * 2
        if children:
            thoughts += [
                f"{random.choice(children)} grows so fast. Was I ever that small?",
                f"What kind of world will {random.choice(children)} have?",
            ]
        if partner:
            thoughts += [
                f"{partner} was already up when I woke. The place beside me was still warm.",
                f"Do I tell {partner} often enough? I do not think so.",
            ]
        elif agent.age < 50:
            thoughts.append("Everybody goes home to somebody. I go home.")
        if near:
            friend = random.choice(near)
            thoughts += [f"{friend} looked tired yesterday. I should ask.", f"What would I do without {friend}?"]
        else:
            thoughts.append("I could be gone for a whole day, and who would notice?")
        if agent.age > 55:
            thoughts.append("My knees knew about this weather before I did.")
        if agent.life_satisfaction < 0.5:
            thoughts.append("Is this all? I thought there would be more.")
        elif agent.life_satisfaction > 0.85:
            thoughts.append("If I could keep one day in a pot with a lid, it would be one like these.")
        for trait_name, thought in OF_CHARACTER.items():
            if trait_name in traits:
                thoughts.append(thought)
        thoughts += [
            f"{sentence(belief.answer)}. The longer I think about it, the more it fits."
            for belief in self.believed_by(agent.name)[-1:]
        ]
        return thoughts

    # In the evening

    def evening(self, engine: Any) -> List[Dict[str, Any]]:
        """What came of today's tries, and what occupies people from now on. Returns what others hear of."""
        day, living, life = engine.world.current_day, engine._living(), engine.daily_life
        news: List[Dict[str, Any]] = []
        self._hear_from_others(engine, living, day)
        for one in list(self.open):
            agent, plan = living.get(one.by), life.plans.get(one.by)
            if agent is None or not self._still_matters(one, agent, engine, living, day, news):
                continue
            if one.kind == "riddle" and plan and plan.believes:
                self._believe(one, agent, plan.believes, day, news)
            elif one.idea and life.tried.get(one.by) is not None and self._was_it(one, life.tried[one.by]):
                self._see_what_comes(one, agent, life.tried[one.by].way, engine, day, news)
            elif (
                plan
                and plan.gives_up
                and one.attempts
                and not one.sworn
                and one.kind not in NEVER_GIVEN_UP
                and one.failures
            ):
                self._give_up(one, agent, day, news, engine)
            if one.ended is None and one.doubts_since is not None and plan and plan.gives_up is False:
                one.doubts_since, one.will = None, 0.6  # they talked themselves into going on
            if one.ended is None and one.doubts_since is not None:
                asks_model = bool(life.model and not life.plan_problem)
                if not asks_model or day - one.doubts_since >= PATIENCE:
                    self._decide(one, agent, day, news, engine)
        self._share_beliefs(engine, living, day, news)
        for agent in living.values():
            if _at_home(agent):
                self._wonder(agent, engine, living, day, news)
        del self.past[:-KEPT]
        return news

    @staticmethod
    def _was_it(one: Struggle, tried: Try) -> bool:
        return tried.first == one.idea.text

    def _hear_from_others(self, engine: Any, living: Dict[str, Any], day: int) -> None:
        """Friends give help, and new heart."""
        for talk in engine.daily_life.conversations:
            if len(talk.participants) != 2:
                continue
            for name, other in (talk.participants, talk.participants[::-1]):
                for one in self.of(name):
                    if name not in living or other not in living:
                        continue
                    word = relationship(living[name], living[other])
                    if word in CLOSE and one.will > 0:
                        one.will = min(1.0, one.will + PRAISED)
                    if talk.occasion == "help" and not one.asked and one.question == talk_question(engine, talk, name):
                        one.asked.append(other)
                        one.ready = day + random.randint(1, 3)
                        if random.random() < (0.9 if word in CLOSE else 0.65):
                            one.helper, one.will = other, min(1.0, one.will + 0.2)
                            _remember(
                                living[name],
                                f"{other} will help me find out {in_first_person(one.question)}",
                                0.7,
                                "hopeful",
                                "relationship",
                            )
                            _remember(
                                living[other],
                                f"I will help {name} find out {one.question}",
                                0.6,
                                living[other].emotion,
                                "relationship",
                            )
                        else:
                            _remember(
                                living[name],
                                f"I asked {other} for help and got none",
                                0.7,
                                "disappointed",
                                "relationship",
                            )

    def _still_matters(self, one, agent, engine, living, day, news) -> bool:
        """Life goes on meanwhile. Some troubles end by themselves."""
        other = living.get(one.about)
        if one.helper and (one.helper not in living or living[one.helper].village != agent.village):
            one.helper = None
        if agent.village != one.village:  # what occupies them comes along, but a hut half built stays behind
            one.village = agent.village
            if one.kind == "home":
                return self._end(one, day, False)
        village = engine.settlements.villages[one.village].civilisation
        if one.kind == "daily":
            solver = next((trick for trick in village.tricks if trick["id"] == one.about), None)
            if solver:
                _remember(agent, f"{solver['by']} found out {one.question} before me", 0.7, "thoughtful", "reflection")
            return not (solver or village.knows(DAILY[one.about].until or "nothing")) or self._end(one, day, False)
        if one.kind == "idea" and village.knows(one.about):
            finder = next(found["by"] for found in village.known if found["id"] == one.about)
            if finder == one.by:
                one.answer = own_tries(engine, one) or DISCOVERIES[one.about].title.lower()
                one.attempts.append(Attempt(day, one.answer, "it worked", True, one.helper))
                return self._end(one, day, True)
            _remember(agent, f"{finder} got there before me. I was so close", 0.8, "disappointed", "reflection")
            return self._end(one, day, False)
        if one.kind == "love":
            if agent.romantic_partner == one.about:
                self._finish_love(one, agent, day)
                return False
            if (
                other is None
                or not engine.love_romance_system.longs_for(agent.name, one.about)
                or other.romantic_partner
            ):
                rival = other and other.romantic_partner
                self._end(one, day, False)
                engine.love_romance_system.let_go(agent.name)
                if rival:
                    self._break_heart(one, agent, rival, living, day, news, engine)
                return False
        if one.kind in ("ill", "peace", "friend") and other is None:
            return self._end(one, day, False)
        if one.kind == "ill" and other.health > 0.75:
            one.answer = one.attempts[-1].way if one.attempts else "time"
            _remember(agent, f"{one.about} is well again", 0.8, "relieved", "relationship")
            return self._end(one, day, True)
        if (
            one.kind == "peace"
            and relationship(agent, other) not in HOSTILE
            and not _quarrel(engine, agent.name, one.about)
        ):
            return self._end(one, day, True)
        if one.kind == "child":
            expecting = engine.family_manager.is_agent_pregnant(agent.name) or engine.family_manager.is_agent_pregnant(
                one.about
            )
            if expecting or agent.romantic_partner != one.about:
                return self._end(one, day, expecting)
        if one.kind == "home" and engine.households.hut_of(agent, living) is not None:
            return self._end(one, day, True)
        return True

    def _see_what_comes(
        self, one: Struggle, agent: Any, way: str, engine: Any, day: int, news: List[Dict[str, Any]]
    ) -> None:
        failed = one.idea.failed if way == one.idea.text else random.choice(CAME_TO_NOTHING)
        one.idea = None
        good, solved, came = self._outcome(one, agent, engine)
        one.attempts.append(Attempt(day, way, came or failed, good, one.helper))
        one.ready = day + random.randint(*((2, 5) if one.kind == "love" else (8, 20) if one.sworn else (3, 9)))
        if solved:
            self._solve(one, agent, way, engine, day, news)
            return
        if good:
            one.will = min(1.0, one.will + 0.1)
            _remember(agent, f"I tried {way}, and {came}", 0.6, "hopeful", "experience")
            return
        agent.emotion, agent.emotion_intensity = random.choice(("frustrated", "thoughtful", "disappointed")), 0.5
        _remember(agent, f"I tried {way}, but {failed}", 0.6, agent.emotion, "experience")
        if one.kind in NEVER_GIVEN_UP:
            return
        one.will -= (0.62 - 0.45 * grit(agent)) * random.uniform(0.7, 1.3) * (0.5 if one.sworn else 1.0)
        if one.will <= 0 and one.doubts_since is None:
            one.doubts_since = day

    def _outcome(self, one: Struggle, agent: Any, engine: Any) -> Tuple[bool, bool, str]:
        """Whether it went well, whether that settles it, and what came of it if it is not the usual failure."""
        if one.kind == "idea":
            return False, False, ""  # if it had worked, the discovery would have been made at work
        if one.kind == "love":
            went_well = engine.love_romance_system.last_deeds.get(agent.name, False)
            return went_well, False, random.choice(WENT_WELL).format(x=one.about) if went_well else ""
        skill = max(skill_level(agent, name) for name in WORK_KINDS[one_work(one, engine)].skills)
        chance = 0.03 + 0.035 * one.failures + 0.1 * skill + 0.1 * bool(one.helper)
        chance += 0.05 * bool({"curious", "clever", "wise"} & set(agent.traits)) + 0.03 * len(one.known)
        if one.kind == "daily" and DAILY[one.about].hard:
            chance *= 0.4
        if one.kind == "home":
            good = random.random() < 0.4 + chance
            done = good and sum(attempt.well for attempt in one.attempts) + 1 > WALLS
            return good, done, random.choice(HELD) if good else ""
        if one.kind == "riddle":
            chance = 0.05 + 0.1 * len(one.attempts)
        elif one.kind == "self":
            chance = 0.08 + 0.08 * len(one.attempts)
        elif one.kind == "ill":
            other = engine._living()[one.about]
            other.health = min(1.0, other.health + 0.06)
            chance = 0.15 + 0.3 * skill_level(agent, "healing")
        elif one.kind == "grief":
            chance = 0.06 + 0.07 * len(one.attempts)
        elif one.kind == "child":
            engine.households.hope[agent.name] = engine.world.current_day
            return False, False, ""
        elif one.kind in ("peace", "friend"):
            other = engine._living()[one.about]
            chance = 0.1 + 0.3 * trait(other, "agreeableness") + 0.05 * one.failures
        solved = random.random() < min(0.6, chance)
        return solved, solved, "it worked" if solved else ""

    def _solve(self, one: Struggle, agent: Any, way: str, engine: Any, day: int, news: List[Dict[str, Any]]) -> None:
        if one.kind == "riddle":
            self._believe(one, agent, None, day, news)
            return
        for ending in AGAIN:
            way = way.removesuffix(ending)
        one.answer = way
        self._end(one, day, True)
        other = engine._living().get(one.about)
        tries = len(one.attempts)
        agent.emotion, agent.emotion_intensity = "proud" if one.kind in ("daily", "home") else "relieved", 0.7
        agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.05)
        if one.kind == "daily":
            civilisation = engine.settlements.villages[one.village].civilisation
            civilisation.find_trick(one.about, agent.name, way, day)
            effort = f" after {tries - 1} failed {'try' if tries == 2 else 'tries'}" if tries > 1 else ""
            helped = f", with help from {one.helper}" if one.helper else ""
            took_up = f", where {one.after} had given up" if one.after else ""
            text = f"{agent.name} found out {one.question}{effort}{helped}{took_up}: {way}"
            news.append(_news("solution", [agent.name] + [one.helper] * bool(one.helper), text, 0.85))
            engine._leave_mark(agent.name, "solved", f"finding out {one.question}")
            _remember(agent, f"I found out {one.question}: {way}", 0.95, "proud", "life_milestone")
        elif one.kind == "self":
            self.rest_until[_key(one)] = day + AT_PEACE
            _remember(
                agent,
                f"I asked myself {in_first_person(one.question)}. It helped, {way}",
                0.85,
                "at peace",
                "reflection",
            )
            engine._leave_mark(agent.name, "at_peace", f"finding out {one.question}")
        elif one.kind == "peace":
            quarrel = _quarrel(engine, agent.name, one.about)
            if quarrel:
                engine._feel_quarrels([engine.conflict_system.reconcile(quarrel, agent, other)])
            else:
                for a, b in ((agent, other), (other, agent)):
                    a.relationships[b.name] = step_bond(relationship(a, b), "closer")
                news.append(
                    _news(
                        "peace",
                        [agent.name, one.about],
                        f"{agent.name} and {one.about} speak with each other again, after {way}",
                        0.7,
                    )
                )
                engine._leave_mark(agent.name, "peace", f"making peace with {one.about}")
        elif one.kind == "friend":
            for a, b in ((agent, other), (other, agent)):
                if relationship(a, b) not in CLOSE:
                    a.relationships[b.name] = "friend"
            _remember(agent, f"{one.about} and I are friends now", 0.85, "happy", "relationship")
        elif one.kind == "ill":
            other.health = min(1.0, other.health + 0.35)
            news.append(
                _news(
                    "healed",
                    [agent.name, one.about],
                    f"{one.about} is getting better, after {agent.name} tried {way}",
                    0.75,
                )
            )
            engine._leave_mark(agent.name, "solved", f"{one.about} getting well")
        elif one.kind == "grief":
            _remember(
                agent,
                f"I can think of {one.about} now without breaking. It helped, {way}",
                0.9,
                "at peace",
                "reflection",
            )
        elif one.kind == "home":
            hut = engine.households.build_own(agent, engine, day)
            if hut:
                news.append(hut)

    def _decide(self, one: Struggle, agent: Any, day: int, news: List[Dict[str, Any]], engine: Any) -> None:
        """Nothing worked. Do they give up?"""
        one.doubts_since = None
        if one.sworn or (
            one.kind in ("daily", "idea", "riddle", "home", "child") and random.random() < grit(agent) ** 2.5
        ):
            one.will = 1.0
            if not one.sworn:
                one.sworn = True
                if one.kind in ("daily", "idea", "riddle"):
                    text = f"{agent.name} will not give up. They want to find out {one.question}, however long it takes"
                    news.append(_news("sworn", [agent.name], text, 0.65))
                _remember(
                    agent,
                    f"I will not give up. I will find out {in_first_person(one.question)}",
                    0.9,
                    "determined",
                    "goal",
                )
            return
        self._give_up(one, agent, day, news, engine)

    def _give_up(self, one: Struggle, agent: Any, day: int, news: List[Dict[str, Any]], engine: Any) -> None:
        self._end(one, day, False)
        one.gave_up = True
        self.rest_until[_key(one)] = day + REST
        agent.life_satisfaction = max(0.0, agent.life_satisfaction - 0.04)
        agent.emotion, agent.emotion_intensity = "resigned", 0.5
        tries = f"{len(one.attempts)} {'try' if len(one.attempts) == 1 else 'tries'}"
        if one.kind == "love":
            engine.love_romance_system.let_go(agent.name)
            text, mind = (
                f"{agent.name} has let go of {one.about}, after {tries} to win their heart",
                f"I have to let go of {one.about}",
            )
        elif one.kind == "riddle":
            text, mind = (
                f"{agent.name} says that nobody can know {one.question}",
                f"Nobody can know {one.question}, and I can live with that",
            )
        elif one.kind in ("daily", "idea"):
            text = f"{agent.name} has given up on finding out {one.question}, after {tries}"
            mind = f"I have given up on finding out {one.question}. Let somebody else try"
        else:
            text, mind = "", f"I have stopped asking myself {in_first_person(one.question)}"
        if text:
            news.append(_news("gave_up", [agent.name], text, 0.55))
        engine._leave_mark(
            agent.name, "gave_up", f"giving up on {one.about if one.kind == 'love' else 'something that mattered'}"
        )
        _remember(agent, mind, 0.8, "resigned", "reflection")

    def _end(self, one: Struggle, day: int, solved: bool) -> bool:
        """Always returns False, for those who ask whether it still matters."""
        if one in self.open:
            self.open.remove(one)
            one.ended, one.solved, one.idea = day, solved, None
            self.past.append(one)
        return False

    def _finish_love(self, one: Struggle, agent: Any, day: int) -> None:
        one.answer = one.attempts[-1].way if one.attempts else "being there"
        self._end(one, day, True)
        _remember(agent, f"{one.about} feels the same. I could shout it over the river", 0.95, "in love", "romantic")

    def _break_heart(self, one, agent, rival: str, living, day: int, news, engine) -> None:
        """The one they love chose somebody else."""
        agent.emotion, agent.emotion_intensity = "heartbroken", 0.8
        agent.life_satisfaction = max(0.0, agent.life_satisfaction - 0.1)
        _remember(
            agent, f"{one.about} is with {rival} now. I have to watch it every day", 0.95, "heartbroken", "romantic"
        )
        news.append(
            _news("heartbreak", [agent.name], f"{agent.name} loved {one.about}, but {one.about} chose {rival}", 0.65)
        )
        engine._leave_mark(agent.name, "heartbreak", f"losing {one.about} to {rival}")
        other = living.get(rival)
        if (
            other
            and relationship(agent, other) not in FAMILY
            and random.random() < 0.6 - 0.5 * trait(agent, "agreeableness")
        ):
            agent.relationships[rival] = step_bond(relationship(agent, other), "colder")

    # Where it begins

    def begin(
        self, kind: str, about: str, agent: Any, question: str, because: str, day: int, wait: Tuple[int, int] = (2, 7)
    ) -> Struggle:
        one = Struggle(kind, about, agent.name, agent.village, question, because, day, day + random.randint(*wait))
        self.open.append(one)
        return one

    def begin_asking_themselves(self, what: str, agent: Any, day: int) -> None:
        """Something happened that makes somebody wonder about who they are."""
        open_ones = [one for one in self.of(agent.name) if not one.of_the_heart]
        if not open_ones and agent.age >= 9 and day >= self.rest_until.get(f"{agent.name} self {what}", 0):
            self.begin("self", what, agent, SELF[what].question, SELF[what].because, day)

    def _wonder(self, agent: Any, engine: Any, living: Dict[str, Any], day: int, news: List[Dict[str, Any]]) -> None:
        mine_now = self.of(agent.name)
        if not any(one.of_the_heart for one in mine_now):
            self._feel(agent, engine, living, day)
        if any(not one.of_the_heart for one in mine_now) or agent.age < ASKS_WHY:
            return
        if agent.age >= 12 and self._notice(agent, engine, day):
            return
        if not self._look_inside(agent, engine, living, day):
            self._ask_why(agent, engine, day)

    def _feel(self, agent: Any, engine: Any, living: Dict[str, Any], day: int) -> None:
        """Whom they love, miss, fear for or cannot stand comes first."""
        here = [other for other in living.values() if other is not agent and _meets(agent, other)]

        def begin(kind: str, about: str) -> None:
            trouble = HEART[kind]
            if day >= self.rest_until.get(f"{agent.name} {kind} {about}", 0):
                self.begin(kind, about, agent, trouble.question.format(x=about), trouble.because.format(x=about), day)

        if agent.age >= GRIEVING_AGE:
            for event in reversed(engine.world.events[-40:]):
                gone = event.participants[0] if event.event_type == "death" and event.participants else None
                if gone and event.day == day and relationship_word(agent.relationships.get(gone, "stranger")) in CLOSE:
                    begin("grief", gone)
                    return
        if agent.age < ADULT:
            return
        loved = engine.love_romance_system.loved_by(agent.name)
        if loved in living and not agent.romantic_partner:
            begin("love", loved)
            return
        ill = [other for other in here if other.health < 0.6 and relationship(agent, other) in CLOSE]
        if ill and random.random() < 0.3:
            begin("ill", min(ill, key=lambda other: other.health).name)
            return
        foes = [
            other.name
            for other in here
            if relationship(agent, other) in HOSTILE
            or ((quarrel := _quarrel(engine, agent.name, other.name)) and day - quarrel.since > 10)
        ]
        if foes and random.random() < 0.015 * trait(agent, "agreeableness") * (
            0.3 if SELDOM_ASKS & set(agent.traits) else 1
        ):
            begin("peace", random.choice(foes))
            return
        if engine.households.waiting_for_child(agent, engine, day) and random.random() < 0.02:
            begin("child", agent.romantic_partner)
            return
        if engine.households.needs_roof(agent, engine, living) and random.random() < 0.03:
            begin("home", "a hut")
            return
        friends = [other for other in here if relationship(agent, other) in CLOSE]
        strangers = [o for o in here if o.age >= ADULT and relationship(agent, o) not in CLOSE | HOSTILE]
        if len(friends) < 2 and strangers and random.random() < 0.02:
            begin("friend", max(strangers, key=lambda other: trait(other, "agreeableness")).name)

    def _notice(self, agent: Any, engine: Any, day: int) -> bool:
        """What went wrong at work today, or gave them a strange idea."""
        if random.random() > 0.05 * (
            0.4 + trait(agent, "openness") + 0.4 * bool({"curious", "clever", "practical"} & set(agent.traits))
        ):
            return False
        village = engine.settlements.villages[agent.village].civilisation
        worked = {a.kind for a in engine.daily_life.activities if a.agent == agent.name}
        taken = {(one.kind, one.about) for one in self.open if one.village == agent.village}
        ideas = [
            name
            for name in village.within_reach()
            if worked & set(DISCOVERIES[name].work) and village.effort.get(name, 0) > HUNCH * DISCOVERIES[name].effort
        ]
        solved = {trick["id"] for trick in village.tricks}
        troubles = [
            name
            for name, trouble in DAILY.items()
            if worked & set(trouble.work)
            and name not in solved
            and (not trouble.seasons or engine.world.season in trouble.seasons)
            and village.knows(trouble.needs)
            and not (trouble.until and village.knows(trouble.until))
        ]
        options = [("idea", name) for name in ideas] * 2 + [("daily", name) for name in troubles]
        options = [
            o for o in options if o not in taken and day >= self.rest_until.get(f"{agent.name} {o[0]} {o[1]}", 0)
        ]
        if not options:
            return False
        kind, name = random.choice(options)
        if kind == "idea":
            question, because = IDEA_QUESTIONS[name], "it came to them at work and does not let go"
        else:
            question, because = DAILY[name].question, DAILY[name].because
        before = next(
            (
                p
                for p in reversed(self.past)
                if (p.kind, p.about, p.village) == (kind, name, agent.village) and p.attempts
            ),
            None,
        )
        one = self.begin(kind, name, agent, question, because, day)
        if before and before.by != agent.name:
            one.after, one.known = before.by, before.known + [attempt.way for attempt in before.attempts]
        elif before:
            one.known = [attempt.way for attempt in before.attempts]
        return True

    def _look_inside(self, agent: Any, engine: Any, living: Dict[str, Any], day: int) -> bool:
        """What somebody asks themselves depends on their age, on who they are and on whom they care for."""
        if agent.age < 9 or random.random() > 0.004 + 0.006 * trait(agent, "neuroticism"):
            return False
        traits, skills = set(agent.traits), [v for v in agent.skills.values() if isinstance(v, (int, float))]
        children = [living[name] for name in agent.family.get("children", []) if name in living]
        asks = {
            "grown": agent.age < ADULT,
            "old": agent.age >= 58,
            "remembered": agent.age >= 45 or "ambitious" in traits,
            "parent": any(2 <= child.age < 14 for child in children),
            "worth": ADULT <= agent.age < 35 and max(skills, default=0) < 0.7,
            "restless": agent.age >= ADULT and bool({"restless", "adventurous", "curious", "ambitious"} & traits),
            "temper": bool({"bitter", "proud", "stubborn", "competitive"} & traits),
            "afraid": trait(agent, "neuroticism") > 0.55 or bool({"cautious", "withdrawn"} & traits),
        }
        options = [n for n, does in asks.items() if does and day >= self.rest_until.get(f"{agent.name} self {n}", 0)]
        if not options:
            return False
        name = random.choice(options)
        self.begin("self", name, agent, SELF[name].question, SELF[name].because, day)
        return True

    def _ask_why(self, agent: Any, engine: Any, day: int) -> None:
        answered = {belief.riddle for belief in self.believed_by(agent.name)}
        child = agent.age < ADULT
        chance = 0.012 if child else 0.0015 + 0.004 * bool({"curious", "wise", "empathetic"} & set(agent.traits))
        lost = any(
            event.event_type == "death"
            and event.day > day - 60
            and event.participants
            and event.participants[0] in agent.relationships
            for event in engine.world.events[-200:]
        )
        if random.random() > chance * (4 if lost else 1):
            return
        open_questions = [
            name
            for name in RIDDLES
            if name not in answered
            and day >= self.rest_until.get(f"{agent.name} riddle {name}", 0)
            and (name != "dead" or lost)
        ]
        if open_questions:
            name = "dead" if lost and "dead" in open_questions else random.choice(open_questions)
            because = "someone they knew died" if name == "dead" else "nobody could tell them when they asked"
            self.begin("riddle", name, agent, RIDDLES[name].question, because, day)

    # What people come to believe

    def _believe(self, one: Struggle, agent: Any, answer: Optional[str], day: int, news: List[Dict[str, Any]]) -> None:
        """An answer they can live with. `answer` is what a language model came up with."""
        riddle = RIDDLES[one.about]
        if answer is None:
            near = {b.answer: 0.6 for b in self.beliefs if b.riddle == one.about}
            weights = [
                0.3 + len(suits & set(agent.traits)) + near.get(text, 0.0)
                for text, suits in ((t, set(w)) for t, w in riddle.answers.items())
            ]
            answer = random.choices(list(riddle.answers), weights=weights)[0]
        one.answer = answer
        self._end(one, day, True)
        self._hold(one.about, riddle.question, answer, agent, day)
        agent.life_satisfaction = min(1.0, agent.life_satisfaction + 0.03)
        _remember(agent, f"I believe that {answer}", 0.85, "at peace", "reflection")
        news.append(
            _news(
                "belief",
                [agent.name],
                f"{agent.name} has thought long about {riddle.question} and now believes that {answer}",
                0.6,
            )
        )

    def _hold(self, riddle: str, question: str, answer: str, agent: Any, day: int) -> None:
        for belief in self.beliefs:
            if belief.riddle == riddle and agent.name in belief.held_by:
                belief.held_by.remove(agent.name)
        same = next((b for b in self.beliefs if (b.riddle, b.answer) == (riddle, answer)), None)
        if same:
            same.held_by.append(agent.name)
        else:
            self.beliefs.append(Belief(riddle, question, answer, agent.name, day, [agent.name]))

    def _share_beliefs(self, engine: Any, living: Dict[str, Any], day: int, news: List[Dict[str, Any]]) -> None:
        """Beliefs pass from one person to another, and two of them do not always get along."""
        for belief in self.beliefs:
            belief.held_by = [name for name in belief.held_by if name in living]
        for talk in engine.daily_life.conversations:
            if len(talk.participants) != 2 or not all(name in living for name in talk.participants):
                continue
            for a, b in (talk.participants, talk.participants[::-1]):
                teller, listener = living[a], living[b]
                for belief in self.believed_by(a):
                    if b in belief.held_by or listener.age < ASKS_WHY:
                        continue
                    other = next((o for o in self.believed_by(b) if o.riddle == belief.riddle), None)
                    trusts = relationship(listener, teller) in CLOSE
                    suits = bool(set(RIDDLES[belief.riddle].answers.get(belief.answer, ())) & set(listener.traits))
                    likely = 0.008 * (0.5 + trait(listener, "openness")) * (2 if trusts else 1) * (3 if suits else 1)
                    if other is None and random.random() < likely:
                        self._hold(belief.riddle, belief.question, belief.answer, listener, day)
                        _remember(
                            listener,
                            f"{a} told me that {belief.answer}. I believe it too",
                            0.7,
                            "thoughtful",
                            "relationship",
                        )
                        for one in [s for s in self.of(b) if (s.kind, s.about) == ("riddle", belief.riddle)]:
                            one.answer = belief.answer
                            self._end(one, day, True)
                    elif (
                        other
                        and random.random() < 0.001
                        and (key := f"{min(a, b)}|{max(a, b)} {belief.riddle}") not in self.argued
                    ):
                        self.argued.append(key)
                        _remember(
                            teller, f"{b} and I cannot agree on {belief.question}", 0.7, "annoyed", "relationship"
                        )
                        _remember(
                            listener, f"{a} and I cannot agree on {belief.question}", 0.7, "annoyed", "relationship"
                        )
                        news.append(
                            _news("disagreement", [a, b], f"{a} and {b} cannot agree on {belief.question}", 0.5)
                        )
                        if not trusts and random.random() < 0.3:
                            listener.relationships[a] = step_bond(relationship(listener, teller), "colder")


OF_CHARACTER = {
    "curious": "There is a sound in the reeds that I cannot place. I have to know.",
    "stubborn": "They said it cannot be carried in one go. We will see about that.",
    "bitter": "They laugh over there, and it stops when I come closer.",
    "proud": "Nobody said a word about my work yesterday. Not one word.",
    "kind": "Somebody left their bowl half full. I will find out who has no appetite.",
    "ambitious": "They remember those who did something. Not those who meant to.",
    "restless": "What is behind that hill? And behind the one after it?",
    "suspicious": "Somebody moved my things. Only a little, but they moved them.",
    "optimistic": "Something good will happen today. It is overdue.",
    "withdrawn": "If I go early, I have the river to myself.",
    "cautious": "Everything is fine. That is what worries me.",
    "protective": "I counted them all last night. Twice.",
    "humorous": "If I put a frog into the water jar, who screams first?",
    "wise": "The young ones think it all began with them. So did we.",
    "patient": "It will be ready when it is ready. Hurry never made a pot better.",
    "practical": "First the handle, then the leaking jar. Then we can talk about dreams.",
}

IDEA_QUESTIONS = {
    "bow": "how to throw a spear further than an arm can",
    "sewing": "how to join two hides so that no wind gets through",
    "pottery": "how to make mud as hard as stone",
    "nets": "how to catch many fish at once",
    "huts": "how to build a home that stays where it is",
    "farming": "how to make seeds grow where people want them",
    "well": "how to reach the water under the ground",
    "herding": "how to make a wild goat stay",
    "weaving": "how to make cloth out of threads",
    "copper": "how to get the shiny part out of the green stones",
    "wheel": "how to move a load without carrying it",
    "writing": "how to keep words so that nobody forgets them",
    "bronze": "how to make copper harder",
    "laws": "how to make rules that count for everyone",
    "iron": "how to get metal out of the red stones",
}


def ways_of(one: Struggle) -> Tuple[Way, ...]:
    if one.kind == "daily":
        return DAILY[one.about].ways
    if one.kind == "self":
        return SELF[one.about].ways
    if one.kind == "idea":
        return IDEAS[one.about]
    return RIDDLES[one.about].looks if one.kind == "riddle" else HEART[one.kind].ways


def grit(agent: Any) -> float:
    """How well someone bears failing, from 0 to 1."""
    traits = set(agent.traits)
    level = 0.3 + 0.4 * trait(agent, "conscientiousness") - 0.25 * (trait(agent, "neuroticism") - 0.5)
    level += 0.12 * min(3, len(STEADFAST & traits)) - 0.12 * len(FAINT & traits)
    return max(0.05, min(0.95, level))


def sentence(text: str) -> str:
    return text[:1].upper() + text[1:]


def one_work(one: Struggle, engine: Any) -> str:
    tried = engine.daily_life.tried.get(one.by)
    return tried.work if tried and WORK_KINDS[tried.work].skills else "craft"


def own_tries(engine: Any, one: Struggle) -> str:
    tried = engine.daily_life.tried.get(one.by)
    return tried.way if tried else ""


def talk_question(engine: Any, talk: Any, name: str) -> str:
    """What somebody asked for help with in this talk."""
    askings = (a for c in engine.daily_life.all_circumstances.values() for a in c.askings)
    return next((a.topic for a in askings if a.about == "help" and a.by == name and a.other in talk.participants), "")


def _at_home(agent: Optional[Any]) -> bool:
    return agent is not None and agent.guest_of is None


def _meets(agent: Any, other: Any) -> bool:
    return agent.whereabouts == other.whereabouts


def _quarrel(engine: Any, a: str, b: str) -> Optional[Any]:
    return next((q for q in engine.conflict_system.active_conflicts.values() if set(q.people) == {a, b}), None)


def _key(one: Struggle) -> str:
    return f"{one.by} {one.kind} {one.about}"


def _ago(days: int) -> str:
    return "today" if days < 1 else f"{days} days" if days < 60 else f"{days // 30} months"


def _news(kind: str, people: List[str], text: str, importance: float) -> Dict[str, Any]:
    return {"type": kind, "people": people, "news": text, "importance": importance}


def _remember(agent: Any, text: str, importance: float, emotion: str, kind: str) -> None:
    agent.memory.store_memory(text, importance=importance, emotion=emotion, memory_type=kind)
