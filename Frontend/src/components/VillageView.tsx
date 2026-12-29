import { useCallback, useEffect, useMemo, useState } from 'react';
import { BookOpen, CloudLightning, Globe, Pause, Play, SkipForward, Undo2 } from 'lucide-react';
import { toast } from 'sonner';
import { Chronicle } from './Chronicle';
import { PersonPanel } from './PersonPanel';
import { Sending } from './Sending';
import { WorldCanvas } from './WorldCanvas';
import { Worlds } from './Worlds';
import {
  ApiError, ControlAction, useAgents, useDay, useEvents, useSimulationControl, useSimulationState,
  useSimulationWebSocket,
} from '@/services/api';
import { LiveDay, liveHour } from '@/world/schedule';
import type { Live } from '@/world/World';

const SPEEDS = [
  { label: '1×', daySeconds: 300 },
  { label: '2×', daySeconds: 150 },
  { label: '4×', daySeconds: 75 },
];

/** Where everybody eats, depending on the weather */
const PLACES: Record<string, string> = { campfire: 'By the fire', roof: 'Under the big roof', awning: 'Under the hides, out of the rain' };

const timeOfDay = (hour: number) => {
  const clock = hour % 24;
  if (clock < 5 || clock >= 22) return 'Night';
  if (clock < 11.5) return 'Morning';
  if (clock < 14) return 'Midday';
  return clock < 18 ? 'Afternoon' : 'Evening';
};

const clockTime = (hour: number) => {
  const minutes = Math.floor(((hour % 24) * 60) / 5) * 5;
  return `${Math.floor(minutes / 60)}:${String(minutes % 60).padStart(2, '0')}`;
};

const sentence = (text: string) => text[0].toUpperCase() + text.slice(1);

/** Re-renders a few times a second, for the clock and the words being said. */
const useTicks = () => {
  const [, tick] = useState(0);
  useEffect(() => {
    const timer = setInterval(() => tick((count) => count + 1), 250);
    return () => clearInterval(timer);
  }, []);
};

