"""
What people can rack their brains over, and what they may try.

Five kinds: things that make every day harder and could be done better, ideas that may
become a discovery (see civilisation.py), questions nobody has an answer to, what people
have to work out with themselves, and matters of the heart. What works is not written here. It differs from world to world, and people
have to find out. struggles.py decides how that goes.
"""

from dataclasses import dataclass, field
from typing import Dict, Optional, Tuple


@dataclass(frozen=True)
class Way:
    text: str  # fits after "tries", such as "hanging the meat in the smoke"
    work: str  # the kind of work it looks like, see WORK in daily_life.py
    failed: str  # fits after "but", what goes wrong


@dataclass(frozen=True)
class Trouble:
    question: str  # fits after "wonders", such as "how to keep meat from going bad"
    because: str  # what set it off, fits after "because"
    ways: Tuple[Way, ...]
    work: Tuple[str, ...] = ()  # who does this work runs into it
    seasons: Tuple[str, ...] = ()
    needs: Optional[str] = None  # the discovery without which nobody would have the problem
    until: Optional[str] = None  # the discovery that ends it
    gains: Dict[str, float] = field(default_factory=dict)  # work that yields more once it is solved
    warmth: float = 0.0
    hard: bool = False  # takes years, and people who do not give up


# What makes every day harder

