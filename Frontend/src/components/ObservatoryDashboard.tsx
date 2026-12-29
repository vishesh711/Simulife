import { useState } from 'react';
import { WorldView3D } from './WorldView3D';
import { MilestoneTracker } from './MilestoneTracker';
import { AgentInspector } from './AgentInspector';
import { ErrorBoundary } from './ErrorBoundary';
import { Activity, Globe, Users, Clock, Heart, Brain, Home, Target, AlertCircle, BarChart3, Swords, FastForward, Pause, Play, Settings, Save, Cloud, Lightbulb } from 'lucide-react';
import { Alert, AlertDescription } from './ui/alert';
import { ScrollArea } from './ui/scroll-area';
import { toast } from './ui/sonner';
import {
  ApiError,
  ControlAction,
  useSimulationState,
  useAgents,
  useEvents,
  useWellbeing,
  useMilestones,
  useSimulationControl,
  useSimulationWebSocket
} from '@/services/api';

export const ObservatoryDashboard = () => {
  const [selectedAgentId, setSelectedAgentId] = useState<string | null>(null);

  const simulationQuery = useSimulationState();
  const agentsQuery = useAgents();
  const eventsQuery = useEvents();
  const wellbeingQuery = useWellbeing();
  const milestonesQuery = useMilestones();
  const { mutate: controlSimulation, isPending: controlPending } = useSimulationControl();
  const { isConnected: wsConnected } = useSimulationWebSocket();

  const error =
    simulationQuery.error || agentsQuery.error || eventsQuery.error || wellbeingQuery.error || milestonesQuery.error;
  const simulation = simulationQuery.data;
  const wellbeing = wellbeingQuery.data;

  const handleSimulationControl = (action: ControlAction) =>
    controlSimulation(action, {
      onError: (error) => toast.error(`Could not ${action} the simulation: ${error.message}`),
    });

  if (error || !simulation || !agentsQuery.data || !eventsQuery.data || !wellbeing || !milestonesQuery.data) {
    return (
      <div className="min-h-screen p-6">
        <div className="max-w-4xl mx-auto">
          <Alert className={error ? 'border-red-500 bg-red-500/10' : ''}>
            <AlertCircle className="h-4 w-4" />
            <AlertDescription>
              {!error && 'Loading the simulation...'}
              {error instanceof ApiError && error.message}
              {error && !(error instanceof ApiError) && (
                <>
                  <strong>Cannot reach the SimuLife server.</strong> Start it with:
                  <code className="text-sm mt-2 block">python api_server.py</code>
                </>
              )}
            </AlertDescription>
          </Alert>
        </div>
      </div>
    );
  }

  const { agents } = agentsQuery.data;
  const { events } = eventsQuery.data;
  const { milestones } = milestonesQuery.data;
  const selectedAgent = agents.find((agent) => agent.id === selectedAgentId);
  const systemErrors = Object.entries(simulation.systemErrors);
  const extinct = simulation.population === 0;

  const getEventIcon = (type: string) => {
    switch (type) {
      case 'conflict':
        return Swords;
      case 'resource_discovery':
        return Lightbulb;
      case 'weather_change':
        return Cloud;
      default:
        return Globe;
    }
  };

  return (
    <div className="min-h-screen">
      <div className="dashboard-container">
        {/* Header */}
        <header style={{ gridArea: 'header' }} className="observatory-card">
          <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-6 p-6">
            <div className="flex items-center gap-4">
              <div className="relative">
                <div className="w-14 h-14 rounded-3xl bg-gradient-to-br from-blue-500 via-purple-600 to-cyan-500 flex items-center justify-center shadow-2xl">
                  <Globe className="h-7 w-7 text-white" />
                </div>
                <div className="absolute -top-1 -right-1">
                  <div className={`status-dot ${wsConnected ? 'status-online' : 'status-offline'}`} />
                </div>
              </div>
              <div>
                <h1 className="text-4xl sm:text-5xl title-gradient">
                  SimuLife Observatory
                </h1>
                <p className="text-slate-400 text-base font-medium mt-1">
                  Real-time Multi-Agent Simulation Monitor
                </p>
              </div>
            </div>
            
            <div className="flex items-center gap-4">
              <div className="badge-modern badge-info">
                Day {simulation.day}
              </div>
              <div className="badge-modern" style={{ backgroundColor: 'rgba(147, 51, 234, 0.1)', color: 'rgb(196, 181, 253)', borderColor: 'rgba(147, 51, 234, 0.3)' }}>
                {simulation.phase}
              </div>
              <div className="text-sm text-slate-400">
                {wsConnected ? 'Connected' : 'Disconnected'}
              </div>
            </div>
          </div>
        </header>

        {/* Sidebar - Civilization Status & Events */}
        <div style={{ gridArea: 'sidebar' }} className="space-y-6">
          {/* Civilization Status */}
          <div className="observatory-card">
            <div className="p-6 border-b border-white/10">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-emerald-500 to-teal-600 flex items-center justify-center">
                  <BarChart3 className="h-5 w-5 text-white" />
                </div>
                <div>
                  <div className="section-title">Civilization Status</div>
                  <div className="text-xs text-slate-400">Phase Progress & Metrics</div>
                </div>
              </div>
            </div>
            
            <div className="p-6 space-y-6">
              {/* Current Phase */}
              <div className="space-y-4">
                <div className="flex items-center justify-between">
                  <div className="text-sm font-medium text-slate-300">Current Phase</div>
                  <div className="badge-modern" style={{ backgroundColor: 'rgba(147, 51, 234, 0.1)', color: 'rgb(196, 181, 253)', borderColor: 'rgba(147, 51, 234, 0.3)' }}>
                    {simulation.phase}
                  </div>
                </div>
                
                <div className="space-y-3">
                  <div className="flex items-center justify-between text-sm">
                    <span className="text-slate-400">Progress</span>
                    <span className="metric-value text-lg">{simulation.phaseProgress}%</span>
                  </div>
                  <div className="progress-professional h-3">
                    <div 
                      className="h-full rounded-full bg-gradient-to-r from-blue-500 to-purple-500 transition-all duration-1000"
                      style={{ width: `${simulation.phaseProgress}%` }}
                    />
                  </div>
                </div>
                
                <div className="text-xs text-slate-400 bg-slate-800/30 p-3 rounded-lg">
                  {simulation.nextPhase
                    ? `Before ${simulation.nextPhase}: ${simulation.nextMilestones.join(', ') || 'all milestones reached'}`
                    : 'Final phase reached'}
                </div>
              </div>

              {/* Key Metrics */}
              <div className="grid grid-cols-2 gap-4">
                <div className="metric-card">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-green-500 to-emerald-600 flex items-center justify-center">
                      <Users className="h-4 w-4 text-white" />
                    </div>
                    <div>
                      <div className="metric-value text-xl">{simulation.population}</div>
                      <div className="metric-label">Population</div>
                      <div className="text-xs text-slate-400 mt-1">
                        {simulation.births} born, {simulation.deaths} died
                      </div>
                    </div>
                  </div>
                </div>

                <div className="metric-card">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-blue-500 to-cyan-600 flex items-center justify-center">
                      <Users className="h-4 w-4 text-white" />
                    </div>
                    <div>
                      <div className="metric-value text-xl">{simulation.worldStats.groups}</div>
                      <div className="metric-label">Groups</div>
                    </div>
                  </div>
                </div>

                <div className="metric-card">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-red-500 to-orange-600 flex items-center justify-center">
                      <Swords className="h-4 w-4 text-white" />
                    </div>
                    <div>
                      <div className="metric-value text-xl">{simulation.worldStats.activeConflicts}</div>
                      <div className="metric-label">Conflicts</div>
                    </div>
                  </div>
                </div>

                <div className="metric-card">
                  <div className="flex items-center gap-3">
                    <div className="w-8 h-8 rounded-lg bg-gradient-to-br from-pink-500 to-rose-600 flex items-center justify-center">
                      <Heart className="h-4 w-4 text-white" />
                    </div>
                    <div>
                      <div className="metric-value text-xl">{wellbeing.couples}</div>
                      <div className="metric-label">Couples</div>
                    </div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Recent Events */}
          <div className="observatory-card h-[400px]">
            <div className="p-6 border-b border-white/10">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-orange-500 to-amber-600 flex items-center justify-center">
                  <Clock className="h-5 w-5 text-white" />
                </div>
                <div>
                  <div className="section-title">Recent Events</div>
                  <div className="text-xs text-slate-400">Live Activity Feed</div>
                </div>
                <div className="badge-modern badge-info ml-auto">
                  {simulation.totalEvents} total
                </div>
              </div>
            </div>
            
            <ScrollArea className="h-[300px] px-6">
              <div className="space-y-3 py-4">
                {events.length === 0 ? (
                  <div className="flex flex-col items-center justify-center h-32 text-center">
                    <Clock className="h-8 w-8 text-slate-600 mb-2" />
                    <div className="text-sm text-slate-400">No recent events</div>
                    <div className="text-xs text-slate-500">Events will appear here as they happen</div>
                  </div>
                ) : (
                  events.map((event, index) => {
                    const Icon = getEventIcon(event.type);
                    return (
                      <div
                        key={event.id}
                        className="event-notification"
                        style={{ animationDelay: `${index * 100}ms` }}
                      >
                        <div className="flex items-start gap-3">
                          <div className="w-8 h-8 rounded-lg bg-slate-700/50 flex items-center justify-center">
                            <Icon className="h-4 w-4" />
                          </div>
                          
                          <div className="flex-1 min-w-0">
                            <div className="flex items-center gap-2 mb-1">
                              <div className="badge-modern text-xs capitalize">
                                {event.type.replace(/_/g, ' ')}
                              </div>
                              <div className="text-xs text-slate-500">
                                Day {event.day}
                              </div>
                            </div>
                            
                            <div className="text-sm text-slate-200 leading-relaxed mb-2">
                              {event.description}
                            </div>
                            
                            {event.agents && event.agents.length > 0 && (
                              <div className="flex items-center gap-2">
                                <div className="text-xs text-slate-500">Agents:</div>
                                <div className="flex gap-1">
                                  {event.agents.map((agent, i) => (
                                    <div 
                                      key={i} 
                                      className="badge-modern text-xs"
                                    >
                                      {agent}
                                    </div>
                                  ))}
                                </div>
                              </div>
                            )}
                          </div>
                        </div>
                      </div>
                    );
                  })
                )}
              </div>
            </ScrollArea>
          </div>
        </div>

        {/* Main Content - 3D World */}
        <div style={{ gridArea: 'main' }} className="observatory-card">
          <div className="p-6 border-b border-white/10">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-cyan-500 to-blue-600 flex items-center justify-center">
                <Globe className="h-5 w-5 text-white" />
              </div>
              <div>
                <div className="section-title">3D World Observatory</div>
                <div className="text-xs text-slate-400">Interactive Simulation Environment</div>
              </div>
            </div>
          </div>
          <div className="p-6">
            <div className="world-container h-[600px]">
              <ErrorBoundary
                fallback={
                  <div className="h-full flex items-center justify-center p-6 text-center text-slate-300">
                    The 3D view could not be shown. Everything else still works.
                  </div>
                }
              >
                <WorldView3D
                  agents={agents}
                  locations={simulation.locations}
                  onAgentClick={(agent) => setSelectedAgentId(agent.id)}
                  isRunning={simulation.isRunning}
                />
              </ErrorBoundary>
            </div>
          </div>
        </div>

        {/* Metrics & Controls */}
        <div style={{ gridArea: 'metrics' }} className="space-y-6">
          {/* Key Metrics */}
          <div className="observatory-card">
            <div className="p-6 border-b border-white/10">
              <div className="section-title">Key Metrics</div>
              <div className="text-xs text-slate-400">System Overview</div>
            </div>
            <div className="p-6 space-y-4">
              <div className="metric-card">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-blue-500 to-cyan-600 flex items-center justify-center">
                    <Activity className="h-5 w-5 text-white" />
                  </div>
                  <div>
                    <div className="metric-value">{simulation.totalEvents}</div>
                    <div className="metric-label">Total Events</div>
                  </div>
                </div>
              </div>

              <div className="metric-card">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-purple-500 to-violet-600 flex items-center justify-center">
                    <Brain className="h-5 w-5 text-white" />
                  </div>
                  <div>
                    <div className="metric-value">{simulation.worldStats.technologies}</div>
                    <div className="metric-label">Technologies</div>
                  </div>
                </div>
              </div>

              <div className="metric-card">
                <div className="flex items-center gap-3">
                  <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-orange-500 to-red-600 flex items-center justify-center">
                    <Target className="h-5 w-5 text-white" />
                  </div>
                  <div>
                    <div className="metric-value">{simulation.worldStats.culturalArtifacts}</div>
                    <div className="metric-label">Cultural Artifacts</div>
                  </div>
                </div>
              </div>
            </div>
          </div>

          {/* Wellbeing */}
          <div className="observatory-card">
            <div className="p-6 border-b border-white/10">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-pink-500 to-rose-600 flex items-center justify-center">
                  <Heart className="h-5 w-5 text-white" />
                </div>
                <div>
                  <div className="section-title">Wellbeing</div>
                  <div className="text-xs text-slate-400">Living agents</div>
                </div>
              </div>
            </div>
            <div className="p-6 grid grid-cols-2 gap-4">
              <div className="text-center p-4 rounded-lg bg-pink-500/5 border border-pink-500/20">
                <div className="metric-value text-pink-300">{wellbeing.averageHealth === null ? '–' : `${wellbeing.averageHealth}%`}</div>
                <div className="metric-label">Average health</div>
              </div>
              <div className="text-center p-4 rounded-lg bg-purple-500/5 border border-purple-500/20">
                <div className="metric-value text-purple-300">{wellbeing.couples}</div>
                <div className="metric-label">Couples</div>
              </div>
              <div className="text-center p-4 rounded-lg bg-blue-500/5 border border-blue-500/20">
                <div className="metric-value text-blue-300">{wellbeing.pregnancies}</div>
                <div className="metric-label">Pregnancies</div>
              </div>
              <div className="text-center p-4 rounded-lg bg-cyan-500/5 border border-cyan-500/20">
                <div className="metric-value text-cyan-300">{wellbeing.agentsWithPurpose}</div>
                <div className="metric-label">Found purpose</div>
              </div>
            </div>
          </div>

          {/* Control Panel */}
          <div className="observatory-card">
            <div className="p-6 border-b border-white/10">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-violet-500 to-purple-600 flex items-center justify-center">
                  <Settings className="h-5 w-5 text-white" />
                </div>
                <div>
                  <div className="section-title">Control Panel</div>
                  <div className="text-xs text-slate-400">Simulation Controls</div>
                </div>
                <div className={`badge-modern ml-auto ${simulation.isRunning ? 'badge-success' : 'badge-warning'}`}>
                  {extinct ? 'Everyone has died' : simulation.isRunning ? 'Running' : 'Paused'}
                </div>
              </div>
            </div>
            <div className="p-6 space-y-6">
              {/* Primary Controls */}
              <div className="space-y-3">
                <div className="text-sm font-medium text-slate-300">Simulation Control</div>
                <div className="grid grid-cols-1 gap-3">
                  <button
                    onClick={() => handleSimulationControl(simulation.isRunning ? 'pause' : 'start')}
                    disabled={controlPending || extinct}
                    className={`control-button disabled:opacity-50 disabled:cursor-not-allowed px-4 py-3 rounded-lg flex items-center justify-center gap-2 ${
                      simulation.isRunning ? 'bg-orange-500/10 border-orange-500/30' : 'bg-green-500/10 border-green-500/30'
                    }`}
                  >
                    {simulation.isRunning ? (
                      <>
                        <Pause className="w-4 h-4" />
                        Pause
                      </>
                    ) : (
                      <>
                        <Play className="w-4 h-4" />
                        Play
                      </>
                    )}
                  </button>
                  
                  <button
                    onClick={() => handleSimulationControl('step')}
                    disabled={controlPending || simulation.isRunning || extinct}
                    className="control-button disabled:opacity-50 disabled:cursor-not-allowed px-3 py-2 rounded-lg flex items-center justify-center gap-2 text-sm"
                  >
                    <FastForward className="w-3 h-3" />
                    Step one day
                  </button>
                </div>
              </div>

              {/* Data Management */}
              <div className="space-y-3">
                <div className="text-sm font-medium text-slate-300">Data Management <span className="font-normal text-slate-400">(not built yet)</span></div>
                <div className="grid grid-cols-2 gap-2">
                  <button disabled className="control-button opacity-50 cursor-not-allowed px-3 py-2 rounded-lg flex items-center justify-center gap-2 text-sm">
                    <Save className="w-3 h-3" />
                    Save
                  </button>
                  
                  <button disabled className="control-button opacity-50 cursor-not-allowed px-3 py-2 rounded-lg flex items-center justify-center gap-2 text-sm">
                    <Cloud className="w-3 h-3" />
                    Export
                  </button>
                </div>
                
                <button disabled className="control-button opacity-50 cursor-not-allowed w-full px-3 py-2 rounded-lg flex items-center justify-center gap-2 text-sm">
                  <BarChart3 className="w-3 h-3" />
                  View Analytics
                </button>
              </div>

              {/* System Status */}
              <div className="space-y-3 text-xs">
                <div className="text-sm font-medium text-slate-300">System Status</div>
                <div className="flex justify-between">
                  <span className="text-slate-400">Target speed</span>
                  <span className="text-white">{simulation.speed} days per second</span>
                </div>
                {systemErrors.length === 0 ? (
                  <div className="text-green-300">No system errors so far</div>
                ) : (
                  <div className="bg-red-500/10 border border-red-500/20 rounded-lg p-3 text-red-300">
                    {systemErrors.map(([system, count]) => (
                      <div key={system}>{system}: {count} errors</div>
                    ))}
                  </div>
                )}
              </div>
            </div>
          </div>

          {/* Milestone Tracker */}
          <div className="observatory-card">
            <div className="p-6 border-b border-white/10">
              <div className="flex items-center gap-3">
                <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-yellow-500 to-orange-600 flex items-center justify-center">
                  <Target className="h-5 w-5 text-white" />
                </div>
                <div>
                  <div className="section-title">Civilization Milestones</div>
                  <div className="text-xs text-slate-400">Progress Tracker</div>
                </div>
                <div className="badge-modern badge-info ml-auto">
                  {milestones.filter((m) => m.achievedDay !== null).length}/{milestones.length}
                </div>
              </div>
            </div>
            <div className="p-6">
              <MilestoneTracker milestones={milestones} />
            </div>
          </div>
        </div>

        {/* Agent Inspector Modal */}
        {selectedAgent && (
          <AgentInspector agent={selectedAgent} onClose={() => setSelectedAgentId(null)} />
        )}
      </div>
    </div>
  );
};
