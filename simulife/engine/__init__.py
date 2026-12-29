"""
SimuLife Engine Package
Main simulation engine components for the virtual world.
"""

from .simulation_loop import SimulationEngine
from .world_state import WorldState, WorldEvent
from .advanced_events import AdvancedEventSystem, EventType
from .cultural_system import CulturalSystem
from .resource_system import ResourceSystem
from .environmental_system import EnvironmentalSystem

# Phase 4: Advanced Behaviors Systems
from .skill_system import SkillSystem
from .specialization_system import SpecializationSystem
from .conflict_system import ConflictSystem
from .cultural_artifacts import CulturalArtifactSystem
from .character import CharacterSystem

# Phase 5: Group Dynamics Systems
from .group_dynamics import GroupDynamicsSystem, GroupType, GroupStatus, AllianceType

# Phase 6: Technology and Innovation Systems
from .technology_system import (TechnologySystem, TechnologyCategory, ResearchStatus, InnovationType, 
                               Technology, ResearchProject, Innovation, TechnologyGoalPriority, 
                               CompetitionType, ResearchFailureType, TechnologyGoal, TechnologyCompetition, 
                               ResearchFailure, TechnologyConflict)

# Phase 7: Population Dynamics Systems
from .mortality_system import MortalitySystem, DeathCause, LifeStage, DeathRecord, AgingEffect
from .genetic_disease_system import GeneticDiseaseSystem, DiseaseType, InheritancePattern, DiseaseSeverity, GeneticDisease, GeneticCarrier
from .population_pressure_system import PopulationPressureSystem, PopulationPressureLevel, MigrationCause, ResourceScarcityType, CarryingCapacity, MigrationEvent
from .generational_culture_system import GenerationalCultureSystem, CultureType, TransmissionType, CulturalEvolution, CulturalElement, GenerationData

# Phase 8: Emergent Phenomena Systems
from .economic_emergence_system import EconomicEmergenceSystem, MarketType, CurrencyType, EconomicRole, TradeGoodCategory, TradeGood, MarketPlace, TradeRoute, EconomicAgent
from .cultural_movements_system import CulturalMovementsSystem, MovementType, MovementStage, BeliefIntensity, PropagationMethod, CulturalBelief, CulturalMovement, CulturalConflict
from .crisis_response_system import CrisisResponseSystem, CrisisType, CrisisSeverity, ResponsePhase, ResponseStrategy, ResponseEffectiveness, SocietalCrisis, CrisisResponse, ResilienceCapacity

# Phase 9: Advanced AI & Meta-Cognition Systems
from .self_awareness_system import SelfAwarenessSystem, IdentityAspect, SelfReflectionType, ConsciousnessLevel, IdentityComponent, SelfReflection, IdentityCrisis, SelfModel
from .meta_cognition_system import MetaCognitionSystem, CognitiveProcess, MetaCognitiveSkill, CognitiveBias, MetaCognitiveInsight, CognitiveBiasRecognition, MetaCognitiveStrategy, ThinkingPattern, MetaCognitiveProfile
from .consciousness_metrics_system import ConsciousnessMetricsSystem, ConsciousnessAspect, ConsciousnessEvent, ConsciousnessProfile, ConsciousnessBreakthrough, ExistentialMoment, CollectiveConsciousnessEvent

# Phase 10: Deep Human Emotions & Life Purpose Systems
from .love_romance_system import LoveRomanceSystem, RelationshipStatus, CourtshipStyle, LoveLanguage, RomanticAttraction, RomanticRelationship, MarriageEvent
from .family_bonds_system import DeepFamilyBondsSystem, FamilyRole, BondType, TraditionType, FamilyBond, FamilyTradition, WisdomTransmission
from .emotional_complexity_system import EmotionalComplexitySystem, EmotionType, ComplexEmotionType, EmotionalState, EmotionalGrowthEvent, EmpathyEvent

# How far the village has come
from .phases import Phase, Phases

# What people make of their lives together
from .settlements import Settlements, Village
from .undertakings import Undertaking, Undertakings
from .institutions import Institution, Institutions
from .neighbours import Neighbours
from .purposes import Purpose, Purposes
from .memorable_days import MemorableDay, MemorableDays