DAILY: Dict[str, Trouble] = {
    "meat": Trouble(
        "how to keep meat from going bad",
        "half of the last deer rotted before anyone could eat it",
        (
            Way("hanging strips of meat in the smoke", "craft", "the fat dripped into the fire and all of it burned"),
            Way("burying the meat in cold ground", "forage", "something dug it up in the night"),
            Way("rubbing the meat with salt from the rocks", "hunt", "the rain washed the salt off again"),
            Way("drying thin slices in the wind", "hunt", "the birds took every piece"),
        ),
        ("hunt",),
        gains={"hunt": 1.12},
    ),
    "smoke": Trouble(
        "how to get the smoke out of the tents",
        "everyone wakes up coughing",
        (
            Way("cutting a hole where the poles meet", "build", "it rained straight onto the beds"),
            Way("burning only wood that lay dry for a year", "wood", "there was far too little of it"),
            Way("moving the fire closer to the entrance", "build", "the wind blew the smoke right back in"),
        ),
        ("build", "wood"),
        until="huts",
        warmth=0.02,
    ),
    "draught": Trouble(
        "how to keep the cold wind out at night",
        "the wind finds every gap",
        (
            Way("stuffing the gaps with moss", "build", "the moss dried and fell out within days"),
            Way("piling earth against the walls", "build", "the first rain carried it away"),
            Way("hanging a second hide behind the entrance", "craft", "it was torn off in the night"),
            Way("warming stones in the fire and taking them to bed", "wood", "one of the stones burst"),
        ),
        ("build", "wood", "guard"),
        ("autumn", "winter"),
        warmth=0.03,
    ),
    "water_load": Trouble(
        "how to carry more water with every walk",
        "their shoulders hurt from all the walks to the river",
        (
            Way("carrying two skins on a pole", "water", "the pole snapped halfway up the bank"),
            Way("sewing a bigger water skin", "craft", "the seam opened and all of it ran out"),
            Way("sealing a basket with resin", "forage", "it leaked faster than anyone could walk"),
        ),
        ("water",),
        until="well",
        gains={"water": 1.15},
    ),
    "slippery": Trouble(
        "how to get down to the river without slipping",
        "someone falls on the wet bank every few days",
        (
            Way("laying flat stones into the bank", "water", "the river moved them overnight"),
            Way("driving stakes into the mud as steps", "wood", "they gave way under the first full load"),
            Way("tying a rope between the trees", "fish", "the knot came loose at the worst moment"),
        ),
        ("water", "fish"),
        gains={"water": 1.05, "fish": 1.08},
    ),
    "blunt": Trouble(
        "how to keep a blade sharp",
        "the blades go blunt after a day",
        (
            Way("grinding the edge on wet sandstone", "craft", "a piece of the edge broke off"),
            Way("warming the stone in the fire before striking it", "craft", "it shattered into splinters"),
            Way("looking for a harder stone in the mountains", "explore", "the stones there were no better"),
        ),
        ("craft", "wood"),
        until="copper",
        gains={"wood": 1.1, "craft": 1.1},
    ),
    "wet_wood": Trouble(
        "how to keep the firewood dry",
        "the wood hissed and smoked again this morning",
        (
            Way("stacking the wood bark side up", "wood", "the lowest rows stood in water"),
            Way("building a small roof over the wood", "build", "the wind lifted it off"),
            Way("standing the logs against the trees", "wood", "they fell over and rolled into the mud"),
        ),
        ("wood", "guard"),
        ("autumn", "winter", "spring"),
        gains={"wood": 1.12},
    ),
    "tracks": Trouble(
        "how to get closer to the deer",
        "the herd always hears them coming",
        (
            Way(
                "rubbing mud on the skin against the smell",
                "hunt",
                "it dried, cracked and itched, and the deer looked up",
            ),
            Way("waiting in a tree above the path", "hunt", "a whole day passed and none came by"),
            Way("walking against the wind", "hunt", "the wind turned at the last moment"),
            Way("wrapping the feet in soft hide", "hunt", "a branch cracked anyway"),
        ),
        ("hunt",),
        gains={"hunt": 1.1},
    ),
    "trap": Trouble(
        "how to catch fish while everyone sleeps",
        "they stand in the cold water for hours",
        (
            Way("weaving a basket that fish swim into", "fish", "they swam straight out again"),
            Way("damming a side arm with stones", "fish", "the current took the dam"),
            Way("leaving baited hooks of bone overnight", "fish", "the bait was gone and the hooks too"),
        ),
        ("fish",),
        gains={"fish": 1.15},
    ),
    "berries": Trouble(
        "how to have berries in winter",
        "there is nothing sweet to eat for half of the year",
        (
            Way("drying berries on warm stones", "forage", "they turned black and tasted of ash"),
            Way("covering berries with honey", "forage", "the ants found them first"),
            Way("pressing berries and fat into cakes", "craft", "the cakes went rancid"),
        ),
        ("forage", "herbs"),
        ("summer", "autumn"),
        gains={"forage": 1.12},
    ),
    "mice": Trouble(
        "how to keep the mice out of the grain",
        "there were holes in every sack",
        (
            Way("setting the grain on posts", "farm", "the mice simply climbed up"),
            Way("keeping the grain in sealed pots", "craft", "it was damp inside and the grain sprouted"),
            Way("raising a fox cub to hunt the mice", "hunt", "it ran away with a fish"),
        ),
        ("farm",),
        needs="farming",
        gains={"farm": 1.1},
    ),
    "tired_soil": Trouble(
        "how to make the tired field grow again",
        "the ears are smaller every year",
        (
            Way("spreading ash over the field", "farm", "the rain washed it into the river"),
            Way("letting half of the field rest", "farm", "only thistles grew there"),
            Way("digging fish scraps into the furrows", "farm", "the birds tore everything up again"),
            Way("leading water from the river to the field", "farm", "it drowned the seedlings"),
        ),
        ("farm",),
        ("spring", "summer"),
        needs="farming",
        gains={"farm": 1.12},
    ),
    "goats": Trouble(
        "how to stop the goats from breaking out",
        "they ate the young crops again",
        (
            Way("weaving thorns into the fence", "farm", "the goats ate the thorns"),
            Way("tying the oldest goat to a stake", "farm", "she pulled it out and led all the others away"),
            Way("raising the fence by an arm's length", "wood", "they jumped over it as if it were nothing"),
        ),
        ("farm", "wood"),
        needs="herding",
        gains={"farm": 1.08},
    ),
    "leak": Trouble(
        "how to make a roof that does not leak",
        "it dripped on the beds all night",
        (
            Way("laying the reeds twice as thick", "build", "the poles bent under the weight"),
            Way("making the roof steeper", "build", "the reeds slid down one by one"),
            Way("smearing clay over the reeds", "build", "it cracked in the sun and fell off"),
        ),
        ("build",),
        needs="huts",
        gains={"build": 1.1},
        warmth=0.02,
    ),
    "kiln": Trouble(
        "how to make the kiln hotter",
        "the metal only softens and will not run",
        (
            Way("blowing into the fire through reeds", "craft", "the reeds caught fire"),
            Way("digging the kiln into the windy slope", "craft", "the wall split from the heat"),
            Way("burning charcoal instead of wood", "wood", "most of it had turned to ash"),
        ),
        ("craft",),
        needs="copper",
        gains={"craft": 1.12},
    ),
}

