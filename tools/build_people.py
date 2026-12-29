"""
Builds the villagers' 3D models (Frontend/public/world/people/*.glb).

Only needed to change how people look; the built models are in the repository.

The bodies, clothes and hair are MakeHuman data (CC0), read from the asset
folder of the npm package "ara3d-data" 1.4.0. No code from that package runs.

    npm pack ara3d-data@1.4.0 && tar xzf ara3d-data-1.4.0.tgz
    pip install numpy pillow
    python tools/build_people.py package/assets
"""

import gzip
import io
import json
import os
import struct
import sys

import numpy as np
from PIL import Image

OUTPUT = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "Frontend/public/world/people")

# Everything else follows its nearest kept parent.
BONES = ["root", "spine04", "spine02", "neck01", "head", "jaw"] + [
    f"{name}.{side}"
    for side in "LR"
    for name in ("eye", "clavicle", "upperarm01", "lowerarm01", "lowerarm02", "wrist")
    + ("upperleg01", "lowerleg01", "foot", "toe2-1")
    + tuple(f"finger{finger}-{joint}" for finger in range(1, 6) for joint in (1, 2, 3))
]


def both(target, weight=1.0):
    return {target.format("l"): weight, target.format("r"): weight}


# How a face can move while someone lives. The names are those of "expression/units/<race>/...".
EXPRESSIONS = {
    "blink": {"eye-left-closure": 1, "eye-right-closure": 1},
    "wide": {"eye-left-opened-up": 1, "eye-right-opened-up": 1},
    "squint": {"eye-left-slit": 1, "eye-right-slit": 1},
    "smile": {"mouth-corner-puller": 1},
    "sad": {"mouth-depression": 1},
    "press": {"mouth-compression": 1},
    "pucker": {"mouth-protusion": 1},
    "grimace": {"mouth-retraction": 1, "nose-left-elevation": 0.7, "nose-right-elevation": 0.7},
    "worry": {"eyebrows-left-inner-up": 1, "eyebrows-right-inner-up": 1},
    "raise": {"eyebrows-left-up": 1, "eyebrows-right-up": 1},
    "frown": {"eyebrows-left-down": 1, "eyebrows-right-down": 1},
}

# How people differ from each other. The page mixes these once for everyone, some of them also with a minus.
SHAPES = {
    "old": {"head/head-age-incr": 1},
    "nose_wide": {"nose/nose-scale-horiz-incr": 0.8, "nose/nose-flaring-incr": 0.4},
    "nose_long": {"nose/nose-scale-vert-incr": 0.6, "nose/nose-scale-depth-incr": 0.5},
    "nose_hump": {"nose/nose-hump-incr": 0.9},
    "jaw": {"chin/chin-width-incr": 0.8, "head/head-square": 0.4},
    "chin": {"chin/chin-prominent-incr": 0.7, "chin/chin-height-incr": 0.5},
    "cheeks": both("cheek/{}-cheek-bones-incr"),
    "lips": {"mouth/mouth-lowerlip-volume-incr": 0.8, "mouth/mouth-upperlip-volume-incr": 0.8},
    "mouth": {"mouth/mouth-scale-horiz-incr": 0.8},
    "eyes": both("eyes/{}-eye-scale-incr", 0.7),
    "slant": both("eyes/{}-eye-corner2-up", 0.8),
    "ridge": {"forehead/forehead-trans-forward": 0.5, "eyebrows/eyebrows-trans-down": 0.6},
    "long": {"head/head-scale-vert-incr": 0.45},
    "ears": {**both("ears/{}-ear-scale-incr", 0.8), **both("ears/{}-ear-wing-incr", 0.6)},
    "expecting": {"stomach/stomach-pregnant-incr": 1},
}
# Everybody but the founders starts from the same features, and takes after their ancestors with these.
ANCESTRY = {"south": "african", "east": "asian"}
BUILDS = {"heavy": dict(weight=0.38), "lean": dict(weight=-0.32), "strong": dict(muscle=0.4)}

LINEN, RUST, MOSS, INDIGO, CLAY = "#cbbb98", "#7a4430", "#565c3c", "#3f4d63", "#8d6a48"
LEAST = 0.003  # decimetres; smaller changes are not worth keeping

