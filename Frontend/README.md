# SimuLife Frontend

The live 3D village: a realistic valley where the simulation's agents are people who walk, work, talk and sleep.

## What you see

- **The world** - Village, forest, river, fields and mountains, with day and night, the engine's seasons and its weather
- **The people** - Everyone does what the engine decided for them, and says what it wrote, at the same moment for every viewer
- **A person** - Click someone to follow them and see their health, mood, goal, relationships, skills and memories
- **Conversation** - Speech bubbles, and the talk so far in the corner
- **Chronicle** - Population, events and milestones
- **Controls** - Play, pause, skip to the next day, and speed

## Technology Stack

- **React 18** with TypeScript
- **Vite** for fast development and building
- **Tailwind CSS** for styling
- **shadcn/ui** component library
- **React Query** for efficient data fetching and caching
- **three.js** for the 3D world, with trees from **EZ-Tree**
- **WebSockets** for real-time updates

## Getting Started

### Prerequisites

- Node.js 18+ and npm
- SimuLife backend server running on port 8000

### Installation

1. Install dependencies:
   ```bash
   npm install
   ```

2. Start the development server:
   ```bash
   npm run dev
   ```

3. Open your browser to [http://localhost:5173](http://localhost:5173)

### Backend Connection

The frontend connects to the SimuLife API server at `http://localhost:8000`. Make sure the backend is running:

```bash
# In the main SimuLife directory
python api_server.py
```

## API Endpoints

The frontend connects to these backend endpoints:

- `GET /api/simulation` - Current simulation state
- `GET /api/agents` - All living agents
- `GET /api/day` - What everyone does and says during the current day
- `GET /api/events` - Recent simulation events
- `GET /api/wellbeing` - Health, couples, pregnancies, life purpose
- `GET /api/milestones` - Every milestone, with the day it was reached
- `POST /api/control/{action}` - Control simulation (`start`, `pause`, `step`)
- `POST /api/control/day-length/{seconds}` - How long one day takes to watch
- `WebSocket /ws` - Announces when there is new data to fetch

While no simulation is loaded, the data endpoints answer `503` with the reason. There is no sample data.

## Development

### Scripts

- `npm run dev` - Start development server
- `npm run build` - Build for production
- `npm run preview` - Preview production build
- `npm run lint` - Lint code

### Environment Variables

Create a `.env` file for custom API URLs:

```env
VITE_API_URL=http://localhost:8000
VITE_WS_URL=ws://localhost:8000/ws
```

## Project Structure

```
src/
├── components/          # VillageView (the page), WorldCanvas, PersonPanel, Chronicle
│   └── ui/             # Base UI components (shadcn/ui)
├── services/api.ts     # SimuLife API integration
└── world/
    ├── World.ts        # Renderer, camera, labels and clicks
    ├── layout.ts       # Where everything is, and how people walk there
    ├── schedule.ts     # Turns the engine's day into where everyone is at any hour
    ├── poses.ts        # Body language
    ├── people.ts       # Bodies and tools
    └── terrain.ts, nature.ts, village.ts, sky.ts, season.ts, noise.ts
public/world/           # Models and textures (see CREDITS.md)
```

The people's models are built by `tools/build_people.py`.

## Contributing

1. Fork the repository
2. Create a feature branch
3. Make your changes
4. Test thoroughly
5. Submit a pull request

## License

Part of the SimuLife project. See the main project for license information.
