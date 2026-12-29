# 🌍 SimuLife: Multi-Agent LLM Simulation

> *A persistent virtual world populated by AI agents with personalities, emotions, and memory*

SimuLife is an ambitious simulation where AI agents live, learn, form relationships, build societies, and evolve over time. Watch as digital civilizations emerge from simple interactions between autonomous agents powered by Large Language Models.

## ✨ What Makes SimuLife Special

🧠 **Intelligent Agents**: Each agent has personality traits, emotions, goals, and vector-based memory (FAISS)  
🤝 **Emergent Relationships**: Agents form friendships, rivalries, families, and factions organically  
🏛️ **Society Building**: Watch factions, belief systems, customs, and governance structures emerge  
⏰ **Persistent Evolution**: The world runs continuously, with agents aging, learning, and changing  
💾 **Full Persistence**: Save and reload entire civilizations, including agent memories and world state  
🎭 **Rich Interactions**: Agents negotiate, debate, collaborate, and build culture through language  

## 🧬 Core Architecture

### Agent System
Each agent is a complete AI entity with:
- **Identity**: Name, age, personality traits, values
- **Memory**: FAISS vector store for experiences, relationships, reflections
- **Emotions**: Dynamic emotional states that affect decision-making
- **Goals**: Personal objectives that drive behavior
- **Relationships**: Complex social networks with other agents
- **Skills & Beliefs**: Evolving capabilities and worldview

### World Simulation
- **Time Progression**: Day/night cycles, seasons, years
- **Environment**: Dynamic weather, resources, multiple locations
- **Events**: Random world events that affect all agents
- **Persistence**: Complete world state saved to disk

### Memory & Learning
- **Vector Memory**: Semantic search through past experiences
- **Reflection System**: Agents contemplate and learn from experiences
- **Relationship Tracking**: Dynamic social network evolution
- **Cultural Memory**: Shared beliefs and customs emerge organically

## 🚀 Quick Start

### Installation

```bash
# Clone the repository
git clone https://github.com/yourusername/simulife
cd simulife

# Install dependencies
pip install -r requirements.txt

# Run your first simulation
python main.py --days 5
```

Python 3.10 or newer is required. The first run downloads a small text-embedding model (about 90 MB), so it needs an internet connection.

### Watch the village live

Start the server from the project folder:

```bash
python api_server.py
```

Then, in a second terminal (needs Node.js 18 or newer):

```bash
cd Frontend
npm ci
npm run dev
```

Open http://localhost:5173 in a browser with graphics acceleration. The village starts paused on its first morning.
Press **Play** to watch everyone work, meet and talk. Drag to look around, scroll to move closer, and click a person to
follow them. A day takes five minutes at normal speed.

### Saving worlds

The village is saved every day by itself, and continues where it was when you start the server again. Open **Worlds**
(the globe) to save it under a name, go back to a saved world, or begin a new one. The world you leave is kept as
"Previous world". A save holds everything: people, memories, relationships, pregnancies, groups and discoveries, so a
world goes on exactly as if you had never left. API keys are never saved.

Saves are folders in `data/saves`. Delete a folder to delete that save. Saves made by earlier versions did not hold
the whole world and can no longer be opened.

### A civilisation from nothing

The people start as a small band of gatherers with fire, stone tools and tents of hide. Nothing else is given to them.
Whoever hunts, digs, builds or watches the sky gets ideas from that work, and one day somebody works something out: the
bow, pottery, huts, farming, the well, herding, weaving, copper, the wheel, writing, laws, bronze and iron. Each step
follows from earlier ones, as it did in human history, and changes how they live and what stands in the village.
The Chronicle lists what they have found out, who did it, and when people did the same in our own past. The path from
the bow to iron takes about a year of village time, where real people needed tens of thousands of years.

Dates are what archaeologists currently think. Some early ones, such as the first bows, are still debated.
`simulife/engine/civilisation.py` holds the whole path.

What people do and say comes from the simulation. Without a language model, their lines are composed from their real
goals, moods, relationships and work.

### From travellers to a people

The village moves through six phases: a band of travellers, makers, couples, families, one people, neighbours. A phase
begins when its steps have really happened, such as the first wedding, the first hut or a child born here turning one.
The Chronicle shows the days they happened and what comes next. The last phase begins once some of them have started a
village of their own and the two villages visit each other. In some worlds nobody ever wants that.

