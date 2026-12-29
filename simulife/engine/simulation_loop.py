"""
Simulation Loop for SimuLife
Main engine that runs the world in ticks and coordinates agent actions.
"""

import json
import random
import time
import traceback
import os
from typing import Dict, List, Any, Optional
from ..agents.base_agent import BaseAgent
from ..agents.lifespan import DAYS_PER_YEAR, GROWN_UP, NINE_MONTHS
from ..agents.reproduction import FamilyManager
from .world_state import WorldState
from . import savegame
from .civilisation import Civilisation
from .character import CharacterSystem
from .daily_life import CLOSE, FAMILY, WORK, DailyLife, relationship
from .newcomers import traveller
from .advanced_events import AdvancedEventSystem
from .cultural_system import CulturalSystem
from .resource_system import ResourceSystem
from .environmental_system import EnvironmentalSystem
# Phase 4: Advanced Behaviors Systems
from .skill_system import SkillSystem
from .specialization_system import SpecializationSystem
from .conflict_system import ConflictSystem
from .cultural_artifacts import CulturalArtifactSystem
# Phase 5: Group Dynamics Systems
from .group_dynamics import GroupDynamicsSystem
# Phase 6: Technology and Innovation Systems
from .technology_system import TechnologySystem
# Phase 7: Population Dynamics Systems
from .mortality_system import DeathCause, MortalitySystem
from .genetic_disease_system import GeneticDiseaseSystem
from .population_pressure_system import PopulationPressureSystem
from .population_dynamics import PopulationDynamicsSystem
from .generational_culture_system import GenerationalCultureSystem
# Phase 8: Emergent Phenomena Systems
from .economic_emergence_system import EconomicEmergenceSystem
from .cultural_movements_system import CulturalMovementsSystem
from .crisis_response_system import CrisisResponseSystem
# Phase 10: Love & Romance System
from .love_romance_system import LoveRomanceSystem
# Phase 10: Deep Human Emotions & Life Purpose Systems
from .family_bonds_system import DeepFamilyBondsSystem
from .emotional_complexity_system import EmotionalComplexitySystem
# What people make of their lives together
from . import community
from .settlements import Settlements
from .undertakings import Undertakings
from .wild_animals import WildAnimals
from .appearances import Appearances
from .institutions import Institutions
from .neighbours import Neighbours
from .purposes import Purposes
from .struggles import Struggles
from .hardships import Hardships
from .households import Households
from .memorable_days import MemorableDays
# Phase Detection System
from .phases import Phases

RUN_SETTINGS = {"save_dir", "agent_config_paths", "tick_delay", "load_errors"}

# Added after the first worlds were saved. Attribute -> how it starts
NEWER_SYSTEMS = {
    "character_system": CharacterSystem,
    "phases": Phases,
    "neighbours": Neighbours,
    "undertakings": Undertakings,
    "institutions": Institutions,
    "purposes": Purposes,
    "struggles": Struggles,
    "households": Households,
    "memorable_days": MemorableDays,
    "wild_animals": WildAnimals,
    "hardships": Hardships,
    "appearances": Appearances,
}


