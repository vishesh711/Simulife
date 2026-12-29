import { X } from 'lucide-react';
import { toast } from 'sonner';
import { useSending, type SimulationState } from '@/services/api';

interface Props {
  state: SimulationState;
  onClose: () => void;
}

const WEATHER = new Set(['rain', 'storm', 'snow', 'fog', 'heat']);

/** What somebody watching can let come over these people. */
export const Sending = ({ state, onClose }: Props) => {
  const { mutate: send, isPending } = useSending();
  const coming = (title: string) => state.sent.includes(title);
  const choices = (weather: boolean) =>
    state.canSend
      .filter(({ id }) => WEATHER.has(id) === weather)
      .map(({ id, title, text }) => (
        <li key={id}>
          <button
            onClick={() => send(id, { onError: (failure) => toast.error(`That did not work: ${failure.message}`) })}
            disabled={isPending || coming(title)}
          >
            <strong>{title}</strong>
            <span className="quiet">{coming(title) ? 'Comes tomorrow' : text}</span>
          </button>
        </li>
      ));
  return (
    <aside className="panel chronicle sending" aria-label="What comes over them">
      <header>
        <div>
          <h2>What comes over them</h2>
          <p className="quiet">It comes tomorrow. What they do about it is up to them.</p>
        </div>
        <button className="icon-button" onClick={onClose} aria-label="Close">
          <X size={18} />
        </button>
      </header>
      <section>
        <h3>Weather</h3>
        <ul>{choices(true)}</ul>
      </section>
      <section>
        <h3>Trouble</h3>
        <ul>{choices(false)}</ul>
      </section>
    </aside>
  );
};
