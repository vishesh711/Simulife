import { X } from 'lucide-react';
import type { Agent, Struggle, Wound } from '@/services/api';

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

const PRIVATE = ['love', 'peace', 'friend', 'ill', 'grief', 'child', 'home', 'self'];

const whereItStands = ({ by, attempts, helper, sworn, after }: Struggle) =>
  [
    after && `${after} gave up on this before.`,
    helper && `${helper} helps.`,
    sworn ? `${by} will not give up.` : attempts.length === 0 && 'Still thinking about where to begin.',
  ]
    .filter(Boolean)
    .join(' ');

const howItEnded = ({ solved, gaveUp, ended }: Struggle) =>
  solved ? `Day ${ended}: found a way` : gaveUp ? `Day ${ended}: gave up` : `Day ${ended}: it no longer mattered`;

const Tries = ({ of }: { of: Struggle }) => (
  <ul className="tries">
    {of.attempts.slice(-4).map((attempt) => (
      <li key={attempt.day} className={attempt.well ? 'well' : undefined}>
        <span className="quiet">Day {attempt.day}</span> Tried {attempt.way}, {attempt.well ? 'and' : 'but'} {attempt.came}.
      </li>
    ))}
  </ul>
);

const DEPTHS = ['', 'light', 'deep', 'terrible'];
const howItHeals = ({ tended_by, inflamed, left }: Wound) =>
  [tended_by ? `${tended_by} looks after it.` : 'Nobody looks after it.', inflamed ? 'It is inflamed.' : left < 0.35 && 'It has almost healed.'].filter(Boolean).join(' ');

const both = (names: string[]) => (names.length > 1 ? `${names.slice(0, -1).join(', ')} and ${names[names.length - 1]}` : names[0]);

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
    {agent.look.wounds
      .filter((wound) => !wound.healed)
      .map((wound) => (
        <p key={`${wound.day}${wound.where}`} className="failure">
          Has a {DEPTHS[wound.depth]} {wound.kind} on the {wound.where} from {wound.by}, since day {wound.day}. {howItHeals(wound)}
        </p>
      ))}
    {agent.illness && (
      <p className="failure">
        Has {agent.illness.text}{agent.illness.inBed && ' and has to lie down'}.
      </p>
    )}
    {agent.thought && <p className="thought">“{agent.thought}”</p>}
    {agent.currentGoal && <p>Wants to {agent.currentGoal.replace(/^to /, '')}.</p>}
    {agent.parents.length > 0 && <p>Child of {both(agent.parents)}.</p>}
    {agent.children.length > 0 && (
      <p>
        {agent.children.length === 1 ? 'Has a child' : `Has ${agent.children.length} children`}: {both(agent.children)}.
      </p>
    )}
    {agent.childWish && (
      <p>
        {agent.name} {agent.childWish}.
      </p>
    )}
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
    <p className="quiet">
      {agent.name} is {agent.look.words}
      {agent.look.trophies > 0 && `, and wears the teeth of ${agent.look.trophies === 1 ? 'an animal' : `${agent.look.trophies} animals`} they killed`}.
    </p>
    {agent.quarrels.map((quarrel) => (
      <p key={quarrel.with} className="failure">
        Quarrels with {quarrel.with} over {quarrel.over}.
      </p>
    ))}

    {agent.struggles.length > 0 && (
      <section>
        <h3>What will not leave them alone</h3>
        {agent.struggles.map((one) => (
          <div key={`${one.kind}${one.question}`} className="struggle">
            <p>
              <strong>
                {PRIVATE.includes(one.kind) ? 'Wonders' : 'Wants to find out'} {one.question}
              </strong>
              <span className="quiet">, because {one.because}</span>
            </p>
            <Tries of={one} />
            {whereItStands(one) && <p className="quiet">{whereItStands(one)}</p>}
          </div>
        ))}
      </section>
    )}

    {agent.believes.length > 0 && <p>Believes that {agent.believes.join(', and that ')}.</p>}

    <Level label="Health" value={agent.health} />
    <Level label="Energy" value={agent.energy} />
    <Level label="Contentment" value={agent.lifeSatisfaction} />

    {agent.pastStruggles.length > 0 && (
      <section>
        <h3>What they went through</h3>
        {[...agent.pastStruggles].reverse().map((one) => (
          <details key={`${one.since}${one.kind}${one.question}`} className="struggle">
            <summary>
              {one.question[0].toUpperCase() + one.question.slice(1)}
              <span className="quiet">
                {' '}
                {howItEnded(one)}
                {one.attempts.length > 1 && ` after ${one.attempts.length} tries`}
              </span>
            </summary>
            <Tries of={one} />
          </details>
        ))}
      </section>
    )}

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
