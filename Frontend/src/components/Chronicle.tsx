import { X } from 'lucide-react';
import type { SimulationEvent, SimulationState } from '@/services/api';

interface Props {
  state: SimulationState;
  events: SimulationEvent[];
  onClose: () => void;
}

/** What has happened to the village so far. */
export const Chronicle = ({ state, events, onClose }: Props) => {
  const { age, discoveries } = state.civilisation;
  const failures = Object.entries(state.systemErrors);
  return (
    <aside className="panel chronicle" aria-label="Chronicle">
      <header>
        <div>
          <h2>Chronicle</h2>
          <p className="quiet">
            {state.population} living, {state.births} born, {state.deaths} died. {age}.
          </p>
        </div>
        <button className="icon-button" onClick={onClose} aria-label="Close the chronicle">
          <X size={18} />
        </button>
      </header>

      <p className="quiet">
        {state.dialogue.model
          ? `Conversations are written by ${state.dialogue.model}.`
          : 'Conversations are put together from simple lines. Add an AI model’s API key to have them written for real.'}
      </p>

      {failures.length > 0 && (
        <p className="failure">
          Parts of the simulation failed: {failures.map(([system, count]) => `${system} (${count}×)`).join(', ')}. The
          server log has details.
        </p>
      )}

      <section>
        <h3>What they have found out</h3>
        {discoveries.length === 0 && (
          <p className="quiet">They know fire, stone tools and tents of hide, as people did for most of our past.</p>
        )}
        <ul className="entries">
          {[...discoveries].reverse().map((discovery) => (
            <li key={discovery.id}>
              <span className="quiet">Day {discovery.day}</span>
              <span>
                <strong>{discovery.title}</strong>
                <br />
                {discovery.news}.
                <br />
                <span className="quiet">{discovery.history}</span>
              </span>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h3>Events</h3>
        {events.length === 0 && <p className="quiet">Nothing has happened yet.</p>}
        <ul className="entries">
          {events.map((event) => (
            <li key={event.id}>
              <span className="quiet">Day {event.day}</span>
              <span>{event.description}</span>
            </li>
          ))}
        </ul>
      </section>

    </aside>
  );
};
