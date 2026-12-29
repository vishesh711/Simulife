"""
The great troubles that come over a village, and what people may do about them.

What helps is not written here. It differs from world to world, and people have to find
out, while the water rises. They argue, follow whoever convinces them, and see for
themselves. How that goes is decided in hardships.py.
"""

from dataclasses import dataclass
from typing import Dict, Tuple

RITE = "rite"  # what soothes people, and changes nothing about the river


@dataclass(frozen=True)
class Way:
    id: str
    text: str  # fits after "is for", such as "piling up a wall along the bank"
    does: str  # fits after a name
    did: str  # fits after "I"
    act: str  # what the page shows
    place: str
    hands: float  # which share of the grown-ups it takes
    says: str  # how somebody argues for it
    helped: str  # what people see when it works
    failed: str  # and when it does not
    lasting: str = ""  # what stays when it has worked, as people would say it
    draws: Tuple[str, ...] = ()  # the characters who think of it


@dataclass(frozen=True)
class Kind:
    title: str
    comes: Tuple[str, ...]  # the news, for {who}
    alarm: Tuple[Tuple[str, str], ...]  # what people do before anything is agreed: ("does", act)
    ways: Tuple[Way, ...]
    over: Tuple[str, ...]  # the news when it is over
    doubts: Tuple[str, ...]  # what whoever is against it says
    dread: Tuple[str, ...]  # how people open the talk about it
    mark: str  # fits after "since"