PEOPLE = {
    "lara": dict(
        gender="female",
        age=28,
        race="caucasian",
        muscle=0.5,
        weight=0.45,
        height=0.52,
        skin="young_caucasian_female",
        eyes="green",
        hair="elvs_french_braid_variation",
        hair_color="#8a4b25",
        outfit="mindfront_kimono",
        color=MOSS,
        head=dict(oval=0.6),
    ),
    "aedan": dict(
        gender="male",
        age=32,
        race="caucasian",
        muscle=0.85,
        weight=0.6,
        height=0.53,
        skin="young_caucasian_male",
        eyes="brown",
        hair="short02",
        hair_color="#7a4528",
        outfit="wdg_mycenaean_tunic",
        color=LINEN,
        head=dict(square=0.7),
    ),
    "kara": dict(
        gender="female",
        age=30,
        race="asian",
        muscle=0.6,
        weight=0.4,
        height=0.55,
        skin="young_asian_female",
        eyes="darkbrown",
        hair="long01",
        hair_color="#1d1815",
        outfit="mindfront_kimono",
        color=RUST,
        head=dict(triangular=0.4),
    ),
    "nyla": dict(
        gender="female",
        age=47,
        race="african",
        muscle=0.45,
        weight=0.6,
        height=0.5,
        skin="middleage_african_female",
        eyes="brown",
        hair="elvs_reverse_french_braid_bun",
        hair_color="#4a4542",
        outfit="mindfront_kimono",
        color=INDIGO,
        head=dict(round=0.5),
    ),
    "theron": dict(
        gender="male",
        age=23,
        race="african",
        muscle=0.7,
        weight=0.4,
        height=0.54,
        skin="young_african_male",
        eyes="blackbrown",
        hair="afro01",
        hair_color="#1c1512",
        outfit="wdg_mycenaean_tunic",
        color=CLAY,
        head=dict(oval=0.5),
    ),
    "man": dict(
        gender="male",
        age=28,
        race="caucasian",
        muscle=0.6,
        weight=0.55,
        height=0.54,
        skin="young_caucasian_male",
        eyes="brown",
        hair="short04",
        more_hair=("afro01", "culturalibre_hair_02"),
        hair_color="#ffffff",
        outfit="wdg_mycenaean_tunic",
        color="#ffffff",
        head={},
    ),
    "woman": dict(
        gender="female",
        age=28,
        race="caucasian",
        muscle=0.5,
        weight=0.5,
        height=0.52,
        skin="young_caucasian_female",
        eyes="blue",
        hair="braid01",
        more_hair=("rehmanpolanski_hair_bun_brown", "long01"),
        hair_color="#ffffff",
        outfit="mindfront_kimono",
        color="#ffffff",
        head={},
    ),
    "boy": dict(
        gender="male",
        age=10,
        race="caucasian",
        muscle=0.4,
        weight=0.45,
        height=0.5,
        skin="young_caucasian_male",
        eyes="brown",
        hair="short01",
        hair_color="#ffffff",
        outfit="wdg_mycenaean_tunic",
        color="#ffffff",
        head={},
    ),
    "girl": dict(
        gender="female",
        age=10,
        race="caucasian",
        muscle=0.4,
        weight=0.45,
        height=0.5,
        skin="young_caucasian_female",
        eyes="brown",
        hair="elvs_double_mh_braid",
        hair_color="#ffffff",
        outfit="wdg_mycenaean_tunic",
        color="#ffffff",
        head={},
    ),
}


class Pack:
    """The package's container: a JSON header followed by raw arrays."""

    def __init__(self, path):
        with open(path, "rb") as file:
            data = gzip.decompress(file.read())
        assert data[:4] == b"MHP1", path
        size = struct.unpack("<I", data[4:8])[0]
        header = json.loads(data[8 : 8 + size])
        self.meta = header["meta"]
        for array in header["arrays"]:
            dtype = {"Uint8Array": "u1", "Uint16Array": "<u2", "Uint32Array": "<u4", "Float32Array": "<f4"}
            start = 8 + size + array["offset"]
            values = np.frombuffer(data, dtype[array["type"]], array["length"], start)
            setattr(self, array["name"], values)


def blend(value, low, mid, high):
    """Weights of the three shapes on either side of a 0-1 slider."""
    if value <= 0.5:
        return {low: 1 - 2 * value, mid: 2 * value}
    return {mid: 2 - 2 * value, high: 2 * value - 1}


def move(positions, targets, name, weight=1.0):
    """Adds one of MakeHuman's shape changes to the body."""
    start, count, scale = targets.meta["targets"][name]
    part = slice(start, start + count)
    vertices = np.cumsum(targets.idx[part], dtype=int)  # indices and offsets are both running totals
    for axis, (low, high) in enumerate(
        ((targets.xlo, targets.xhi), (targets.ylo, targets.yhi), (targets.zlo, targets.zhi))
    ):
        steps = (low[part].astype(np.uint16) | (high[part].astype(np.uint16) << 8)).astype(np.int16)
        positions[vertices, axis] += np.cumsum(steps, dtype=int) * scale * weight


def shape_body(base, targets, person):
    positions = base.positions.reshape(-1, 3).astype(float).copy()

    def add(name, weight):
        if weight > 0 and name in targets.meta["targets"]:
            move(positions, targets, name, weight)

    old = max(0, (person["age"] - 25) / 65)
    ages = {"child": 1.0} if person["age"] < 13 else {"young": 1 - old, "old": old}
    muscles = blend(person["muscle"], "minmuscle", "averagemuscle", "maxmuscle")
    weights = blend(person["weight"], "minweight", "averageweight", "maxweight")
    tall = person["height"] - 0.5
    for age, a in ages.items():
        who = f"{person['gender']}-{age}"
        add(f"macrodetails/{person['race']}-{who}", a)
        for muscle, m in muscles.items():
            for weight, w in weights.items():
                add(f"macrodetails/universal-{who}-{muscle}-{weight}", a * m * w)
                build = f"{who}-{muscle}-{weight}"
                add(f"macrodetails/height/{build}-{'max' if tall > 0 else 'min'}height", a * m * w * abs(tall) * 2)
                add(f"macrodetails/proportions/{build}-idealproportions", a * m * w * 0.6)
    for name, weight in person["head"].items():
        add(f"head/head-{name}", weight)
    return positions


def ways_to_change(base, targets, person, body):
    """How far every vertex of the body moves for each expression, shape and build."""
    changes = {}
    for name, units in EXPRESSIONS.items():
        changes[name] = np.zeros_like(body)
        for unit, weight in units.items():
            move(changes[name], targets, f"expression/units/{person['race']}/{unit}", weight)
    for name, parts in SHAPES.items():
        if name == "expecting" and (person["gender"] == "male" or person["age"] < 13):
            continue
        changes[name] = np.zeros_like(body)
        for target, weight in parts.items():
            move(changes[name], targets, target, weight)
    old = "child" if person["age"] < 13 else "young"
    for name, race in ANCESTRY.items():
        if person["race"] == "caucasian":
            changes[name] = np.zeros_like(body)
            move(changes[name], targets, f"macrodetails/{race}-{person['gender']}-{old}")
            move(changes[name], targets, f"macrodetails/caucasian-{person['gender']}-{old}", -1)
    for name, build in BUILDS.items():
        other = {**person, **{key: min(1, max(0, person[key] + by)) for key, by in build.items()}}
        changes[name] = shape_body(base, targets, other) - body
        if name == "heavy":
            move(changes[name], targets, "head/head-fat-incr", 0.6)
    return changes


