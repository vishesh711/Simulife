# SimuLife

**A living valley of AI people. They start with fire, stone tools and tents, and nobody tells them what to do next.**

![People of a village in a forest clearing on a summer day](docs/images/village.jpg)

Five people arrive in a valley. They get hungry, work, talk, quarrel, fall in love, have children, grow old and die,
and their children carry the village on.
Somebody watches clay harden by the fire and has an idea. Somebody else cannot stand the crowd any more and leaves to
start a village of their own. You watch it all live, in a 3D world in your browser.

It runs on your own computer and needs no API key. With one, an AI model decides what people do and writes what they say.

## What you can watch

<table>
  <tr>
    <td width="50%"><img src="docs/images/evening-fire.jpg" alt="Villagers sit around the fire after dark"><br><b>Evenings by the fire.</b> Everyone eats together and talks about the day they really had.</td>
    <td width="50%"><img src="docs/images/talk.jpg" alt="Two villagers talk, with a speech bubble above one of them"><br><b>People, not dots.</b> Children take after their parents. Hands, faces and legs move with what people do.</td>
  </tr>
  <tr>
    <td><img src="docs/images/wolves.jpg" alt="Four villagers stand together in front of a pack of wolves"><br><b>Wild animals.</b> Who stands, runs or steps in between depends on character and on what the village has learned.</td>
    <td><img src="docs/images/night-bear.jpg" alt="A woman holds a burning branch in front of a bear standing upright at night"><br><b>Danger at night.</b> A bear comes for the stores. Wounds take weeks to heal, and scars stay.</td>
  </tr>
  <tr>
    <td><img src="docs/images/rain.jpg" alt="Villagers sit under a big thatched roof on a rainy evening"><br><b>Weather that matters.</b> When it rains they run for a dry place, work under cover and eat under the roof they built.</td>
    <td><img src="docs/images/flood.jpg" alt="Five villagers kneel in the rain and build a wall of earth against the river"><br><b>Real trouble.</b> Floods, drought, fever, hunger, fire. They argue about what to do, fail, and learn. You can send it yourself.</td>
  </tr>
  <tr>
    <td><img src="docs/images/winter.jpg" alt="A village under deep snow"><br><b>Seasons that matter.</b> Winter means cold, hunger and footprints in the snow.</td>
    <td><img src="docs/images/two-villages.jpg" alt="A village with fields and a goat pen beside a river in the autumn rain"><br><b>Villages of their own.</b> People founded this one themselves. Up to three can stand along the river.</td>
  </tr>
</table>

Click anyone to follow them and see what is on their mind. The chronicle keeps what the villages found out, made and
went through.

| A person | The chronicle |
| --- | --- |
| ![A villager's panel with health, goal, looks and relationships](docs/images/person.jpg) | ![The chronicle with the village's discoveries and events](docs/images/chronicle.jpg) |

## Start it

You need Python 3.10 or newer, Node.js 18 or newer, and a browser with graphics acceleration.

```bash
git clone https://github.com/vishesh711/Simulife.git
cd Simulife
pip install -r requirements.txt
python api_server.py
```

The first start downloads a small model for people's memories (about 90 MB). Then open a second terminal in the same
folder:

```bash
cd Frontend
npm ci
npm run dev
```

Open <http://localhost:5173> and press **Play**.

| To | Do this |
| --- | --- |
| Look around | Drag. Scroll to move closer |
| Follow somebody | Click them, or their name on the right |
| Go to another village | Click its name above the list of people |
| Skip to the next day | Use the button next to **Play**. A day takes five minutes at 1× |
| Send weather or trouble | Open the cloud with the lightning and choose. It comes tomorrow |
| Read what has happened | Open the chronicle (the book) |
| Save, go back or begin again | Open **Worlds** (the globe). The village also saves itself every day |

## Let an AI model decide and speak

Get a free API key for [Nemotron 3.5 Super](https://build.nvidia.com/nvidia/nemotron-3.5-super-vl-120b-a12b) from
NVIDIA, and set it before you start the server:

```bash
export NVIDIA_API_KEY="your-key-here"
```

On Windows, use `$env:NVIDIA_API_KEY="your-key-here"` in PowerShell. `GROQ_API_KEY` and `OPENAI_API_KEY` work the same
way. To choose another model, or one on your own computer, copy `config.py.example` to `config.py` and change it there.

The model gets two requests per village and day: one to plan everybody's day, one to write the talks. It never decides
whether something works out. The villagers' details are sent to the service you choose. If the service fails, people
follow their habits, and the page says why.

## Learn more

- [Life in the valley](docs/life-in-the-valley.md): what people do, and why
- [How it works](docs/how-it-works.md): the code, the API, adding your own people, tests

## Licence

[MIT](LICENSE). The people are built from MakeHuman data (CC0), and the plants come from EZ-Tree (MIT). See the
[credits](Frontend/public/world/CREDITS.md).