# What goes wrong on the way to a discovery

IDEAS: Dict[str, Tuple[Way, ...]] = {
    "bow": (
        Way("bending a young ash branch with a cord", "craft", "it broke with a loud crack"),
        Way("shooting a straight stick from the bent branch", "hunt", "it tumbled and fell ten steps away"),
        Way("tying feathers to the end of the stick", "craft", "they came off at the first shot"),
    ),
    "sewing": (
        Way("pushing sinew through hide with a thorn", "craft", "the thorn broke at every third hole"),
        Way("boring an eye into a splinter of bone", "craft", "it split along the middle"),
        Way("lacing two hides together", "craft", "the holes tore open when anyone moved"),
    ),
    "pottery": (
        Way("shaping a bowl from river mud", "craft", "it cracked while it dried"),
        Way("setting a clay bowl close to the fire", "craft", "it burst with a bang"),
        Way("mixing sand into the clay", "water", "it crumbled between the fingers"),
    ),
    "nets": (
        Way("knotting cords into squares", "craft", "the holes were so wide that every fish got through"),
        Way("stretching a net across the stream", "fish", "the current rolled it into a ball"),
    ),
    "huts": (
        Way("setting posts into the ground", "build", "they leaned over after the first storm"),
        Way("weaving branches into a wall and covering it with mud", "build", "the mud fell off in slabs"),
        Way("talking the others into staying", "build", "they laughed and went on packing"),
    ),
    "farming": (
        Way("pushing seeds into the soil by the river", "forage", "the flood took them"),
        Way("scattering seeds on open ground", "forage", "the birds had eaten all of them by noon"),
        Way("watering a patch of grass with grain", "water", "it grew tall and carried nothing"),
    ),
    "well": (
        Way("digging down where the grass is greenest", "build", "the hole fell in on itself"),
        Way("lining the hole with stones", "build", "it stayed dry down to the bottom"),
    ),
    "herding": (
        Way("feeding a young goat by hand", "hunt", "it was gone in the morning"),
        Way("driving two goats into a thicket", "hunt", "they found the only gap in it"),
    ),
    "weaving": (
        Way("crossing threads on a frame of sticks", "craft", "the whole thing unravelled"),
        Way("hanging stones on the threads to keep them tight", "craft", "the threads snapped one after the other"),
    ),
    "copper": (
        Way("heating green stones in the kiln", "craft", "they only turned black"),
        Way("crushing the green stones before heating them", "craft", "the wind blew the powder away"),
    ),
    "wheel": (
        Way("rolling a load over round logs", "wood", "someone had to carry the logs to the front again and again"),
        Way("cutting a slice from a trunk", "wood", "it split along the grain"),
        Way("putting a pole through two slices of wood", "craft", "it jammed after ten steps"),
    ),
    "writing": (
        Way("scratching one line for every basket", "study", "a week later nobody knew what the lines meant"),
        Way("drawing a small picture for every word", "study", "the others read something quite different"),
    ),
    "bronze": (
        Way("mixing the grey stone into the copper", "craft", "it came out brittle as an old bone"),
        Way("melting both stones together at once", "craft", "they would not mix"),
    ),
    "laws": (
        Way("asking everyone what is fair", "study", "no two of them said the same"),
        Way("writing down what the old ones decided", "study", "two of the tablets said the opposite"),
    ),
    "iron": (
        Way("burying red stones in burning charcoal", "craft", "a grey sponge came out that fell to pieces"),
        Way("hammering the glowing lump", "craft", "it burst into sparks"),
        Way("blowing air into the fire for a whole day", "wood", "it was still not hot enough"),
    ),
}


