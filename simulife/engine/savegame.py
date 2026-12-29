"""
Saving a whole world to one file, and bringing it back exactly.

Every system keeps its own objects, and many of them point at each other. So instead
of each system choosing what to save, the complete web of objects is written as a flat
JSON table in which entries refer to each other by number. Nothing can be forgotten,
and things that were shared are still shared after loading.

Unlike pickle, a save can only ever create plain data and classes of this project, so
opening one that somebody else made cannot run their code.

A class that holds something that does not belong in a file defines state_to_save(),
which returns what does, and restore_state(state), which puts the rest back.
"""

import gzip
import importlib
import json
import os
import random
import re
import shutil
from collections import Counter, defaultdict, deque
from datetime import datetime
from enum import Enum
from types import MethodType
from typing import Any, Dict, List, Optional

import numpy as np

FORMAT = 1
WORLD_FILE, ABOUT_FILE = "world.json.gz", "about.json"
PLAIN = (type(None), bool, int, float, str)
FACTORIES = {"list": list, "dict": dict, "set": set, "int": int, "float": float, "str": str}
PACKAGE = __name__.split(".")[0] + "."


# Parts of these modules were replaced. Older worlds may still hold what is no longer there.
REPLACED = {
    f"{PACKAGE}engine.{name}"
    for name in (
        "skill_system",
        "specialization_system",
        "conflict_system",
        "cultural_artifacts",
        "phase_detector",
        "social_institutions_system",
        "civilizational_milestones_system",
        "inter_group_diplomacy_system",
        "life_purpose_system",
        "self_awareness_system",
        "meta_cognition_system",
        "consciousness_metrics_system",
    )
}


class Outdated:
    """Stands in for something that an older version saved and nothing uses any more."""


class SaveError(Exception):
    """A save that cannot be written or read, with a reason to show people."""


# From objects to a table


def pack(root: Any) -> List[Any]:
    """The table of everything that can be reached from `root`, which becomes entry 0."""
    table: List[Any] = []
    number: Dict[int, int] = {}
    waiting: List[Any] = []
    kept_alive: List[Any] = []  # so that no id is used twice while we work

    def ref(value: Any) -> Any:
        if type(value) in PLAIN:
            return value
        if isinstance(value, np.generic):
            return value.item()
        if type(value) is tuple and all(type(item) in PLAIN for item in value):
            # Whether two of these are the same one depends on the interpreter, and means nothing.
            table.append(["tuple", list(value)])
            return [len(table) - 1]
        if id(value) not in number:
            number[id(value)] = len(table)
            table.append(None)
            waiting.append(value)
        return [number[id(value)]]

    def pairs(mapping: Dict) -> List[Any]:
        return [[ref(key), ref(value)] for key, value in mapping.items()]

    def entry(value: Any) -> List[Any]:
        kind = type(value)
        if kind in (set, frozenset):
            return [kind.__name__, [ref(item) for item in sorted(value, key=str)]]
        if kind in (list, tuple):
            return [kind.__name__, [ref(item) for item in value]]
        if kind is dict or kind is Counter:
            return [kind.__name__, pairs(value)]
        if kind is defaultdict:
            factory = value.default_factory
            if factory is not None and FACTORIES.get(factory.__name__) is not factory:
                raise SaveError(f"Cannot save a defaultdict that is filled by {factory}")
            return ["defaultdict", pairs(value), factory and factory.__name__]
        if kind is deque:
            return ["deque", [ref(item) for item in value], value.maxlen]
        if kind is datetime:
            return ["datetime", value.isoformat()]
        if kind is MethodType:
            return ["method", ref(value.__self__), value.__name__]
        if kind.__module__.startswith(PACKAGE):
            name = f"{kind.__module__}:{kind.__qualname__}"
            if isinstance(value, Enum):
                return ["enum", name, value.name]
            state = value.state_to_save() if hasattr(value, "state_to_save") else vars(value)
            kept_alive.append(state)
            return ["object", name, {key: ref(item) for key, item in state.items()}]
        raise SaveError(f"Cannot save a {kind.__module__}.{kind.__qualname__}")

    ref(root)
    while waiting:
        value = waiting.pop()
        kept_alive.append(value)
        table[number[id(value)]] = entry(value)
    return table


# From a table back to objects


def find_class(name: str) -> type:
    module_name, _, class_name = name.partition(":")
    if not module_name.startswith(PACKAGE):
        raise SaveError(f"The save asks for {name}, which is not part of SimuLife")
    try:
        found: Any = importlib.import_module(module_name)
        for part in class_name.split("."):
            found = getattr(found, part)
    except (ImportError, AttributeError):
        if module_name in REPLACED:
            return Outdated
        raise SaveError(f"The save uses {name}, which this version of SimuLife does not have") from None
    if not isinstance(found, type) or found.__module__ != module_name:
        raise SaveError(f"The save asks for {name}, which is not a class of SimuLife")
    return found