### What they start by themselves

Nothing here is planned. A wish grows in somebody out of their own life, they ask the others face to face, and everyone
decides for themselves. If too few agree, nothing comes of it.

- **Villages of their own**: an old grudge, too many people around one fire or a restless heart can make someone want to
  leave. If enough come along, they set out in spring with what they know and what they can carry, and begin again with
  tents further down the river. Up to three villages can stand there. One that becomes too small is given up.
- **What they keep up together**: a council that sits down with those who quarrel, lessons for the children, healers,
  stones for the dead and an autumn feast. Each one starts because somebody missed it, and ends when nobody carries it on.
- **Neighbours**: people walk over to see friends, or to ask for what runs short, and stay the night. Out of these visits
  come trade, teaching, promises, disputes and marriages.
- **What they live for**: the work people keep doing and what happens to them can give their life a direction, such as
  healing, building or roaming. It draws them to certain work and wishes.
- **Days they remember**: a winter that took nobody, the last tent, a first grandchild. People make songs about them.

Once there is more than one village, their names appear above the list of people. Click one to fly there.

### What will not leave them alone

People question things. What they try can go wrong, and then they think again.

- **Everyday problems**: meat rots, the roof leaks, the wolves come close. Somebody it happens to starts to think about it, tries something where everyone can see it, and mostly fails. A solution makes life easier for the whole village. Some problems take years.
- **Asking for help**: after a few failures most people ask somebody who is close to them or knows the work. Proud and withdrawn people wait longer.
- **Giving up, or not**: every failure costs will, and character decides how much. Some give up, and somebody else may go on from what they had already tried. A few swear never to give up.
- **Questions nobody can answer**: what the stars are, where the dead go. People come to believe something that suits them, tell others about it and disagree.
- **Themselves**: whether they are any good, how to grow old, how to be a good parent, how to stop being afraid.
- **Love and family**: they court in ways one can watch, and get their hearts broken. Both partners decide whether they want a child, and talk about it if only one does. Huts belong to the people who live in them, and one can build one's own.

Click a person to see what is on their mind, every try and what came of it. The chronicle lists what the village worked out, what nobody has solved yet, and what people believe. With an AI model, people have their own ideas about what to try, what to believe and when they have had enough. Whether a try works is never the model's choice.

### Life leaves its marks

- **Learning**: people get better at the work they do, faster next to somebody who knows it well. Whoever keeps doing
  the same work becomes known for it, as the hunter, the healer or the storyteller.
- **Quarrels**: two people can fall out over a borrowed knife or who decides for everyone. Then they avoid each other
  or speak sharply, until they make peace or a friend helps them. A quarrel that lasts too long ends the friendship.
- **Loss**: a death is mourned by those who were close.
- **Stories and things**: people sing, tell, paint, carve and weave what happened to them. A song nobody passes on is
  lost with the last person who knew it.
- **Character**: a birth, a loss, a quarrel or a great discovery can change who someone is. The same loss may leave one
  person bitter and another gentle, depending on who they were before. This takes a year or more between changes. With
  an AI model, it decides who they become.

Click a person to see what they are known for, whom they quarrel with and how life changed them. The Chronicle lists
what the villages have made.

### The animals around them

Wolves, bears, lions, wild boars and snakes live around every village, move with the seasons and get hungry.

- **Meetings**: only people who are out there meet them. What someone does then depends on their character, their
  fears and what the village has learned: stand, shout, throw, back away, run, freeze, climb, or step in front of
  somebody they love. Running from wolves makes it worse, and so does shouting at a boar. Nobody knows that at first.
- **Wounds**: a deep one keeps people in bed for weeks, with a healer beside them. It can turn hot, and it can kill.
  Scars stay.
- **What it does to people**: fear keeps them away from a place, courage changes how others see them, and an animal that
  hurt somebody gets a name. Somebody may swear to hunt it down.
- **What they do about it**: after enough has happened, they stop going out alone, keep fires burning all night, build
  a fence of thorns, or raise a wolf cub.

Everybody also looks like somebody. Children take after their parents, hair turns grey, a hungry winter shows, and
clothes follow the season. Click a person to read what they look like.

