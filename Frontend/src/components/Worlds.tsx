import { useState } from 'react';
import { X } from 'lucide-react';
import { toast } from './ui/sonner';
import { SavedWorld, SimulationState, useSaves, useWorldActions } from '@/services/api';

interface Props {
  state: SimulationState;
  onClose: () => void;
  /** Another world is on screen now */
  onOpened: () => void;
}

/** These are written by the server itself. */
const AUTOMATIC: Record<string, string> = {
  Autosave: 'Kept up to date every day. The village continues from here when you start it again.',
  'Previous world': 'The world you were in before you opened this one.',
};

const savedAt = (time: string) =>
  new Date(time).toLocaleString(undefined, { day: 'numeric', month: 'short', hour: 'numeric', minute: '2-digit' });

/** Save this world, go back to another one, or begin again. */
export const Worlds = ({ state, onClose, onOpened }: Props) => {
  const [name, setName] = useState(`Day ${state.day}`);
  const [confirming, setConfirming] = useState<string | null>(null);
  const { data, error } = useSaves();
  const { save, open, begin } = useWorldActions();
  const busy = save.isPending || open.isPending || begin.isPending;
  const saves = data?.saves ?? [];
  const chosen = name.trim();
  const replaces = saves.some((saved) => saved.name.toLowerCase() === chosen.toLowerCase());
  const onError = (failure: Error) => toast.error(`That did not work: ${failure.message}`);

  const saveNow = () => {
    if (replaces && confirming !== 'save') return setConfirming('save');
    setConfirming(null);
    save.mutate(chosen, { onSuccess: () => toast.success(`Saved as “${chosen}”`), onError });
  };
  const go = (saved: SavedWorld | null) => {
    const onSuccess = () => {
      toast.success(saved ? `You are back in “${saved.name}”` : 'A new world begins');
      onOpened();
    };
    if (saved) open.mutate(saved.name, { onSuccess, onError });
    else begin.mutate(undefined, { onSuccess, onError });
  };

  return (
    <aside className="panel chronicle worlds" aria-label="Worlds">
      <header>
        <h2>Worlds</h2>
        <button className="icon-button" onClick={onClose} aria-label="Close worlds">
          <X size={18} />
        </button>
      </header>

      <section>
        <h3>Save this world</h3>
        <form
          onSubmit={(event) => {
            event.preventDefault();
            saveNow();
          }}
        >
          <input
            value={name}
            maxLength={60}
            aria-label="Name of the save"
            onChange={(event) => {
              setName(event.target.value);
              setConfirming(null);
            }}
          />
          <button className="solid-button" disabled={busy || !chosen}>
            {save.isPending ? 'Saving…' : confirming === 'save' ? 'Replace it' : 'Save'}
          </button>
        </form>
        {confirming === 'save' && <p>There already is a save with this name. Replace it?</p>}
      </section>

      <section>
        <h3>Go back to a world</h3>
        {error && <p className="failure">The saves could not be read: {error.message}</p>}
        {data && saves.length === 0 && <p className="quiet">Nothing is saved yet.</p>}
        <ul className="entries saves">
          {saves.map((saved) => (
            <li key={saved.name}>
              <span>
                <strong>{saved.name}</strong>
                <br />
                Day {saved.day}, {saved.season}, {saved.population} people, {saved.age}
                <br />
                <span className="quiet">{AUTOMATIC[saved.name] ?? `Saved ${savedAt(saved.savedAt)}`}</span>
              </span>
              <button className="solid-button" disabled={busy} onClick={() => go(saved)} aria-label={`Open ${saved.name}`}>
                Open
              </button>
            </li>
          ))}
        </ul>
      </section>

      <section>
        <h3>Begin again</h3>
        <p className="quiet">Five people, a fire and nothing else. This world is kept as “Previous world”.</p>
        {confirming === 'new' ? (
          <p className="choices">
            <button className="solid-button" disabled={busy} onClick={() => go(null)}>
              Leave this world
            </button>
            <button className="solid-button" disabled={busy} onClick={() => setConfirming(null)}>
              Stay
            </button>
          </p>
        ) : (
          <button className="solid-button" disabled={busy} onClick={() => setConfirming('new')}>
            New world
          </button>
        )}
      </section>
    </aside>
  );
};