# Questions without an answer


# These take years. Many try, most give up, and somebody may get there in the end.

DAILY.update(
    {
        "fever": Trouble(
            "how to bring down a fever",
            "all they could do was sit there and hold a hot hand",
            (
                Way("boiling willow bark in a pot", "forage", "it was so bitter that nobody kept it down"),
                Way("cooling the forehead with wet cloth", "water", "the heat came back within the hour"),
                Way("trying one herb after the other", "forage", "one of them gave them a rash"),
                Way(
                    "writing down which plant was given to whom",
                    "study",
                    "every one of them helped somebody and nobody twice",
                ),
            ),
            ("forage", "water", "guard"),
            needs="pottery",
            hard=True,
        ),
        "boat": Trouble(
            "how to get across the river with dry feet",
            "the best berries grow on the other side",
            (
                Way("tying three trunks together", "wood", "they turned over in the middle"),
                Way("hollowing out a trunk with fire", "craft", "it burned through at the bottom"),
                Way(
                    "stretching hides over a frame of branches", "craft", "it filled with water before it left the bank"
                ),
                Way("laying a long trunk from bank to bank", "build", "the river took it with the next rain"),
            ),
            ("fish", "explore"),
            gains={"fish": 1.1, "forage": 1.05},
            hard=True,
        ),
        "flood": Trouble(
            "how to keep the river out of the field in spring",
            "a whole corner of the field lay under water",
            (
                Way("piling up a wall of earth along the bank", "build", "the water simply went around it"),
                Way("digging a channel to lead the water away", "farm", "it filled with mud in one night"),
                Way("planting willows close together on the bank", "farm", "the goats ate the young shoots"),
            ),
            ("farm",),
            ("spring", "summer"),
            needs="farming",
            gains={"farm": 1.1},
            hard=True,
        ),
        "bread": Trouble(
            "how to bake bread that is not hard as stone",
            "the old ones can no longer chew it",
            (
                Way("leaving the dough out for a night", "farm", "it smelled sour and the mice had been at it"),
                Way("baking it under a pot in the embers", "craft", "it was black outside and wet inside"),
                Way("stirring honey into the dough", "forage", "it stuck to the stone and to everybody's hands"),
                Way("grinding the grain twice", "farm", "it took all day and tasted the same"),
            ),
            ("farm", "craft"),
            needs="farming",
            hard=True,
        ),
        "wolves": Trouble(
            "how to live near the wolves without fear",
            "there were tracks between the homes this morning",
            (
                Way(
                    "leaving bones for them at the edge of the forest", "hunt", "the next night there were more of them"
                ),
                Way("raising a cub that lost its mother", "guard", "it ran back into the forest"),
                Way("sitting still where they pass, night after night", "guard", "they knew and took another way"),
            ),
            ("guard", "hunt"),
            gains={"hunt": 1.1},
            hard=True,
        ),
        "light": Trouble(
            "how to have light at night without a fire",
            "the nights are long and the hands want something to do",
            (
                Way("burning fat in a hollow stone", "craft", "it smoked so much that everyone ran outside"),
                Way("dipping rushes into goat fat", "craft", "they were gone in a moment"),
                Way("collecting beetles that glow", "forage", "in the morning they were only beetles"),
            ),
            ("craft", "study"),
            ("autumn", "winter"),
            hard=True,
        ),
        "joints": Trouble(
            "how to ease aching hands and knees",
            "getting up takes some of them half the morning",
            (
                Way("rubbing them with warm fat and nettles", "forage", "now they burned as well"),
                Way("wrapping them in hot sand", "wood", "it helped until the sand was cold"),
                Way("stretching every morning before sunrise", "guard", "nobody else came after the second day"),
            ),
            ("build", "farm", "guard"),
            hard=True,
        ),
        "colour": Trouble(
            "how to make a blue that stays",
            "the sky is blue and nothing they make ever is",
            (
                Way("crushing blue flowers into fat", "forage", "it was grey by the evening"),
                Way("boiling cloth with berries", "craft", "it came out the colour of mud"),
                Way("letting leaves rot in a pot for days", "craft", "nobody wanted to stand anywhere near it"),
                Way("grinding a blue stone from the hills", "explore", "it fell off as soon as it was dry"),
            ),
            ("craft", "forage"),
            needs="weaving",
            hard=True,
        ),
    }
)


