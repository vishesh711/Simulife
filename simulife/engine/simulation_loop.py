"""
Simulation Loop for SimuLife
Main engine that runs the world in ticks and coordinates agent actions.
"""

import json
import random
import time
import traceback
import os
from typing import Dict, List, Any, Optional, Tuple
from ..agents.base_agent import BaseAgent
from ..agents.reproduction import FamilyManager
from .world_state import WorldState, WorldEvent
from . import savegame
from .civilisation import Civilisation
from .character import CharacterSystem
from .daily_life import CLOSE, FAMILY, WORK, Circumstances, DailyLife, average, relationship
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
from .mortality_system import MortalitySystem
from .genetic_disease_system import GeneticDiseaseSystem
from .population_pressure_system import PopulationPressureSystem
from .population_dynamics import PopulationDynamicsSystem
from .generational_culture_system import GenerationalCultureSystem
# Phase 8: Emergent Phenomena Systems
from .social_institutions_system import SocialInstitutionsSystem
from .economic_emergence_system import EconomicEmergenceSystem
from .cultural_movements_system import CulturalMovementsSystem
from .civilizational_milestones_system import CivilizationalMilestonesSystem
from .crisis_response_system import CrisisResponseSystem
from .inter_group_diplomacy_system import InterGroupDiplomacySystem
# Phase 9: Advanced AI & Meta-Cognition Systems
from .self_awareness_system import SelfAwarenessSystem
from .meta_cognition_system import MetaCognitionSystem
from .consciousness_metrics_system import ConsciousnessMetricsSystem
# Phase 10: Love & Romance System
from .love_romance_system import LoveRomanceSystem
# Phase 10: Deep Human Emotions & Life Purpose Systems
from .life_purpose_system import LifePurposeSystem
from .family_bonds_system import DeepFamilyBondsSystem
from .emotional_complexity_system import EmotionalComplexitySystem
# Phase Detection System
from .phase_detector import PhaseDetector