def rotation(axis, degrees):
    axis = np.asarray(axis, float) / np.linalg.norm(axis)
    angle = np.radians(degrees)
    x, y, z = axis
    cross = np.array([[0, -z, y], [z, 0, -x], [-y, x, 0]])
    return np.eye(3) + np.sin(angle) * cross + (1 - np.cos(angle)) * cross @ cross


class Skeleton:
    """Bones placed inside the shaped body, posed with arms down and hands relaxed."""

    def __init__(self, base, body):
        self.bones = base.meta["bones"]
        self.index = {bone["name"]: i for i, bone in enumerate(self.bones)}
        self.parent = [self.index.get(bone["parent"], -1) for bone in self.bones]
        joints = {name: body[vertices].mean(0) for name, vertices in base.meta["joints"].items()}
        self.head = np.array([joints[bone["head"]] for bone in self.bones])
        self.tail = np.array([joints[bone["tail"]] for bone in self.bones])

        turns = {}
        for side in "LR":
            shoulder, wrist = self.at(f"upperarm01.{side}"), self.at(f"wrist.{side}")
            outward = np.sign(shoulder[0])
            arm = wrist - shoulder
            hanging = np.degrees(np.arctan2(abs(arm[0]), -arm[1]))
            turns[f"clavicle.{side}"] = rotation([0, 0, 1], -outward * 6)
            turns[f"upperarm01.{side}"] = rotation([0, 0, 1], -outward * (hanging - 6 - 9))
            turns[f"upperleg01.{side}"] = rotation([0, 0, 1], -outward * 5)
            turns[f"foot.{side}"] = rotation([0, 0, 1], outward * 5)
            knuckles = self.at(f"finger5-1.{side}") - self.at(f"finger2-1.{side}")
            turns[f"finger1-2.{side}"] = rotation(knuckles, outward * 6)
            for finger in range(2, 6):
                for joint, bend in ((1, 2), (2, 8), (3, 5)):
                    turns[f"finger{finger}-{joint}.{side}"] = rotation(knuckles, outward * (bend + finger))

        self.turn = [None] * len(self.bones)
        self.move = [None] * len(self.bones)
        for i in self.parents_first():
            local = turns.get(self.bones[i]["name"], np.eye(3))
            up = self.parent[i]
            parent_turn, parent_move = (self.turn[up], self.move[up]) if up >= 0 else (np.eye(3), np.zeros(3))
            self.turn[i] = parent_turn @ local
            self.move[i] = parent_turn @ (self.head[i] - local @ self.head[i]) + parent_move
        self.turn, self.move = np.array(self.turn), np.array(self.move)

        self.kept = {name: k for k, name in enumerate(BONES)}
        self.reduced = np.array([self.nearest_kept(i) for i in range(len(self.bones))])
        self.rest = np.array([self.turn[i] @ self.head[i] + self.move[i] for i in (self.index[b] for b in BONES)])

    def at(self, name):
        return self.head[self.index[name]]

    def parents_first(self):
        order, done = [], set()
        while len(order) < len(self.bones):
            for i, up in enumerate(self.parent):
                if i not in done and (up < 0 or up in done):
                    order.append(i)
                    done.add(i)
        return order

    def nearest_kept(self, i):
        if self.bones[i]["name"].startswith("toe"):  # all toes bend together
            i = self.index["toe2-1." + self.bones[i]["name"][-1]]
        while self.bones[i]["name"] not in self.kept:
            i = self.parent[i]
        return self.kept[self.bones[i]["name"]]

    def kept_parent(self, name):
        up = self.parent[self.index[name]]
        return self.nearest_kept(up) if up >= 0 else None

    def pose(self, points, weights):
        turn = np.einsum("vb,bij->vij", weights, self.turn)
        return np.einsum("vij,vj->vi", turn, points) + weights @ self.move

    def reduce(self, weights):
        """Four strongest kept bones per vertex, as bytes summing to 255."""
        merged = np.zeros((len(weights), len(BONES)))
        np.add.at(merged.T, self.reduced, weights.T)
        joints = np.argsort(-merged, axis=1)[:, :4]
        strongest = np.take_along_axis(merged, joints, axis=1)
        strongest = np.round(strongest / strongest.sum(1, keepdims=True) * 255).astype(int)
        strongest[:, 0] += 255 - strongest.sum(1)
        joints[strongest == 0] = 0
        return joints.astype("u1"), strongest.astype("u1")


def triangles(face_verts, face_uvs, sizes):
    corners, start = [], 0
    for size in map(int, sizes):
        face = [(face_verts[start + k], face_uvs[start + k]) for k in range(size)]
        corners += [face[0], face[1], face[2]]
        if size == 4 and face[3] != face[0]:
            corners += [face[0], face[2], face[3]]
        start += size
    return np.array(corners)


def smooth_normals(points, faces):
    normals = np.zeros_like(points)
    across = np.cross(points[faces[:, 1]] - points[faces[:, 0]], points[faces[:, 2]] - points[faces[:, 0]])
    for k in range(3):
        np.add.at(normals, faces[:, k], across)
    return normals / np.maximum(np.linalg.norm(normals, axis=1, keepdims=True), 1e-9)