# What people have to work out with themselves. Who does, is decided in struggles.py.

SELF: Dict[str, Trouble] = {
    "old": Trouble(
        "how to be of use now that the years weigh on them",
        "somebody took the heavy basket out of their hands without a word",
        (
            Way("teaching the young ones what their hands still know", "craft", "they ran off after a moment"),
            Way("carrying as much as everybody else", "wood", "their back gave them no rest that night"),
            Way("getting up before everyone to light the fire", "wood", "somebody had already done it"),
            Way("telling how it was in the first winter", "study", "people had heard it before"),
        ),
    ),
    "worth": Trouble(
        "whether they are any good at anything",
        "somebody else did in a morning what takes them three days",
        (
            Way("practising where nobody can see it", "craft", "the hands did not do what the head wanted"),
            Way("doing the hardest work of the day alone", "wood", "it was only half done by evening"),
            Way("trying something they never did before", "explore", "it was no better than the last thing"),
            Way("watching the best of them for a whole day", "guard", "it looked easy, and it was not"),
        ),
    ),
    "restless": Trouble(
        "why every day feels like the one before",
        "they woke up and already knew how the day would end",
        (
            Way("walking a way they never walked before", "explore", "it led back to the same river"),
            Way("doing everything today in the wrong order", "forage", "it only took longer"),
            Way("spending the night on the hill", "guard", "it was cold, and that was all"),
            Way("carving whatever comes to mind", "craft", "it looked like everything else they carved"),
        ),
    ),
    "temper": Trouble(
        "how to stop saying things they regret",
        "they saw the other's face after they had said it",
        (
            Way("counting stones before every answer", "guard", "the word was out before the third stone"),
            Way("going off to chop wood whenever it boils up", "wood", "it was still there afterwards"),
            Way("saying one kind thing to everybody", "forage", "it sounded as if they wanted something"),
        ),
    ),
    "afraid": Trouble(
        "how to sleep without being afraid",
        "every sound in the dark is somebody coming, or somebody dying",
        (
            Way("sitting awake and giving every sound a name", "guard", "there was one that had no name"),
            Way("walking into the dark alone, ten steps further each night", "guard", "at the tenth step they ran"),
            Way("wearing themselves out until they drop", "wood", "they lay awake with aching arms"),
        ),
    ),
    "parent": Trouble(
        "how to be a good parent",
        "the child looked at them as if they had all the answers",
        (
            Way("taking the child along to work for a day", "forage", "there were tears before noon"),
            Way("carving a small animal for the child", "craft", "it broke, and so did the peace"),
            Way("being strict for once", "guard", "the child did not speak to them until dark"),
            Way("answering every single question", "study", "there were more of them than answers"),
        ),
    ),
    "grown": Trouble(
        "who they want to be when they are grown",
        "somebody asked, and they did not know",
        (
            Way("going along with the hunters", "hunt", "they sneezed at the wrong moment"),
            Way("shaping something out of clay", "craft", "nobody could tell what it was"),
            Way("standing guard like the big ones", "guard", "they fell asleep"),
            Way("finding a place nobody knows", "explore", "somebody's footprints were already there"),
        ),
    ),
    "remembered": Trouble(
        "what will be left of them one day",
        "they counted who is gone already",
        (
            Way("planting a tree that will outlive them", "farm", "a goat outlived it"),
            Way("pressing their hand into wet clay", "craft", "it cracked while it dried"),
            Way("telling their whole life to someone young", "study", "they fell asleep before the good part"),
            Way("building something without telling anyone", "build", "nobody noticed"),
        ),
    ),
}