def unpack(table: List[Any], root: Any = None) -> Any:
    """Rebuild everything in the table. An existing `root` is filled instead of made anew."""
    made: List[Any] = [None] * len(table)
    ready = [False] * len(table)

    def make(index: int) -> Any:
        """The object itself, which may still be empty, so that objects can point at each other."""
        if ready[index]:
            return made[index]
        entry = table[index]
        kind = entry[0]
        if index == 0 and root is not None:
            value = root
        elif kind in ("list", "dict", "set"):
            value = FACTORIES[kind]()
        elif kind == "Counter":
            value = Counter()
        elif kind == "defaultdict":
            value = defaultdict(FACTORIES[entry[2]] if entry[2] else None)
        elif kind == "deque":
            value = deque(maxlen=entry[2])
        elif kind == "datetime":
            value = datetime.fromisoformat(entry[1])
        elif kind in ("tuple", "frozenset"):
            value = (tuple if kind == "tuple" else frozenset)(get(item) for item in entry[1])
        elif kind == "enum":
            kinds = find_class(entry[1])
            value = None if kinds is Outdated else kinds[entry[2]]
        elif kind == "method":
            owner = get(entry[1])
            method = getattr(type(owner), entry[2], None)
            if isinstance(owner, Outdated):
                value = None
            elif not type(owner).__module__.startswith(PACKAGE) or method is None:
                raise SaveError(f"The save uses an unknown method: {entry[2]}")
            else:
                value = MethodType(method, owner)
        elif kind == "object":
            owner_class = find_class(entry[1])
            value = owner_class.__new__(owner_class)
        else:
            raise SaveError(f"The save holds an unknown kind of data: {kind}")
        made[index], ready[index] = value, True
        return value

    def get(value: Any) -> Any:
        return make(value[0]) if type(value) is list else value

    states = {}
    for index, entry in enumerate(table):
        if entry[0] == "object":
            states[index] = {key: get(item) for key, item in entry[2].items()}
            if not hasattr(make(index), "restore_state"):
                vars(make(index)).update(states[index])
    # Only now do objects have what they may need to serve as a key.
    for index, entry in enumerate(table):
        value, kind = make(index), entry[0]
        if kind in ("list", "deque"):
            value.extend(get(item) for item in entry[1])
        elif kind == "set":
            value.update(get(item) for item in entry[1])
        elif kind in ("dict", "Counter", "defaultdict"):
            for key, item in entry[1]:
                value[get(key)] = get(item)
    # The root comes last, when everything it holds is complete.
    for index, state in sorted(states.items(), reverse=True):
        if hasattr(made[index], "restore_state"):
            made[index].restore_state(state)
    return made[0]


# To and from a folder


def capture(engine: Any) -> bytes:
    """The world as it is at this moment, together with the luck that awaits it."""
    version, numbers, spare = random.getstate()
    data = {"format": FORMAT, "random": [version, list(numbers), spare], "world": pack(engine)}
    return gzip.compress(json.dumps(data, separators=(",", ":")).encode(), compresslevel=1)


def restore(engine: Any, saved: bytes) -> None:
    """Turn `engine` into the saved world. If that fails, it is left as it was."""
    before = dict(vars(engine))
    try:
        data = json.loads(gzip.decompress(saved))
        if data["format"] != FORMAT:
            raise SaveError(f"The save has format {data['format']}, but this version reads format {FORMAT}")
        unpack(data["world"], engine)
        version, numbers, spare = data["random"]
        random.setstate((version, tuple(numbers), spare))
    except Exception as error:
        vars(engine).clear()
        vars(engine).update(before)
        if isinstance(error, SaveError):
            raise
        raise SaveError(f"The save is damaged ({type(error).__name__}: {error})") from error


def folder(save_dir: str, name: str) -> str:
    """Where a save lives. Names are a single plain folder name, never a path to somewhere else."""
    if not re.fullmatch(r"[\w][\w .,'()-]{0,59}", name) or name != name.strip(" ."):
        raise SaveError("A save's name can have up to 60 letters, digits, spaces and simple punctuation")
    return os.path.join(save_dir, name)


def write(save_dir: str, name: str, saved: bytes, about: Dict[str, Any]) -> Dict[str, Any]:
    """Store a captured world. The previous save of that name stays intact until the new one is complete."""
    path = folder(save_dir, name)
    about = {"name": name, "savedAt": datetime.now().astimezone().isoformat(timespec="milliseconds"), **about}
    os.makedirs(path, exist_ok=True)
    for file_name, content in ((WORLD_FILE, saved), (ABOUT_FILE, json.dumps(about, indent=2).encode())):
        unfinished = os.path.join(path, file_name + ".part")
        with open(unfinished, "wb") as f:
            f.write(content)
            f.flush()
            os.fsync(f.fileno())
        os.replace(unfinished, os.path.join(path, file_name))
    return about


def read(save_dir: str, name: str) -> bytes:
    path = folder(save_dir, name)
    try:
        with open(os.path.join(path, WORLD_FILE), "rb") as f:
            return f.read()
    except FileNotFoundError:
        if os.path.exists(os.path.join(path, "agents.json")):
            raise SaveError(f"“{name}” was made by an older version that did not save the whole world") from None
        raise SaveError(f"There is no save called “{name}”") from None


def exists(save_dir: str, name: str) -> bool:
    return os.path.exists(os.path.join(folder(save_dir, name), WORLD_FILE))


def about(save_dir: str, name: str) -> Optional[Dict[str, Any]]:
    path = folder(save_dir, name)
    try:
        with open(os.path.join(path, ABOUT_FILE), encoding="utf-8") as f:
            described = json.load(f)
        return {**described, "name": name} if os.path.exists(os.path.join(path, WORLD_FILE)) else None
    except (OSError, ValueError, TypeError):
        return None


def list_saves(save_dir: str) -> List[Dict[str, Any]]:
    """What is known about every save, the latest first."""
    saves = []
    for name in os.listdir(save_dir) if os.path.isdir(save_dir) else []:
        try:
            saves.append(about(save_dir, name))
        except SaveError:
            continue  # a folder that is not one of ours
    return sorted(filter(None, saves), key=lambda save: str(save.get("savedAt", "")), reverse=True)


def set_aside(save_dir: str, name: str) -> str:
    """Rename a save that cannot be read, so that a new one does not replace it."""
    kept = f"{name} unreadable {datetime.now():%Y-%m-%d %H-%M-%S}"
    shutil.move(folder(save_dir, name), folder(save_dir, kept))
    return kept