### Let an AI model decide and speak for them

Get a free API key for [Nemotron 3.5 Super](https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b) from
NVIDIA, and set it before you start the server:

```bash
export NVIDIA_API_KEY="your-key-here"
```

On Windows, use `$env:NVIDIA_API_KEY="your-key-here"` in PowerShell. `GROQ_API_KEY` and `OPENAI_API_KEY` work the same
way, and `config.py.example` shows how to choose another model or one on your own computer.

Every morning, one request lets the model decide what each person does: their work, whom they look for at noon, and
sometimes a new aim in life. Click someone to read what they were thinking. People can only do what they already know
how to do. When food, water or firewood run low, some have to go and get it, so a bad decision cannot end the village.

A second request writes the day's talks, knowing everyone's character, mood, goals, work and memories of each other.
What people take away from a talk becomes a memory, and can bring them closer or drive them apart. The villagers'
details are sent to the service you choose. If it fails, people fall back to habit and simple lines, and the page says why.

### Tests

```bash
pip install -e ".[dev]"
python -m pytest
```

## 📚 Documentation

**New to SimuLife?** Check out our comprehensive documentation:

- **🚀 [Quick Start Guide](QUICK_START_GUIDE.md)** - Get running in 5 minutes (no API keys needed!)
- **📋 [Development Log](DEVELOPMENT_LOG.md)** - Complete phase-wise development progress and current capabilities  
- **📁 [Documentation System](docs/README.md)** - Organized docs with templates for tracking development

**Key Points:**
- ✅ **Works immediately** without any API keys using intelligent MockLLMProvider
- 🔧 **Optional LLM integration** with NVIDIA, Groq or OpenAI, which then decides what people do and writes what they say
- 📈 **5/9 development phases complete** with sophisticated agent behaviors
- 🧬 **Reproduction system** with genetic inheritance and family trees
- 🎭 **Advanced events** including cultural, political, and discovery mechanics

### Basic Usage

```bash
# Run a 10-day simulation
python main.py --days 10

# Run in interactive mode
python main.py --interactive

# Load a previous simulation
python main.py --load my_save --days 5

# Disable verbose output
python main.py --no-verbose --days 20
```

## 📁 Project Structure

```
simulife/
├── agents/                    # Agent system
│   ├── base_agent.py         # Core agent class
│   ├── memory_manager.py     # FAISS-based memory
│   └── __init__.py
├── engine/                    # Simulation engine
│   ├── simulation_loop.py    # Main simulation loop
│   ├── world_state.py        # World management
│   └── __init__.py
└── __init__.py

data/
├── agent_configs/             # Agent configuration files
│   ├── lara.json             # Sample agent: Lara (curious mage)
│   ├── aedan.json            # Sample agent: Aedan (protective brother)
│   ├── kara.json             # Sample agent: Kara (ambitious rival)
│   ├── nyla.json             # Sample agent: Nyla (wise healer)
│   └── theron.json           # Sample agent: Theron (young explorer)
└── saves/                    # Simulation save files

main.py                       # Main entry point
requirements.txt              # Dependencies
README.md                     # This file
```

## 🎮 Interactive Commands

When running with `--interactive`, you can use these commands:

- `run [days]` - Run simulation for N days (default: 1)
- `status` - Show current world status
- `agent <name>` - View detailed agent information
- `save <name>` - Save current simulation state
- `quit` - Exit simulation

## 🧪 Sample Agents

SimuLife comes with 5 pre-configured agents to get you started:

- **Lara**: A curious and ambitious mage seeking ancient knowledge
- **Aedan**: Lara's protective brother, focused on family and security  
- **Kara**: An ambitious rival with political aspirations
- **Nyla**: A wise healer who maintains community balance
- **Theron**: A young explorer seeking adventure and discovery

Each agent has unique traits, goals, relationships, and starting memories that create interesting dynamics.

## 📊 What Emerges Over Time

As your simulation runs, you'll witness:

### 🤝 Relationship Evolution
- Strangers become friends or rivals
- Romance and family formation
- Political alliances and conflicts
- Mentorship and knowledge transfer

