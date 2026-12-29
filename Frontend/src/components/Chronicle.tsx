import { X } from 'lucide-react';
import type { SimulationEvent, SimulationState, VillageState } from '@/services/api';

interface Props {
  state: SimulationState;
  events: SimulationEvent[];
  onClose: () => void;
}

const sentence = (text: string) => text[0].toUpperCase() + text.slice(1);

const howTheyGetOn = ({ name, visits, trades, promised, dispute }: VillageState['neighbours'][number]) => {
  if (dispute) return `Argues with ${name} about ${dispute}.`;
  if (promised) return `Promised ${name} to help each other whenever one runs short.`;
  if (trades) return `Trades with ${name}.`;
  return visits ? `People walk over to ${name} and back.` : `Nobody has walked over to ${name} yet.`;
};

/** The animals around a village, and what its people have learned about them. */
const Wild = ({ village }: { village: VillageState }) => {
  const feared = village.animals.filter(({ name }) => name);
  return (
    <>
      {village.sign && <p>{village.sign}.</p>}
      {feared.length > 0 && (
        <p>
          People are afraid of {feared.map(({ name, species }) => `${name} the ${species}`).join(' and ')}.
        </p>
      )}
      {village.vow && (
        <p>
          {village.vow.by} has sworn to hunt down {village.vow.name}
          {village.vow.with.length > 1 && `, together with ${village.vow.with.filter((name) => name !== village.vow!.by).join(' and ')}`}.
        </p>
      )}
      {village.lessons.length > 0 && <p>They have learned that {village.lessons.join('; that ')}.</p>}
      <ul className="entries">
        {[...village.precautions.map(({ day, text, by }) => ({ day, text, by })), ...village.dogs.map(({ day, name, owner }) => ({ day, text: `${name}, a tame wolf, stays with them`, by: owner }))].map(({ day, text, by }) => (
          <li key={text}>
            <span className="quiet">Day {day}</span>
            <span>
              {text}
              <span className="quiet">: {by}</span>
            </span>
          </li>
        ))}
      </ul>
    </>
  );
};

/** What came over a village, and what its people learned from it. */
const Ordeals = ({ village, today }: { village: VillageState; today: number }) => (
  <>
    {village.known.length > 0 && <p>They have learned to help themselves:</p>}
    <ul className="entries">
      {village.known.map(({ kind, way, day, text, by }) => (
        <li key={`${kind}${way}`}>
          <span className="quiet">Day {day}</span>
          <span>
            {sentence(text)}
            <span className="quiet">: {by}</span>
          </span>
        </li>
      ))}
      {village.roof && (
        <li>
          <span className="quiet">Day {village.roof.day}</span>
          <span>
            A big roof stands beside the fire, so that everybody can eat together in the rain
            <span className="quiet">: {village.roof.by}</span>
          </span>
        </li>
      )}
    </ul>
    {[...village.ordeals].reverse().map((ordeal) => (
      <details key={ordeal.id} open={ordeal.over === null || undefined}>
        <summary>
          <strong>{sentence(ordeal.title)}</strong>, {ordeal.over === null ? `since day ${ordeal.began}` : ordeal.over === ordeal.began ? `day ${ordeal.began}` : `day ${ordeal.began} to ${ordeal.over}`}
        </summary>
        <ul className="entries">
          {ordeal.story
            .filter(({ day }) => day < today || ordeal.over !== null)
            .map(({ day, text }) => (
              <li key={`${day}${text}`}>
                <span className="quiet">Day {day}</span>
                <span>{text}</span>
              </li>
            ))}
        </ul>
      </details>
    ))}
  </>
);