KINDS: Dict[str, Kind] = {
    "flood": Kind(
        "the flood",
        ("The river has left its bed and is coming towards the homes", "{who} woke up because the water had reached the first tents"),
        (("stares at the rising water", "look"), ("carries their own things to a dry place", "haul"), ("pushes sticks into the mud to see how fast the water rises", "tend")),
        (
            Way("dyke", "piling up a wall of earth and stones along the bank", "piles up earth and stones along the bank", "piled up earth and stones against the river", "dam", "river", 0.7, "If we do not stop it at the bank, we stop it nowhere. Stones first, then earth.", "the wall held, and the water stayed on the other side", "the river went through the wall as if it were not there", "A wall of earth and stones keeps the river out", ("brave", "stubborn", "protective", "practical")),
            Way("ditch", "digging a ditch that leads the water around the homes", "digs a ditch around the homes", "dug a ditch for the water", "dig", "village_center", 0.6, "Water goes where it is easy. Then let us make it easy for it, over there.", "the water found the ditch and ran past the homes", "the ditch filled up and ran over within the hour", "A ditch leads high water around the homes", ("curious", "wise", "patient", "practical")),
            Way("slope", "carrying the stores up the slope", "carries baskets up the slope", "carried the stores up the slope", "haul", "mountains", 0.6, "Leave the river to the river. We save the food and the hides, and wait up there.", "what mattered was dry when the water came", "half of it slid back down with the mud", "The stores stand up on the slope, where no water reaches them", ("cautious", "gentle", "loyal")),
            Way(RITE, "giving the river something so that it calms down", "gives the river a gift and asks it to go back", "asked the river to go back", "plead", "river", 0.4, "It is angry. My grandmother gave it the best fish she had, and it went back.", "the water stood still for a while", "the river took the gift and went on rising", "Every spring they give the first fish back to the river", ("empathetic", "suspicious", "optimistic", "withdrawn")),
        ),
        ("The river is back in its bed. Mud is everywhere", "The water has gone down. They find fish between the tents"),
        ("And when it comes over that, what then?", "That is a lot of work for something that will not hold.", "You have never even seen the river like this."),
        ("Look at it. By tonight it is in our beds.", "It has never been this high. Not that I remember."),
        "the flood",
    ),
    "drought": Kind(
        "the drought",
        ("It has not rained for so long that the river is only a trickle", "The grass is yellow and the river shows its stones. Nobody remembers the last rain"),
        (("looks at the sky for a cloud", "look"), ("counts the full water skins", "tend"), ("digs up a root and finds it dry", "dig")),
        (
            Way("seep", "digging for water where the river used to run", "digs for water in the dry river bed", "dug for water in the river bed", "dig", "river", 0.4, "The river has not gone away. It has gone down. We only have to follow it.", "the hole filled with cool brown water", "they found stones, and under the stones more stones", "A deep hole in the river bed gives water even in dry months", ("stubborn", "curious", "practical", "patient")),
            Way("spring", "looking for a spring in the mountains", "climbs up to look for a spring", "looked for a spring up in the mountains", "explore", "mountains", 0.3, "Where do the goats drink? They are not thirsty. I want to know where they go.", "somebody heard it before they saw it: water, running out of the rock", "every stream up there was as dry as down here", "They know a spring in the mountains that never runs dry", ("adventurous", "restless", "brave")),
            Way("sips", "letting everybody drink only three times a day", "measures out the water, one bowl for each", "measured out the water", "tend", "village_center", 0.25, "What we have is enough if nobody takes more than the others. One bowl. For me too.", "the skins were still half full in the evening", "somebody always was thirsty in the night, and the skins were empty in the morning", "In dry months everyone drinks from the same small bowl", ("wise", "cautious", "suspicious", "loyal")),
            Way(RITE, "dancing until it rains", "dances and calls for rain", "danced for the rain", "plead", "village_center", 0.7, "The sky does not know that we are here. So we have to be loud.", "a cloud came over the mountains and looked at them", "the sky stayed as blue as before", "They dance when the rain is late", ("optimistic", "empathetic", "restless")),
        ),
        ("It rains, and everybody stands outside with an open mouth", "The river is talking again. The dry months are over"),
        ("And while we do that, we get even thirstier.", "We did that yesterday, only with other words.", "Your tongue is dry from talking."),
        ("The children asked for water in the night. I had none.", "Three more days like this, and we have to leave here."),
        "the drought",
    ),
    "frost": Kind(
        "the great cold",
        ("The cold has become so hard that trees burst in the night", "A cold has come that nobody knew. The breath freezes on the hides"),
        (("rubs snow on white fingers", "tend"), ("puts everything on that they own", "tend"), ("counts what is left of the firewood", "look")),
        (
            Way("together", "sleeping all in one place, close together", "carries hides together for one big bed", "helped to make one big bed for all", "haul", "village_center", 0.4, "One body freezes. Ten bodies are a fire. I do not care who snores.", "in the morning it was almost warm under the hides", "nobody slept, and the ones at the edge froze all the same", "In the worst cold they all sleep in one place", ("kind", "loyal", "gentle", "optimistic")),
            Way("bigfire", "keeping a big fire going day and night", "drags wood to the big fire", "dragged wood to the big fire", "wood", "forest", 0.5, "A fire that never goes out. We take turns, and nobody sleeps through it.", "even the snow around the fire melted", "it ate more wood than all of them could carry", "A big fire burns day and night when it freezes hard", ("practical", "protective", "brave")),
            Way("moss", "stuffing every gap with moss and hanging a second hide", "stuffs moss into every gap", "stuffed the gaps with moss", "tend", "village_center", 0.4, "The cold comes in by the same holes every night. I know each of them by name.", "for the first time the water did not freeze beside the bed", "the moss was frozen by morning, and so were they", "In autumn they stuff every gap with moss", ("patient", "wise", "curious", "cautious")),
        ),
        ("The ice drips from the branches. The great cold is over", "Somebody took off a hide today. It is getting warmer"),
        ("I am too cold to argue. But it will not help.", "And who fetches all of that, with these fingers?"),
        ("Touch the baby. Then tell me that it is fine as it is.", "The water skins burst in the night."),
        "the great cold",
    ),
    "sickness": Kind(
        "the fever",
        ("A fever goes round. {who} was the first who did not get up", "{who} burns with fever, and others have begun to shiver too"),
        (("feels their own forehead again and again", "stand"), ("keeps away from everybody who coughs", "look"), ("brings {ill} something to drink", "tend")),
        (
            Way("apart", "keeping the sick apart from the others", "carries food to where the sick lie, and does not go in", "carried food to the sick, and stayed outside", "haul", "village_center", 0.25, "It jumps from one to the next, you all have seen it. Then let it have nobody to jump to.", "since then nobody else fell ill", "those who were well yesterday lie beside the others today", "Whoever has a fever sleeps apart until it is over", ("cautious", "suspicious", "wise")),
            Way("bark", "making everyone drink boiled willow bark", "boils willow bark over the fire", "boiled willow bark for everyone", "brew", "village_center", 0.25, "It is so bitter that no fever stays in the same mouth.", "the foreheads were cooler by the evening", "they only threw up on top of everything else", "Against fever they boil the bark of the willow", ("kind", "gentle", "patient", "curious")),
            Way("upstream", "fetching clean water from far upstream", "fetches water from far upstream", "fetched clean water from far upstream", "water", "river", 0.3, "We wash in it, and we drink it, and the goats stand in it. I would be sick too.", "those who drank it got better one after the other", "it was the same fever with fresher water", "They drink only water from upstream of the village", ("practical", "stubborn", "restless")),
            Way(RITE, "driving the fever out with noise", "beats on hollow wood to drive the fever out", "beat on hollow wood until my arms hurt", "plead", "village_center", 0.5, "Something has come in here that does not belong here. We have to scare it.", "the sick at least laughed", "nobody could sleep, and the fever stayed", "They beat on hollow wood when somebody is ill", ("optimistic", "brave", "bitter")),
        ),
        ("Nobody has a fever any more. They air every hide they have", "The fever has gone as it came. They count who is still there"),
        ("And if you are wrong, we are all ill.", "My mother did it differently, and she lived.", "You just want to do something. Anything."),
        ("Who is next? You? Me?", "This morning I was afraid to wake them. Afraid that they would not wake."),
        "the fever",
    ),
    "hunger": Kind(
        "the hungry weeks",
        ("The stores are nearly empty, and everybody knows it", "{who} opened the last basket, and it was half full", "Mould has got into the stores, and most of it has to be thrown away"),
        (("scrapes out a basket that is already empty", "tend"), ("says that they are not hungry and looks away", "stand"), ("goes through the grass for anything that can be eaten", "forage")),
        (
            Way("halves", "cutting every meal in half", "divides the food into small equal parts", "divided the food, and everybody watched my hands", "tend", "village_center", 0.2, "Half today is better than nothing in a week. The children first.", "it was little, but there was some for everyone each day", "after three days people were too weak to look for more", "When stores run low, everybody eats half, the children first", ("wise", "cautious", "loyal", "kind")),
            Way("roots", "digging up the roots nobody likes", "digs for bitter roots", "dug up bitter roots", "forage", "forest", 0.5, "They taste of mud and make your tongue numb. And they fill you. I have eaten them.", "nobody asked for more, but nobody was hungry", "half of the village lay there with a sore belly", "They know which roots can be eaten when there is nothing else", ("practical", "stubborn", "curious", "patient")),
            Way("allhunt", "going out to hunt, all of them together", "drives game towards the hunters", "drove the game towards the hunters", "hunt", "forest", 0.6, "Everybody who can walk. We make a line and drive them out of the wood.", "in the evening there was meat for everyone", "they made so much noise that the forest was empty for days", "When food runs out, the whole village goes hunting together", ("brave", "adventurous", "competitive", "proud")),
            Way("nightfish", "fishing day and night, in turns", "fishes until the fingers are blue", "fished until I could not feel my fingers", "fish", "river", 0.35, "The river never sleeps. Why do we? Two by day, two by night.", "in the grey of the morning the baskets were full", "they caught colds, and three small fish", "In hungry weeks somebody fishes at every hour", ("patient", "restless", "withdrawn")),
        ),
        ("The baskets are filling up again. Someone laughed at the meal", "They have eaten until they were full, for the first time in weeks"),
        ("And who decides that? You?", "I am hungry now, not in a week.", "You have never gone to bed hungry, have you?"),
        ("I counted it. Then I counted it again.", "Somebody has to say it: it will not be enough."),
        "the hungry weeks",
    ),
    "wreck": Kind(
        "the storm damage",
        ("The storm has torn down the home of {who}",),
        (("looks for their things in the mud", "tend"), ("holds a torn hide and says nothing", "stand")),
        (
            Way("deep", "setting the poles deeper into the ground", "digs deep holes for the new poles", "dug deep holes for the poles", "rebuild", "village_center", 0.35, "As deep as my arm. Then it can pull as much as it likes.", "it stood as if it had grown there", "the poles stood, and the hides flew away", "They set the poles of their homes an arm deep", ("practical", "patient", "stubborn")),
            Way("stones", "weighing the edges down with heavy stones", "rolls heavy stones onto the edge of the home", "rolled stones onto the edge", "rebuild", "village_center", 0.35, "Heavy stones, all around. The wind is strong, but it is lazy.", "nothing moved any more, however hard they pulled", "the next gust lifted it, stones and all", "Heavy stones hold down the edge of every home", ("brave", "proud", "loyal", "protective")),
            Way("ropes", "tying everything down with long ropes", "ties long ropes from the poles to the ground", "tied everything down with ropes", "rebuild", "village_center", 0.3, "It has to give a little, like a reed. What is stiff, breaks.", "it swayed, and stayed", "the first rope snapped before they were done with the last", "Long ropes hold their homes in every storm", ("curious", "wise", "gentle")),
        ),
        ("The home of {who} stands again",),
        ("It stood like that before. You see where it lies now.", "Then you sleep in it first."),
        ("We were in there. Do you understand? We were in there a moment before.", "It cannot stay like this. The next one comes."),
        "the storm that took a home",
    ),
    "fire": Kind(
        "the fire",
        ("The home of {who} has burned down",),
        (("looks for what is left in the ashes", "tend"), ("cannot stop looking at the black ground", "stand")),
        (
            Way("skins", "keeping full water skins beside every home", "builds the home up again and puts water beside it", "built the home up again and put water beside it", "rebuild", "village_center", 0.35, "When it burns, the river is too far away. The water has to be there before the fire.", "every home now has its water, and people sleep better", "the skins leaked and stood empty when somebody looked", "Full water skins stand beside every home", ("practical", "cautious", "protective")),
            Way("clear", "clearing away everything dry around the homes", "builds the home up again and clears away what is dry", "built the home up again and cleared the dry grass away", "rebuild", "village_center", 0.35, "Fire walks on grass. Take the grass away, and it has to stay where it is.", "a spark flew that night and found nothing", "the grass was back before the home was", "Nothing dry lies around their homes any more", ("wise", "curious", "patient")),
            Way("watch", "having someone watch the fire every night", "builds the home up again and talks about who will watch the fire", "built the home up again and took the first watch", "rebuild", "village_center", 0.3, "It was a spark, and everybody was asleep. So one of us must not sleep.", "whoever watched trod out two sparks in the first night", "whoever watched was asleep before the others", "Somebody watches the fire every night", ("loyal", "stubborn", "brave")),
        ),
        ("The home of {who} stands again. It still smells of smoke",),
        ("It will burn again. Everything burns.", "And who is going to do that every day?"),
        ("I still smell it. In my hair, in my hands.", "It went so fast. I had not even called out, and the roof was gone."),
        "the fire",
    ),
}

# What somebody can send, and what they are told about it
SENDINGS: Dict[str, Tuple[str, str]] = {
    "rain": ("Rain", "It rains for hours"),
    "storm": ("A storm", "Thunder, lightning and wind that tears at the homes"),
    "snow": ("Snow", "It snows all day"),
    "fog": ("Fog", "Nobody sees ten steps ahead"),
    "heat": ("Heat", "The sun burns from noon on"),
    "flood": ("A flood", "The river leaves its bed"),
    "drought": ("A drought", "It does not rain for weeks"),
    "frost": ("A great cold", "A week of bitter frost"),
    "sickness": ("A fever", "Somebody falls ill, and it spreads"),
    "fire": ("A fire", "A home begins to burn"),
    "hunger": ("Hunger", "Most of the stores have gone bad"),
}


def way_of(kind: str, name: str) -> Way:
    return next(way for way in KINDS[kind].ways if way.id == name)
