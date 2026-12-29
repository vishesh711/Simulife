import { X } from 'lucide-react';
import type { Agent } from '@/services/api';

const Level = ({ label, value }: { label: string; value: number }) => (
  <div className="level">
    <span>{label}</span>
    <meter min={0} max={100} value={value} aria-label={label} />
    <span className="level-value">{value}</span>
  </div>
);

const strongest = (levels: Record<string, number>, count: number) =>
  Object.entries(levels)
    .sort(([, a], [, b]) => b - a)
    .slice(0, count);

const readable = (name: string) => name.replace(/_/g, ' ');

interface Props {
  agent: Agent;
  doing: string;
  onClose: () => void;
  onSelect: (name: string) => void;
  /** Names of people who can be followed */
  living: Set<string>;
  /** What they want to begin and ask the others about */
  plan?: { wish: string; why: string; along: string[]; leaving: boolean };
  /** The village they live in, if there is more than one */
  home?: string;
}

/** Who someone is, how they feel and what they remember. */
export const PersonPanel = ({ agent, doing, onClose, onSelect, living, plan, home }: Props) => (
  <aside className="panel person-panel" aria-label={`About ${agent.name}`}>
    <header>
      <div>
        <h2>{agent.name}</h2>
        <p className="quiet">
          {agent.calling && `${agent.calling[0].toUpperCase()}${agent.calling.slice(1)}, `}
          {agent.age} years old, feels {agent.emotion}
          {home && `, lives in ${home}`}
        </p>
      </div>
      <button className="icon-button" onClick={onClose} aria-label="Back to the village">
        <X size={18} />
      </button>
    </header>

    <p className="person-doing">{doing}</p>
    {agent.thought && <p className="thought">“{agent.thought}”</p>}
    {agent.currentGoal && <p>Wants to {agent.currentGoal.replace(/^to /, '')}.</p>}
    {plan && (
      <p>
        {agent.name} wants to {plan.wish}, because {plan.why}.{' '}
        {plan.leaving
          ? `They wait for spring to leave with ${plan.along.join(', ')}.`
          : plan.along.length
            ? `${plan.along.join(', ')} will come along.`
            : 'Nobody has agreed yet.'}
      </p>
    )}
    {agent.lifePurpose && (
      <p>
        Lives to {agent.lifePurpose.text}
        <span className="quiet">, after {agent.lifePurpose.because}</span>
      </p>
    )}
    {agent.keepsUp.length > 0 && <p>Keeps up {agent.keepsUp.join(' and ')}.</p>}
    <p className="quiet">{agent.traits.join(', ')}</p>
    {agent.quarrels.map((quarrel) => (
      <p key={quarrel.with} className="failure">
        Quarrels with {quarrel.with} over {quarrel.over}.
      </p>
    ))}

    <Level label="Health" value={agent.health} />
    <Level label="Energy" value={agent.energy} />
    <Level label="Contentment" value={agent.lifeSatisfaction} />

    {agent.changes.length > 0 && (
      <section>
        <h3>How life changed them</h3>
        <ul className="entries">
          {[...agent.changes].reverse().map((change) => (
            <li key={change.day}>
              <span className="quiet">Day {change.day}</span>
              <span>
                Became {change.became} since {change.because}
              </span>
            </li>
          ))}
        </ul>
      </section>
    )}

    {Object.keys(agent.relationships).length > 0 && (
      <section>
        <h3>People</h3>
        <ul>
          {Object.entries(agent.relationships).map(([name, relation]) => (
            <li key={name} className="pair">
              {living.has(name) ? (
                <button className="text-button" onClick={() => onSelect(name)}>
                  {name}
                </button>
              ) : (
                <span>{name}</span>
              )}
              <span className="quiet">{readable(relation)}</span>
            </li>
          ))}
        </ul>
      </section>
    )}

    {Object.keys(agent.skills).length > 0 && (
      <section>
        <h3>Good at</h3>
        {strongest(agent.skills, 4).map(([name, value]) => (
          <Level key={name} label={readable(name)} value={value} />
        ))}
      </section>
    )}

    {agent.recentMemories.length > 0 && (
      <section>
        <h3>Remembers</h3>
        <ul className="memories">
          {agent.recentMemories.map((memory, index) => (
            <li key={index}>{memory}</li>
          ))}
        </ul>
      </section>
    )}
  </aside>
);