/** The living village, full screen, with a few quiet controls on top. */
export const VillageView = () => {
  const [selected, setSelected] = useState<string | null>(null);
  const [watched, setWatched] = useState(0);
  const [book, setBook] = useState<'chronicle' | 'worlds' | 'sending' | null>(null);
  const simulationQuery = useSimulationState();
  const agentsQuery = useAgents();
  const dayQuery = useDay();
  const eventsQuery = useEvents();
  const { mutate: control, isPending } = useSimulationControl();
  useSimulationWebSocket();
  useTicks();

  const state = simulationQuery.data;
  const receivedAt = simulationQuery.dataUpdatedAt;
  const agents = agentsQuery.data?.agents;
  const day = dayQuery.data;

  // Rebuilt only when people or their plans change, so polling does not disturb the scene.
  const known = state?.villages.map(({ civilisation }) => civilisation.discoveries.map(({ id }) => id).join()).join('|');
  const names = agents?.map(({ name, village, guestOf, hut }) => `${name} ${village} ${guestOf} ${hut}`).join();
  const roofs = state?.villages.map(({ roof }) => (roof ? 'yes' : '')).join() ?? '';
  const knows = useMemo(() => (known ?? '').split('|').map((ids) => new Set(ids.split(','))), [known]);
  // eslint-disable-next-line react-hooks/exhaustive-deps
  const liveDay = useMemo(() => (day && agents ? new LiveDay(day, agents, knows, roofs.split(',').map(Boolean)) : null), [day, names, knows, roofs]);
  const hour = useCallback(
    () => (state && day ? liveHour(state, day.day, receivedAt) : 0),
    [state, day, receivedAt]
  );
  const live = useMemo<Live | null>(
    () => (state && agents && liveDay ? { state, agents, day: liveDay, hour, knows } : null),
    [state, agents, liveDay, hour, knows]
  );

  const error = simulationQuery.error ?? agentsQuery.error ?? dayQuery.error;
  if (!live) {
    return (
      <main className="village">
        <div className="world-notice">
          {!error && <p>Waking the village…</p>}
          {error instanceof ApiError && <p>{error.message}</p>}
          {error && !(error instanceof ApiError) && (
            <p>
              Cannot reach the SimuLife server. Start it with <code>python api_server.py</code>
            </p>
          )}
        </div>
      </main>
    );
  }

  const now = hour();
  const act = (action: ControlAction) =>
    control(action, { onError: (failure) => toast.error(`That did not work: ${failure.message}`) });
  const running = live.state.isRunning;
  const notBegun = live.state.day === 0;
  const extinct = live.state.population === 0;
  const person = live.agents.find((agent) => agent.name === selected);
  const villages = live.state.villages.filter((village) => !village.abandoned);
  // Whoever is followed takes the view along when they walk to another village.
  const whereabouts = (name: string) => live.day.at(name, now)?.village ?? 0;
  const place = person ? whereabouts(person.name) : villages.some(({ id }) => id === watched) ? watched : 0;
  const { civilisation, name: placeName } = live.state.villages[place];
  const doing = (name: string) => live.day.at(name, now)?.text ?? '';
  const select = (name: string | null) => {
    // Afterwards one is where this person was.
    if (person || name) setWatched(whereabouts(name ?? person!.name));
    setSelected(name);
    if (name) setBook(null);
  };

  const found = civilisation.discoveries.find((discovery) => discovery.day === day!.day);
  const solved = live.state.solutions.find((solution) => solution.day === day!.day && solution.village === place);
  const ordeal = live.state.villages[place].ordeals.find(({ began, over }) => began <= day!.day && (over === null || over >= day!.day));
  // The day is known from its beginning, but nobody should read in the morning how the evening ends.
  const told = ordeal?.story.filter((part) => part.day < day!.day || now > 18) ?? [];
  const leaving = eventsQuery.data?.events.find((event) => event.type === 'founding' && event.day === day!.day);
  const begun = leaving && live.state.villages.find((village) => leaving.description.includes(`${village.name},`));
  const talks = live.day.talks
    .filter((talk) => talk.village === place)
    .map((talk) => ({ talk, line: LiveDay.lineAt(talk, now) }))
    .filter(({ line }) => line >= 0);
  const heard = person ? talks.find(({ talk }) => talk.participants.includes(person.name)) : talks[0];

  return (
    <main className="village">
      <WorldCanvas live={live} selected={selected} village={place} onSelect={select} />

      <div className="when">
        <h1>{notBegun ? 'SimuLife' : `Day ${day!.day}`}</h1>
        <p>
          {timeOfDay(now)}, {clockTime(now)}
        </p>
        <p>
          {live.state.season}, {live.day.weatherAt(now) ?? live.state.weather}
        </p>
        <p className="age">{villages.length > 1 ? `${sentence(placeName)}, ${civilisation.age}` : civilisation.age}</p>
        {live.state.sent.length > 0 && <p className="coming">Tomorrow: {live.state.sent.join(', ').toLowerCase()}</p>}
        {error && <p className="failure">Connection lost. Trying again…</p>}
        {live.state.saveProblem && <p className="failure">{live.state.saveProblem}</p>}
        {live.state.dialogue.problem ? (
          <p className="failure">
            {live.state.dialogue.problem} People {live.state.dialogue.planProblem && 'follow habit and '}use simple lines today.
          </p>
        ) : (
          live.state.dialogue.planProblem && (
            <p className="failure">{live.state.dialogue.planProblem} People follow habit today.</p>
          )
        )}
      </div>

      {begun && leaving ? (
        <section className="panel discovery" aria-label="A new village">
          <h2>{begun.name}</h2>
          <p>{leaving.description}.</p>
          <p className="quiet">They set out in the morning.</p>
        </section>
      ) : found ? (
        <section className="panel discovery" aria-label="Discovery">
          <h2>{found.title}</h2>
          <p>{found.news}.</p>
          <p className="quiet">In our own history: {found.history}</p>
        </section>
      ) : ordeal ? (
        <section className="panel discovery" aria-label="What they are up against">
          <h2>{sentence(ordeal.title)}</h2>
          <p className="quiet">{ordeal.began === day!.day ? 'Since today' : `Since day ${ordeal.began}`}</p>
          {told.slice(-2).map((part) => (
            <p key={`${part.day}${part.text}`}>{part.text}</p>
          ))}
        </section>
      ) : solved && (
        <section className="panel discovery" aria-label="Something solved">
          <h2>{sentence(solved.question)}</h2>
          <p>
            {solved.by} found it out by {solved.way}.
          </p>
        </section>
      )}

      {heard && (
        <section className="panel talk" aria-label="Conversation" aria-live="off">
          <p className="quiet">
            {PLACES[heard.talk.location] ?? (heard.talk.participants.length > 3 ? `${sentence(heard.talk.topic)}` : heard.talk.participants.join(' and '))}
          </p>
          {heard.talk.lines.slice(Math.max(0, heard.line - 2), heard.line + 1).map((line, index, shown) => (
            <p key={`${heard.talk.id}-${heard.line - shown.length + index}`} className={index === shown.length - 1 ? 'saying' : 'said'}>
              <button className="text-button" onClick={() => select(line.speaker)}>
                {line.speaker}
              </button>{' '}
              {line.text}
            </p>
          ))}
        </section>
      )}

      {book === 'worlds' ? (
        <Worlds
          state={live.state}
          onClose={() => setBook(null)}
          onOpened={() => {
            setWatched(0);
            setBook(null);
            setSelected(null);
          }}
        />
      ) : book === 'sending' ? (
        <Sending state={live.state} onClose={() => setBook(null)} />
      ) : book === 'chronicle' ? (
        <Chronicle
          state={live.state}
          events={eventsQuery.data?.events ?? []}
          onClose={() => setBook(null)}
        />
      ) : person ? (
        <PersonPanel
          agent={person}
          doing={doing(person.name)}
          plan={live.state.plans.find((plan) => plan.by === person.name)}
          home={villages.length > 1 ? live.state.villages[person.village].name : undefined}
          living={new Set(live.agents.map((agent) => agent.name))}
          onSelect={select}
          onClose={() => select(null)}
        />
      ) : (
        <nav className="people" aria-label="Villagers">
          {villages.length > 1 && (
            <div className="places" role="group" aria-label="Villages">
              {villages.map(({ id, name }) => (
                <button key={id} aria-pressed={id === place} onClick={() => setWatched(id)}>
                  {sentence(name)}
                </button>
              ))}
            </div>
          )}
          {live.agents.filter((agent) => whereabouts(agent.name) === place).map((agent) => (
            <button key={agent.id} onClick={() => select(agent.name)}>
              <strong>{agent.name}</strong>
              <span>{doing(agent.name).replace(`${agent.name} `, '')}</span>
            </button>
          ))}
        </nav>
      )}

      <div className="controls">
        {extinct ? (
          <>
            <p>Nobody is left. The village has gone quiet.</p>
            <button className="solid-button" onClick={() => setBook('worlds')}>
              Go to another world
            </button>
          </>
        ) : (
          <>
            {notBegun && !running && !isPending && <p>Press play to begin their first day.</p>}
            {(isPending || (notBegun && running)) && <p className="preparing">The next day is being written…</p>}
            <div className="panel control-bar">
              <button
                className="play"
                onClick={() => act(running ? 'pause' : 'start')}
                disabled={isPending}
                aria-label={running ? 'Pause' : 'Play'}
              >
                {running ? <Pause size={20} /> : <Play size={20} />}
              </button>
              <button className="icon-button" onClick={() => act('step')} disabled={isPending} aria-label="Skip to the next day" title="Skip to the next day">
                <SkipForward size={18} />
              </button>
              <div className="speeds" role="group" aria-label="Speed">
                {SPEEDS.map(({ label, daySeconds }) => (
                  <button key={label} aria-pressed={live.state.daySeconds === daySeconds} onClick={() => act(`day-length/${daySeconds}`)}>
                    {label}
                  </button>
                ))}
              </div>
              {person && (
                <button className="icon-button" onClick={() => select(null)} aria-label="Back to the village" title="Back to the village">
                  <Undo2 size={18} />
                </button>
              )}
              <button className="icon-button" aria-pressed={book === 'sending'} onClick={() => setBook(book === 'sending' ? null : 'sending')} disabled={notBegun} aria-label="Send weather or trouble" title="Send weather or trouble">
                <CloudLightning size={18} />
              </button>
              <button className="icon-button" aria-pressed={book === 'chronicle'} onClick={() => setBook(book === 'chronicle' ? null : 'chronicle')} aria-label="Chronicle" title="Chronicle">
                <BookOpen size={18} />
              </button>
              <button className="icon-button" aria-pressed={book === 'worlds'} onClick={() => setBook(book === 'worlds' ? null : 'worlds')} aria-label="Worlds: save, open or begin again" title="Save, open or begin a world">
                <Globe size={18} />
              </button>
            </div>
          </>
        )}
      </div>
    </main>
  );
};