@dataclass(frozen=True)
class Riddle:
    question: str  # fits after "wonders"
    asked: str  # how a child asks it
    looks: Tuple[Way, ...]  # `failed` is what they see, and it does not settle anything
    answers: Dict[str, Tuple[str, ...]]  # what one may come to believe -> the characters it suits


RIDDLES: Dict[str, Riddle] = {
    "dead": Riddle(
        "where people go when they die",
        "Where did they go? And when do they come back?",
        (
            Way("sitting by the river until the light is gone", "study", "nothing answered"),
            Way("sleeping where the dead one used to sleep", "guard", "there was only a dream of their voice"),
            Way("asking the oldest ones what they were told", "study", "each of them had heard something else"),
        ),
        {
            "the dead become the stars and look down on us": ("optimistic", "kind", "gentle", "curious"),
            "the dead stay near for as long as someone says their name": ("loyal", "empathetic", "protective"),
            "the dead sleep, and there is nothing after it": ("practical", "bitter", "suspicious", "stubborn"),
            "the river carries the dead to where it begins": ("wise", "patient", "adventurous"),
        },
    ),
    "stars": Riddle(
        "what the stars are",
        "Who lit all those little fires up there?",
        (
            Way("lying awake and counting the stars", "study", "they had turned before the counting was done"),
            Way("climbing the ridge to be closer to them", "explore", "they were just as far away"),
            Way("scratching their places into a flat stone", "study", "one of them had moved a week later"),
        ),
        {
            "the stars are the fires of people like us": ("curious", "adventurous", "optimistic"),
            "the stars are holes in a great hide, and light shines through": ("practical", "clever", "patient"),
            "the stars are the eyes of animals that watch us": ("suspicious", "cautious", "brave"),
        },
    ),
    "winter": Riddle(
        "why the cold comes back every year",
        "Did we do something wrong, that it is cold again?",
        (
            Way("marking every evening where the sun goes down", "study", "clouds covered it for days"),
            Way("watching which birds leave first", "explore", "some of them stayed"),
            Way("counting the moons from snow to snow", "study", "it came out as twelve, and then as thirteen"),
        ),
        {
            "the sun wanders off and has to be called back": ("optimistic", "loyal", "kind"),
            "the year is a circle, and so is everything else": ("wise", "patient", "curious"),
            "the cold comes to see who is strong": ("proud", "brave", "stubborn", "competitive"),
        },
    ),
    "river": Riddle(
        "where the river comes from",
        "Does the river never run out?",
        (
            Way("following the river upwards for a day", "explore", "it split in two, and then in two again"),
            Way("throwing a marked stick into the water", "fish", "it never came back"),
            Way("putting an ear to the ground beside the spring", "explore", "there was only a dark murmur"),
        ),
        {
            "the mountains drink the snow and give it back slowly": ("practical", "clever", "wise", "curious"),
            "something old lives under the hills and weeps": ("empathetic", "gentle", "withdrawn"),
            "the river is one great snake that bites its own tail": ("adventurous", "brave", "ambitious"),
        },
    ),
    "luck": Riddle(
        "why good people have bad luck",
        "Why did it happen to them? They were nice.",
        (
            Way("remembering what each of them did before it happened", "study", "there was no pattern in it"),
            Way("leaving a gift at the old tree", "forage", "things went neither better nor worse"),
            Way("asking those it happened to", "guard", "they did not want to talk about it"),
        ),
        {
            "nobody deserves their luck, so we have to look after each other": ("kind", "empathetic", "wise", "loyal"),
            "everything that is done comes back one day": ("patient", "optimistic", "protective"),
            "luck belongs to those who take it": ("ambitious", "proud", "bitter", "competitive"),
        },
    ),
    "dreams": Riddle(
        "what dreams are",
        "Last night I could fly. Where was that?",
        (
            Way("telling a dream to everyone right after waking up", "study", "half of it was gone in the telling"),
            Way("falling asleep with a stone in the hand", "guard", "in the dream the hand was empty"),
            Way("asking who else dreamed of the same thing", "study", "two of them had, but not in the same way"),
        ),
        {
            "in dreams we visit those who are far away": ("loyal", "gentle", "adventurous", "empathetic"),
            "dreams are only the day's leftovers": ("practical", "suspicious", "stubborn"),
            "dreams show what is still to come": ("cautious", "curious", "wise", "ambitious"),
        },
    ),
}