/** What has happened to these people so far. */
export const Chronicle = ({ state, events, onClose }: Props) => {
  const { villages } = state;
  const several = villages.length > 1;
  const placeOf = (village: number) => (several ? villages[village].name : '');
  // What was found out in one village and only shown to the others is told once.
  const discoveries = villages
    .flatMap(({ civilisation }) => civilisation.discoveries)
    .filter((discovery, index, all) => all.findIndex((other) => other.id === discovery.id && other.by === discovery.by) === index)
    .sort((a, b) => a.day - b.day);
  const together = villages.flatMap((village) => village.institutions.map((one) => ({ ...one, village: village.id })));
  const wild = villages.filter(
    ({ abandoned, sign, animals, lessons, precautions, dogs, vow }) => !abandoned && (sign || vow || animals.some(({ name }) => name) || lessons.length + precautions.length + dogs.length)
  );
  const troubled = villages.filter(({ abandoned, ordeals, known, roof }) => !abandoned && (roof || ordeals.length + known.length));
  const next = state.phases.find((phase) => phase.day === null);
  const failures = Object.entries(state.systemErrors);
  return (
    <aside className="panel chronicle" aria-label="Chronicle">
      <header>
        <div>
          <h2>Chronicle</h2>
          <p className="quiet">
            {state.population} living, {state.births} born, {state.deaths} died. {state.civilisation.age}.
          </p>
        </div>
        <button className="icon-button" onClick={onClose} aria-label="Close the chronicle">
          <X size={18} />
        </button>
      </header>

      <p className="quiet">
        {state.dialogue.model
          ? `${state.dialogue.model} decides what people do and writes what they say.`
          : 'People follow simple habits and say simple lines. With an AI model’s API key, they decide and speak for themselves.'}
      </p>

      {failures.length > 0 && (
        <p className="failure">
          Parts of the simulation failed: {failures.map(([system, count]) => `${system} (${count}×)`).join(', ')}. The
          server log has details.
        </p>
      )}

      <section>
        <h3>How far they have come</h3>
        <ul className="entries">
          {state.phases
            .filter((phase) => phase.day !== null)
            .map((phase) => (
              <li key={phase.title}>
                <span className="quiet">Day {phase.day}</span>
                <strong>{phase.title}</strong>
              </li>
            ))}
          {next && (
            <li>
              <span className="quiet">Next</span>
              <span>
                <strong>{next.title}</strong>
                {next.steps.map((step) => (
                  <span key={step.title} className={step.day === null ? 'step' : 'step done'}>
                    {step.title}
                    {step.day !== null && `: day ${step.day}`}
                    {step.day === null && step.waitsFor && ` (${step.waitsFor.toLowerCase()})`}
                  </span>
                ))}
              </span>
            </li>
          )}
        </ul>
      </section>

      {several && (
        <section>
          <h3>Where they live</h3>
          <ul className="entries">
            {villages.map((village) => (
              <li key={village.id}>
                <span className="quiet">Day {village.founded}</span>
                <span>
                  <strong>{sentence(village.name)}</strong>
                  {village.abandoned ? ', left behind' : `, ${village.population} people, ${village.civilisation.age}`}
                  {village.founder && (
                    <span className="quiet">
                      <br />
                      {village.founder} started it because {village.why}.
                    </span>
                  )}
                  {village.neighbours
                    .filter(({ name }) => villages.findIndex((other) => other.name === name) > village.id)
                    .map((neighbour) => (
                      <span key={neighbour.name}>
                        <br />
                        {howTheyGetOn(neighbour)}
                      </span>
                    ))}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {together.length > 0 && (
        <section>
          <h3>What they keep up together</h3>
          <ul className="entries">
            {together.map((one) => (
              <li key={`${one.village}${one.kind}`}>
                <span className="quiet">Day {one.since}</span>
                <span>
                  {sentence(one.title)}
                  {several && ` in ${placeOf(one.village)}`}
                  <span className="quiet">: {one.members.join(', ')}</span>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {wild.length > 0 && (
        <section>
          <h3>The animals around them</h3>
          {wild.map((village) => (
            <div key={village.id} className="struggle">
              {several && <p className="quiet">Around {placeOf(village.id)}</p>}
              <Wild village={village} />
            </div>
          ))}
        </section>
      )}

      {troubled.length > 0 && (
        <section>
          <h3>What came over them</h3>
          {troubled.map((village) => (
            <div key={village.id} className="struggle">
              {several && <p className="quiet">{sentence(placeOf(village.id))}</p>}
              <Ordeals village={village} today={state.day} />
            </div>
          ))}
        </section>
      )}

      {state.memorableDays.length > 0 && (
        <section>
          <h3>Days they remember</h3>
          <ul className="entries">
            {[...state.memorableDays].reverse().map((entry) => (
              <li key={`${entry.day}${entry.village}${entry.news}`}>
                <span className="quiet">Day {entry.day}</span>
                <span>
                  {entry.news}
                  {several && <span className="quiet"> ({placeOf(entry.village)})</span>}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      <section>
        <h3>What they have found out</h3>
        {discoveries.length === 0 && (
          <p className="quiet">They know fire, stone tools and tents of hide, as people did for most of our past.</p>
        )}
        <ul className="entries">
          {[...discoveries].reverse().map((discovery) => (
            <li key={`${discovery.id}${discovery.by}`}>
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

      {state.solutions.length > 0 && (
        <section>
          <h3>What they worked out</h3>
          <ul className="entries">
            {[...state.solutions].reverse().map((solution) => (
              <li key={`${solution.id}${solution.village}`}>
                <span className="quiet">Day {solution.day}</span>
                <span>
                  <strong>{sentence(solution.question)}</strong>
                  <br />
                  {solution.by} found it out by {solution.way}
                  {several && <span className="quiet"> ({placeOf(solution.village)})</span>}
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {state.unsolved.length > 0 && (
        <section>
          <h3>What nobody has solved yet</h3>
          <ul className="entries">
            {state.unsolved.map((one) => {
              const tries = `${one.attempts.length} ${one.attempts.length === 1 ? 'try' : 'tries'}`;
              const last = one.attempts[one.attempts.length - 1];
              return (
                <li key={`${one.kind}${one.question}${one.village}`}>
                  <span className="quiet">Day {one.since}</span>
                  <span>
                    <strong>{sentence(one.question)}</strong>
                    <br />
                    {one.gaveUp
                      ? `${one.by} gave up after ${tries}`
                      : one.sworn
                        ? `${one.by} will not give up, after ${tries}`
                        : `${one.by} is at it, after ${tries}`}
                    <span className="quiet">
                      . Last: {last.way}, but {last.came}
                    </span>
                  </span>
                </li>
              );
            })}
          </ul>
        </section>
      )}

      {state.beliefs.length > 0 && (
        <section>
          <h3>What they believe</h3>
          <ul className="entries beliefs">
            {state.beliefs.map((belief) => (
              <li key={`${belief.question}${belief.answer}`}>
                <span className="quiet">{sentence(belief.question)}</span>
                <span>
                  {sentence(belief.answer)}
                  <span className="quiet">: {belief.heldBy.join(', ')}</span>
                </span>
              </li>
            ))}
          </ul>
        </section>
      )}

      {state.works.length > 0 && (
        <section>
          <h3>What they made</h3>
          <ul className="entries">
            {[...state.works].reverse().map((work) => (
              <li key={`${work.day}${work.kind}${work.subject}`}>
                <span className="quiet">Day {work.day}</span>
                <span>
                  A {work.kind} of {work.subject}
                  <span className="quiet">
                    , by {work.creator}
                    {work.lost && '. Nobody remembers it any more'}
                  </span>
                </span>
              </li>
            ))}
          </ul>
        </section>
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

    </aside>
  );
};