### 🏛️ Society Formation  
- **Factions**: Groups form around shared goals or ideologies
- **Beliefs**: Agents develop shared worldviews and explanations
- **Customs**: Repeated behaviors become traditions
- **Leadership**: Natural leaders emerge and gain followers

### 🎭 Cultural Development
- **Mythology**: Agents create stories to explain world events
- **Values**: Collective moral and ethical systems develop
- **Knowledge**: Information spreads and evolves through the population
- **Conflict**: Disagreements lead to debates, negotiations, or conflicts

### 📈 Long-term Evolution
- Population growth through agent reproduction
- Technology and skill development
- Geographical expansion and territory claims
- Multi-generational storytelling and memory

## ⚙️ Configuration

### Creating New Agents

Create a JSON file in `data/agent_configs/`:

```json
{
  "id": "agent_006",
  "name": "YourAgent",
  "age": 25,
  "traits": ["creative", "social", "determined"],
  "goals": ["master artistry", "build community"],
  "current_goal": "master artistry",
  "emotion": "excited",
  "location": "village_center",
  "relationships": {
    "Lara": "friend"
  },
  "skills": {
    "artistry": 0.8,
    "social": 0.6
  }
}
```

### Simulation Settings

Modify these parameters in `main.py` or the simulation engine:

- `tick_delay`: Time between simulation steps
- `interactions_per_day`: How many interactions each agent can have
- `save_interval`: Auto-save frequency
- Memory retention and importance thresholds

## 🛠️ Advanced Features (Coming Soon)

### LLM Integration
- Connect to OpenAI GPT-4, Claude, or Groq for enhanced decision-making
- Natural language conversations between agents
- Dynamic goal and personality evolution

### Agent Reproduction & Genetics
- Agents can form families and have children
- Trait inheritance and genetic combination
- Multi-generational dynamics and family trees

### Advanced Society Features
- Economic systems and resource management
- Complex political structures and governance
- War, diplomacy, and territorial expansion
- Technology development and knowledge trees

### Visualization & Analysis
- Real-time network graphs of relationships
- Timeline visualization of major events
- Population statistics and demographic analysis
- Interactive world map and agent tracking

## 🤝 Contributing

SimuLife is an open-source project! Contributions are welcome:

1. **Fork the repository**
2. **Create a feature branch**: `git checkout -b feature/amazing-feature`
3. **Make your changes** and add tests
4. **Commit your changes**: `git commit -m 'Add amazing feature'`
5. **Push to the branch**: `git push origin feature/amazing-feature`
6. **Open a Pull Request**

### Areas for Contribution
- LLM integration modules
- New agent behaviors and decision-making logic
- Visualization and analysis tools
- Performance optimizations
- Documentation and examples
- Agent reproduction and genetics system
- Web interface for simulation control

## 📜 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

## 🌟 Inspiration & Vision

SimuLife is inspired by:
- **The Sims** + **Civilization** gameplay
- **Westworld** and **Ex Machina** AI consciousness themes  
- **Academic research** in multi-agent systems and emergent behavior
- **Conway's Game of Life** and cellular automata

Our vision is to create a platform for:
- **AI Research**: Study emergent behavior and social dynamics
- **Storytelling**: Generate rich narratives from agent interactions
- **Education**: Teach concepts of sociology, psychology, and AI
- **Entertainment**: Watch fascinating digital worlds unfold
- **Experimentation**: Test theories about society and human behavior

## 🎯 Roadmap

### Phase 1: Foundation ✅
- [x] Core agent system with memory
- [x] Basic simulation loop
- [x] World state management
- [x] Save/load functionality
- [x] Interactive mode

### Phase 2: Intelligence 🚧
- [ ] LLM integration for decision-making
- [ ] Natural language agent conversations
- [ ] Advanced memory summarization
- [ ] Dynamic personality evolution

### Phase 3: Society 🔮
- [ ] Agent reproduction and families
- [ ] Economic systems
- [ ] Complex faction politics
- [ ] Cultural evolution tracking

### Phase 4: Interface 🔮
- [ ] Web-based simulation viewer
- [ ] Real-time visualization
- [ ] Agent behavior analytics
- [ ] Scenario editor

---

**Start your digital civilization today!** 🌍

```bash
python main.py --interactive
```

*Watch as consciousness emerges from code...*