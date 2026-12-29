"""
Callings: what someone is to the village.

Nobody is given a role. Whoever keeps doing the same work and gets good at it is
known for it one day, and others start to rely on them.
"""

from typing import Any, Dict, List, Tuple

# Kind of work -> what people call them, the role other systems know, and the skill it takes
CALLINGS: Dict[str, Tuple[str, str, str]] = {
    "hunt": ("hunter", "explorer", "survival"),
    "forage": ("gatherer", "healer", "herbalism"),
    "fish": ("fisher", "explorer", "survival"),
    "farm": ("farmer", "artisan", "crafting"),
    "wood": ("woodcutter", "artisan", "athletics"),
    "build": ("builder", "artisan", "crafting"),
    "craft": ("toolmaker", "artisan", "crafting"),
    "herbs": ("healer", "healer", "healing"),
    "explore": ("pathfinder", "explorer", "exploration"),
    "study": ("storyteller", "scholar", "wisdom"),
    "guard": ("guard", "guardian", "strategy"),
}
SHIFTS_NEEDED = 60
SKILL_NEEDED = 0.5
CLEARLY_MORE = 1.4  # how much more than their old work someone does before the village sees them differently


class SpecializationSystem:
    def __init__(self):
        self.callings: Dict[str, str] = {}  # name -> kind of work

    def find_callings(self, agents: List[Any], practice: Dict[str, Dict[str, float]]) -> List[Dict[str, Any]]:
        """Returns whom the village sees in a new light today."""
        events = []
        for agent in agents:
            shifts = practice.get(agent.name, {})
            fitting = {
                kind: count
                for kind, count in shifts.items()
                if kind in CALLINGS
                and count >= SHIFTS_NEEDED
                and agent.skills.get(CALLINGS[kind][2], 0) >= SKILL_NEEDED
            }
            current = self.callings.get(agent.name)
            if not agent.is_alive or not fitting:
                continue
            best = max(fitting, key=fitting.get)
            if best == current or (current and fitting[best] < CLEARLY_MORE * shifts.get(current, 0)):
                continue
            self.callings[agent.name] = best
            agent.specialization = CALLINGS[best][1]
            events.append(
                {"type": "calling", "agent": agent.name, "calling": f"a {CALLINGS[best][0]}", "first": not current}
            )
        return events

    def title(self, name: str) -> str:
        """What people call someone, or an empty string."""
        return CALLINGS[self.callings[name]][0] if name in self.callings else ""