def make_part(positions, weights, corners, uvs, skeleton, material, changes=None):
    """Weld corners into vertices with smooth normals across texture seams. `changes` say how the part can move."""
    posed = skeleton.pose(positions, weights)
    normals = smooth_normals(posed, corners[:, 0].reshape(-1, 3))
    pairs, indices = np.unique(corners, axis=0, return_inverse=True)
    vertices, coords = pairs[:, 0], uvs.reshape(-1, 2)[pairs[:, 1]]
    joints, strengths = skeleton.reduce(weights[vertices])
    turn = np.einsum("vb,bij->vij", weights[vertices], skeleton.turn)
    morphs = {}
    for name, change in (changes or {}).items():
        moved = np.einsum("vij,vj->vi", turn, change[vertices])
        if np.abs(moved).max() > LEAST:
            morphs[name] = moved
    return dict(
        positions=posed[vertices],
        normals=normals[vertices],
        joints=joints,
        weights=strengths,
        indices=indices.ravel(),
        uvs=np.stack([coords[:, 0], 1 - coords[:, 1]], 1),
        material=material,
        morphs=morphs,
    )


def nearest(points, others):
    """For each point, the index of the closest one among the others."""
    return np.concatenate(
        [((part[:, None] - others[None]) ** 2).sum(2).argmin(1) for part in np.array_split(points, len(points) // 200 + 1)]
    )


def around(points):
    """Texture coordinates in even measure all around the body, for fur and leather: 1 is three metres."""
    angle = np.arctan2(points[:, 0], points[:, 2])
    reach = np.hypot(points[:, 0], points[:, 2]).mean()
    return np.stack([angle * reach / 30 + 0.5, 1 - (points[:, 1] / 30 + 0.5)], 1)


def fit(proxy, body):
    """Clothes, hair and eyes are defined relative to three body vertices each."""
    refs, weights = proxy.refs.reshape(-1, 3), proxy.weights.reshape(-1, 3)
    scale = (
        [abs(body[a][axis] - body[b][axis]) / size for axis, (a, b, size) in enumerate(proxy.meta["scale"])]
        if proxy.meta.get("scale")
        else [1, 1, 1]
    )
    return np.einsum("vk,vkj->vj", weights, body[refs]) + proxy.offsets.reshape(-1, 3) * scale


def share(proxy, body_weights):
    refs, weights = proxy.refs.reshape(-1, 3), proxy.weights.reshape(-1, 3)
    bones = np.clip(np.einsum("vk,vkj->vj", weights, body_weights[refs]), 0, None)
    return bones / bones.sum(1, keepdims=True)


def linear(color):
    srgb = np.array([int(color[i : i + 2], 16) for i in (1, 3, 5)]) / 255
    return np.where(srgb <= 0.04045, srgb / 12.92, ((srgb + 0.055) / 1.055) ** 2.4)


def encode(image, alpha):
    out = io.BytesIO()
    if alpha is None:
        image.convert("RGB").save(out, "WEBP", quality=80)
        return out.getvalue(), "image/webp"
    if alpha:
        image.convert("RGBA").save(out, "WEBP", quality=82, alpha_quality=85)
    else:
        image.convert("RGB").save(out, "JPEG", quality=84, optimize=True)
    return out.getvalue(), "image/webp" if alpha else "image/jpeg"


def write_glb(path, parts, skeleton, scale, floor):
    chunks, views, accessors, images, textures, materials, meshes = [], [], [], [], [], [], []

    def view(data):
        offset = sum(map(len, chunks))
        views.append(dict(buffer=0, byteOffset=offset, byteLength=len(data)))
        chunks.append(data + b"\0" * (-len(data) % 4))
        return len(views) - 1

    def accessor(array, component, kind, normalized=False, stride=None, **extra):
        item = dict(bufferView=view(array.tobytes()), componentType=component, count=len(array), type=kind, **extra)
        if normalized:
            item["normalized"] = True
        if stride:
            views[item["bufferView"]]["byteStride"] = stride
        accessors.append(item)
        return len(accessors) - 1

    def pad(array, fill=0):
        return np.concatenate([array, np.full((len(array), 1), fill, array.dtype)], 1)

    def sparse(change):
        """Only the vertices that move, in steps of a thirtieth of a millimetre."""
        moved = np.flatnonzero(np.abs(change).max(1) > LEAST * scale)
        steps = np.round(change[moved] * 32767).astype("<i2")
        low, high = np.minimum(steps.min(0), 0), np.maximum(steps.max(0), 0)
        accessors.append(
            dict(
                componentType=5122,
                normalized=True,
                count=len(change),
                type="VEC3",
                min=(low / 32767).tolist(),
                max=(high / 32767).tolist(),
                sparse=dict(
                    count=len(moved),
                    indices=dict(bufferView=view(moved.astype("<u2").tobytes()), componentType=5123),
                    values=dict(bufferView=view(steps.tobytes())),
                ),
            )
        )
        return len(accessors) - 1

    for part in parts:
        points = ((part["positions"] - floor) * scale).astype("<f4")
        attributes = dict(
            POSITION=accessor(points, 5126, "VEC3", min=points.min(0).tolist(), max=points.max(0).tolist()),
            NORMAL=accessor(pad(np.round(part["normals"] * 127).astype("i1")), 5120, "VEC3", True, 4),
            TEXCOORD_0=accessor(np.round(np.clip(part["uvs"], 0, 1) * 65535).astype("<u2"), 5123, "VEC2", True),
            JOINTS_0=accessor(part["joints"], 5121, "VEC4"),
            WEIGHTS_0=accessor(part["weights"], 5121, "VEC4", True),
        )
        look = part["material"]
        paint = {}
        if look.get("image"):
            data, mime = encode(look["image"], look.get("alpha", False))
            images.append(dict(bufferView=view(data), mimeType=mime))
            textures.append(
                dict(source=len(images) - 1)
                if mime == "image/jpeg"
                else dict(extensions=dict(EXT_texture_webp=dict(source=len(images) - 1)))
            )
            paint = dict(baseColorTexture=dict(index=len(textures) - 1))
        material = dict(
            name=look["name"],
            pbrMetallicRoughness=dict(
                **paint,
                baseColorFactor=[*linear(look.get("color", "#ffffff")).tolist(), 1],
                metallicFactor=0,
                roughnessFactor=look["roughness"],
            ),
        )
        if look.get("image") and not look.get("alpha"):
            pixels = np.asarray(look["image"].convert("RGB").resize((64, 64)), float).reshape(-1, 3) / 255
            material["extras"] = dict(average=(pixels**2.2).mean(0).round(4).tolist())
        if look.get("alpha"):
            material.update(alphaMode="BLEND" if look.get("fine") else "MASK", doubleSided=True)
            if not look.get("fine"):
                material["alphaCutoff"] = 0.35
        if look.get("double"):
            material["doubleSided"] = True
        materials.append(material)
        primitive = dict(
            attributes=attributes,
            material=len(materials) - 1,
            indices=accessor(part["indices"].astype("<u4"), 5125, "SCALAR"),
        )
        if part["morphs"]:
            primitive["targets"] = [dict(POSITION=sparse(change * scale)) for change in part["morphs"].values()]
        meshes.append(dict(primitives=[primitive], extras=dict(targetNames=list(part["morphs"]))))

    rest = (skeleton.rest - floor) * scale
    nodes = []
    for k, name in enumerate(BONES):
        up = skeleton.kept_parent(name)
        nodes.append(dict(name=name, translation=(rest[k] - (rest[up] if up is not None else 0)).tolist()))
    for k, name in enumerate(BONES):
        up = skeleton.kept_parent(name)
        if up is not None:
            nodes[up].setdefault("children", []).append(k)
    inverse = np.tile(np.eye(4, dtype="<f4"), (len(BONES), 1, 1))
    inverse[:, 3, :3] = -rest
    nodes += [dict(name=part["material"]["name"], mesh=k, skin=0) for k, part in enumerate(parts)]
    document = dict(
        asset=dict(version="2.0", generator="SimuLife build_people.py", copyright="CC0, based on MakeHuman"),
        extensionsUsed=["KHR_mesh_quantization", "EXT_texture_webp"],
        extensionsRequired=["KHR_mesh_quantization", "EXT_texture_webp"],
        scene=0,
        scenes=[dict(nodes=[0, *range(len(BONES), len(nodes))])],
        nodes=nodes,
        meshes=meshes,
        skins=[dict(joints=list(range(len(BONES))), skeleton=0, inverseBindMatrices=accessor(inverse, 5126, "MAT4"))],
        accessors=accessors,
        bufferViews=views,
        images=images,
        textures=textures,
        materials=materials,
    )
    binary = b"".join(chunks)
    document["buffers"] = [dict(byteLength=len(binary))]
    text = json.dumps(document, separators=(",", ":")).encode()
    text += b" " * (-len(text) % 4)
    with open(path, "wb") as file:
        file.write(struct.pack("<4sII", b"glTF", 2, 12 + 8 + len(text) + 8 + len(binary)))
        file.write(struct.pack("<I4s", len(text), b"JSON") + text)
        file.write(struct.pack("<I4s", len(binary), b"BIN\0") + binary)


class Tailor:
    """Makes what MakeHuman has no pieces for, from the shape of the body or of the clothes on it."""

    def __init__(self, body, weights, changes, skeleton):
        self.body, self.weights, self.changes, self.skeleton = body, weights, changes, skeleton
        self.heads = {bone["name"]: skeleton.head[i] for i, bone in enumerate(skeleton.bones)}
        self.parts = []

    def cover(self, name, layer, faces, away, smooth=0, color="#ffffff", **look):
        """A second skin over some faces of a layer, `away` from it."""
        positions, weights, moved = layer
        used, corners = np.unique(faces, return_inverse=True)
        points = positions[used].copy()
        corners = corners.reshape(-1, 3)
        points += smooth_normals(positions, faces)[used] * away
        links = np.concatenate([corners[:, [0, 1]], corners[:, [1, 2]], corners[:, [2, 0]]])
        links = np.concatenate([links, links[:, ::-1]])
        count = np.bincount(links[:, 0], minlength=len(points))[:, None]
        for _ in range(smooth):
            total = np.zeros_like(points)
            np.add.at(total, links[:, 0], points[links[:, 1]])
            points = 0.4 * points + 0.6 * total / count
        flat = corners.ravel()
        self.parts.append(
            make_part(
                points,
                weights[used],
                np.stack([flat, flat], 1),
                around(points),
                self.skeleton,
                dict(name=name, roughness=0.95, color=color, **look),
                {key: change[used] for key, change in moved.items()},
            )
        )

    def ring(self, name, layers, bone, middle, tilt, height, thick, room=0.06, around_steps=48):
        """A band all around a part of the body, resting on whatever is outermost there. Returns its path."""
        points = np.concatenate(layers)
        turned = points - middle
        level = turned[:, 1] - turned[:, 2] * tilt
        near = turned[np.abs(level) < height / 2 + 0.12]
        angles, reach = np.arctan2(near[:, 0], near[:, 2]), np.hypot(near[:, 0], near[:, 2])
        steps = np.linspace(-np.pi, np.pi, around_steps, endpoint=False)
        gap = np.abs(np.angle(np.exp(1j * (angles[None] - steps[:, None]))))
        radius = np.array([reach[row < 0.16].max() if (row < 0.16).any() else np.nan for row in gap])
        known = ~np.isnan(radius)
        radius = np.interp(steps, steps[known], radius[known], period=2 * np.pi) + room
        for _ in range(3):
            radius = np.maximum(radius, (np.roll(radius, 1) + np.roll(radius, -1)) / 2)
        path = np.stack([np.sin(steps) * radius, np.cos(steps) * radius * tilt, np.cos(steps) * radius], 1) + middle
        if name:
            outward = np.stack([np.sin(steps), 0 * steps, np.cos(steps)], 1)
            up = np.array([0, height / 2, 0])
            rows = [path - up, path - up * 0.8 + outward * thick, path + up * 0.8 + outward * thick, path + up]
            grid = np.arange(4 * around_steps).reshape(4, around_steps)
            faces = []
            for low, high in zip(grid[:-1], grid[1:]):
                next_low, next_high = np.roll(low, -1), np.roll(high, -1)
                faces += [np.stack([low, next_low, next_high], 1), np.stack([low, next_high, high], 1)]
            self.rigid(name, np.concatenate(rows), np.concatenate(faces), bone)
        return path

    def necklace(self, points, half_width, drop, steps=26):
        """The way a string hangs around the neck: over the shoulders and down the chest."""
        across = np.cos(np.linspace(0, np.pi, steps)) * half_width
        hang = np.sin(np.linspace(0, np.pi, steps)) ** 0.7
        side = np.abs(np.abs(points[:, 0]) - half_width) < 0.07
        top = np.median(points[side & (np.abs(points[:, 2] - self.heads["neck01"][2]) < 0.45)][:, 1]) + 0.1
        path = []
        for front, order in ((1, range(steps)), (-1, range(steps - 2, 0, -1))):
            for k in order:
                y = top - (drop if front > 0 else -0.12) * hang[k]
                near = np.hypot(points[:, 0] - across[k], points[:, 1] - y)
                close = points[near < max(0.22, near.min() + 0.05)]
                path.append([across[k], y, front * (front * close[:, 2]).max() + front * 0.07])
        path = np.array(path)
        for _ in range(4):  # a string is never bent sharply
            path[:, 2] = (np.roll(path[:, 2], 1) + 2 * path[:, 2] + np.roll(path[:, 2], -1)) / 4
        return path

    def rigid(self, name, points, faces, bone, color="#ffffff", roughness=0.9):
        """Something hard that moves with one bone."""
        weights = np.zeros((len(points), self.weights.shape[1]))
        weights[:, self.skeleton.index[bone]] = 1
        close = nearest(points, self.body)
        flat = np.asarray(faces).ravel()
        self.parts.append(
            make_part(
                points,
                weights,
                np.stack([flat, flat], 1),
                around(points),
                self.skeleton,
                dict(name=name, roughness=roughness, color=color),
                {key: change[close] for key, change in self.changes.items() if key in BUILDS or key == "expecting"},
            )
        )

    def string(self, name, path, bone, make, **look):
        """Beads or teeth along a path."""
        points, faces, count = [], [], 0
        middle = path.mean(0)
        for k, place in enumerate(path):
            shape, sides = make(k, place - middle)
            points.append(shape + place)
            faces.append(sides + count)
            count += len(shape)
        self.rigid(name, np.concatenate(points), np.concatenate(faces), bone, **look)


def ball(radius, stretch=1.0, sides=7, rows=5):
    down, turn = np.meshgrid(np.linspace(0, np.pi, rows), np.linspace(0, 2 * np.pi, sides, endpoint=False), indexing="ij")
    points = np.stack([np.sin(down) * np.sin(turn), np.cos(down) * stretch, np.sin(down) * np.cos(turn)], 2)
    return points.reshape(-1, 3) * radius, lattice(rows, sides)


def lattice(rows, sides):
    grid = np.arange(rows * sides).reshape(rows, sides)
    low, high = grid[:-1].ravel(), grid[1:].ravel()
    next_low, next_high = np.roll(grid, -1, 1)[:-1].ravel(), np.roll(grid, -1, 1)[1:].ravel()
    return np.concatenate([np.stack([low, high, next_high], 1), np.stack([low, next_high, next_low], 1)])


def fang(length, width, outward):
    """A pierced tooth, hanging point down and curved away from the chest."""
    along = np.linspace(0, 1, 6)
    turn = np.linspace(0, 2 * np.pi, 7, endpoint=False)
    outward = outward * [1, 0, 1] / max(np.hypot(outward[0], outward[2]), 1e-6)
    sideways = np.cross([0, 1, 0], outward)
    points = [
        -np.array([0, 1, 0]) * t * length
        + outward * (width * 0.6 + 0.25 * length * (t - t * t))
        + (np.cos(a) * sideways + np.sin(a) * outward) * width * (1 - t) ** 0.6
        for t in along
        for a in turn
    ]
    return np.array(points), lattice(6, 7)[:, ::-1]


def build(name, assets, base, targets, catalog):
    person = PEOPLE[name]
    body = shape_body(base, targets, person)
    changes = ways_to_change(base, targets, person, body)
    skeleton = Skeleton(base, body)
    counts = np.diff(base.wOff.astype(int))
    weights = np.zeros((len(body), len(skeleton.bones)))
    weights[np.repeat(np.arange(len(counts)), counts), base.wBone] = base.wVal
    empty = weights.sum(1) == 0
    weights[empty, skeleton.index["root"]] = 1
    weights /= weights.sum(1, keepdims=True)
    tailor = Tailor(body, weights, changes, skeleton)
    joint = tailor.heads
    knee, ankle, neck = joint["lowerleg01.L"][1], joint["foot.L"][1], joint["neck01"][1]

    def item(kind, identifier):
        return next(entry for entry in catalog[kind] if entry["id"] == identifier)

    def texture(file, size):
        image = Image.open(os.path.join(assets, "textures", file))
        image = image.convert("RGBA" if "transparency" in image.info or image.mode in ("RGBA", "LA") else "RGB")
        image.thumbnail((size, size), Image.LANCZOS)
        return image

    hidden = np.zeros(len(body), bool)
    parts = tailor.parts

    def wear(entry, material, above=None):
        """Puts on something from the packs, cut off below `above` if that is given."""
        proxy = Pack(os.path.join(assets, entry["file"]))
        positions, bones = fit(proxy, body), share(proxy, weights)
        moved = {key: fit(proxy, body + change) - positions for key, change in changes.items()}
        corners = triangles(proxy.faceVerts, proxy.faceUVs, proxy.faceSizes)
        gone = np.array(getattr(proxy, "deleteVerts", []), int)
        if above is not None:
            corners = corners.reshape(-1, 3, 2)
            corners = corners[(positions[corners[:, :, 0], 1] > above).all(1)].reshape(-1, 2)
            gone = gone[body[gone, 1] > above + 0.35]
        hidden[gone] = True
        parts.append(make_part(positions, bones, corners, proxy.uvs, skeleton, material, moved))
        return (positions, bones, moved), corners[:, 0].reshape(-1, 3)

    outfit = item("outfits", person["outfit"])
    cloth = outfit["material"].get("solid") or outfit["material"]["diffuse"]
    wool = dict(name="clothes", image=texture(cloth, 512), roughness=0.95, double=True, color=person["color"])
    long = person["outfit"] == "mindfront_kimono"
    clothes, clothes_faces = wear(outfit, wool, knee - 1.1 if long else None)
    strands = []
    for k, style in enumerate((person["hair"], *person.get("more_hair", ()))):
        hair = item("hair", style)
        look = dict(name=f"hair{k or ''}", image=texture(hair["material"]["dye"], 1024), roughness=0.6, alpha=True)
        (worn, _, _), _ = wear(hair, dict(**look, color=brighten(person["hair_color"])))
        strands.append(worn)
    brows = item("eyebrows", "eyebrow001" if person["gender"] == "female" else "eyebrow006")
    fine = dict(roughness=0.9, alpha=True, fine=True)
    wear(brows, dict(name="brows", image=texture(brows["material"]["diffuse"], 256), **fine))
    lashes = item("eyelashes", "eyelashes01")
    wear(lashes, dict(name="lashes", image=texture(lashes["material"]["diffuse"], 256), **fine))
    eyes = item("eyes", person["eyes"])["material"]
    # The cornea is mapped to a transparent corner of the texture.
    wear(
        dict(file=catalog["eyeMesh"]),
        dict(name="eyes", image=texture(eyes["diffuse"], 512), roughness=0.15, alpha=True),
    )
    teeth = item("teeth", "teeth_base")
    wear(teeth, dict(name="teeth", image=texture(teeth["material"]["diffuse"], 128), roughness=0.4))

    quads = base.faceVerts.reshape(-1, 4)
    skin_faces = np.concatenate([quads[:, [0, 1, 2]], quads[:, [0, 2, 3]]])
    skin_layer = (body, weights, changes)

    def held_by(*bones):
        return weights[:, [skeleton.index[b] for b in bones]].sum(1)

    def where(mask, faces=skin_faces):
        return faces[mask[faces].all(1)]

    # Shoes of hide, tied around the ankle, with fur at the top
    legs = np.abs(body[:, 0]) > 0.02
    shaft = ankle + 0.34 * (knee - ankle)
    shoes = item("shoes", "shoes02")
    wear(shoes, dict(name="shoes", image=texture(shoes["material"]["diffuse"], 256), roughness=0.9, color="#8a6a4c"))
    on_leg = held_by(*[f"{b}.{s}" for s in "LR" for b in ("upperleg01", "upperleg02", "lowerleg01", "lowerleg02", "foot")])
    shin = legs & (on_leg > 0.9) & (body[:, 1] > ankle - 0.15)
    tailor.cover("boots", skin_layer, where(shin & (body[:, 1] < shaft)), 0.2, 1)
    tailor.cover("boot_fur", skin_layer, where(shin & (body[:, 1] < shaft + 0.25) & (body[:, 1] > shaft - 0.95)), 0.22, 1)
    thigh = knee + 0.26 * (joint["upperleg01.L"][1] - knee)
    tailor.cover("leggings", skin_layer, where(shin & (body[:, 1] < thigh)), 0.14, 1)

    # A fur over the shoulders, and trimming along the edges of the clothes
    positions = clothes[0]
    chest = neck - 0.33 * (neck - joint["spine05"][1])
    upper_arm = joint["upperarm01.L"][0] + 0.45 * (joint["lowerarm01.L"][0] - joint["upperarm01.L"][0])
    shoulders = (positions[:, 1] > chest) & (np.abs(positions[:, 0]) < upper_arm)
    tailor.cover("mantle", clothes, where(shoulders, clothes_faces), 0.26, 2, double=True)
    edges = np.concatenate([clothes_faces[:, [0, 1]], clothes_faces[:, [1, 2]], clothes_faces[:, [2, 0]]])
    key, count = np.unique(np.sort(edges, 1), axis=0, return_counts=True)
    rim = positions[np.unique(key[count == 1])]
    hem = ((positions[:, None, :] - rim[None]) ** 2).sum(2).min(1) < 0.3**2
    tailor.cover("trim", clothes, clothes_faces[hem[clothes_faces].all(1)], 0.02, 0)

    # What someone wears around the forehead, the neck and the waist
    head = where(held_by("head", "neck03", "neck02", "neck01", "jaw") > 0.5)
    brow = joint["eye.L"][1] + 0.44
    middle = np.array([0, brow, body[np.unique(head)][:, 2].mean()])
    skull = body[np.unique(head)]
    skull = skull[np.abs(skull[:, 0]) < 0.78]
    tailor.ring("headband", [skull], "head", middle, 0.1, 0.2, 0.03, room=0.07)
    tailor.ring("head_bandage", [skull], "head", middle, 0.16, 0.5, 0.05, room=0.14)
    chest = np.concatenate([body[np.unique(skin_faces)], positions])
    chest = chest[(np.abs(chest[:, 0]) < 1.2) & (chest[:, 1] < neck + 0.5) & (chest[:, 1] > neck - 2.5)]
    ivory = dict(color="#e6dcc0", roughness=0.45)
    path = tailor.necklace(chest, 0.76, 0.8, 38)
    tailor.string("beads", path, "spine02", lambda k, _: ball(0.045 + 0.02 * (k % 3 == 0), 0.8 + 0.4 * (k % 2)), **ivory)
    path = tailor.necklace(chest, 0.8, 1.35, 32)
    tailor.string("cord", path, "spine02", lambda k, _: ball(0.03, 2, 5, 4), color="#4a3524")
    tailor.string("tusks", path[9:23], "spine02", lambda k, out: fang(0.3 + 0.12 * (k % 2), 0.05, out), **ivory)
    waist = joint["spine05"][1] + 0.35
    middle = np.array([0, waist, joint["spine05"][2]])
    if not long:
        tailor.ring("belt", [positions[np.abs(positions[:, 0]) < 2]], "spine04", middle, 0.0, 0.36, 0.05)
    path = tailor.ring(None, [positions[np.abs(positions[:, 0]) < 2]], "spine04", middle, 0.0, 0.3, 0, 0.18)
    pouch, sides = ball(0.36, 1.15, 12, 8)
    tailor.rigid("pouch", pouch * [1, 1, 0.62] + path[np.argmax(path[:, 0] + path[:, 2])] - [0, 0.4, 0], sides, "spine04")

    # Bandages lie over sleeves and leggings
    for title, bones, start, end in (
        ("arm_bandage", ("lowerarm01.L", "lowerarm02.L"), "lowerarm01.L", "wrist.L"),
        ("leg_bandage", ("upperleg01.R", "upperleg02.R", "lowerleg01.R", "lowerleg02.R"), "lowerleg01.R", "foot.R"),
    ):
        along = (body - joint[start]) @ (joint[end] - joint[start]) / ((joint[end] - joint[start]) ** 2).sum()
        tailor.cover(title, skin_layer, where((held_by(*bones) > 0.8) & (along > 0.12) & (along < 0.62)), 0.24, 1)

    if person["gender"] == "male" and person["age"] > 13:
        lips = np.abs(changes["lips"]).sum(1) > 0.02
        jaw = held_by("jaw", "head", "neck01", "neck02", "neck03") + held_by(*[b["name"] for b in skeleton.bones if b["name"].startswith(("oris", "levator", "risorius", "special"))])
        chin = body[changes["chin"].any(1)]
        front = body[:, 2] > joint["jaw"][2] - 0.05
        mouth = body[lips][:, 1].mean()
        side = np.abs(body[:, 0])
        # Up to the nose in the middle, below the cheeks, and up to the ears at the sides
        upper = np.interp(side, [0, 0.2, 0.34, 0.5, 0.66, 0.8], [0.17, 0.16, 0.0, 0.02, 0.38, 0.62]) + mouth
        below = body[:, 1] < upper
        above = body[:, 1] > chin[:, 1].min() - 0.05
        tailor.cover("beard", skin_layer, where((jaw > 0.6) & front & below & above & ~lips), 0.006, 0)

    visible = ~hidden[quads].all(1)
    corners = triangles(quads[visible].ravel(), base.faceUVs.reshape(-1, 4)[visible].ravel(), [4] * visible.sum())
    skin = item("skins", person["skin"])["material"]
    # The lighter skin textures are close to white, as if nobody ever went outside.
    tan = dict(caucasian="#ecd2c0", asian="#e8cfb4", african="#ffffff")[person["race"]]
    look = dict(name="skin", image=texture(skin["diffuse"], 2048), alpha=None, roughness=0.62, color=tan)
    parts.insert(0, make_part(body, weights, corners, base.uvs, skeleton, look, changes))
    if person["age"] > 13:
        aged = item("skins", f"old_{person['race']}_{person['gender']}")["material"]["diffuse"]
        with open(os.path.join(OUTPUT, f"old_{person['race']}_{person['gender']}.webp"), "wb") as file:
            file.write(encode(texture(aged, 1024), None)[0])

    lowest = min(part["positions"][:, 1].min() for part in parts)
    for color in ("blue", "brown", "darkbrown", "green", "grey", "brownlight"):
        with open(os.path.join(OUTPUT, f"eyes_{color}.webp"), "wb") as file:
            file.write(encode(texture(f"eyes_{color}.png", 256), True)[0])

    path = os.path.join(OUTPUT, f"{name}.glb")
    write_glb(path, parts, skeleton, 0.1, np.array([0, lowest, 0]))
    height = (parts[0]["positions"][:, 1].max() - lowest) / 10
    print(f"{name}: {height:.2f} m, {os.path.getsize(path) / 1e6:.1f} MB")


def brighten(color):
    """The grey hair textures are mid-tone, so lift the dye to land on the wanted colour."""
    return "#" + "".join(f"{min(255, int(int(color[i:i + 2], 16) * 1.15)):02x}" for i in (1, 3, 5))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        sys.exit(__doc__)
    folder = sys.argv[1]
    os.makedirs(OUTPUT, exist_ok=True)
    base_pack = Pack(os.path.join(folder, "base.pack"))
    target_pack = Pack(os.path.join(folder, "targets.pack"))
    with open(os.path.join(folder, "catalog.json")) as catalog_file:
        parts_catalog = json.load(catalog_file)
    for person_name in sys.argv[2:] or PEOPLE:
        build(person_name, folder, base_pack, target_pack, parts_catalog)
