/**
 * SimuLife API Service
 * Handles all communication with the FastAPI backend
 */

import { useQuery, useMutation, useQueryClient } from '@tanstack/react-query';
import { useEffect, useState } from 'react';

const API_BASE_URL = import.meta.env.VITE_API_URL || 'http://localhost:8000';
const WS_URL = import.meta.env.VITE_WS_URL || API_BASE_URL.replace(/^http/, 'ws') + '/ws';

export interface SimulationState {
  day: number;
  season: string;
  weather: string;
  population: number;
  births: number;
  deaths: number;
  phase: string;
  phases: Phase[];
  isRunning: boolean;
  /** How many real seconds one day takes to watch */
  daySeconds: number;
  /** How much of the current day has passed, from 0 to 1 */
  dayProgress: number;
  totalEvents: number;
  worldStats: {
    groups: number;
    activeConflicts: number;
    technologies: number;
    culturalArtifacts: number;
  };
  /** Why the last automatic save failed, if it did */
  saveProblem: string | null;
  civilisation: Civilisation;
  /** Failures so far, by engine system */
  systemErrors: Record<string, number>;
  /** The language model that writes the talks, or null if they are composed; and why it failed today, if it did */
  dialogue: {
    /** Decides what people do and writes what they say; null without an API key */
    model: string | null;
    /** Why it did not write today's talks */
    problem: string | null;
    /** Why it did not decide today */
    planProblem: string | null;
  };
  /** Every place where people live or lived, the first one first. Their ids are their places in this list. */
  villages: VillageState[];
  /** What somebody wants to begin and is asking the others about */
  plans: { by: string; wish: string; why: string; along: string[]; leaving: boolean }[];
  /** What made daily life easier, and who found it out */
  solutions: { id: string; question: string; by: string; way: string; day: number; village: number }[];
  /** What they try to find out, or have given up on */
  unsolved: Struggle[];
  /** Answers to questions nobody can settle */
  beliefs: { question: string; answer: string; by: string; heldBy: string[] }[];
  /** What a village will tell its grandchildren about */
  memorableDays: { day: number; village: number; news: string }[];
  /** Stories, songs and things people made */
  works: { day: number; kind: string; subject: string; creator: string; lost: boolean }[];
}

/** Something a person racks or racked their brains over. */
export interface Struggle {
  /** "daily", "idea", "riddle", or a matter of the heart such as "love" */
  kind: string;
  /** Fits after "find out" */
  question: string;
  because: string;
  by: string;
  village: number;
  since: number;
  /** `way` fits after "tried", `came` after "but", or after "and" if it went well */
  attempts: { day: number; way: string; came: string; well: boolean }[];
  helper: string | null;
  /** Who gave up on it before them */
  after: string | null;
  /** They will never give up */
  sworn: boolean;
  ended: number | null;
  solved: boolean;
  gaveUp: boolean;
  answer: string | null;
}

export interface Civilisation {
  /** Such as "Age of farmers" */
  age: string;
  /** How many huts have replaced tents */
  homes: number;
  discoveries: Discovery[];
}

export interface VillageState {
  id: number;
  name: string;
  /** Who started it and why, or null for the first one */
  founder: string | null;
  why: string | null;
  founded: number;
  population: number;
  abandoned: boolean;
  civilisation: Civilisation;
  /** What its people keep up together, such as a council */
  institutions: { kind: string; title: string; members: string[]; since: number }[];
  /** How many of its people died */
  stones: number;
  neighbours: { name: string; visits: number; trades: number; promised: boolean; dispute: string | null }[];
}

/** One part of the village's way, such as "Families", with what has to happen first */
export interface Phase {
  title: string;
  /** The day it began, or null if it has not */
  day: number | null;
  steps: { title: string; day: number | null; news: string | null; waitsFor: string }[];
}

export interface Discovery {
  id: string;
  title: string;
  day: number;
  by: string;
  /** What happened, in one sentence */
  news: string;
  /** When and where people found this out in real history */
  history: string;
}

/** Levels such as health, energy, skills and personality run from 0 to 100. */
export interface Agent {
  id: string;
  name: string;
  age: number;
  gender: string;
  location: string;
  /** The village they live in */
  village: number;
  /** The village they sleep in, if it is not their own */
  guestOf: number | null;
  groups: string[];
  health: number;
  energy: number;
  lifeSatisfaction: number;
  emotion: string;
  emotionIntensity: number;
  currentGoal: string | null;
  /** What went through their head this morning */
  thought: string | null;
  struggles: Struggle[];
  /** The last ones that ended, the oldest first */
  pastStruggles: Struggle[];
  /** Fits after "believes that" */
  believes: string[];
  /** Such as "hopes for a child with Kara" */
  childWish: string | null;
  /** The hut they live in, or null for a tent */
  hut: number | null;
  /** What the village knows them as, such as "hunter" */
  calling: string | null;
  quarrels: { with: string; over: string }[];
  /** How life changed them */
  changes: { day: number; became: string; because: string }[];
  goals: string[];
  traits: string[];
  personality: Record<string, number>;
  relationships: Record<string, string>;
  partner: string | null;
  skills: Record<string, number>;
  /** What they live for; `text` fits after "lives to" and `because` after "after" */
  lifePurpose: { text: string; since: number; because: string } | null;
  /** What they do together with others, such as "the council" */
  keepsUp: string[];
  memoriesCount: number;
  recentMemories: string[];
}

