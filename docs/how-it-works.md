# How it works

```
data/agent_configs/*.json     the first five people
        │
simulife/                     the simulation (Python): works out one day at a time
        │
api_server.py                 runs the clock, saves every day, answers the page on port 8000
        │
Frontend/                     the 3D world (React, three.js): shows the day everyone is living
```

The engine works out a whole day at once: who works where, who meets whom, what is said, which animal comes by. The page
then plays that day hour by hour, so everybody watching sees the same moment. Nothing on the page is made up there. If
the server is not running, the page says so.

## One day in the engine

`SimulationEngine.run_day` in `simulife/engine/simulation_loop.py` runs the 29 systems, one after the other. A system
that fails is noted in `system_errors`, and the others carry on.

| What | Files in `simulife/engine/` |
| --- | --- |
| The world, its weather and events | `world_state`, `environmental_system`, `advanced_events` |
| What weather and trouble do to people, and what they do about it | `hardships`, `skies`, `ordeals` |
| A day of work, meetings and talks | `daily_life`, `decision_maker`, `dialogue_writer` |
| Food and trade | `resource_system`, `economic_emergence_system` |
| Discoveries | `civilisation`, `technology_system` |
| What someone can do and is known for | `skill_system`, `specialization_system`, `purposes` |
| What goes on inside people | `struggles`, `troubles`, `emotional_complexity_system`, `character` |
| Love, children and homes | `love_romance_system`, `households`, `family_bonds_system` |
| Quarrels and peace | `conflict_system` |
| What people start and keep up together | `community`, `undertakings`, `institutions`, `settlements`, `neighbours`, `newcomers` |
| Culture | `cultural_system`, `cultural_artifacts`, `cultural_movements_system`, `generational_culture_system`, `group_dynamics`, `memorable_days` |
| Animals and wounds | `wild_animals`, `beasts` |
| What people look like | `appearances` |
| Growing old, illness and death | `mortality_system`, `genetic_disease_system` |
| When there are many people, or too little of something | `population_dynamics`, `population_pressure_system`, `crisis_response_system` |
| The six phases of a village | `phases` |
| Saving and loading | `savegame` |

`simulife/agents/` holds the people themselves: `lifespan` (how fast they age: `DAYS_PER_YEAR`), `base_agent` (who they are), `memory_manager` (what they remember, found
again by meaning), `reproduction` (pregnancies and what children inherit) and `llm_integration` (the AI services).

## Add your own people

Put a file such as `data/agent_configs/mira.json` next to the others, then begin a new world.

```json
{
  "name": "Mira",
  "age": 25,
  "gender": "female",
  "traits": ["creative", "social"],
  "goals": ["learn to weave"],
  "current_goal": "learn to weave",
  "relationships": { "Lara": "friend" },
  "skills": { "crafting": 0.6 }
}
```

The five existing files show what else can be set. A world that is already running keeps the people it has.

## Run it without the page

```bash
python main.py --days 10
```

`--interactive` lets you type commands such as `run 5`, `status`, `agent Lara` and `save my-world`. `--load my-world`
continues a save, and `--help` lists the rest.

## The API

While no world is loaded, the data addresses answer `503` with the reason. With the server running,
<http://localhost:8000/docs> lets you try each one.

| Address | What it does |
| --- | --- |
| `GET /api/simulation` | The world, its villages, discoveries and phases |
| `GET /api/agents` | Everyone alive |
| `GET /api/day` | What everyone does and says today, by the hour |
| `GET /api/events?limit=20` | What has happened, newest first |
| `GET /api/wellbeing`, `GET /api/milestones` | Health, couples and pregnancies; the phases reached |
| `POST /api/control/start`, `pause` or `step` | Runs or stops the clock, or skips to the next day |
| `POST /api/send/{what}` | Sends weather or trouble for tomorrow, such as `rain` or `flood`. `canSend` in `GET /api/simulation` lists what is possible now |
| `POST /api/control/day-length/{seconds}` | How long a day takes to watch, from 20 to 900 seconds |
| `GET /api/saves`, `POST /api/saves` | Lists the saves; saves this world under a name |
| `POST /api/worlds/open`, `POST /api/worlds/new` | Opens a save; begins a new world |
| `WebSocket /ws` | Says when there is something new to fetch |

To run the server and the page on different addresses, set `SIMULIFE_CORS_ORIGINS` (where the page is) for the server and
`VITE_API_URL` (where the server is) for the page.

## The page

`Frontend/src/components/` holds the panels, and `Frontend/src/services/api.ts` fetches the data. The world is in
`Frontend/src/world/`:

| What | Files |
| --- | --- |
| The scene, camera, names and clicks | `World.ts` |
| Where everyone is and what they do at any hour | `schedule.ts`, `encounters.ts`, `layout.ts` |
| People: bodies, faces, clothes, movement | `people.ts`, `looks.ts`, `poses.ts` |
| Animals and fur | `animals.ts`, `fur.ts` |
| Huts, wells, fields and tools | `village.ts` |
| Land, water, plants, sky, seasons | `terrain.ts`, `nature.ts`, `sky.ts`, `season.ts`, `sunlight.ts`, `noise.ts` |
| The look of the picture | `film.ts` |

The finished 3D models are in `Frontend/public/world/`. `tools/build_people.py` and `tools/build_animals.py` made them.
You only need these to change how people or animals look; each file says at the top how to run it.

## Check your changes

```bash
pip install -e ".[dev]"
```

```bash
python -m pytest
```

```bash
cd Frontend && npx tsc -p tsconfig.app.json --noEmit && npm run lint && npm run build
```

GitHub runs the same checks on every push, and also a real 10-day simulation. New Python code in `tests/` and
`api_server.py` is formatted with `black` and `isort`.