class SimulationEngine:
    """
    Main simulation engine that orchestrates the SimuLife world.
    Manages agents, world state, time progression, and interactions.
    """
    
    def __init__(self, agent_config_paths: List[str] = None, 
                 world_config: Optional[Dict] = None,
                 save_dir: str = "data/saves"):
        # Initialize world state
        self.world = WorldState(world_config)
        
        # Initialize agents
        self.agents: List[BaseAgent] = []
        self.agent_config_paths = agent_config_paths or []
        self.save_dir = save_dir
        
        # Initialize family manager for reproduction
        self.family_manager = FamilyManager()
        
        # Initialize advanced event system
        self.civilisation = Civilisation()
        self.settlements = Settlements(self.civilisation)
        self.neighbours = Neighbours()
        self.daily_life = DailyLife(self.civilisation, self.settlements, self.neighbours)
        self.event_system = AdvancedEventSystem()
        
        # Initialize Phase 3 completion systems
        self.cultural_system = CulturalSystem()
        self.resource_system = ResourceSystem()
        self.environmental_system = EnvironmentalSystem()
        
        # Initialize Phase 4: Advanced Behaviors systems
        self.skill_system = SkillSystem()
        self.specialization_system = SpecializationSystem()
        self.conflict_system = ConflictSystem()
        self.cultural_artifact_system = CulturalArtifactSystem()
        self.character_system = CharacterSystem()
        
        # Initialize Phase 5: Group Dynamics systems
        self.group_dynamics_system = GroupDynamicsSystem()
        
        # Initialize Phase 6: Technology and Innovation systems
        self.technology_system = TechnologySystem()
        
        # Initialize Phase 7: Population Dynamics systems
        self.mortality_system = MortalitySystem()
        self.genetic_disease_system = GeneticDiseaseSystem()
        self.population_pressure_system = PopulationPressureSystem()
        self.population_dynamics_system = PopulationDynamicsSystem(carrying_capacity=50)  # Start with smaller capacity
        self.generational_culture_system = GenerationalCultureSystem()
        
        # Initialize Phase 8: Emergent Phenomena systems
        self.economic_emergence_system = EconomicEmergenceSystem()
        self.cultural_movements_system = CulturalMovementsSystem()
        self.crisis_response_system = CrisisResponseSystem()
        
        # Initialize Phase 10: Deep Human Emotions & Life Purpose systems
        self.love_romance_system = LoveRomanceSystem()
        self.family_bonds_system = DeepFamilyBondsSystem()
        self.emotional_complexity_system = EmotionalComplexitySystem()
        
        # What people make of their lives together
        self.undertakings = Undertakings()
        self.institutions = Institutions()
        self.purposes = Purposes()
        self.struggles = Struggles()
        self.households = Households()
        self.memorable_days = MemorableDays()
        self.wild_animals = WildAnimals()
        self.hardships = Hardships()
        self.appearances = Appearances()
        self.daily_life.wild, self.daily_life.hardships = self.wild_animals, self.hardships
        
        # Initialize Phase Detection System
        self.phases = Phases()
        
        # Create save directory
        os.makedirs(save_dir, exist_ok=True)
        
        # Simulation settings
        self.tick_delay = 1.0  # Seconds between ticks
        self.interactions_per_day = 3  # Max interactions per agent per day
        self.max_agents_per_interaction = 4
        
        # Statistics
        self.stats = {
            "days_simulated": 0,
            "total_interactions": 0,
            "total_events": 0,
            "agent_births": 0,
            "agent_deaths": 0
        }
        
        # Problems that did not stop the simulation, so callers can surface them
        self.load_errors: List[str] = []
        self.system_errors: Dict[str, int] = {}
        self.days_per_year = DAYS_PER_YEAR  # the pace of life in this world, see lifespan.py
        
        # Load agents from configs
        self._load_agents()

    def _load_agents(self) -> None:
        """Load agents from configuration files."""
        for config_path in self.agent_config_paths:
            try:
                with open(config_path, 'r') as f:
                    config = json.load(f)
                
                agent = BaseAgent(config, self.world.current_day)
                self.agents.append(agent)
                
                print(f"✓ Loaded agent: {agent.name}")
                
            except Exception as e:
                self.load_errors.append(f"{config_path}: {e}")
                print(f"✗ Failed to load agent from {config_path}: {e}")
        
        # Update world population stats
        self._update_population_stats()

    def _report_error(self, system: str, error: Exception) -> None:
        """Record a failure in one system without stopping the day."""
        self.system_errors[system] = self.system_errors.get(system, 0) + 1
        print(f"ERROR in {system}: {error}")

    def _announce(self, names: List[str], event_type: str, news: str, importance: float = 0.8,
                  village: Any = "theirs") -> None:
        """Tell people, so that they talk about it. By default the village where it happened to `names` hears of it."""
        if village == "theirs":
            village = next((agent.whereabouts for name in names for agent in self.agents if agent.name == name), 0)
        self.world.add_agent_event(names, event_type, news, "village_center", importance, village)

    def _tell_all(self, names: List[str], event_type: str, news: str) -> None:
        self._announce(names, event_type, news, 0.7)

    def _leave_mark(self, name: str, kind: str, what: str) -> None:
        agent = self._living().get(name)
        if agent:
            community.happened(self, agent, kind, what)

    def _living(self) -> Dict[str, BaseAgent]:
        return {agent.name: agent for agent in self.agents if agent.is_alive}

    def _hungry(self) -> List[str]:
        """The names of those who live where food or water runs out."""
        villages = community.hungry_villages(self)
        return [agent.name for agent in self._living().values() if agent.village in villages]

    def _feel_quarrels(self, events: List[Dict[str, Any]]) -> None:
        """Falling out and making peace is talked about, and stays with those it happened to."""
        because = {
            "quarrel": "the quarrel with {}",
            "peace": "making peace with {}",
            "grudge": "the break with {}",
            "too_late": "{} died unforgiven",
        }
        for event in events:
            a, b = event["people"]
            if event["news"]:
                self._announce([a, b], event["type"], f"{a} and {b} {event['news']}")
            for name, other in ((a, b), (b, a)):
                self._leave_mark(name, event["type"], because[event["type"]].format(other))
            if event["type"] == "grudge":
                parted = self.households.part(self, [a, b], event["reason"], self.world.current_day)
                if parted:
                    self._announce(parted["people"], parted["type"], parted["news"], parted["importance"])
            if event.get("helper"):
                self._leave_mark(event["helper"], "helped", f"helping {a} and {b} make peace")

    def _courting(self) -> List[str]:
        """Who did something for the one they love today."""
        tried = self.daily_life.tried
        return [one.by for one in self.struggles.open if one.kind == "love" and one.by in tried
                and one.idea and tried[one.by].first == one.idea.text]

    def _lose_to_wounds(self, name: str) -> None:
        """Somebody did not live through the night after what an animal did to them."""
        agent = self._living()[name]
        by = self.wild_animals.wounds_of(name)[-1].by
        self.mortality_system._process_death(
            agent, {"cause": DeathCause.ACCIDENT.value, "circumstances": f"died of the wounds from {by}"}, self.world.current_day
        )
        self._mourn({"agent": name, "age": agent.age, "of": f"of the wounds from {by}"})

    def _lose_to_illness(self, name: str) -> None:
        """Somebody did not live through the night with a fever."""
        agent = self._living()[name]
        self.mortality_system._process_death(
            agent, {"cause": DeathCause.DISEASE.value, "circumstances": "died of the fever"}, self.world.current_day
        )
        self._mourn({"agent": name, "age": agent.age, "of": "of the fever"})

    def _grow_up(self) -> None:
        """The day on which a child of the village is a child no more."""
        for agent in self._living().values():
            parents = agent.family.get("parents", [])
            if parents and self.world.current_day - agent.birth_day == GROWN_UP * DAYS_PER_YEAR:
                self._announce([agent.name], "grown_up", f"{agent.name}, the child of {' and '.join(parents)}, is grown up now", 0.8)
                agent.memory.store_memory("I am not a child any more", importance=0.8, emotion="proud", memory_type="life_milestone")

    def _mourn(self, death: Dict[str, Any]) -> None:
        """The village hears of a death, and those who were close grieve."""
        gone = next(agent for agent in self.agents if agent.name == death["agent"])
        self._announce([gone.name], "death", f"{gone.name} died{' ' + death['of'] if 'of' in death else ''} at the age of {death['age']}", 1.0)
        self.stats["agent_deaths"] += 1
        for agent in self._living().values():
            word = relationship(agent, gone)
            if word not in CLOSE and agent.romantic_partner != gone.name:
                agent.memory.store_memory(f"{gone.name} died", importance=0.7, emotion="sad")
                continue
            family = word in FAMILY or agent.romantic_partner == gone.name
            agent.emotion, agent.emotion_intensity = "grieving", 0.9 if family else 0.6
            agent.life_satisfaction = max(0.0, agent.life_satisfaction - (0.2 if family else 0.1))
            agent.memory.store_memory(
                f"{gone.name} died. I miss them every day", importance=0.95, emotion="grieving", memory_type="relationship"
            )
            community.happened(self, agent, "loss", f"the death of {gone.name}")

    def _change_people(self) -> List[Dict[str, Any]]:
        hungry = self._hungry()
        for agent in self._living().values():
            if agent.name in hungry:
                community.happened(self, agent, "hunger", "the hungry days")
            if agent.health < 0.35:
                community.happened(self, agent, "illness", "being so ill")
        life = self.daily_life
        chosen = {name: plan.becomes for name, plan in life.plans.items() if plan.becomes}
        changes = self.character_system.live_on(
            self.agents, self.world.current_day, chosen, can_ask=bool(life.model and not life.plan_problem)
        )
        for change in changes:
            self._announce(
                [change["agent"]], "character", f"{change['agent']} has become {change['became']} since {change['because']}"
            )
        return changes

    def _update_population_stats(self) -> None:
        """Update world population statistics."""
        if self.agents:
            avg_age = sum(agent.age for agent in self.agents) / len(self.agents)
        else:
            avg_age = 0
        
        self.world.update_population_stats(
            total_agents=len(self.agents),
            births=self.stats["agent_births"],
            deaths=self.stats["agent_deaths"],
            average_age=avg_age
        )

    def run_day(self, verbose: bool = True) -> Dict[str, Any]:
        """
        Run a single day of simulation.
        
        Returns:
            Dict containing summary of the day's events
        """
        day_summary = {"day": self.world.current_day}
        
        try:
            if verbose:
                season_info = f"{self.world.season}, {self.world.weather}"
                world_info = f"Day {self.world.current_day} of Year {self.world.year}, {season_info}. The weather is {self.world.weather}."
                
                # Add resource status
                resource_statuses = []
                for resource, level in self.world.resources.items():
                    if level > 1.2:
                        status = "abundant"
                    elif level > 0.8:
                        status = "adequate"
                    elif level > 0.4:
                        status = "scarce"
                    else:
                        status = "critically low"
                    resource_statuses.append(f"{resource} is {status}")
                resource_status = ", ".join(resource_statuses)
                
                # Add recent events context
                recent_events = self.world.get_recent_events(3)
                events_context = ""
                if recent_events:
                    # Handle WorldEvent objects properly
                    first_event = recent_events[0]
                    if hasattr(first_event, 'description'):
                        events_context = f" Recent events include: {first_event.description}"
                    else:
                        events_context = f" Recent events include: {str(first_event)}"
                
                world_description = f"   {world_info} Resources: {resource_status}.{events_context}"
                print(f"\n🌅 Day {self.world.current_day} begins ({season_info})")
                print(world_description)

            # Step 1: Generate world events
            try:
                world_events = self.event_system.generate_daily_events(self.world, self.agents)
                for event in world_events:
                    # Add event using the correct WorldState method
                    event_participants = event.get('participants', [])
                    self.world.add_agent_event(
                        event_participants, 
                        event.get('event_type', 'general'),
                        event.get('description', 'Unknown event'),
                        event.get('location', 'village_center'),
                        event.get('importance', 0.5)
                    )
                    if verbose:
                        print(f"   🌍 World Event: {event.get('description', 'Unknown event')}")
                day_summary["world_events"] = world_events
            except Exception as e:
                self._report_error("world events generation", e)
                world_events = []
                day_summary["world_events"] = []

            # Step 2: Process agent actions and interactions
            try:
                for agent in self.agents:
                    self.resource_system.initialize_agent_resources(agent)
                    agent.memory.today = self.world.current_day
                for name in self.wild_animals.dawn(self):
                    self._lose_to_wounds(name)
                for name in self.hardships.dawn(self):
                    self._lose_to_illness(name)
                self.daily_life.wild, self.daily_life.hardships = self.wild_animals, self.hardships
                self.daily_life.all_circumstances = community.morning(self)
                interactions = self.daily_life.live_day(self.world, self.agents)
                for discovery in self.daily_life.discoveries:
                    self._announce([discovery["by"]], "discovery", discovery["news"], 1.0)
                    self._leave_mark(discovery["by"], "discovery", "finding out something nobody knew")
                    if verbose:
                        print(f"   💡 Discovery: {discovery['news']}")
                self.environmental_system.shelter_of = {
                    village.id: (village.civilisation.housing, village.civilisation.warmth)
                    for village in self.settlements.villages
                }
                self._process_debates(interactions)
                day_summary["interactions"] = interactions
            except Exception as e:
                self._report_error("daily life", e)
                interactions = []
                day_summary["interactions"] = []

            # Step 3: Process Phase 3 systems (Cultural, Resource, Environmental)
            # 3a: Process cultural evolution and knowledge transfer
            try:
                cultural_events = self.cultural_system.process_cultural_evolution(
                    self.agents, self.world.current_day, self.world)
                day_summary["cultural_events"] = cultural_events
            except Exception as e:
                self._report_error("cultural system", e)
                cultural_events = []
                day_summary["cultural_events"] = []

            # 3b: Process resource management and trading
            try:
                resource_events = self.resource_system.process_daily_resources(
                    self.agents, self.world.resources, self.world.current_day)
                day_summary["resource_events"] = resource_events
            except Exception as e:
                self._report_error("resource system", e)
                resource_events = []
                day_summary["resource_events"] = []

            # 3c: Process environmental effects and agent adaptation
            try:
                environmental_events = self.environmental_system.process_environmental_effects(
                    self.agents, self.world, self.world.current_day)
                day_summary["environmental_events"] = environmental_events
            except Exception as e:
                self._report_error("environmental system", e)
                environmental_events = []
                day_summary["environmental_events"] = []

            # Step 4: Process Phase 4: Advanced Behaviors systems
            # 4a: Process skill development and practice
            try:
                skill_events = self.skill_system.learn_from_work(
                    self.agents, self.daily_life.activities, WORK)
                for event in skill_events:
                    self._tell_all([event["agent"]], "mastery", f"{event['agent']} has mastered {event['skill']}")
                    self._leave_mark(event["agent"], "mastery", f"mastering {event['skill']}")
                day_summary["skill_events"] = skill_events
            except Exception as e:
                self._report_error("skill system", e)
                skill_events = []
                day_summary["skill_events"] = []

            # 4b: Process specialization activities and advancement
            try:
                specialization_events = self.specialization_system.find_callings(
                    self.agents, self.skill_system.practice)
                for event in specialization_events:
                    if event["first"]:
                        self._tell_all([event["agent"]], "calling", f"People now see {event['agent']} as {event['calling']}")
                        self._leave_mark(event["agent"], "calling", f"becoming {event['calling']}")
                day_summary["specialization_events"] = specialization_events
            except Exception as e:
                self._report_error("specialization system", e)
                specialization_events = []
                day_summary["specialization_events"] = []

            # 4c: Process conflicts and resolution attempts
            try:
                conflict_events = self.conflict_system.process_daily_conflicts(
                    self.agents, self.world.current_day, self.daily_life.conversations, self._hungry())
                self._feel_quarrels(conflict_events)
                day_summary["conflict_events"] = conflict_events
            except Exception as e:
                self._report_error("conflict system", e)
                conflict_events = []
                day_summary["conflict_events"] = []

            # 4d: Process cultural artifact creation and preservation
            try:
                artifact_events = self.cultural_artifact_system.process_daily_artifacts(
                    self.agents, self.world.current_day, self.daily_life.activities, self.world.events,
                    {village.id: [found["id"] for found in village.civilisation.known]
                     for village in self.settlements.villages},
                    {village.id: [entry.subject for entry in self.memorable_days.days if entry.village == village.id]
                     for village in self.settlements.villages})
                for event in artifact_events:
                    self._announce([event["agent"]] if event["agent"] else [], "culture", event["news"])
                    if event["agent"]:
                        self._leave_mark(event["agent"], "making", "making something that will last")
                day_summary["artifact_events"] = artifact_events
            except Exception as e:
                self._report_error("artifact system", e)
                artifact_events = []
                day_summary["artifact_events"] = []

            # Step 5: Process Phase 5: Group Dynamics systems
            try:
                group_events = self.group_dynamics_system.process_daily_group_activities(
                    self.agents, self.world.current_day)
                day_summary["group_events"] = group_events
            except Exception as e:
                self._report_error("group dynamics", e)
                group_events = []
                day_summary["group_events"] = []

            # Step 6: Process Phase 6: Technology and Innovation systems
            try:
                technology_events = self.technology_system.process_daily_technology_activities(
                    self.agents, self.group_dynamics_system.groups, self.world.current_day)
                day_summary["technology_events"] = technology_events
            except Exception as e:
                self._report_error("technology system", e)
                technology_events = []
                day_summary["technology_events"] = []

            # Step 7: Process Phase 7: Population Dynamics systems
            # 7a: Process aging, death, and mortality
            try:
                aging_events = self.mortality_system.process_daily_aging(
                    self.agents, self.world.current_day)
                for event in aging_events:
                    if event["type"] == "death":
                        self._mourn(event)
                self._grow_up()
                day_summary["aging_events"] = aging_events
            except Exception as e:
                self._report_error("mortality system", e)
                aging_events = []
                day_summary["aging_events"] = []

            # 7b: Process genetic diseases and health effects
            try:
                disease_events = self.genetic_disease_system.process_daily_disease_effects(
                    self.agents, self.world.current_day)
                day_summary["disease_events"] = disease_events
            except Exception as e:
                self._report_error("disease system", e)
                disease_events = []
                day_summary["disease_events"] = []

            # 7c: Process population pressure and migration
            try:
                population_events = self.population_pressure_system.process_daily_population_pressure(
                    self.agents, self.world.resources, self.world.current_day)
                day_summary["population_events"] = population_events
            except Exception as e:
                self._report_error("population pressure", e)
                population_events = []
                day_summary["population_events"] = []
            
            # 7c2: Process enhanced population dynamics (resource scarcity, carrying capacity, natural regulation)
            try:
                alive_agents = [a for a in self.agents if getattr(a, 'is_alive', True)]
                
                # Every village has land of its own
                self.population_dynamics_system.carrying_capacity = 50 * len(self.settlements.lived_in)

                # Calculate population and resource pressures
                population_metrics = self.population_dynamics_system.calculate_population_metrics(alive_agents)
                resource_pressure = self.population_dynamics_system.calculate_resource_pressure(alive_agents)
                
                # Apply population pressure effects
                pressure_events = self.population_dynamics_system.apply_population_pressure_effects(
                    alive_agents, resource_pressure, population_metrics.population_pressure)
                
                # Check carrying capacity
                capacity_exceeded, capacity_events = self.population_dynamics_system.check_carrying_capacity_exceeded(alive_agents)
                
                # Apply natural population regulation (mortality, disease, etc.)
                regulation_events = self.population_dynamics_system.natural_population_regulation(
                    alive_agents, self.world.current_day)
                
                # Update agent fertility based on age
                for agent in alive_agents:
                    if hasattr(agent, 'update_fertility_with_age'):
                        agent.update_fertility_with_age()
                
                # Collect all population dynamics events
                all_pop_events = pressure_events + capacity_events + regulation_events
                day_summary["enhanced_population_events"] = all_pop_events
                day_summary["population_metrics"] = {
                    "total_population": population_metrics.total_population,
                    "population_pressure": population_metrics.population_pressure,
                    "resource_pressure": resource_pressure,
                    "carrying_capacity": self.population_dynamics_system.carrying_capacity,
                    "avg_age": population_metrics.avg_age,
                    "gender_ratio": population_metrics.gender_ratio
                }
                
            except Exception as e:
                self._report_error("enhanced population dynamics", e)
                day_summary["enhanced_population_events"] = []
                day_summary["population_metrics"] = {}

            # 7d: Process generational cultural transmission
            try:
                cultural_transmission_events = self.generational_culture_system.process_daily_cultural_transmission(
                    self.agents, self.world.current_day)
                day_summary["cultural_transmission_events"] = cultural_transmission_events
            except Exception as e:
                self._report_error("cultural transmission", e)
                cultural_transmission_events = []
                day_summary["cultural_transmission_events"] = []

            # Step 8: Process Phase 8: Emergent Phenomena systems
            # 8b: Process economic emergence (markets, currency, trade networks)
            try:
                economic_events = self.economic_emergence_system.process_daily_economic_emergence(
                    self.agents, self.group_dynamics_system.groups, self.world, self.world.current_day)
                day_summary["economic_events"] = economic_events
            except Exception as e:
                self._report_error("economic system", e)
                economic_events = []
                day_summary["economic_events"] = []

            # 8c: Process cultural movements (ideologies, belief systems, social movements)
            try:
                movement_events = self.cultural_movements_system.process_daily_cultural_movements(
                    self.agents, self.group_dynamics_system.groups, self._normalize_events(world_events), self.world.current_day)
                day_summary["movement_events"] = movement_events
            except Exception as e:
                self._report_error("cultural movements", e)
                movement_events = []
                day_summary["movement_events"] = []

            # 8e: Process crisis response (collective adaptation to challenges)
            try:
                crisis_events = self.crisis_response_system.process_daily_crisis_response(
                    self.agents, {},
                    self.group_dynamics_system.groups, self._normalize_events(world_events), self.world, self.world.current_day)
                day_summary["crisis_events"] = crisis_events
            except Exception as e:
                self._report_error("crisis response", e)
                crisis_events = []
                day_summary["crisis_events"] = []

            # Step 10: Process Phase 10: Deep Human Emotions & Life Purpose systems
            # 10a: Process romantic development and love
            try:
                romance_events = self.love_romance_system.process_daily_romantic_development(
                    self.agents, self.world.current_day, self.conflict_system.active_conflicts.values(), self._courting())
                day_summary["romance_events"] = romance_events
                for event in romance_events:
                    if event["type"] in ("engagement", "marriage_ceremony"):
                        news = "want to marry" if event["type"] == "engagement" else "got married"
                        self._announce(event["couple"], event["type"], f"{' and '.join(event['couple'])} {news}")
                    if event["type"] == "marriage_ceremony":
                        for name, partner in (event["couple"], event["couple"][::-1]):
                            self._leave_mark(name, "love", f"the wedding with {partner}")
                        community.move_together(self, event["couple"])
            except Exception as e:
                self._report_error("romance system", e)
                romance_events = []
                day_summary["romance_events"] = []

            # 10c: Process deep family bonds and traditions
            try:
                family_events = self.family_bonds_system.process_daily_family_bonds(
                    self.agents, self.world.current_day)
                day_summary["family_events"] = family_events
            except Exception as e:
                self._report_error("family bonds system", e)
                family_events = []
                day_summary["family_events"] = []

            # 10d: Process emotional complexity and empathy
            try:
                emotional_events = self.emotional_complexity_system.process_daily_emotional_complexity(
                    self.agents, self.world.current_day)
                day_summary["emotional_events"] = emotional_events
            except Exception as e:
                self._report_error("emotional complexity system", e)
                emotional_events = []
                day_summary["emotional_events"] = []

            # Step 10a: Process reproduction attempts (with genetic and health considerations)
            try:
                new_conceptions = self._process_reproduction_attempts(verbose)
                day_summary["new_conceptions"] = new_conceptions
            except Exception as e:
                self._report_error("reproduction", e)
                new_conceptions = []
                day_summary["new_conceptions"] = []

            # Step 10b: Process births from pregnancies that are due
            try:
                new_births = self._process_births(verbose)
                day_summary["new_births"] = new_births
            except Exception as e:
                self._report_error("births", e)
                new_births = []
                day_summary["new_births"] = []

            # Step 10c: Travellers may settle in a small village
            try:
                day_summary["newcomers"] = [newcomer.name for newcomer in self._welcome_newcomers(verbose)]
            except Exception as e:
                self._report_error("newcomers", e)
                day_summary["newcomers"] = []

            # Step 10d: Wishes, new villages, institutions, neighbours, purposes and memorable days
            try:
                day_summary.update(community.evening(self))
            except Exception as e:
                self._report_error("community", e)

            # Step 10e: What people went through changes who they are
            try:
                day_summary["character_events"] = self._change_people()
            except Exception as e:
                self._report_error("character", e)
                day_summary["character_events"] = []

            # Step 11: Check for emergent phenomena (factions, beliefs, etc.)
            try:
                emergent_events = self._check_emergent_phenomena()
                day_summary.update(emergent_events)
            except Exception as e:
                self._report_error("emergent phenomena", e)

            # Step 12: See how far the village has come
            try:
                begun = self.phases.look_back(self.world, self.agents, self.civilisation)
                day_summary["phases"] = [phase.title for phase in begun]
                for phase in begun:
                    self._announce([], "phase", phase.news, 0.9)
                    if verbose:
                        print(f"   🌟 {phase.title}: {phase.news}")
            except Exception as e:
                self._report_error("phases", e)

            # Step 13: Advance world state and agent aging
            try:
                self.world.advance_day()
                self._update_population_stats()
            except Exception as e:
                self._report_error("world advancement", e)

            # Step 14: Update statistics
            try:
                self.stats["days_simulated"] += 1
                self.stats["total_interactions"] += len(interactions)
                self.stats["total_events"] += len(world_events)
                self.stats["cultural_activities"] = len(cultural_events)
                
                # Step 12: Daily summary output
                if verbose:
                    total_activities = (len(interactions) + len(world_events) + len(cultural_events) + 
                                      len(resource_events) + len(environmental_events) + len(skill_events) +
                                      len(specialization_events) + len(conflict_events) + len(artifact_events) +
                                      len(group_events) + len(technology_events) + len(aging_events) +
                                      len(disease_events) + len(population_events) + len(cultural_transmission_events) +
                                      len(economic_events) + len(movement_events) +
                                      len(crisis_events) +
                                      len(romance_events) + len(family_events) + len(emotional_events))
                    
                    print(f"   📊 {total_activities} total activities: {len(interactions)} interactions, {len(world_events)} events, {len(cultural_events)} cultural, {len(resource_events)} resource, {len(environmental_events)} environmental, {len(skill_events)} skill, {len(specialization_events)} specialization, {len(conflict_events)} conflict, {len(artifact_events)} artifact, {len(group_events)} group, {len(technology_events)} technology, {len(aging_events)} aging, {len(disease_events)} disease, {len(population_events)} population, {len(cultural_transmission_events)} cultural transmission, {len(economic_events)} economic, {len(movement_events)} movement, {len(crisis_events)} crisis, {len(romance_events)} romance, {len(family_events)} family, {len(emotional_events)} emotional")
            except Exception as e:
                self._report_error("statistics", e)

            return day_summary

        except Exception as e:
            self._report_error("run_day", e)
            traceback.print_exc()
            return day_summary

    def _process_debates(self, interactions: List[Dict[str, Any]]) -> None:
        """A tense talk sometimes grows into a conflict that the others notice."""
        for talk in interactions:
            if talk["type"] != "debate" or random.random() > 0.1:
                continue
            first, second = talk["participants"]
            event_desc = f"{first} and {second} had a heated debate that drew attention"
            self.world.add_agent_event(
                agent_names=[first, second],
                event_type="conflict",
                description=event_desc,
                location=talk["location"],
                importance=0.6
            )
            for agent in self.agents:
                if agent.is_alive and agent.name not in talk["participants"]:
                    agent.observe_event(event_desc, importance=0.4, emotion_trigger="concerned")

    def _process_world_events(self) -> List[Dict[str, Any]]:
        """Process advanced world events and their effects on agents."""
        # Generate new events using the advanced event system
        new_events = self.event_system.generate_daily_events(self.world, self.agents)
        
        # Process existing world events from the world state
        recent_events = self.world.get_recent_events(days=1)
        processed_events = []
        
        # Handle new advanced events
        for event_data in new_events:
            # Add to world state for tracking
            world_event = self.world.add_agent_event(
                agent_names=event_data.get("participants", []),
                event_type=event_data["type"],
                description=event_data["description"],
                location=event_data["location"],
                importance=event_data["importance"]
            )
            
            # Notify affected agents
            for agent in self.agents:
                if (agent.is_alive and 
                    (not event_data["participants"] or agent.name in event_data["participants"] or
                     agent.location == event_data["location"])):
                    
                    # Determine emotional response based on event type
                    emotion_map = {
                        "natural": "concerned",
                        "social": "interested", 
                        "discovery": "excited",
                        "crisis": "worried",
                        "cultural": "curious",
                        "political": "alert",
                        "follow_up": "reflective"
                    }
                    
                    emotion = emotion_map.get(event_data["type"], "neutral")
                    agent.observe_event(event_data["description"], event_data["importance"], emotion)
            
            processed_events.append({
                "event": event_data["description"],
                "type": event_data["type"],
                "location": event_data["location"],
                "affected_agents": event_data["participants"],
                "importance": event_data["importance"],
                "source": "advanced_system"
            })
        
        # Handle traditional world events
        for event in recent_events:
            if event.day == self.world.current_day:
                # This is today's event, process it
                affected_agents = []
                
                # Find agents in the event location
                for agent in self.agents:
                    if agent.location == event.location:
                        affected_agents.append(agent)
                        
                        # Agent observes the event
                        emotion_map = {
                            "resource_discovery": "excited",
                            "natural_phenomenon": "curious",
                            "mysterious_occurrence": "intrigued"
                        }
                        
                        emotion = emotion_map.get(event.event_type, "neutral")
                        agent.observe_event(event.description, event.importance, emotion)
                
                processed_events.append({
                    "event": event.description,
                    "type": event.event_type,
                    "location": event.location,
                    "affected_agents": [a.name for a in affected_agents],
                    "importance": event.importance,
                    "source": "world_state"
                })
        
        return processed_events

    def _check_emergent_phenomena(self) -> Dict[str, List]:
        """Check for emergent phenomena like faction formation, new beliefs, etc."""
        new_factions = []
        new_beliefs = []
        new_customs = []
        
        # Check for potential faction formation
        # (Simplified logic - could be much more sophisticated)
        if len(self.agents) >= 3 and random.random() < 0.05:  # 5% chance per day
            # Look for agents with shared goals or strong relationships
            potential_leaders = [a for a in self.agents if "ambitious" in a.traits]
            
            if potential_leaders:
                leader = random.choice(potential_leaders)
                followers = []
                
                for agent in self.agents:
                    if (agent != leader and 
                        leader.relationships.get(agent.name) in ["friend", "family"] and
                        len(followers) < 3):
                        followers.append(agent.name)
                
                if len(followers) >= 2:
                    faction_name = f"{leader.name}'s Circle"
                    ideology = random.choice([
                        "Knowledge seekers",
                        "Community builders", 
                        "Tradition keepers",
                        "Innovation advocates"
                    ])
                    
                    self.world.add_faction(
                        name=faction_name,
                        leader=leader.name,
                        members=followers,
                        ideology=ideology,
                        location=leader.location
                    )
                    
                    new_factions.append({
                        "name": faction_name,
                        "leader": leader.name,
                        "members": followers,
                        "ideology": ideology
                    })
        
        # Check for new belief formation
        # (Triggered by significant events or agent discoveries)
        important_events = self.world.get_important_events(threshold=0.7)
        recent_important = [e for e in important_events if e.day >= self.world.current_day - 7]
        
        if recent_important and random.random() < 0.1:  # 10% chance if important event
            event = recent_important[-1]
            
            # Some agents might develop beliefs around this event
            believers = []
            for agent in self.agents:
                if (agent.location == event.location and 
                    "curious" in agent.traits and
                    random.random() < 0.3):
                    believers.append(agent.name)
            
            if len(believers) >= 2:
                belief_name = f"The {event.event_type.replace('_', ' ').title()} Phenomenon"
                description = f"A belief system that formed around {event.description}"
                
                self.world.add_belief(
                    belief_name=belief_name,
                    description=description,
                    believers=believers
                )
                
                new_beliefs.append({
                    "name": belief_name,
                    "believers": believers,
                    "origin_event": event.description
                })
        
        return {
            "new_factions": new_factions,
            "new_beliefs": new_beliefs,
            "new_customs": new_customs
        }

    def _process_reproduction_attempts(self, verbose: bool = False) -> List[Dict[str, Any]]:
        """Married couples may conceive, with genetic considerations."""
        new_conceptions = []
        
        for agent1, agent2 in self.love_romance_system.married_couples(self.agents):
            compatible, _, _ = self.genetic_disease_system.check_reproduction_compatibility(agent1, agent2)
            if not compatible and random.random() < 0.5:
                continue  # Reduced chance if genetic issues
            if random.random() > self.households.readiness(agent1, agent2, self):
                continue  # At least one of them does not want a child now
            
            pregnancy_data = self.family_manager.attempt_reproduction(
                agent1, agent2, self.world.current_day, self)
            if not pregnancy_data:
                continue
            
            new_conceptions.append({
                "mother": pregnancy_data["mother"],
                "father": pregnancy_data["father"],
                "conception_day": pregnancy_data["conception_day"],
                "due_date": pregnancy_data["due_date"],
                "location": agent1.location,
                "expected_babies": pregnancy_data["baby_count"]
            })
            self._announce([pregnancy_data["mother"], pregnancy_data["father"]], "pregnancy",
                           f"{pregnancy_data['mother']} and {pregnancy_data['father']} are expecting a child")
            
            if verbose:
                print(f"   🤰 Conception: {pregnancy_data['mother']} is pregnant with {pregnancy_data['father']}'s child")
                print(f"      Due date: Day {pregnancy_data['due_date']} (in {pregnancy_data['gestation_days']} days)")
        
        return new_conceptions

    def _welcome_newcomers(self, verbose: bool = False) -> List[BaseAgent]:
        """Add whoever arrives today to the village they come to."""
        newcomers = []
        for village in self.settlements.lived_in:
            people = self.settlements.residents(self.agents, village.id)
            alone = self.love_romance_system.alone(people, self.world.current_day)
            config = traveller(self.world, people, self.agents, alone)
            if config is None:
                continue
            newcomer = BaseAgent(config, self.world.current_day)
            newcomer.village = village.id
            self.resource_system.initialize_agent_resources(newcomer)
            self.agents.append(newcomer)
            newcomers.append(newcomer)
            self._announce([newcomer.name], "arrival", f"{newcomer.name} came over the mountains and wants to stay")
            if verbose:
                print(f"   🎒 Arrival: {newcomer.name}, {newcomer.age}, settles in {village.name}")
        return newcomers

    def _process_births(self, verbose: bool = False) -> List[Dict[str, Any]]:
        """Check for pregnancies that are due and deliver babies."""
        births = self.family_manager.check_pregnancies(self.world.current_day, self)
        
        for birth in births:
            # Update statistics
            self.stats["agent_births"] += 1
            for child, mother in ((a, b) for a in self.agents for b in self.agents
                                  if a.name == birth["child_name"] and b.name == birth["parents"][0]):
                child.village, child.guest_of = mother.village, mother.guest_of
            self._announce([birth["child_name"], *birth["parents"]], "birth",
                           f"{birth['child_name']} was born to {' and '.join(birth['parents'])}", 0.9)
            for parent in birth["parents"]:
                self._leave_mark(parent, "birth", f"the birth of {birth['child_name']}")
            
            if verbose:
                if birth["is_multiple"]:
                    print(f"   👶👶 Multiple birth: {birth['child_name']} (baby {birth['baby_number']} of {birth['total_babies']}) born to {birth['parents'][0]} and {birth['parents'][1]}")
                else:
                    print(f"   👶 Birth: {birth['child_name']} born to {birth['parents'][0]} and {birth['parents'][1]} after {birth['pregnancy_duration']} days")
        
        return births

    def _normalize_events(self, events: List[Any]) -> List[Dict[str, Any]]:
        """Normalize events to ensure they're all dictionaries, not strings or other types."""
        normalized = []
        for event in events:
            if isinstance(event, dict):
                normalized.append(event)
            elif isinstance(event, str):
                # Convert string to a basic dictionary format
                normalized.append({
                    "type": "string_event",
                    "description": event,
                    "participants": [],
                    "location": "unknown",
                    "importance": 0.5
                })
            elif hasattr(event, '__dict__'):
                # Convert object to dictionary
                event_dict = {
                    "type": getattr(event, 'event_type', 'unknown'),
                    "description": getattr(event, 'description', str(event)),
                    "participants": getattr(event, 'participants', []),
                    "location": getattr(event, 'location', 'unknown'),
                    "importance": getattr(event, 'importance', 0.5)
                }
                normalized.append(event_dict)
            else:
                # Fallback for any other type
                normalized.append({
                    "type": "unknown_event",
                    "description": str(event),
                    "participants": [],
                    "location": "unknown",
                    "importance": 0.5
                })
        return normalized

    def run_simulation(self, days: int, verbose: bool = True, 
                      save_interval: int = 10) -> List[Dict[str, Any]]:
        """
        Run the simulation for a specified number of days.
        """
        daily_summaries = []
        
        print(f"🌍 Starting SimuLife simulation for {days} days...")
        print(f"   Population: {len(self.agents)} agents")
        print(f"   Starting location: {self.world.season} season, Day {self.world.current_day}")
        
        try:
            for day in range(days):
                # Run one day
                summary = self.run_day(verbose=verbose)
                daily_summaries.append(summary)
                
                # Auto-save periodically
                if day % save_interval == 0:
                    self.save_simulation(f"auto_save_day_{self.world.current_day}")
                
                # Optional delay between days
                if self.tick_delay > 0:
                    time.sleep(self.tick_delay)
                
                # Check for early termination conditions
                alive_agents = [a for a in self.agents if a.is_alive]
                if len(alive_agents) == 0:
                    print("🚫 Simulation ended: No agents remaining")
                    break
        
        except KeyboardInterrupt:
            print("\n⏸️  Simulation paused by user")
        
        # Final save
        self.save_simulation(f"final_save_day_{self.world.current_day}")
        
        # Print final statistics
        self._print_final_stats()
        
        return daily_summaries

    def _print_final_stats(self) -> None:
        """Print final simulation statistics."""
        print(f"\n📊 Simulation Statistics:")
        print(f"   Days simulated: {self.stats['days_simulated']}")
        print(f"   Total interactions: {self.stats['total_interactions']}")
        print(f"   Total events: {self.stats['total_events']}")
        print(f"   Final population: {len([a for a in self.agents if a.is_alive])}")
        print(f"   Active factions: {len(self.world.factions)}")
        print(f"   Belief systems: {len(self.world.beliefs)}")
        print(f"   World events: {len(self.world.events)}")

    def get_agent_summary(self, agent_name: str) -> Optional[Dict[str, Any]]:
        """Get detailed summary of a specific agent."""
        agent = next((a for a in self.agents if a.name == agent_name), None)
        if not agent:
            return None
        
        memory_stats = agent.memory.get_memory_stats()
        
        return {
            "basic_info": {
                "name": agent.name,
                "age": agent.age,
                "traits": agent.traits,
                "current_goal": agent.current_goal,
                "emotion": f"{agent.emotion} ({agent.emotion_intensity:.1f})"
            },
            "status": {
                "health": agent.health,
                "energy": agent.energy,
                "location": agent.location,
                "life_satisfaction": agent.life_satisfaction
            },
            "social": {
                "relationships": agent.relationships,
                "family": agent.family,
                "faction": agent.faction,
                "reputation": agent.reputation
            },
            "memory": memory_stats,
            "recent_actions": agent.action_history[-5:] if agent.action_history else []
        }

    def describe_save(self) -> Dict[str, Any]:
        """What someone wants to know about a save before opening it."""
        return {
            "day": self.world.current_day,
            "season": self.world.season,
            "population": sum(agent.is_alive for agent in self.agents),
            "age": self.civilisation.age,
        }

    def state_to_save(self) -> Dict[str, Any]:
        """The whole world, but not where this run keeps its files or how fast it goes."""
        return {name: value for name, value in vars(self).items() if name not in RUN_SETTINGS}

    def restore_state(self, state: Dict[str, Any]) -> None:
        # Systems that did not exist when the world was saved start anew.
        for name, system in NEWER_SYSTEMS.items():
            if name not in state:
                setattr(self, name, system())
        for name, saved in state.items():
            if isinstance(saved, savegame.Outdated):
                continue
            current = vars(self).get(name)
            # A newer version may have given a system something the save does not know about.
            if type(saved) is type(current) and hasattr(saved, "__dict__"):
                vars(saved).update({key: value for key, value in vars(current).items() if key not in vars(saved)})
            setattr(self, name, saved)
        if state.get("days_per_year") != DAYS_PER_YEAR:
            self._change_pace(state.get("days_per_year", 365))
        if "settlements" not in state:
            self.settlements = Settlements(self.civilisation)
        self.daily_life.settlements, self.daily_life.neighbours = self.settlements, self.neighbours
        self.daily_life.wild, self.daily_life.hardships = self.wild_animals, self.hardships

    def _change_pace(self, before: int) -> None:
        """A world saved when people aged at another pace. Everyone stays as old as they are."""
        day, pace = self.world.current_day, DAYS_PER_YEAR / before
        for agent in self.agents:
            if agent.is_alive:
                agent.birth_day = day - int((day - agent.birth_day) * pace)
        births = self.family_manager.last_births
        births.update({name: day - round((day - born) * pace) for name, born in births.items()})
        for one in self.family_manager.pregnancy_manager.active_pregnancies.values():
            one["conception_day"] = day - round((day - one["conception_day"]) * pace)
            one["due_date"] = one["conception_day"] + NINE_MONTHS
            one["gestation_days"] = NINE_MONTHS
        usual = LoveRomanceSystem()
        self.love_romance_system.days_until_engagement = usual.days_until_engagement
        self.love_romance_system.mourning_days = usual.mourning_days
        self.days_per_year = DAYS_PER_YEAR

    def save_simulation(self, save_name: str) -> None:
        """Save the complete world: every person, memory and system."""
        savegame.write(self.save_dir, save_name, savegame.capture(self), self.describe_save())
        print(f"💾 Simulation saved to {os.path.join(self.save_dir, save_name)}")

    def load_simulation(self, save_name: str) -> bool:
        """Continue a saved world exactly where it was. If that fails, this world stays as it is."""
        try:
            savegame.restore(self, savegame.read(self.save_dir, save_name))
        except savegame.SaveError as e:
            print(f"❌ {e}")
            return False
        print(f"📂 Simulation loaded from {os.path.join(self.save_dir, save_name)}")
        return True