# Matters of the heart. {x} is the other person.

HEART: Dict[str, Trouble] = {
    "love": Trouble(
        "how to win {x}'s heart",
        "they cannot think of anything but {x}",
        (
            Way("bringing {x} the first ripe berries", "forage", "{x} shared them with everybody"),
            Way("carving a small bird for {x}", "craft", "{x} said thanks and put it away"),
            Way("making {x} laugh", "guard", "nobody laughed, least of all {x}"),
            Way("helping {x} with the heaviest work", "wood", "{x} said they could manage alone"),
            Way("singing where {x} can hear it", "study", "one note went wrong and the children giggled"),
            Way("showing {x} the most beautiful place in the valley", "explore", "it rained and {x} wanted to go home"),
            Way("telling {x} the plain truth", "guard", "{x} looked at the ground and said nothing"),
        ),
    ),
    "peace": Trouble(
        "how to live side by side with {x} again",
        "they and {x} have not said a kind word for too long",
        (
            Way("leaving the best piece of meat at {x}'s door", "hunt", "{x} gave it to the goats"),
            Way("saying sorry to {x} first", "guard", "{x} turned around and walked away"),
            Way("quietly doing {x}'s share of the work", "wood", "{x} took it as an insult"),
            Way("asking {x} what really hurt them", "study", "it ended in shouting"),
        ),
    ),
    "friend": Trouble(
        "how to find a friend here",
        "they sit by the fire with everyone and still feel alone",
        (
            Way("asking {x} to come along to work", "forage", "{x} had already promised someone else"),
            Way("telling {x} an old secret", "guard", "{x} did not know what to say"),
            Way("making a small gift for {x}", "craft", "{x} forgot it by the fire"),
        ),
    ),
    "ill": Trouble(
        "what could help {x}",
        "{x} is ill and gets no better",
        (
            Way("boiling willow bark for {x}", "herbs", "{x} could not keep it down"),
            Way("sitting with {x} all night", "guard", "the fever stayed"),
            Way("looking for a root the old ones spoke of", "herbs", "nobody could say what it looked like"),
            Way("feeding {x} broth, spoon by spoon", "forage", "{x} would not eat"),
        ),
    ),
    "grief": Trouble(
        "how to go on without {x}",
        "{x} is dead",
        (
            Way("doing the work that {x} always did", "wood", "it only made the gap bigger"),
            Way("talking to {x} as if they were still here", "study", "the silence afterwards was worse"),
            Way(
                "carrying a stone up to where {x} liked to sit",
                "explore",
                "the view was the same, and that was the worst of it",
            ),
            Way("giving away what belonged to {x}", "guard", "it felt wrong, and by evening everything was back"),
        ),
    ),
    "child": Trouble(
        "why no child comes",
        "they have hoped for a child for so long",
        (
            Way("drinking a tea of red clover", "herbs", "nothing changed"),
            Way("asking the oldest woman for advice", "study", "she only told them to wait"),
            Way("tying a ribbon to the old tree with {x}", "forage", "another moon passed for nothing"),
        ),
    ),
    "home": Trouble(
        "how to get a roof of their own",
        "they want a door they can close behind them",
        (
            Way("setting the corner posts of a hut", "build", "one of them had rotted at the bottom"),
            Way("raising the walls of a hut", "build", "the rain brought a wall down in the night"),
            Way("tying the roof of a hut", "build", "the wind took half of it"),
            Way("felling straight trunks for a hut", "wood", "the best one split"),
        ),
        needs="huts",
    ),
}


def in_first_person(text: str) -> str:
    """The same in the first person."""
    text = (
        text.replace("of their own", "of my own")
        .replace("weigh on them", "weigh on me")
        .replace("left of them", "left of me")
    )
    return text.replace("they are", "I am").replace("they want", "I want").replace("they regret", "I regret")