export interface SimulationEvent {
  id: string;
  day: number;
  type: string;
  description: string;
  agents: string[];
  location: string;
}

/** Hours run from 6 at dawn to 22 at night. */
export interface Activity {
  agent: string;
  kind: string;
  location: string;
  start: number;
  end: number;
  description: string;
  conversation: string | null;
  village: number;
  /** The village they walked here from, or null */
  came_from: number | null;
}

export interface Conversation {
  id: string;
  participants: string[];
  location: string;
  start: number;
  end: number;
  topic: string;
  tone: 'warm' | 'neutral' | 'hostile';
  village: number;
  /** Such as "council" or "feast", or empty */
  occasion: string;
  lines: { speaker: string; text: string }[];
}

export interface Day {
  day: number;
  activities: Activity[];
  conversations: Conversation[];
}

export interface Wellbeing {
  couples: number;
  pregnancies: number;
  averageHealth: number | null;
  agentsWithPurpose: number;
}

export interface SavedWorld {
  name: string;
  savedAt: string;
  day: number;
  season: string;
  population: number;
  age: string;
}

export type ControlAction = 'start' | 'pause' | 'step' | `day-length/${number}`;

/** The server answered, but refused the request and said why. */
export class ApiError extends Error {}

const apiCall = async <T>(endpoint: string, options: RequestInit = {}): Promise<T> => {
  const response = await fetch(`${API_BASE_URL}${endpoint}`, options);
  if (!response.ok) {
    const body = await response.json().catch(() => null);
    throw new ApiError(
      typeof body?.detail === 'string' ? body.detail : `${response.status} ${response.statusText}`
    );
  }
  return response.json();
};

// The WebSocket announces new days; polling covers the times it is disconnected.
const POLL_INTERVAL = 5000;
const LIVE_QUERY_KEY = 'live';

const useLiveQuery = <T>(name: string, endpoint: string) =>
  useQuery({
    queryKey: [LIVE_QUERY_KEY, name],
    queryFn: () => apiCall<T>(endpoint),
    refetchInterval: POLL_INTERVAL,
  });

export const useSimulationState = () => useLiveQuery<SimulationState>('simulation', '/api/simulation');
export const useAgents = () => useLiveQuery<{ agents: Agent[] }>('agents', '/api/agents');
export const useDay = () => useLiveQuery<Day>('day', '/api/day');
export const useEvents = () => useLiveQuery<{ events: SimulationEvent[] }>('events', '/api/events?limit=30');
export const useWellbeing = () => useLiveQuery<Wellbeing>('wellbeing', '/api/wellbeing');

export const useSimulationControl = () => {
  const queryClient = useQueryClient();
  return useMutation({
    mutationFn: (action: ControlAction) => apiCall(`/api/control/${action}`, { method: 'POST' }),
    onSettled: () => queryClient.invalidateQueries({ queryKey: [LIVE_QUERY_KEY] }),
  });
};

export const useSaves = () => useLiveQuery<{ saves: SavedWorld[] }>('saves', '/api/saves');

const post = <T>(endpoint: string, body?: unknown) =>
  apiCall<T>(endpoint, {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body ?? {}),
  });

/** Saving, opening and beginning worlds. */
export const useWorldActions = () => {
  const queryClient = useQueryClient();
  const onSettled = () => queryClient.invalidateQueries({ queryKey: [LIVE_QUERY_KEY] });
  const save = useMutation({ mutationFn: (name: string) => post('/api/saves', { name }), onSettled });
  const open = useMutation({ mutationFn: (name: string) => post('/api/worlds/open', { name }), onSettled });
  const begin = useMutation({ mutationFn: () => post('/api/worlds/new'), onSettled });
  return { save, open, begin };
};

/** Refetches live data whenever the server announces a change. */
export const useSimulationWebSocket = () => {
  const [isConnected, setIsConnected] = useState(false);
  const queryClient = useQueryClient();

  useEffect(() => {
    let socket: WebSocket;
    let retry: ReturnType<typeof setTimeout>;
    let unmounted = false;

    const connect = () => {
      socket = new WebSocket(WS_URL);
      socket.onopen = () => setIsConnected(true);
      socket.onmessage = (event) => {
        if (JSON.parse(event.data).type === 'simulation_update') {
          queryClient.invalidateQueries({ queryKey: [LIVE_QUERY_KEY] });
        }
      };
      socket.onclose = () => {
        if (unmounted) return;
        setIsConnected(false);
        retry = setTimeout(connect, 3000);
      };
    };

    connect();
    return () => {
      unmounted = true;
      clearTimeout(retry);
      socket.close();
    };
  }, [queryClient]);

  return { isConnected };
};