__all__ = [
    'SimulationEngine',
    'WorldState', 
    'WorldEvent',
    'AdvancedEventSystem',
    'EventType',
    'CulturalSystem',
    'ResourceSystem', 
    'EnvironmentalSystem',
    # Phase 4 Systems
    'SkillSystem',
    'SpecializationSystem',
    'ConflictSystem',
    'CulturalArtifactSystem',
    'CharacterSystem',
    # Phase 5 Systems
    'GroupDynamicsSystem',
    'GroupType',
    'GroupStatus',
    'AllianceType',
    # Phase 6 Systems
    'TechnologySystem',
    'TechnologyCategory',
    'ResearchStatus',
    'InnovationType',
    'Technology',
    'ResearchProject',
    'Innovation',
    'TechnologyGoalPriority',
    'CompetitionType',
    'ResearchFailureType',
    'TechnologyGoal',
    'TechnologyCompetition',
    'ResearchFailure',
    'TechnologyConflict',
    # Phase 7 Systems
    'MortalitySystem',
    'DeathCause',
    'LifeStage',
    'DeathRecord',
    'AgingEffect',
    'GeneticDiseaseSystem',
    'DiseaseType',
    'InheritancePattern',
    'DiseaseSeverity',
    'GeneticDisease',
    'GeneticCarrier',
    'PopulationPressureSystem',
    'PopulationPressureLevel',
    'MigrationCause',
    'ResourceScarcityType',
    'CarryingCapacity',
    'MigrationEvent',
    'GenerationalCultureSystem',
    'CultureType',
    'TransmissionType',
    'CulturalEvolution',
    'CulturalElement',
    'GenerationData',
    # Phase 8 Systems
    'EconomicEmergenceSystem',
    'MarketType',
    'CurrencyType',
    'EconomicRole',
    'TradeGoodCategory',
    'TradeGood',
    'MarketPlace',
    'TradeRoute',
    'EconomicAgent',
    'CulturalMovementsSystem',
    'MovementType',
    'MovementStage',
    'BeliefIntensity',
    'PropagationMethod',
    'CulturalBelief',
    'CulturalMovement',
    'CulturalConflict',
    'CrisisResponseSystem',
    'CrisisType',
    'CrisisSeverity',
    'ResponsePhase',
    'ResponseStrategy',
    'ResponseEffectiveness',
    'SocietalCrisis',
    'CrisisResponse',
    'ResilienceCapacity',
    # Phase 9 Systems
    'SelfAwarenessSystem',
    'IdentityAspect',
    'SelfReflectionType',
    'ConsciousnessLevel',
    'IdentityComponent',
    'SelfReflection',
    'IdentityCrisis',
    'SelfModel',
    'MetaCognitionSystem',
    'CognitiveProcess',
    'MetaCognitiveSkill',
    'CognitiveBias',
    'MetaCognitiveInsight',
    'CognitiveBiasRecognition',
    'MetaCognitiveStrategy',
    'ThinkingPattern',
    'MetaCognitiveProfile',
    'ConsciousnessMetricsSystem',
    'ConsciousnessAspect',
    'ConsciousnessEvent',
    'ConsciousnessProfile',
    'ConsciousnessBreakthrough',
    'ExistentialMoment',
    'CollectiveConsciousnessEvent',
    # Phase 10 Systems
    'LoveRomanceSystem',
    'RelationshipStatus',
    'CourtshipStyle',
    'LoveLanguage',
    'RomanticAttraction',
    'RomanticRelationship',
    'MarriageEvent',
    'DeepFamilyBondsSystem',
    'FamilyRole',
    'BondType',
    'TraditionType',
    'FamilyBond',
    'FamilyTradition',
    'WisdomTransmission',
    'EmotionalComplexitySystem',
    'EmotionType',
    'ComplexEmotionType',
    'EmotionalState',
    'EmotionalGrowthEvent',
    'EmpathyEvent',
    # How far the village has come
    'Phase',
    'Phases',
    # What people make of their lives together
    'Settlements', 'Village', 'Undertakings', 'Undertaking', 'Institutions', 'Institution',
    'Neighbours', 'Purposes', 'Purpose', 'MemorableDays', 'MemorableDay',
]
