import { X } from 'lucide-react';
import type { Milestone, SimulationEvent, SimulationState } from '@/services/api';

interface Props {
  state: SimulationState;
  events: SimulationEvent[];
  milestones: Milestone[];
  onClose: () => void;
}

/** What has happened to the village so far. */
export const Chronicle = ({ state, events, milestones, onClose }: Props) => {
  const reached = milestones.filter((milestone) => milestone.achievedDay !== null);
  const failures = Object.entries(state.systemErrors);
  return (
    <aside className="panel chronicle" aria-label="Chronicle">
      <header>
        <div>
          <h2>Chronicle</h2>
          <p className="quiet">
            {state.population} living, {state.births} born, {state.deaths} died. {state.phase}.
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

      <section>
        <h3>Milestones</h3>
        {reached.length === 0 && <p className="quiet">None reached yet.</p>}
        <ul className="entries">
          {reached.map((milestone) => (
            <li key={milestone.id}>
              <span className="quiet">Day {milestone.achievedDay}</span>
              <span>{milestone.title}</span>
            </li>
          ))}
        </ul>
      </section>
    </aside>
  );
};