RUN_SETTINGS = {"save_dir", "agent_config_paths", "tick_delay", "load_errors"}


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
        self.daily_life = DailyLife(self.civilisation)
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
        self.social_institutions_system = SocialInstitutionsSystem()
        self.economic_emergence_system = EconomicEmergenceSystem()
        self.cultural_movements_system = CulturalMovementsSystem()
        self.civilizational_milestones_system = CivilizationalMilestonesSystem()
        self.crisis_response_system = CrisisResponseSystem()
        self.inter_group_diplomacy_system = InterGroupDiplomacySystem()
        
        # Initialize Phase 9: Advanced AI & Meta-Cognition systems
        self.self_awareness_system = SelfAwarenessSystem()
        self.meta_cognition_system = MetaCognitionSystem()
        self.consciousness_metrics_system = ConsciousnessMetricsSystem()
        
        # Initialize Phase 10: Deep Human Emotions & Life Purpose systems
        self.love_romance_system = LoveRomanceSystem()
        self.life_purpose_system = LifePurposeSystem()
        self.family_bonds_system = DeepFamilyBondsSystem()
        self.emotional_complexity_system = EmotionalComplexitySystem()
        
        # Initialize Phase Detection System
        self.phase_detector = PhaseDetector()
        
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

    def _announce(self, names: List[str], event_type: str, news: str, importance: float = 0.8) -> None:
        """Tell the village, so that people talk about it."""
        self.world.add_agent_event(names, event_type, news, "village_center", importance)

    def _tell_all(self, names: List[str], event_type: str, news: str) -> None:
        self._announce(names, event_type, news, 0.7)

    def _leave_mark(self, name: str, kind: str, what: str) -> None:
        agent = self._living().get(name)
        if agent:
            self.character_system.happened(agent, kind, what)

    def _living(self) -> Dict[str, BaseAgent]:
        return {agent.name: agent for agent in self.agents if agent.is_alive}

    def _hungry(self) -> bool:
        people = list(self._living().values())
        return bool(people) and min(average(people, "food"), average(people, "water")) < 0.3

    def _circumstances(self) -> Circumstances:
        """What people should know about each other before the day begins."""
        changes = {name: self.character_system.changes_of(name) for name in self._living()}
        callings = {name: self.specialization_system.title(name) for name in self._living()}
        return Circumstances(
            quarrels=list(self.conflict_system.active_conflicts.values()),
            turning_points=self.character_system.at_turning_point(self.agents, self.world.current_day),
            callings={name: calling for name, calling in callings.items() if calling},
            changes={
                name: f"{past[-1]['became']} since {past[-1]['because']}" for name, past in changes.items() if past
            },
            stories=self.cultural_artifact_system.told(),
        )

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
            if event.get("helper"):
                self._leave_mark(event["helper"], "helped", f"helping {a} and {b} make peace")

    def _mourn(self, death: Dict[str, Any]) -> None:
        """The village hears of a death, and those who were close grieve."""
        gone = next(agent for agent in self.agents if agent.name == death["agent"])
        self._announce([gone.name], "death", f"{gone.name} died at the age of {death['age']}", 1.0)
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
            self.character_system.happened(agent, "loss", f"the death of {gone.name}")

    def _change_people(self) -> List[Dict[str, Any]]:
        hungry = self._hungry()
        for agent in self._living().values():
            if hungry:
                self.character_system.happened(agent, "hunger", "the hungry days")
            if agent.health < 0.35:
                self.character_system.happened(agent, "illness", "being so ill")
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
                self.daily_life.circumstances = self._circumstances()
                interactions = self.daily_life.live_day(self.world, self.agents)
                discovery = self.daily_life.discovery
                if discovery:
                    self._announce([discovery["by"]], "discovery", discovery["news"], 1.0)
                    self._leave_mark(discovery["by"], "discovery", "finding out something nobody knew")
                    if verbose:
                        print(f"   💡 Discovery: {discovery['news']}")
                self.environmental_system.housing = self.civilisation.housing
                self.environmental_system.warmth = self.civilisation.warmth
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
                    [found["id"] for found in self.civilisation.known])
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
            # 8a: Process emergent social institutions (governments, schools, religions)
            try:
                institutional_events = self.social_institutions_system.process_daily_institutional_emergence(
                    self.agents, self.group_dynamics_system.groups, self.world, self.world.current_day)
                day_summary["institutional_events"] = institutional_events
            except Exception as e:
                self._report_error("institutional system", e)
                institutional_events = []
                day_summary["institutional_events"] = []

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

            # 8d: Process civilizational milestones (major achievements and progress)
            try:
                milestone_events = self.civilizational_milestones_system.process_daily_milestone_analysis(
                    self.agents, self.group_dynamics_system.groups, 
                    getattr(self.social_institutions_system, 'institutions', {}),
                    getattr(self.cultural_movements_system, 'movements', {}),
                    self.economic_emergence_system.get_economic_summary(),
                    self.technology_system.get_technology_summary(),
                    self.world, self.world.current_day)
                day_summary["milestone_events"] = milestone_events
            except Exception as e:
                self._report_error("milestone system", e)
                milestone_events = []
                day_summary["milestone_events"] = []

            # 8e: Process crisis response (collective adaptation to challenges)
            try:
                crisis_events = self.crisis_response_system.process_daily_crisis_response(
                    self.agents, getattr(self.social_institutions_system, 'institutions', {}),
                    self.group_dynamics_system.groups, self._normalize_events(world_events), self.world, self.world.current_day)
                day_summary["crisis_events"] = crisis_events
            except Exception as e:
                self._report_error("crisis response", e)
                crisis_events = []
                day_summary["crisis_events"] = []

            # 8f: Process inter-group diplomacy (international relations and treaties)
            try:
                diplomacy_events = self.inter_group_diplomacy_system.process_daily_diplomacy(
                    self.agents, self.group_dynamics_system.groups,
                    getattr(self.social_institutions_system, 'institutions', {}),
                    self._normalize_events(world_events), self.world.current_day)
                day_summary["diplomacy_events"] = diplomacy_events
            except Exception as e:
                self._report_error("diplomacy system", e)
                diplomacy_events = []
                day_summary["diplomacy_events"] = []

            # Step 9: Process Phase 9: Advanced AI & Meta-Cognition systems
            # 9a: Process self-awareness and identity development
            try:
                self_awareness_events = self.self_awareness_system.process_daily_self_awareness_development(
                    self.agents, self.world.current_day)
                day_summary["self_awareness_events"] = self_awareness_events
            except Exception as e:
                self._report_error("self-awareness system", e)
                self_awareness_events = []
                day_summary["self_awareness_events"] = []

            # 9b: Process meta-cognitive development (thinking about thinking)
            try:
                metacognition_events = self.meta_cognition_system.process_daily_metacognitive_development(
                    self.agents, self.world.current_day)
                day_summary["metacognition_events"] = metacognition_events
            except Exception as e:
                self._report_error("metacognition system", e)
                metacognition_events = []
                day_summary["metacognition_events"] = []

            # 9c: Process consciousness measurement and tracking
            try:
                consciousness_events = self.consciousness_metrics_system.process_daily_consciousness_measurement(
                    self.agents, self.world.current_day)
                day_summary["consciousness_events"] = consciousness_events
            except Exception as e:
                self._report_error("consciousness system", e)
                consciousness_events = []
                day_summary["consciousness_events"] = []

            # Step 10: Process Phase 10: Deep Human Emotions & Life Purpose systems
            # 10a: Process romantic development and love
            try:
                romance_events = self.love_romance_system.process_daily_romantic_development(
                    self.agents, self.world.current_day, self.conflict_system.active_conflicts.values())
                day_summary["romance_events"] = romance_events
                for event in romance_events:
                    if event["type"] in ("engagement", "marriage_ceremony"):
                        news = "want to marry" if event["type"] == "engagement" else "got married"
                        self._announce(event["couple"], event["type"], f"{' and '.join(event['couple'])} {news}")
                    if event["type"] == "marriage_ceremony":
                        for name, partner in (event["couple"], event["couple"][::-1]):
                            self._leave_mark(name, "love", f"the wedding with {partner}")
            except Exception as e:
                self._report_error("romance system", e)
                romance_events = []
                day_summary["romance_events"] = []

            # 10b: Process life purpose discovery and development
            try:
                purpose_events = self.life_purpose_system.process_daily_purpose_development(
                    self.agents, self.world.current_day)
                day_summary["purpose_events"] = purpose_events
            except Exception as e:
                self._report_error("life purpose system", e)
                purpose_events = []
                day_summary["purpose_events"] = []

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

            # Step 10d: What people went through changes who they are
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

            # Step 12: Process Phase Detection and Civilization Progression
            try:
                recent_events = []  # Collect all events from this day
                recent_events.extend(world_events)
                recent_events.extend(interactions)
                recent_events.extend(cultural_events)
                recent_events.extend(romance_events)
                recent_events.extend(milestone_events)
                
                # Check for phase transition
                phase_transition = self.phase_detector.check_transition(
                    self.world, self.agents, recent_events)
                
                if phase_transition:
                    # Execute phase transition
                    self.phase_detector.transition_to_phase(
                        phase_transition.to_phase, phase_transition)
                    
                    if verbose:
                        print(f"🌟 CIVILIZATION PHASE TRANSITION!")
                        print(f"   From: {phase_transition.from_phase}")
                        print(f"   To: {phase_transition.to_phase}")
                        print(f"   Population: {phase_transition.population_at_transition} agents")
                        print(f"   Confidence: {phase_transition.confidence:.1%}")
                        if phase_transition.trigger_milestones:
                            print(f"   Triggered by milestones: {[m.name for m in phase_transition.trigger_milestones]}")
                
                # Get current phase status for summary
                phase_status = self.phase_detector.get_current_status(self.world, self.agents)
                day_summary["phase_status"] = phase_status
                
                # Show milestone progress in verbose mode
                if verbose:
                    milestone_progress = self.phase_detector.get_milestone_progress()
                    if milestone_progress:
                        print(f"   📊 Phase Progress ({phase_status['current_phase']}):")
                        print(f"      Next Phase: {milestone_progress.get('target_phase', 'Unknown')}")
                        print(f"      Progress: {milestone_progress.get('progress_percentage', 0):.1f}%")
                        if milestone_progress.get('recent_milestones'):
                            print(f"      Recent Milestones: {', '.join(phase_status['recent_milestones'])}")
            except Exception as e:
                self._report_error("phase detection", e)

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
                                      len(institutional_events) + len(economic_events) + len(movement_events) +
                                      len(milestone_events) + len(crisis_events) + len(diplomacy_events) +
                                      len(self_awareness_events) + len(metacognition_events) + len(consciousness_events) +
                                      len(romance_events))
                    
                    total_activities = (len(interactions) + len(world_events) + len(cultural_events) + 
                                      len(resource_events) + len(environmental_events) + len(skill_events) +
                                      len(specialization_events) + len(conflict_events) + len(artifact_events) +
                                      len(group_events) + len(technology_events) + len(aging_events) +
                                      len(disease_events) + len(population_events) + len(cultural_transmission_events) +
                                      len(institutional_events) + len(economic_events) + len(movement_events) +
                                      len(milestone_events) + len(crisis_events) + len(diplomacy_events) +
                                      len(self_awareness_events) + len(metacognition_events) + len(consciousness_events) +
                                      len(romance_events) + len(purpose_events) + len(family_events) + len(emotional_events))
                    
                    print(f"   📊 {total_activities} total activities: {len(interactions)} interactions, {len(world_events)} events, {len(cultural_events)} cultural, {len(resource_events)} resource, {len(environmental_events)} environmental, {len(skill_events)} skill, {len(specialization_events)} specialization, {len(conflict_events)} conflict, {len(artifact_events)} artifact, {len(group_events)} group, {len(technology_events)} technology, {len(aging_events)} aging, {len(disease_events)} disease, {len(population_events)} population, {len(cultural_transmission_events)} cultural transmission, {len(institutional_events)} institutional, {len(economic_events)} economic, {len(movement_events)} movement, {len(milestone_events)} milestone, {len(crisis_events)} crisis, {len(diplomacy_events)} diplomacy, {len(self_awareness_events)} self-awareness, {len(metacognition_events)} metacognition, {len(consciousness_events)} consciousness, {len(romance_events)} romance, {len(purpose_events)} purpose, {len(family_events)} family, {len(emotional_events)} emotional")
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
                            "mysterious_occurrence": "intrigued",
                            "weather_change": "neutral"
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
        """Add whoever arrives today to the village."""
        config = traveller(self.world, self.agents)
        if config is None:
            return []
        newcomer = BaseAgent(config, self.world.current_day)
        self.resource_system.initialize_agent_resources(newcomer)
        self.agents.append(newcomer)
        self._announce([newcomer.name], "arrival", f"{newcomer.name} came over the mountains and wants to stay")
        if verbose:
            print(f"   🎒 Arrival: {newcomer.name}, {newcomer.age}, settles in the village")
        return [newcomer]

    def _process_births(self, verbose: bool = False) -> List[Dict[str, Any]]:
        """Check for pregnancies that are due and deliver babies."""
        births = self.family_manager.check_pregnancies(self.world.current_day, self)
        
        for birth in births:
            # Update statistics
            self.stats["agent_births"] += 1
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
        if "character_system" not in state:
            self.character_system = CharacterSystem()
        for name, saved in state.items():
            current = vars(self).get(name)
            # A newer version may have given a system something the save does not know about.
            if type(saved) is type(current) and hasattr(saved, "__dict__"):
                vars(saved).update({key: value for key, value in vars(current).items() if key not in vars(saved)})
            setattr(self, name, saved)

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
