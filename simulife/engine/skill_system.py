"""
Skills: people get better at what they do.

Every shift of work teaches a little, more when someone better works alongside, and
less the more one already knows. Children start at six with nothing and learn the
trades of the village next to the adults. Age takes some of it back, see
mortality_system.py.
"""

from typing import Any, Dict, List

LEARNING = 0.0012  # of what is still missing, per shift: about half a craft in a year of doing nothing else
WITH_A_TEACHER = 2.0
TEACHER_KNOWS_MORE = 0.15
FADING = 0.998  # per day, so that a calling reflects the last years and not a whole life
MASTERY = 0.9


class SkillSystem:
    def __init__(self):
        self.practice: Dict[str, Dict[str, float]] = {}  # name -> kind of work -> recent shifts
        self.masters: Dict[str, List[str]] = {}  # name -> skills

    def learn_from_work(self, agents: List[Any], activities: List[Any], work: Dict[str, Any]) -> List[Dict[str, Any]]:
        """Everyone learns from today's work. Returns who became a master of something."""
        by_name = {agent.name: agent for agent in agents if agent.is_alive}
        for name in list(self.practice):
            if name not in by_name:
                del self.practice[name]
        for shifts in self.practice.values():
            for kind in shifts:
                shifts[kind] *= FADING

        for name, agent in by_name.items():
            # Whoever comes to the village as a master is no news
            self.masters.setdefault(name, [s for s in agent.skills if known(agent.skills, s) >= MASTERY - 0.02])

        shifts_today = [a for a in activities if a.agent in by_name and a.kind in work and a.kind != "rest"]
        before = {name: dict(agent.skills) for name, agent in by_name.items()}
        events = []
        for shift in shifts_today:
            agent, skills = by_name[shift.agent], work[shift.kind].skills
            if not skills:
                continue
            practised = self.practice.setdefault(agent.name, {})
            practised[shift.kind] = practised.get(shift.kind, 0.0) + 1
            company = [
                before[other.agent]
                for other in shifts_today
                if other.agent != agent.name and (other.kind, other.start) == (shift.kind, shift.start)
            ]
            for place, skill in enumerate(skills[:2]):
                level = known(agent.skills, skill)
                taught = any(known(theirs, skill) > level + TEACHER_KNOWS_MORE for theirs in company)
                gain = LEARNING * (1 - level) * (WITH_A_TEACHER if taught else 1.0) / (1 if place == 0 else 2)
                agent.skills[skill] = min(1.0, level + gain)
                if agent.skills[skill] >= MASTERY and skill not in self.masters[agent.name]:
                    self.masters[agent.name].append(skill)
                    events.append({"type": "mastery", "agent": agent.name, "skill": skill})
        return events


def known(skills: Dict[str, Any], name: str) -> float:
    level = skills.get(name, 0.0)
    return level if isinstance(level, (int, float)) else 0.0
